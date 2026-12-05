import sqlite3

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.config import obter_config
from mainerp.data.models.base_model import BaseModel

# \erp\model\produto.py
from mainerp.data.money import de_centavos, para_centavos


class Produto(BaseModel):
    TABLE_NAME = "produtos"

    def __init__(
        self,
        id=None,
        nome="",
        preco_custo=0.0,
        preco_venda=0.0,
        estoque=0,
        fornecedor_id=None,
        ativo=True,
        tamanho="",
        cor="",
        ea="",
        referencia="",
        fornecedor_nome="Nenhum",
    ):
        self.id = id
        self.nome = nome
        self.preco_custo = preco_custo
        self.preco_venda = preco_venda
        self.estoque = estoque
        self.fornecedor_id = fornecedor_id
        self.ativo = ativo
        self.tamanho = tamanho
        self.cor = cor
        self.ea = ea
        self.referencia = referencia
        self.fornecedor_nome = fornecedor_nome

    @staticmethod
    def estoque_negativo_permitido() -> bool:
        """Opção "Permitir estoque negativo" de Configurações."""
        return obter_config().obter_permitir_estoque_negativo()

    @staticmethod
    def markup_minimo() -> float | None:
        """Markup mínimo de Configurações, em % sobre o custo (``None``: nenhum)."""
        return obter_config().obter_markup_minimo()

    def _precos_gravados(self) -> tuple[int, int] | None:
        """Custo e venda gravados, em centavos, ou ``None`` para produto novo."""
        if not self.id:
            return None
        resultado = Produto.executar_query(
            "SELECT preco_custo_centavos, preco_venda_centavos FROM produtos "
            "WHERE id = ?",
            (self.id,),
        )
        if not isinstance(resultado, list):
            raise TypeError("A consulta dos preços não retornou uma lista.")
        return (int(resultado[0][0]), int(resultado[0][1])) if resultado else None

    def _preco_abaixo_do_minimo(
        self, custo_centavos: int, venda_centavos: int
    ) -> str | None:
        """Mensagem de recusa se o preço de venda ficar abaixo do markup mínimo.

        Só é conferido em produto novo ou quando o custo ou a venda mudam: um
        produto antigo abaixo do mínimo continua sendo vendido, inativado e
        reativado normalmente (essas operações também gravam o produto).
        """
        from mainerp.domain.utils.produto_utils import (
            centavos_por_markup,
            formatar_percentual,
        )

        markup = Produto.markup_minimo()
        if markup is None:
            return None
        minimo = centavos_por_markup(custo_centavos, markup)
        if venda_centavos >= minimo:
            return None
        if self._precos_gravados() == (custo_centavos, venda_centavos):
            return None
        preco = f"R$ {de_centavos(minimo):.2f}".replace(".", ",")
        return (
            f"O preço de venda está abaixo do mínimo de {preco}, que corresponde "
            f"ao markup mínimo de {formatar_percentual(markup)} sobre o custo "
            "definido em Configurações."
        )

    def _estoque_gravado(self) -> int | None:
        """Estoque atual no banco, ou ``None`` para produto ainda não gravado."""
        if not self.id:
            return None
        resultado = Produto.executar_query(
            "SELECT estoque FROM produtos WHERE id = ?", (self.id,)
        )
        if not isinstance(resultado, list):
            raise TypeError("A consulta do estoque não retornou uma lista.")
        return int(resultado[0][0] or 0) if resultado else None

    def _estoque_negativo_recusado(self) -> bool:
        """Sem a opção, recusa deixar o estoque negativo ou mais negativo.

        Um estoque que já estava negativo pode ser mantido ou aumentado.
        """
        estoque = int(self.estoque or 0)
        if estoque >= 0 or Produto.estoque_negativo_permitido():
            return False
        gravado = self._estoque_gravado()
        return gravado is None or estoque < gravado

    def salvar(self):
        from mainerp.domain.utils.produto_utils import ProdutoUtils

        erros = ProdutoUtils.validar_produto(
            self.nome, self.preco_custo, self.preco_venda
        )
        if self._estoque_negativo_recusado():
            erros.append(
                "O estoque não pode ficar negativo (um estoque que já está "
                "negativo pode ser mantido ou aumentado). Para permitir, marque "
                '"Permitir estoque negativo" em Configurações.'
            )
        if erros:
            raise ValueError("\n".join(erros))

        custo_centavos = para_centavos(self.preco_custo)
        venda_centavos = para_centavos(self.preco_venda)
        abaixo_do_minimo = self._preco_abaixo_do_minimo(custo_centavos, venda_centavos)
        if abaixo_do_minimo:
            raise ValueError(abaixo_do_minimo)
        self.preco_custo = float(de_centavos(custo_centavos))
        self.preco_venda = float(de_centavos(venda_centavos))

        if self.id:
            query = """
                UPDATE produtos
                SET nome=?, preco_custo_centavos=?, preco_venda_centavos=?,
                    estoque=?, fornecedor_id=?, ativo=?, tamanho=?, cor=?, ea=?,
                    referencia=?
                WHERE id=?
            """
            params = (
                self.nome,
                custo_centavos,
                venda_centavos,
                self.estoque,
                self.fornecedor_id,
                self.ativo,
                self.tamanho,
                self.cor,
                self.ea,
                self.referencia,
                self.id,
            )
        else:
            query = """
                INSERT INTO produtos
                (nome, preco_custo_centavos, preco_venda_centavos, estoque,
                 fornecedor_id, ativo, tamanho, cor, ea, referencia)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            params = (
                self.nome,
                custo_centavos,
                venda_centavos,
                self.estoque,
                self.fornecedor_id,
                self.ativo,
                self.tamanho,
                self.cor,
                self.ea,
                self.referencia,
            )

        result = self.executar_query(query, params)
        if not self.id:
            if not isinstance(result, int):
                raise RuntimeError("A inserção do produto não retornou um ID.")
            self.id = result
        return self.id

    def atualizar_estoque(self, nova_quantidade):
        self.estoque = nova_quantidade
        self.salvar()

    @staticmethod
    def buscar_quantidade_em_condicionais(
        produto_id, ignorar_condicional_id=None, cursor=None
    ) -> int:
        """Soma as unidades do produto reservadas em condicionais ativas."""
        query = """
            SELECT COALESCE(SUM(ic.quantidade), 0)
            FROM itens_condicional ic
            INNER JOIN condicionais c ON c.id = ic.condicional_id
            WHERE ic.produto_id = ? AND c.status = 'ativa'
              AND (? IS NULL OR c.id <> ?)
        """
        params = (produto_id, ignorar_condicional_id, ignorar_condicional_id)
        if cursor is None:
            resultado = Produto.executar_query(query, params)
        else:
            cursor.execute(query, params)
            resultado = cursor.fetchall()
        if not isinstance(resultado, list):
            raise TypeError("A consulta de condicionais ativas não retornou uma lista.")
        return int(resultado[0][0]) if resultado else 0

    @staticmethod
    def listar_reservas_em_condicionais(
        produto_id, ignorar_condicional_id=None
    ) -> list[tuple[int, str, str | None, int]]:
        """Condicionais ativas que reservam o produto, das mais antigas às mais novas.

        Cada item: (id da condicional, cliente, devolução prevista, quantidade).
        """
        resultado = Produto.executar_query(
            """
            SELECT c.id, COALESCE(cl.nome, ''), c.data_prevista_devolucao,
                   SUM(ic.quantidade)
            FROM itens_condicional ic
            INNER JOIN condicionais c ON c.id = ic.condicional_id
            LEFT JOIN clientes cl ON cl.id = c.cliente_id
            WHERE ic.produto_id = ? AND c.status = 'ativa'
              AND (? IS NULL OR c.id <> ?)
            GROUP BY c.id
            ORDER BY c.data_prevista_devolucao, c.id
            """,
            (produto_id, ignorar_condicional_id, ignorar_condicional_id),
        )
        if not isinstance(resultado, list):
            raise TypeError("A consulta de condicionais ativas não retornou uma lista.")
        return [
            (int(id_), str(cliente), data, int(quantidade))
            for id_, cliente, data, quantidade in resultado
        ]

    def calcular_estoque_livre(self, ignorar_condicional_id=None) -> int:
        """Físico menos condicionais ativas; negativo quando faltam unidades."""
        estoque = int(self.estoque or 0)
        if self.id is None:
            return estoque
        reservado = self.buscar_quantidade_em_condicionais(
            self.id, ignorar_condicional_id
        )
        return estoque - reservado

    def calcular_estoque_disponivel(self, ignorar_condicional_id=None) -> int:
        """Estoque que pode ser vendido ou entregue: físico menos condicionais ativas."""
        return max(0, self.calcular_estoque_livre(ignorar_condicional_id))

    def pode_ser_inativado(self):
        """
        Verifica se o produto pode ser inativado.
        Retorna um dicionário com 'pode' (bool) e 'motivos' (lista de strings)
        """
        motivos = []

        # Verifica se tem estoque
        if self.estoque > 0:
            motivos.append(f"Produto possui estoque: {self.estoque} unidades")

        # Verifica se está em pedidos ativos
        pedidos_count = self._contar_pedidos_ativos()
        if pedidos_count is None:
            motivos.append("Não foi possível verificar os pedidos que contêm o produto")
        elif pedidos_count > 0:
            motivos.append(f"Produto está em {pedidos_count} pedido(s) ativo(s)")

        # Verifica se está em condicionais ativas
        condicionais_count = self._contar_condicionais_ativas()
        if condicionais_count is None:
            motivos.append(
                "Não foi possível verificar as condicionais que contêm o produto"
            )
        elif condicionais_count > 0:
            motivos.append(
                f"Produto está em {condicionais_count} condicional(ais) ativa(s)"
            )

        return {"pode": len(motivos) == 0, "motivos": motivos}

    def _contar_pedidos_ativos(self) -> int | None:
        """Conta quantos pedidos ativos contêm este produto (None se a consulta falhar)."""
        try:
            query = """
                SELECT COUNT(DISTINCT p.id)
                FROM pedidos p
                INNER JOIN itens_pedido ip ON p.id = ip.pedido_id
                WHERE ip.produto_id = ? AND p.status IN ('aberto', 'pendente', 'processando')
            """
            result = self.executar_query(query, (self.id,))
            if not isinstance(result, list):
                raise TypeError("A consulta de pedidos ativos não retornou uma lista.")
            return result[0][0] if result else 0
        except sqlite3.Error:
            # Sem a verificação, a inativação é recusada.
            registrar_excecao(
                __name__,
                "Exception handled in Produto._contar_pedidos_ativos in models/produto.py",
            )
            return None

    def _contar_condicionais_ativas(self) -> int | None:
        """Conta quantas condicionais ativas contêm este produto (None se a consulta falhar)."""
        try:
            query = """
                SELECT COUNT(DISTINCT c.id)
                FROM condicionais c
                INNER JOIN itens_condicional ic ON c.id = ic.condicional_id
                WHERE ic.produto_id = ? AND c.status = 'ativa'
            """
            result = self.executar_query(query, (self.id,))
            if not isinstance(result, list):
                raise TypeError(
                    "A consulta de condicionais ativas não retornou uma lista."
                )
            return result[0][0] if result else 0
        except sqlite3.Error:
            # Sem a verificação, a inativação é recusada.
            registrar_excecao(
                __name__,
                "Exception handled in Produto._contar_condicionais_ativas in models/produto.py",
            )
            return None

    def inativar(self):
        """Inativa o produto após verificar se é possível"""
        verificacao = self.pode_ser_inativado()
        if not verificacao["pode"]:
            raise ValueError(
                "Produto não pode ser inativado:\n" + "\n".join(verificacao["motivos"])
            )

        self.ativo = False
        self.salvar()

    def reativar(self):
        self.ativo = True
        self.salvar()

    def buscar_entradas(self):
        """Retorna compras recebidas deste produto, da mais recente para a mais antiga."""
        if self.id is None:
            return []

        query = """
            SELECT p.data_recebimento, ip.quantidade, ip.preco_custo_centavos
            FROM itens_pedido ip
            INNER JOIN pedidos p ON p.id = ip.pedido_id
            WHERE ip.produto_id = ? AND p.status = 'recebido'
            ORDER BY p.data_recebimento DESC, p.id DESC, ip.id DESC
        """
        resultados = self.executar_query(query, (self.id,))
        if not isinstance(resultados, list):
            raise TypeError("A consulta de entradas não retornou uma lista.")
        return [
            {
                "data": data,
                "quantidade": quantidade,
                "valor_unitario": float(de_centavos(valor_centavos)),
            }
            for data, quantidade, valor_centavos in resultados
        ]

    @staticmethod
    def buscar_todos(apenas_ativos=True):
        query = """
            SELECT p.id, p.nome, p.preco_custo_centavos,
                   p.preco_venda_centavos, p.estoque, p.fornecedor_id, p.ativo,
                   p.tamanho, p.cor, p.ea, p.referencia, f.nome
            FROM produtos p
            LEFT JOIN fornecedores f ON p.fornecedor_id = f.id
        """
        if apenas_ativos:
            query += " WHERE p.ativo = 1"
        query += " ORDER BY p.nome"

        resultados = Produto.executar_query(query)
        if not isinstance(resultados, list):
            raise TypeError("A consulta de produtos não retornou uma lista.")
        produtos = []
        for row in resultados:
            # Trata campos que podem não existir em DBs antigos
            produto = Produto(
                id=row[0],
                nome=row[1],
                preco_custo=float(de_centavos(row[2])),
                preco_venda=float(de_centavos(row[3])),
                estoque=row[4],
                fornecedor_id=row[5],
                ativo=row[6],
                tamanho=row[7] if len(row) > 7 else "",
                cor=row[8] if len(row) > 8 else "",
                ea=row[9] if len(row) > 9 else "",
                referencia=row[10] if len(row) > 10 else "",
                fornecedor_nome=row[11] if len(row) > 11 and row[11] else "Nenhum",
            )
            produtos.append(produto)

        return produtos

    @staticmethod
    def buscar_por_id(produto_id):
        query = """
            SELECT p.id, p.nome, p.preco_custo_centavos,
                   p.preco_venda_centavos, p.estoque, p.fornecedor_id, p.ativo,
                   p.tamanho, p.cor, p.ea, p.referencia, f.nome
            FROM produtos p
            LEFT JOIN fornecedores f ON p.fornecedor_id = f.id
            WHERE p.id = ?
        """

        resultados = Produto.executar_query(query, (produto_id,))
        if not isinstance(resultados, list):
            raise TypeError("A consulta por produto não retornou uma lista.")
        if resultados:
            row = resultados[0]
            produto = Produto(
                id=row[0],
                nome=row[1],
                preco_custo=float(de_centavos(row[2])),
                preco_venda=float(de_centavos(row[3])),
                estoque=row[4],
                fornecedor_id=row[5],
                ativo=row[6],
                tamanho=row[7] if len(row) > 7 else "",
                cor=row[8] if len(row) > 8 else "",
                ea=row[9] if len(row) > 9 else "",
                referencia=row[10] if len(row) > 10 else "",
                fornecedor_nome=row[11] if len(row) > 11 and row[11] else "Nenhum",
            )
            return produto
        return None
