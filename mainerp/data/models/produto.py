import sqlite3
from datetime import date

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.config import Config, obter_config
from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models import base_model
from mainerp.data.models.base_model import BaseModel

# \erp\model\produto.py
from mainerp.data.money import de_centavos, moeda_centavos, para_centavos

ESTOQUE_NEGATIVO_RECUSADO = (
    "O estoque não pode ficar negativo (um estoque que já está "
    "negativo pode ser mantido ou aumentado). Para permitir, marque "
    '"Permitir estoque negativo" em Configurações.'
)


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
        grupo="",
        subgrupo="",
        colecao="",
        preco_promocional: float | None = None,
        promocao_inicio: date | None = None,
        promocao_fim: date | None = None,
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
        self.grupo = grupo
        self.subgrupo = subgrupo
        self.colecao = colecao
        self.preco_promocional = preco_promocional
        self.promocao_inicio = promocao_inicio
        self.promocao_fim = promocao_fim

    @staticmethod
    def estoque_negativo_permitido() -> bool:
        """Opção "Permitir estoque negativo" de Configurações."""
        return obter_config().obter_permitir_estoque_negativo()

    @staticmethod
    def campos_obrigatorios() -> tuple[str, ...]:
        """Campos exigidos no cadastro pelas Configurações, na ordem da tela."""
        exigidos = obter_config().obter_campos_obrigatorios_produto()
        return tuple(c for c in Config.CAMPOS_OBRIGATORIOS_PRODUTO if c in exigidos)

    def conferir_obrigatorios(self) -> None:
        """Lança ``DadoInvalido`` se faltar um campo exigido em Configurações.

        É conferido pelo cadastro (incluir ou editar), não em toda gravação:
        um produto antigo sem cor ou tamanho continua sendo vendido.
        """
        mensagens = {
            "cor": "Informe a cor do produto: ela é obrigatória pelas Configurações.",
            "tamanho": (
                "Informe o tamanho do produto: ele é obrigatório pelas Configurações."
            ),
        }
        for campo in Produto.campos_obrigatorios():
            if not (getattr(self, campo) or "").strip():
                raise DadoInvalido(campo, mensagens[campo])

    @staticmethod
    def markup_minimo() -> float | None:
        """Markup mínimo de Configurações, em % sobre o custo (``None``: nenhum)."""
        return obter_config().obter_markup_minimo()

    def _precos_gravados(self) -> tuple[int, int] | None:
        """Custo e venda gravados, em centavos, ou ``None`` para produto novo."""
        if not self.id:
            return None
        resultado = DatabaseUtils.executar_query(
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

    def promocao_vigente(self, hoje: date | None = None) -> bool:
        """Há preço promocional e ``hoje`` está no período (início e fim incluídos)."""
        hoje = hoje or date.today()
        return (
            self.preco_promocional is not None
            and (self.promocao_inicio is None or self.promocao_inicio <= hoje)
            and (self.promocao_fim is None or hoje <= self.promocao_fim)
        )

    def _conferir_promocao(self, venda_centavos: int) -> int | None:
        """Preço promocional a gravar, em centavos, ou ``DadoInvalido``.

        Pode ficar abaixo do markup mínimo, mas é sempre menor que o preço de
        venda: baixar a venda até ele exige ajustar ou remover a promoção.
        """
        if self.preco_promocional is None:
            if self.promocao_inicio or self.promocao_fim:
                raise DadoInvalido(
                    "preco_promocional",
                    "Informe o preço promocional ou apague as datas da promoção.",
                )
            return None
        promocional = para_centavos(self.preco_promocional)
        if promocional <= 0:
            raise DadoInvalido(
                "preco_promocional", "O preço promocional deve ser maior que zero."
            )
        if promocional >= venda_centavos:
            raise DadoInvalido(
                "preco_promocional",
                f"O preço promocional ({moeda_centavos(promocional)}) deve ser menor "
                f"que o preço de venda ({moeda_centavos(venda_centavos)}). "
                "Ajuste ou remova a promoção.",
            )
        if (
            self.promocao_inicio
            and self.promocao_fim
            and self.promocao_fim < self.promocao_inicio
        ):
            raise DadoInvalido(
                "promocao_fim", "O fim da promoção não pode ser anterior ao início."
            )
        return promocional

    def _conferir_ea(self) -> str:
        """EAN a gravar ("" para usar o automático) ou ``DadoInvalido``.

        O EAN digitado só é conferido quando muda: um produto antigo com EAN
        fora do padrão continua sendo vendido, inativado e reativado (essas
        operações também gravam o produto). Nunca aceita o EAN de outro produto.
        """
        from mainerp.domain.utils.ean import normalizar_ean, validar_ean

        ea = normalizar_ean(self.ea)
        if not ea:
            return ""
        gravado = None
        if self.id:
            resultado = DatabaseUtils.executar_query(
                "SELECT ea FROM produtos WHERE id = ?", (self.id,)
            )
            if isinstance(resultado, list) and resultado:
                gravado = normalizar_ean(resultado[0][0])
        if ea == gravado:
            return ea
        try:
            ea = validar_ean(ea, self.id)
        except ValueError as erro:
            raise DadoInvalido("ea", str(erro)) from erro
        outro = DatabaseUtils.executar_query(
            "SELECT id, nome FROM produtos WHERE ea = ? AND id IS NOT ?",
            (ea, self.id),
        )
        if isinstance(outro, list) and outro:
            raise DadoInvalido(
                "ea",
                f"O EAN {ea} já é usado pelo produto {outro[0][0]} - {outro[0][1]}.",
            )
        return ea

    def salvar(self):
        """Grava o cadastro. O estoque só é gravado na inclusão: depois, muda
        apenas pelas movimentações (``MovimentacaoEstoque``)."""
        from mainerp.domain.utils.produto_utils import ProdutoUtils

        erros = ProdutoUtils.validar_produto(
            self.nome, self.preco_custo, self.preco_venda
        )
        if (
            not self.id
            and int(self.estoque or 0) < 0
            and not Produto.estoque_negativo_permitido()
        ):
            erros.append(ESTOQUE_NEGATIVO_RECUSADO)
        if erros:
            raise ValueError("\n".join(erros))

        custo_centavos = para_centavos(self.preco_custo)
        venda_centavos = para_centavos(self.preco_venda)
        abaixo_do_minimo = self._preco_abaixo_do_minimo(custo_centavos, venda_centavos)
        if abaixo_do_minimo:
            raise ValueError(abaixo_do_minimo)
        promocional_centavos = self._conferir_promocao(venda_centavos)
        ea = self._conferir_ea()
        self.preco_custo = float(de_centavos(custo_centavos))
        self.preco_venda = float(de_centavos(venda_centavos))

        from mainerp.domain.utils.ean import ean_interno

        try:
            # A inclusão e o EAN automático (que usa o código gerado) são
            # gravados juntos.
            with base_model.obter_database().transacao():
                if self.id:
                    DatabaseUtils.executar_query(
                        """
                        UPDATE produtos
                        SET nome=?, preco_custo_centavos=?, preco_venda_centavos=?,
                            fornecedor_id=?, ativo=?, tamanho=?, cor=?,
                            ea=?, referencia=?, grupo=?, subgrupo=?, colecao=?,
                            preco_promocional_centavos=?, promocao_inicio=?,
                            promocao_fim=?
                        WHERE id=?
                        """,
                        (
                            self.nome,
                            custo_centavos,
                            venda_centavos,
                            self.fornecedor_id,
                            self.ativo,
                            self.tamanho,
                            self.cor,
                            ea or ean_interno(self.id),
                            self.referencia,
                            self.grupo,
                            self.subgrupo,
                            self.colecao,
                            promocional_centavos,
                            self.promocao_inicio,
                            self.promocao_fim,
                            self.id,
                        ),
                    )
                    produto_id = self.id
                else:
                    produto_id = DatabaseUtils.executar_query(
                        """
                        INSERT INTO produtos
                        (nome, preco_custo_centavos, preco_venda_centavos, estoque,
                         fornecedor_id, ativo, tamanho, cor, ea, referencia,
                         grupo, subgrupo, colecao, preco_promocional_centavos,
                         promocao_inicio, promocao_fim)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            self.nome,
                            custo_centavos,
                            venda_centavos,
                            self.estoque,
                            self.fornecedor_id,
                            self.ativo,
                            self.tamanho,
                            self.cor,
                            ea or None,
                            self.referencia,
                            self.grupo,
                            self.subgrupo,
                            self.colecao,
                            promocional_centavos,
                            self.promocao_inicio,
                            self.promocao_fim,
                        ),
                    )
                    if not isinstance(produto_id, int):
                        raise RuntimeError("A inserção do produto não retornou um ID.")
                    if not ea:
                        DatabaseUtils.executar_query(
                            "UPDATE produtos SET ea = ? WHERE id = ?",
                            (ean_interno(produto_id), produto_id),
                        )
        except sqlite3.IntegrityError as erro:
            if "produtos.ea" in str(erro):
                raise DadoInvalido(
                    "ea", "Este EAN já é usado por outro produto."
                ) from erro
            raise
        self.id = produto_id
        self.ea = ea or ean_interno(produto_id)
        return self.id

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
            resultado = DatabaseUtils.executar_query(query, params)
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
        resultado = DatabaseUtils.executar_query(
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
            result = DatabaseUtils.executar_query(query, (self.id,))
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
            result = DatabaseUtils.executar_query(query, (self.id,))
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
        resultados = DatabaseUtils.executar_query(query, (self.id,))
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

    _CONSULTA = """
        SELECT p.id, p.nome, p.preco_custo_centavos,
               p.preco_venda_centavos, p.estoque, p.fornecedor_id, p.ativo,
               p.tamanho, p.cor, p.ea, p.referencia, f.nome,
               p.grupo, p.subgrupo, p.colecao,
               p.preco_promocional_centavos, p.promocao_inicio, p.promocao_fim
        FROM produtos p
        LEFT JOIN fornecedores f ON p.fornecedor_id = f.id
    """

    @staticmethod
    def _de_linha(row) -> "Produto":
        """Produto de uma linha de ``_CONSULTA``."""
        # Trata campos que podem não existir em DBs antigos
        return Produto(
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
            grupo=row[12] if len(row) > 12 else "",
            subgrupo=row[13] if len(row) > 13 else "",
            colecao=row[14] if len(row) > 14 else "",
            preco_promocional=(
                float(de_centavos(row[15]))
                if len(row) > 15 and row[15] is not None
                else None
            ),
            promocao_inicio=(
                date.fromisoformat(row[16]) if len(row) > 16 and row[16] else None
            ),
            promocao_fim=(
                date.fromisoformat(row[17]) if len(row) > 17 and row[17] else None
            ),
        )

    @staticmethod
    def _consultar(filtro: str = "", parametros: tuple = ()) -> list["Produto"]:
        resultados = DatabaseUtils.executar_query(
            Produto._CONSULTA + filtro, parametros
        )
        if not isinstance(resultados, list):
            raise TypeError("A consulta de produtos não retornou uma lista.")
        return [Produto._de_linha(row) for row in resultados]

    @staticmethod
    def buscar_todos(apenas_ativos=True):
        filtro = " WHERE p.ativo = 1" if apenas_ativos else ""
        return Produto._consultar(filtro + " ORDER BY p.nome")

    @staticmethod
    def buscar_por_id(produto_id):
        produtos = Produto._consultar(" WHERE p.id = ?", (produto_id,))
        return produtos[0] if produtos else None

    @staticmethod
    def buscar_por_ea(ea: str) -> list["Produto"]:
        """Produtos com o código de barras (EAN), ativos ou não, pelo código."""
        ea = ea.strip()
        if not ea:
            return []
        return Produto._consultar(" WHERE TRIM(p.ea) = ? ORDER BY p.id", (ea,))
