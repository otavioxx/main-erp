"""Telas do inventário: lista, escolha dos produtos e contagem."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from mainerp.data.database import Database
from mainerp.data.models.inventario import Inventario
from mainerp.data.models.movimentacao_estoque import MovimentacaoEstoque
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs import inventario_dialog
from mainerp.ui.dialogs.inventario_dialog import InventarioDialog, NovoInventarioDialog
from mainerp.ui.views import inventario_view
from mainerp.ui.views.inventario_view import InventarioView

SIM = QMessageBox.StandardButton.Yes
NAO = QMessageBox.StandardButton.No


@pytest.fixture
def banco(
    app: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Database]:
    database = Database(str(tmp_path / "inventario.db"))
    for modulo in ("mainerp.data.database_utils", "mainerp.data.models.base_model"):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    with database.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO produtos (id, nome, estoque, ea, grupo, ativo) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, "CALCA", 5, "2000000000015", "JEANS", 1),
                (2, "BLUSA", 4, "2000000000022", "MALHA", 1),
                (3, "SAIA", 3, "2000000000039", "JEANS", 1),
                (4, "ANTIGO", 0, "2000000000046", "JEANS", 0),
            ],
        )
    yield database
    database.close_connection()


@pytest.fixture
def mensagens(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Textos dos avisos; as perguntas respondem Sim."""
    textos: list[str] = []

    def registrar(*args: object) -> QMessageBox.StandardButton:
        textos.append(str(args[2]))
        return SIM

    for nome in ("question", "warning", "information"):
        monkeypatch.setattr(QMessageBox, nome, registrar)
    return textos


def _abrir(ids: list[int]) -> InventarioDialog:
    Inventario.abrir("Teste", ids)
    return InventarioDialog(Inventario.listar()[0])


def _ler(dialogo: InventarioDialog, codigo: str) -> None:
    dialogo.entry_codigo.setText(codigo)
    dialogo.entry_codigo.returnPressed.emit()


def _informar(dialogo: InventarioDialog, total: str) -> None:
    dialogo.entry_quantidade.setText(total)
    dialogo.entry_quantidade.returnPressed.emit()


def _linhas(dialogo: InventarioDialog, *colunas: int) -> list[tuple[str, ...]]:
    linhas = []
    for linha in range(dialogo.tabela.rowCount()):
        celulas = [dialogo.tabela.item(linha, coluna) for coluna in colunas]
        linhas.append(tuple(c.text() if c is not None else "?" for c in celulas))
    return linhas


def test_novo_inventario_pode_ser_de_parte_dos_produtos(banco: Database) -> None:
    dialogo = NovoInventarioDialog()
    assert sorted(dialogo.produto_ids()) == [1, 2, 3]
    assert dialogo.escopo() == "Todos os produtos"
    dialogo.listas["grupo"].setCurrentText("JEANS")
    assert sorted(dialogo.produto_ids()) == [1, 3]
    assert dialogo.escopo() == "Grupo: JEANS"
    assert dialogo.label_total.text() == "Produtos ativos a contar: 2"
    dialogo.deleteLater()


def test_leituras_somam_uma_peca_e_ficam_salvas(
    banco: Database, mensagens: list[str]
) -> None:
    dialogo = _abrir([1, 2, 3])
    for codigo in ("2", "2000000000022", "3"):
        _ler(dialogo, codigo)
    assert dialogo.label_info.text() == "SAIA: 1 na loja"
    assert dialogo.entry_codigo.text() == ""
    assert _linhas(dialogo, 0, 4, 6, 7) == [
        ("1", "", "5", ""),
        ("2", "2", "4", "-2"),
        ("3", "1", "3", "-2"),
    ]
    assert "Contados: 2 de 3" in dialogo.label_resumo.text()
    dialogo.combo_mostrar.setCurrentText("Não contados")
    assert _linhas(dialogo, 1) == [("CALCA",)]
    dialogo.reject()

    # Código inexistente ou inativo avisa e não conta.
    retomado = InventarioDialog(Inventario.listar()[0])
    for codigo in ("99", "4"):
        _ler(retomado, codigo)
        assert retomado.label_info.property("class") == "warning"
    assert "Contados: 2 de 3" in retomado.label_resumo.text()
    assert mensagens == []


def test_informar_o_total_sem_somar(banco: Database, mensagens: list[str]) -> None:
    dialogo = _abrir([2])
    assert dialogo.entry_quantidade.isHidden()
    dialogo.check_leitura.setChecked(False)
    assert not dialogo.entry_quantidade.isHidden()
    _ler(dialogo, "2")
    assert _linhas(dialogo, 4) == [("",)]
    for texto, contado in (("1A", ""), ("", ""), ("6", "6")):
        _informar(dialogo, texto)
        assert _linhas(dialogo, 4) == [(contado,)]
    _ler(dialogo, "2")
    _informar(dialogo, "0")
    assert _linhas(dialogo, 4, 7) == [("0", "-4")]
    assert mensagens == []


@pytest.mark.parametrize("leitura", [True, False])
def test_produto_de_fora_so_entra_se_confirmado(
    banco: Database, monkeypatch: pytest.MonkeyPatch, leitura: bool
) -> None:
    perguntas: list[object] = []
    resposta = NAO

    def perguntar(*args: object) -> QMessageBox.StandardButton:
        perguntas.append(args[2])
        return resposta

    monkeypatch.setattr(QMessageBox, "question", perguntar)
    dialogo = _abrir([1])
    dialogo.check_leitura.setChecked(leitura)
    _ler(dialogo, "2")
    if not leitura:
        _informar(dialogo, "1")
    assert _linhas(dialogo, 0) == [("1",)]
    resposta = SIM
    _ler(dialogo, "2")
    if not leitura:
        _informar(dialogo, "1")
    assert _linhas(dialogo, 0, 4) == [("1", ""), ("2", "1")]
    assert len(perguntas) == 2


def test_alterar_e_limpar_a_contagem_selecionada(
    banco: Database, mensagens: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(inventario_dialog, "solicitar_quantidade", lambda *_a, **_k: 4)
    dialogo = _abrir([1, 2])
    dialogo._selecionar(2)
    assert not dialogo.btn_limpar.isEnabled()
    dialogo.btn_alterar.click()
    assert _linhas(dialogo, 0, 4, 7) == [("1", "", ""), ("2", "4", "0")]
    assert dialogo.btn_limpar.isEnabled()
    dialogo.btn_limpar.click()
    assert _linhas(dialogo, 0, 4) == [("1", ""), ("2", "")]


def test_finalizar_lista_os_nao_contados_e_atualiza_o_estoque(
    banco: Database, mensagens: list[str]
) -> None:
    dialogo = _abrir([1, 2, 3])
    assert not dialogo.btn_finalizar.isEnabled()
    _ler(dialogo, "2")
    dialogo.btn_finalizar.click()
    pergunta, conclusao = mensagens
    assert "2 produto(s) não contado(s) ficarão com estoque 0 (8 peça(s)" in pergunta
    assert "Produtos com o estoque alterado: 3" in pergunta
    assert "• 1 - CALCA" in pergunta
    assert "• 3 - SAIA" in pergunta
    assert conclusao == "Estoque atualizado em 3 produto(s)."
    assert dialogo.result() == QDialog.DialogCode.Accepted
    movimentacoes = MovimentacaoEstoque.listar_periodo(None, None)
    assert [(m.produto_id, m.tipo, m.saldo) for m in movimentacoes] == [
        (3, "SC", 0),
        (2, "SC", 1),
        (1, "SC", 0),
    ]

    # Encerrado: só consulta.
    consulta = InventarioDialog(Inventario.listar()[0])
    assert consulta.barra_entrada.isHidden()
    assert consulta.btn_finalizar.isHidden()
    assert not consulta.btn_finalizar.isEnabled()
    assert not consulta.btn_alterar.isEnabled()
    assert _linhas(consulta, 0, 4, 6, 7)[:2] == [
        ("1", "", "5", "-5"),
        ("2", "1", "4", "-3"),
    ]


def test_lista_continua_o_aberto_e_cancela(
    banco: Database, mensagens: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    abertos: list[int] = []

    class Contagem:
        def __init__(self, inventario: object, _parent: object) -> None:
            abertos.append(getattr(inventario, "id", 0))

        def exec(self) -> int:
            return 0

    monkeypatch.setattr(inventario_view, "InventarioDialog", Contagem)
    monkeypatch.setattr(
        NovoInventarioDialog, "exec", lambda _self: QDialog.DialogCode.Accepted
    )
    tela = InventarioView()
    assert not tela.btn_abrir.isEnabled()
    assert not tela.btn_cancelar.isEnabled()
    tela.btn_novo.click()
    assert len(abertos) == 1
    # Com um aberto, "Novo" continua a contagem dele.
    tela.btn_novo.click()
    assert abertos == [abertos[0]] * 2
    assert tela.tabela.rowCount() == 1

    tela.tabela.selectRow(0)
    tela._atualizar_acoes()
    tela.btn_cancelar.click()
    assert Inventario.listar()[0].status == "cancelado"
    tela.tabela.selectRow(0)
    tela._atualizar_acoes()
    assert tela.btn_abrir.isEnabled()
    assert not tela.btn_cancelar.isEnabled()
    tela.deleteLater()
