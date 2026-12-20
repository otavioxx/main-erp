# \erp\database.py
import logging
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import ClassVar, Iterator

from mainerp.core.config import config
from mainerp.data.money import para_centavos

logger = logging.getLogger(__name__)

# Maior diferença, em centavos, corrigida na parcela em aberto pela migração 7.
LIMITE_AJUSTE_PARCELA_CENTAVOS = 5


def normalizar_opcao(nome: str | None) -> str:
    """Cor, tamanho, grupo etc. como fica nas listas: maiúsculas e espaços simples."""
    return " ".join((nome or "").split()).upper()


def _adaptar_data(valor: date) -> str:
    return valor.isoformat()


def _adaptar_data_hora(valor: datetime) -> str:
    return valor.isoformat(" ")


sqlite3.register_adapter(date, _adaptar_data)
sqlite3.register_adapter(datetime, _adaptar_data_hora)

# Partes do endereço da empresa (migração 6), na ordem de exibição.
COLUNAS_ENDERECO_EMPRESA = (
    "logradouro",
    "numero",
    "complemento",
    "bairro",
    "cidade",
    "uf",
    "cep",
)


class MigracaoError(RuntimeError):
    """Falha ao atualizar o esquema do banco de dados."""


class Database:
    """Acesso ao SQLite com migrações numeradas.

    O esquema é controlado por ``PRAGMA user_version``. Cada migração roda uma
    única vez, dentro de uma transação, e antes de qualquer migração pendente
    é feito um backup automático do banco em ``<dados>/backups``.

    COMO ADICIONAR UMA ALTERAÇÃO DE ESQUEMA
    1. escreva um método ``_migracao_NNN_descricao(self)``;
    2. registre-o em ``MIGRACOES`` com o próximo número;
    3. prefira migrações aditivas; alterações incompatíveis exigem proteção
       contra abertura por versões anteriores e procedimento de recuperação.
    """

    # (versão, nome do método). Nunca renumere nem apague entradas antigas.
    MIGRACOES: ClassVar[list[tuple[int, str]]] = [
        (1, "_migracao_001_esquema_base"),
        (2, "_migracao_002_indices_consultas_frequentes"),
        (3, "_migracao_003_valores_monetarios_centavos"),
        (4, "_migracao_004_remover_colunas_reais"),
        (5, "_migracao_005_devolucoes_e_vales_troca"),
        (6, "_migracao_006_endereco_da_empresa"),
        (7, "_migracao_007_saldos_do_crediario"),
        (8, "_migracao_008_cores_e_tamanhos"),
        (9, "_migracao_009_ean_dos_produtos"),
        (10, "_migracao_010_grupo_subgrupo_e_colecao"),
        (11, "_migracao_011_movimentacoes_de_estoque"),
        (12, "_migracao_012_preco_promocional"),
        (13, "_migracao_013_inventarios"),
        (14, "_migracao_014_quem_recebeu"),
    ]

    MANTER_BACKUPS_MIGRACAO = 10
    _savepoint_ids = iter(range(1, 2**63))

    def __init__(self, db_name=None):
        self.db_name = db_name or config.obter_caminho_banco()
        self.connection = None
        try:
            self.migrar()
        except Exception:
            self.close_connection()
            raise

    def get_connection(self):
        if self.connection is None:
            self.connection = sqlite3.connect(self.db_name)
            self.connection.execute("PRAGMA foreign_keys = ON")
        return self.connection

    def close_connection(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    @contextmanager
    def transacao(self) -> Iterator[sqlite3.Cursor]:
        """Executa operações em uma transação e reverte tudo se houver falha.

        Uma chamada dentro de outra transação usa SAVEPOINT, para que operações
        compostas possam reutilizar este gerenciador sem confirmar parcialmente.
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        savepoint = None
        try:
            if conn.in_transaction:
                savepoint = f"mainerp_sp_{next(self._savepoint_ids)}"
                cursor.execute(f"SAVEPOINT {savepoint}")
            else:
                cursor.execute("BEGIN")

            yield cursor

            if savepoint:
                cursor.execute(f"RELEASE SAVEPOINT {savepoint}")
            else:
                conn.commit()
        except Exception:
            if savepoint:
                cursor.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                cursor.execute(f"RELEASE SAVEPOINT {savepoint}")
            else:
                conn.rollback()
            raise
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # Motor de migrações
    # ------------------------------------------------------------------

    def versao_esquema(self) -> int:
        return self.get_connection().execute("PRAGMA user_version").fetchone()[0]

    def migrar(self):
        """Aplica, em ordem, as migrações que ainda não rodaram neste banco."""
        conn = self.get_connection()
        atual = self.versao_esquema()
        pendentes = [(v, nome) for v, nome in self.MIGRACOES if v > atual]
        if not pendentes:
            return

        destino = pendentes[-1][0]
        backup = self._backup_pre_migracao(atual, destino)

        for versao, nome in pendentes:
            try:
                conn.execute("BEGIN")
                getattr(self, nome)()
                conn.execute(f"PRAGMA user_version = {versao}")
                conn.commit()
            except Exception as e:
                conn.rollback()
                dica = f"\nBackup anterior à migração: {backup}" if backup else ""
                raise MigracaoError(
                    f"Falha ao atualizar o banco de dados para a versão {versao} "
                    f"({nome}): {e}{dica}"
                ) from e

    def _backup_pre_migracao(self, de: int, para: int):
        """Copia o banco atual antes de migrar. Retorna o caminho ou None."""
        conn = self.get_connection()
        tabelas = conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'table'"
        ).fetchone()[0]
        if tabelas == 0:
            return None  # banco novo e vazio: nada a proteger

        pasta = Path(self.db_name).resolve().parent / "backups"
        pasta.mkdir(parents=True, exist_ok=True)
        carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = pasta / f"pre_migracao_v{de}_para_v{para}_{carimbo}.db"

        copia = sqlite3.connect(str(destino))
        try:
            conn.backup(copia)
        finally:
            copia.close()

        antigos = sorted(pasta.glob("pre_migracao_*.db"))
        for velho in antigos[: -self.MANTER_BACKUPS_MIGRACAO]:
            try:
                velho.unlink()
            except OSError:
                pass
        return str(destino)

    @staticmethod
    def _colunas(cursor, tabela):
        cursor.execute(f"PRAGMA table_info({tabela})")
        return [coluna[1] for coluna in cursor.fetchall()]

    def _garantir_coluna(self, cursor, tabela, coluna, definicao):
        """ADD COLUMN se ainda não existir. Retorna True quando adicionou."""
        if coluna in self._colunas(cursor, tabela):
            return False
        cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
        return True

    # ------------------------------------------------------------------
    # Migração 1: esquema base
    # Reúne tudo o que antes rodava a cada abertura do sistema. É idempotente,
    # então serve para bancos novos, antigos e backups restaurados.
    # ------------------------------------------------------------------

    def _migracao_001_esquema_base(self):
        self.init_database()
        cursor = self.get_connection().cursor()

        self._garantir_coluna(cursor, "condicionais", "desconto", "REAL DEFAULT 0")

        for campo, tipo in (
            ("tamanho", "TEXT"),
            ("cor", "TEXT"),
            ("ea", "TEXT"),
            ("referencia", "TEXT"),
        ):
            self._garantir_coluna(cursor, "produtos", campo, tipo)

        if self._garantir_coluna(
            cursor, "itens_pedido", "preco_venda", "REAL DEFAULT 0"
        ):
            cursor.execute("""
                UPDATE itens_pedido
                SET preco_venda = preco_custo * 1.3
                WHERE preco_venda = 0 OR preco_venda IS NULL
            """)

        self._garantir_coluna(cursor, "vendas", "observacao", "TEXT DEFAULT ''")
        self._garantir_coluna(cursor, "vendas", "valor_entrada", "REAL DEFAULT 0")
        if self._garantir_coluna(
            cursor, "vendas", "valor_financiado", "REAL DEFAULT 0"
        ):
            cursor.execute("""
                UPDATE vendas
                SET valor_financiado = total
                WHERE valor_financiado = 0 OR valor_financiado IS NULL
            """)

        self._garantir_coluna(cursor, "pedidos", "desconto", "REAL DEFAULT 0")

    def _migracao_002_indices_consultas_frequentes(self):
        cursor = self.get_connection().cursor()
        indices = (
            ("idx_vendas_status_data", "vendas", ("status", "data_venda")),
            (
                "idx_vendas_cliente_status_data",
                "vendas",
                ("cliente_id", "status", "data_venda"),
            ),
            ("idx_pedidos_status_data", "pedidos", ("status", "data_pedido")),
            (
                "idx_pedidos_fornecedor_status_data",
                "pedidos",
                ("fornecedor_id", "status", "data_pedido"),
            ),
            (
                "idx_condicionais_status_data",
                "condicionais",
                ("status", "data_condicional"),
            ),
            (
                "idx_condicionais_cliente_status_data",
                "condicionais",
                ("cliente_id", "status", "data_condicional"),
            ),
            (
                "idx_duplicatas_status_vencimento",
                "duplicatas",
                ("status", "data_vencimento"),
            ),
            (
                "idx_duplicatas_cliente_status_vencimento",
                "duplicatas",
                ("cliente_id", "status", "data_vencimento"),
            ),
            ("idx_duplicatas_venda_status", "duplicatas", ("venda_id", "status")),
            (
                "idx_duplicatas_pagas_cliente_data",
                "duplicatas_pagas",
                ("cliente_id", "data_pagamento"),
            ),
            (
                "idx_duplicatas_pagas_venda",
                "duplicatas_pagas",
                ("venda_id",),
            ),
            ("idx_itens_venda_venda", "itens_venda", ("venda_id",)),
            (
                "idx_itens_condicional_condicional",
                "itens_condicional",
                ("condicional_id",),
            ),
            ("idx_itens_pedido_pedido", "itens_pedido", ("pedido_id",)),
        )

        for nome, tabela, colunas in indices:
            if not set(colunas).issubset(self._colunas(cursor, tabela)):
                continue
            colunas_sql = ", ".join(colunas)
            cursor.execute(
                f"CREATE INDEX IF NOT EXISTS {nome} ON {tabela} ({colunas_sql})"
            )

    def _migracao_004_remover_colunas_reais(self):
        conn = self.get_connection()
        colunas_reais = {
            "produtos": ("preco_custo", "preco_venda"),
            "vendas": ("total", "desconto", "valor_entrada", "valor_financiado"),
            "itens_venda": ("preco_unitario", "desconto"),
            "duplicatas": ("valor_parcela",),
            "duplicatas_pagas": ("valor_original", "valor_recebido"),
            "condicionais": ("desconto",),
            "itens_condicional": ("preco_unitario",),
            "pedidos": ("valor_total", "valor_frete", "desconto"),
            "itens_pedido": ("preco_custo", "preco_venda", "subtotal"),
        }
        for tabela, colunas in colunas_reais.items():
            existentes = {
                linha[1] for linha in conn.execute(f'PRAGMA table_info("{tabela}")')
            }
            presentes = [coluna for coluna in colunas if coluna in existentes]
            if not presentes:
                continue
            for coluna in presentes:
                centavos = f"{coluna}_centavos"
                if centavos not in existentes:
                    raise sqlite3.DatabaseError(
                        f"Coluna {tabela}.{centavos} ausente na migração."
                    )
                if conn.execute(
                    f'SELECT 1 FROM "{tabela}" '
                    f"WHERE typeof(\"{centavos}\") != 'integer' LIMIT 1"
                ).fetchone():
                    raise sqlite3.DatabaseError(
                        f"Valor inválido em {tabela}.{centavos}; migração interrompida."
                    )
            for evento in ("insert", "update"):
                conn.execute(f'DROP TRIGGER "trg_{tabela}_centavos_{evento}"')
            for coluna in presentes:
                conn.execute(f'ALTER TABLE "{tabela}" DROP COLUMN "{coluna}"')
        if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise sqlite3.DatabaseError("Falha na integridade após a migração.")
        if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise sqlite3.DatabaseError("Referências inválidas após a migração.")

    def _migracao_005_devolucoes_e_vales_troca(self):
        """Cria as tabelas de devoluções e vales-troca (migração aditiva).

        ``devolucao_parcelas.duplicata_id`` não tem chave estrangeira porque as
        parcelas recebidas são removidas de ``duplicatas``.
        """
        conn = self.get_connection()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS devolucoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venda_id INTEGER NOT NULL,
                cliente_id INTEGER NOT NULL,
                data_devolucao DATE NOT NULL,
                valor_total_centavos INTEGER NOT NULL DEFAULT 0
                    CHECK (valor_total_centavos >= 0),
                valor_abatido_centavos INTEGER NOT NULL DEFAULT 0
                    CHECK (valor_abatido_centavos >= 0),
                valor_ressarcido_centavos INTEGER NOT NULL DEFAULT 0
                    CHECK (valor_ressarcido_centavos >= 0),
                forma_ressarcimento TEXT,
                observacao TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (venda_id) REFERENCES vendas (id),
                FOREIGN KEY (cliente_id) REFERENCES clientes (id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS itens_devolucao (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                devolucao_id INTEGER NOT NULL,
                item_venda_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL CHECK (quantidade > 0),
                valor_centavos INTEGER NOT NULL DEFAULT 0 CHECK (valor_centavos >= 0),
                FOREIGN KEY (devolucao_id) REFERENCES devolucoes (id),
                FOREIGN KEY (item_venda_id) REFERENCES itens_venda (id),
                FOREIGN KEY (produto_id) REFERENCES produtos (id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS devolucao_parcelas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                devolucao_id INTEGER NOT NULL,
                duplicata_id INTEGER NOT NULL,
                numero_parcela INTEGER NOT NULL,
                valor_anterior_centavos INTEGER NOT NULL
                    CHECK (valor_anterior_centavos >= 0),
                valor_novo_centavos INTEGER NOT NULL
                    CHECK (valor_novo_centavos >= 0),
                FOREIGN KEY (devolucao_id) REFERENCES devolucoes (id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS vales_troca (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                devolucao_id INTEGER NOT NULL UNIQUE,
                data_emissao DATE NOT NULL,
                FOREIGN KEY (cliente_id) REFERENCES clientes (id),
                FOREIGN KEY (devolucao_id) REFERENCES devolucoes (id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS movimentos_vale (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vale_id INTEGER NOT NULL,
                tipo TEXT NOT NULL CHECK (tipo IN ('emissao', 'uso', 'estorno')),
                venda_id INTEGER,
                valor_centavos INTEGER NOT NULL CHECK (valor_centavos != 0),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (vale_id) REFERENCES vales_troca (id),
                FOREIGN KEY (venda_id) REFERENCES vendas (id)
            )
        """)
        for nome, tabela, colunas in (
            ("idx_devolucoes_venda", "devolucoes", "venda_id"),
            ("idx_devolucoes_cliente_data", "devolucoes", "cliente_id, data_devolucao"),
            ("idx_devolucoes_data", "devolucoes", "data_devolucao"),
            ("idx_itens_devolucao_devolucao", "itens_devolucao", "devolucao_id"),
            ("idx_itens_devolucao_item_venda", "itens_devolucao", "item_venda_id"),
            ("idx_devolucao_parcelas_devolucao", "devolucao_parcelas", "devolucao_id"),
            ("idx_vales_troca_cliente", "vales_troca", "cliente_id"),
            ("idx_movimentos_vale_vale", "movimentos_vale", "vale_id"),
            ("idx_movimentos_vale_venda", "movimentos_vale", "venda_id"),
        ):
            conn.execute(f"CREATE INDEX IF NOT EXISTS {nome} ON {tabela} ({colunas})")

    def _migracao_006_endereco_da_empresa(self):
        """Separa o endereço da empresa em partes (migração aditiva).

        ``empresa.endereco`` continua existindo e passa a guardar o endereço
        montado a partir das partes; os PDFs seguem lendo essa coluna. O texto
        antigo não é dividido aqui: a tela de configurações o apresenta no
        logradouro para o usuário separar.
        """
        cursor = self.get_connection().cursor()
        for coluna in COLUNAS_ENDERECO_EMPRESA:
            self._garantir_coluna(cursor, "empresa", coluna, "TEXT DEFAULT ''")

    def _migracao_007_saldos_do_crediario(self):
        """Corrige divergências antigas entre o total e as parcelas do crediário.

        Vendas registradas antes do cálculo em centavos podem ter entrada +
        recebido + parcelas em aberto diferente do total. São corrigidos dois
        casos, sem alterar a estrutura do banco:

        - diferença de até ``LIMITE_AJUSTE_PARCELA_CENTAVOS`` com parcela em
          aberto: a última parcela em aberto absorve a diferença;
        - venda sem parcela em aberto com recebido acima do total: o excedente
          é retirado do valor recebido acima do original de cada parcela, da
          última para a primeira.

        Ficam de fora vendas canceladas, com devolução, com parcelas em estado
        diferente de ``aberto`` ou ``cancelado`` e os casos que não se encaixam
        nas regras acima.
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        necessarias = {
            "vendas": {"status", "total_centavos", "valor_entrada_centavos"},
            "duplicatas": {
                "venda_id",
                "numero_parcela",
                "data_vencimento",
                "status",
                "valor_parcela_centavos",
            },
            "duplicatas_pagas": {
                "venda_id",
                "numero_parcela",
                "valor_original_centavos",
                "valor_recebido_centavos",
            },
            "devolucoes": {"venda_id"},
        }
        for tabela, colunas in necessarias.items():
            if not colunas <= set(self._colunas(cursor, tabela)):
                return  # banco legado incompleto: não há crediário a corrigir

        vendas = conn.execute(
            """
            SELECT v.id, v.total_centavos,
                   COALESCE(v.valor_entrada_centavos, 0),
                   (SELECT COALESCE(SUM(valor_parcela_centavos), 0) FROM duplicatas d
                     WHERE d.venda_id = v.id AND d.status = 'aberto'),
                   (SELECT COUNT(*) FROM duplicatas d
                     WHERE d.venda_id = v.id AND d.status = 'aberto'),
                   (SELECT COALESCE(SUM(valor_recebido_centavos), 0)
                      FROM duplicatas_pagas p WHERE p.venda_id = v.id)
              FROM vendas v
             WHERE COALESCE(v.status, '') <> 'cancelada'
               AND v.total_centavos IS NOT NULL
               AND (EXISTS (SELECT 1 FROM duplicatas d WHERE d.venda_id = v.id)
                    OR EXISTS (SELECT 1 FROM duplicatas_pagas p
                                WHERE p.venda_id = v.id))
               AND NOT EXISTS (SELECT 1 FROM devolucoes dv WHERE dv.venda_id = v.id)
               AND NOT EXISTS (SELECT 1 FROM duplicatas d WHERE d.venda_id = v.id
                                 AND COALESCE(d.status, '')
                                     NOT IN ('aberto', 'cancelado'))
            """
        ).fetchall()

        parcelas_ajustadas = recebimentos_ajustados = 0
        for venda_id, total, entrada, aberto, qtd_aberto, recebido in vendas:
            diferenca = entrada + aberto + recebido - total
            if diferenca == 0:
                continue
            if qtd_aberto:
                if self._ajustar_ultima_parcela(conn, venda_id, diferenca):
                    parcelas_ajustadas += 1
            elif diferenca > 0 and self._retirar_excedente_recebido(
                conn, venda_id, diferenca
            ):
                recebimentos_ajustados += 1

        if parcelas_ajustadas or recebimentos_ajustados:
            logger.info(
                "Migração 7: %d venda(s) com a última parcela ajustada e %d "
                "com recebimento acima do total corrigido.",
                parcelas_ajustadas,
                recebimentos_ajustados,
            )

    @staticmethod
    def _ajustar_ultima_parcela(
        conn: sqlite3.Connection, venda_id: int, diferenca: int
    ) -> bool:
        """Retira ``diferenca`` da última parcela em aberto (migração 7)."""
        if abs(diferenca) > LIMITE_AJUSTE_PARCELA_CENTAVOS:
            return False
        parcela = conn.execute(
            """
            SELECT id, valor_parcela_centavos FROM duplicatas
             WHERE venda_id = ? AND status = 'aberto'
             ORDER BY numero_parcela DESC, data_vencimento DESC, id DESC
             LIMIT 1
            """,
            (venda_id,),
        ).fetchone()
        novo_valor = parcela[1] - diferenca
        if novo_valor < 1:
            return False
        conn.execute(
            "UPDATE duplicatas SET valor_parcela_centavos = ? WHERE id = ?",
            (novo_valor, parcela[0]),
        )
        logger.info(
            "Migração 7: venda %d, parcela %d ajustada de %d para %d centavos.",
            venda_id,
            parcela[0],
            parcela[1],
            novo_valor,
        )
        return True

    @staticmethod
    def _retirar_excedente_recebido(
        conn: sqlite3.Connection, venda_id: int, excedente: int
    ) -> bool:
        """Reduz recebimentos acima do valor original até o total (migração 7).

        Só altera quando todo o excedente cabe no valor recebido acima do
        original das parcelas; caso contrário, nada é alterado.
        """
        recebimentos = conn.execute(
            """
            SELECT id, valor_original_centavos, valor_recebido_centavos
              FROM duplicatas_pagas
             WHERE venda_id = ?
               AND valor_recebido_centavos > valor_original_centavos
             ORDER BY numero_parcela DESC, id DESC
            """,
            (venda_id,),
        ).fetchall()
        if sum(recebido - original for _, original, recebido in recebimentos) < (
            excedente
        ):
            return False

        restante = excedente
        for pagamento_id, original, recebido in recebimentos:
            if restante == 0:
                break
            retirar = min(recebido - original, restante)
            conn.execute(
                "UPDATE duplicatas_pagas SET valor_recebido_centavos = ? WHERE id = ?",
                (recebido - retirar, pagamento_id),
            )
            logger.info(
                "Migração 7: venda %d, recebimento %d ajustado de %d para %d centavos.",
                venda_id,
                pagamento_id,
                recebido,
                recebido - retirar,
            )
            restante -= retirar
        return True

    def _migracao_008_cores_e_tamanhos(self):
        """Cria as listas de cores e tamanhos do cadastro de produtos (aditiva).

        As listas começam com os valores já usados nos produtos, em maiúsculas e
        sem repetições que só diferem em maiúsculas/minúsculas. Os produtos
        continuam guardando o texto da cor e do tamanho: as listas só oferecem
        as opções do cadastro.
        """
        cursor = self.get_connection().cursor()
        for tabela, coluna in (("cores", "cor"), ("tamanhos", "tamanho")):
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS {tabela} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL UNIQUE
                )
            """)
            cursor.execute(f"SELECT DISTINCT {coluna} FROM produtos")
            nomes: dict[str, str] = {}
            for (valor,) in cursor.fetchall():
                nome = normalizar_opcao(valor)
                if nome:
                    nomes.setdefault(nome.casefold(), nome)
            cursor.executemany(
                f"INSERT OR IGNORE INTO {tabela} (nome) VALUES (?)",
                [(nome,) for nome in nomes.values()],
            )

    def _migracao_009_ean_dos_produtos(self):
        """Dá a cada produto um EAN-13 único e impede EANs repetidos.

        Produto sem EAN recebe o EAN interno (2 + código + dígito verificador).
        Um EAN já informado é mantido, sem os espaços, exceto quando repete o de
        outro produto ou começa com 2 (faixa reservada aos EANs automáticos):
        nesses casos o produto também recebe o EAN interno.
        """
        from mainerp.domain.utils.ean import (
            PREFIXO_INTERNO,
            ean_interno,
            normalizar_ean,
        )

        cursor = self.get_connection().cursor()
        cursor.execute("SELECT id, ea FROM produtos ORDER BY id")
        usados: set[str] = set()
        atualizacoes: list[tuple[str, int]] = []
        for produto_id, ea in cursor.fetchall():
            atual = normalizar_ean(ea)
            automatico = ean_interno(produto_id)
            if (
                atual
                and atual not in usados
                and (atual == automatico or not atual.startswith(PREFIXO_INTERNO))
            ):
                novo = atual
            else:
                novo = automatico
            usados.add(novo)
            if novo != ea:
                atualizacoes.append((novo, produto_id))
        cursor.executemany("UPDATE produtos SET ea = ? WHERE id = ?", atualizacoes)
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_produtos_ea_unico "
            "ON produtos (ea) WHERE ea IS NOT NULL AND ea <> ''"
        )

    def _migracao_010_grupo_subgrupo_e_colecao(self):
        """Grupo, subgrupo e coleção dos produtos, com as listas (aditiva).

        São opcionais e independentes entre si. Como na cor e no tamanho, o
        produto guarda o texto e as listas só oferecem as opções do cadastro.
        """
        cursor = self.get_connection().cursor()
        for tabela, coluna in (
            ("grupos", "grupo"),
            ("subgrupos", "subgrupo"),
            ("colecoes", "colecao"),
        ):
            self._garantir_coluna(cursor, "produtos", coluna, "TEXT")
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS {tabela} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL UNIQUE
                )
            """)

    def _migracao_011_movimentacoes_de_estoque(self):
        """Cria a tabela de movimentações de estoque, vazia (aditiva).

        Só registra o que acontecer a partir daqui; o estoque não é alterado.
        ``origem`` é texto porque uma venda excluída deixa de existir.
        """
        cursor = self.get_connection().cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                produto_id INTEGER NOT NULL,
                data_hora TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                tipo TEXT NOT NULL,
                quantidade INTEGER NOT NULL CHECK (quantidade <> 0),
                saldo INTEGER NOT NULL,
                origem TEXT NOT NULL,
                FOREIGN KEY (produto_id) REFERENCES produtos (id)
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_movimentacoes_estoque_produto "
            "ON movimentacoes_estoque (produto_id)"
        )

    def _migracao_012_preco_promocional(self):
        """Preço promocional dos produtos e período, em branco (aditiva).

        Sem preço, não há promoção; sem data, o período não tem esse limite.
        """
        cursor = self.get_connection().cursor()
        self._garantir_coluna(
            cursor, "produtos", "preco_promocional_centavos", "INTEGER"
        )
        self._garantir_coluna(cursor, "produtos", "promocao_inicio", "DATE")
        self._garantir_coluna(cursor, "produtos", "promocao_fim", "DATE")

    def _migracao_013_inventarios(self):
        """Cria as tabelas do inventário de estoque, vazias (aditiva).

        ``contado`` é o que está na loja; ``estoque``, ``em_condicional`` e
        ``movimentacao_id`` (a última do banco) são os do momento da contagem.
        Os quatro ficam em branco enquanto o produto não é contado.
        """
        cursor = self.get_connection().cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS inventarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                escopo TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'aberto',
                aberto_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                encerrado_em TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS inventario_itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventario_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                contado INTEGER CHECK (contado >= 0),
                estoque INTEGER,
                em_condicional INTEGER,
                movimentacao_id INTEGER,
                UNIQUE (inventario_id, produto_id),
                FOREIGN KEY (inventario_id) REFERENCES inventarios (id),
                FOREIGN KEY (produto_id) REFERENCES produtos (id)
            )
        """)

    def _migracao_014_quem_recebeu(self):
        """Quem recebeu a parcela pelo navegador (aditiva).

        Em branco nos pagamentos antigos e nos registrados no desktop.
        """
        cursor = self.get_connection().cursor()
        self._garantir_coluna(cursor, "duplicatas_pagas", "recebido_por", "TEXT")

    def _migracao_003_valores_monetarios_centavos(self):
        cursor = self.get_connection().cursor()
        conn = self.get_connection()
        tabelas_monetarias = {
            "produtos": ("preco_custo", "preco_venda"),
            "vendas": ("total", "desconto", "valor_entrada", "valor_financiado"),
            "itens_venda": ("preco_unitario", "desconto"),
            "duplicatas": ("valor_parcela",),
            "duplicatas_pagas": ("valor_original", "valor_recebido"),
            "condicionais": ("desconto",),
            "itens_condicional": ("preco_unitario",),
            "pedidos": ("valor_total", "valor_frete", "desconto"),
            "itens_pedido": ("preco_custo", "preco_venda", "subtotal"),
        }

        for tabela, colunas_monetarias in tabelas_monetarias.items():
            colunas_existentes = set(self._colunas(cursor, tabela))
            colunas_convertidas = [
                coluna for coluna in colunas_monetarias if coluna in colunas_existentes
            ]
            if not colunas_convertidas:
                continue

            colunas_novas = []
            for coluna in colunas_convertidas:
                coluna_centavos = f"{coluna}_centavos"
                if self._garantir_coluna(
                    cursor, tabela, coluna_centavos, "INTEGER NOT NULL DEFAULT 0"
                ):
                    colunas_novas.append(coluna)

            if colunas_novas:
                select_cursor = conn.cursor()
                select_cursor.execute(
                    f"SELECT rowid, {', '.join(colunas_novas)} FROM {tabela}"
                )
                update_sql = (
                    f"UPDATE {tabela} SET "
                    + ", ".join(f"{coluna}_centavos = ?" for coluna in colunas_novas)
                    + " WHERE rowid = ?"
                )
                while linhas := select_cursor.fetchmany(500):
                    conn.executemany(
                        update_sql,
                        [
                            tuple(para_centavos(valor) for valor in linha[1:])
                            + (linha[0],)
                            for linha in linhas
                        ],
                    )
                select_cursor.close()

            nomes_legacy = ", ".join(colunas_convertidas)
            # Compensa resíduos binários comuns de valores já arredondados em float.
            atribuicoes = ", ".join(
                f"{coluna}_centavos = CAST(ROUND("
                f"COALESCE(NEW.{coluna}, 0) * 100 + "
                f"CASE WHEN COALESCE(NEW.{coluna}, 0) >= 0 THEN 0.000000001 "
                f"ELSE -0.000000001 END, 0) AS INTEGER)"
                for coluna in colunas_convertidas
            )
            nome_insert = f"trg_{tabela}_centavos_insert"
            nome_update = f"trg_{tabela}_centavos_update"
            cursor.execute(f"""
                CREATE TRIGGER IF NOT EXISTS {nome_insert}
                AFTER INSERT ON {tabela}
                BEGIN
                    UPDATE {tabela}
                    SET {atribuicoes}
                    WHERE rowid = NEW.rowid;
                END
            """)
            cursor.execute(f"""
                CREATE TRIGGER IF NOT EXISTS {nome_update}
                AFTER UPDATE OF {nomes_legacy} ON {tabela}
                BEGIN
                    UPDATE {tabela}
                    SET {atribuicoes}
                    WHERE rowid = NEW.rowid;
                END
            """)

    def init_database(self):
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS empresa (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                cnpj TEXT,
                endereco TEXT,
                telefone TEXT,
                email TEXT,
                logo BLOB
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                cpf_cnpj TEXT,
                endereco TEXT,
                telefone TEXT,
                email TEXT,
                observacao TEXT,
                data_cadastro DATE,
                ativo BOOLEAN DEFAULT 1
            )
        """)

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_clientes_cpf_cnpj_unique
            ON clientes(cpf_cnpj)
            WHERE cpf_cnpj IS NOT NULL AND cpf_cnpj != ''
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fornecedores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                cnpj TEXT,
                endereco TEXT,
                telefone TEXT,
                email TEXT,
                observacao TEXT,
                ativo BOOLEAN DEFAULT 1
            )
        """)

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_fornecedores_cnpj_unique
            ON fornecedores(cnpj)
            WHERE cnpj IS NOT NULL AND cnpj != ''
        """)

        # Tabela produtos com todos os campos (novos e antigos)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS produtos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                preco_custo REAL NOT NULL,
                preco_venda REAL NOT NULL,
                estoque INTEGER DEFAULT 0,
                fornecedor_id INTEGER,
                ativo BOOLEAN DEFAULT 1,
                tamanho TEXT,
                cor TEXT,
                ea TEXT,
                referencia TEXT,
                FOREIGN KEY (fornecedor_id) REFERENCES fornecedores (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vendas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER,
                data_venda DATE,
                total REAL,
                forma_pagamento TEXT,
                status TEXT DEFAULT 'pendente',
                parcelas INTEGER DEFAULT 1,
                desconto REAL DEFAULT 0,
                valor_entrada REAL DEFAULT 0,
                valor_financiado REAL DEFAULT 0,
                observacao TEXT DEFAULT '',
                FOREIGN KEY (cliente_id) REFERENCES clientes (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS itens_venda (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venda_id INTEGER,
                produto_id INTEGER,
                quantidade INTEGER,
                preco_unitario REAL,
                desconto REAL DEFAULT 0,
                FOREIGN KEY (venda_id) REFERENCES vendas (id) ON DELETE CASCADE,
                FOREIGN KEY (produto_id) REFERENCES produtos (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS duplicatas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venda_id INTEGER,
                cliente_id INTEGER,
                numero_parcela INTEGER,
                valor_parcela REAL,
                data_vencimento DATE,
                data_pagamento DATE,
                status TEXT DEFAULT 'aberto',
                FOREIGN KEY (venda_id) REFERENCES vendas (id),
                FOREIGN KEY (cliente_id) REFERENCES clientes (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS duplicatas_pagas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venda_id INTEGER,
                cliente_id INTEGER,
                numero_parcela INTEGER,
                valor_original REAL,
                valor_recebido REAL,
                data_vencimento DATE,
                data_pagamento DATE,
                forma_pagamento TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (venda_id) REFERENCES vendas (id),
                FOREIGN KEY (cliente_id) REFERENCES clientes (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS condicionais (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                data_condicional DATE NOT NULL,
                data_prevista_devolucao DATE,
                status TEXT DEFAULT 'ativa',
                observacao TEXT,
                desconto REAL DEFAULT 0,
                FOREIGN KEY (cliente_id) REFERENCES clientes (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS itens_condicional (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                condicional_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                preco_unitario REAL NOT NULL,
                FOREIGN KEY (condicional_id) REFERENCES condicionais (id) ON DELETE CASCADE,
                FOREIGN KEY (produto_id) REFERENCES produtos (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pedidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fornecedor_id INTEGER NOT NULL,
                data_pedido DATE NOT NULL,
                data_recebimento DATE,
                valor_total REAL DEFAULT 0,
                valor_frete REAL DEFAULT 0,
                desconto REAL DEFAULT 0,
                observacao TEXT,
                status TEXT DEFAULT 'pendente', -- pendente, recebido, cancelado
                FOREIGN KEY (fornecedor_id) REFERENCES fornecedores (id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS itens_pedido (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pedido_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                preco_custo REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (pedido_id) REFERENCES pedidos (id) ON DELETE CASCADE,
                FOREIGN KEY (produto_id) REFERENCES produtos (id)
            )
        """)


_database_por_thread = threading.local()


def obter_database() -> Database:
    """Retorna o gerenciador único do banco para a thread atual."""
    database = getattr(_database_por_thread, "database", None)
    if database is None:
        database = Database()
        _database_por_thread.database = database
    return database
