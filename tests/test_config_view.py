"""Tela Configurações: edição direta, barra de salvar, endereço, logo e backup."""

import gc
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from PyQt6.QtCore import QBuffer, QByteArray, QEvent, QIODevice
from PyQt6.QtGui import QColor, QImage, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollBar,
    QStackedWidget,
    QWidget,
)

from mainerp.core.config import AcessoWeb, Config
from mainerp.data.database import Database
from mainerp.data.models import empresa as empresa_model
from mainerp.data.models.empresa import Empresa, formatar_cep
from mainerp.data.models.opcao_produto import Colecao, Cor, Grupo, Subgrupo, Tamanho
from mainerp.ui.listagem_modelo import apenas_digitos
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.views import config_view, main_window
from mainerp.ui.views.config_view import AJUDA_ENDERECO_ANTIGO, ConfigView
from mainerp.web import servico


def _png(cor: str) -> bytes:
    imagem = QPixmap(10, 10)
    imagem.fill(QColor(cor))
    dados = QByteArray()
    buffer = QBuffer(dados)
    assert buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert imagem.save(buffer, "PNG")
    buffer.close()
    return bytes(dados)


class Ambiente(SimpleNamespace):
    app: QApplication
    config: Config
    empresa: Empresa
    salvos: list[dict[str, Any]]
    mensagens: list[tuple[str, str]]
    respostas: list[QMessageBox.StandardButton]
    backups: Path


@pytest.fixture
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Ambiente]:
    """Tela isolada: configuração, backups e banco ficam em tmp_path."""
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    janelas_anteriores = set(app.topLevelWidgets())
    aplicar_tema(app, "light")
    config = Config(str(tmp_path / "config.json"))
    assert config.salvar_tema("light")
    empresa = Empresa(
        nome="EMPRESA DE TESTE",
        cnpj="12345678000199",
        telefone="11987654321",
        email="contato@empresa.com",
    )
    amb = Ambiente(
        app=app,
        config=config,
        empresa=empresa,
        salvos=[],
        mensagens=[],
        respostas=[],
        backups=tmp_path / "backups",
    )
    empresa.salvar = lambda: amb.salvos.append(dict(vars(empresa)))
    monkeypatch.setattr(config_view.Empresa, "buscar", lambda: empresa)
    monkeypatch.setattr(config_view, "obter_config", lambda: config)
    monkeypatch.setattr(config_view, "ultimo_backup", lambda: None)
    monkeypatch.setattr(config_view, "pasta_backups_automaticos", lambda: amb.backups)
    monkeypatch.setattr(
        config_view.BackupConfig, "get_last_backup_date", classmethod(lambda cls: None)
    )

    def mensagem(*args) -> QMessageBox.StandardButton:
        amb.mensagens.append((args[1], args[2]))
        return QMessageBox.StandardButton.Ok

    for tipo in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, tipo, mensagem)

    def pergunta(*args):
        amb.mensagens.append((args[1], args[2]))
        return amb.respostas.pop(0)

    monkeypatch.setattr(QMessageBox, "question", pergunta)
    yield amb

    # Fecha e destrói já as janelas que o teste abriu. Deixadas para o coletor
    # de lixo, elas podiam ser destruídas no meio de uma chamada do Qt no teste
    # seguinte (aplicar_tema, criação da tela), derrubando a execução com
    # "access violation" de forma intermitente.
    for janela in app.topLevelWidgets():
        if janela not in janelas_anteriores:
            janela.close()
            janela.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    gc.collect()


def _tela(amb: Ambiente) -> ConfigView:
    tela = ConfigView()
    tela.resize(1100, 700)
    tela.show()
    amb.app.processEvents()
    return tela


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_campos_sempre_editaveis_e_barra_so_com_alteracao(
    ambiente: Ambiente, tema: str
) -> None:
    aplicar_tema(ambiente.app, tema)
    tela = _tela(ambiente)

    assert all(not campo.isReadOnly() for campo in tela.findChildren(QLineEdit))
    assert tela.cnpj_edit.text() == "12.345.678/0001-99"
    assert tela.telefone_edit.text() == "(11) 98765-4321"
    assert tela.barra_salvar.isHidden()
    assert not tela.ha_alteracoes_pendentes()

    # Digitar só os dígitos do mesmo CNPJ não é alteração.
    tela.cnpj_edit.setText("12345678000199")
    assert tela.barra_salvar.isHidden()

    tela.nome_edit.setText("OUTRO NOME")
    assert tela.barra_salvar.isVisible()
    tela.nome_edit.setText("EMPRESA DE TESTE")
    assert tela.barra_salvar.isHidden()

    tela.email_edit.setText("novo@empresa.com")
    tela.prazo_devolucao_spin.setValue(10)
    tela.btn_descartar.click()
    assert tela.email_edit.text() == "contato@empresa.com"
    assert tela.prazo_devolucao_spin.value() == ambiente.config.obter_prazo_devolucao()
    assert tela.barra_salvar.isHidden()
    assert ambiente.salvos == []


def test_botoes_mostram_o_texto_inteiro(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    tela.nome_edit.setText("ALTERADO")
    ambiente.app.processEvents()

    for botao in (
        tela.btn_backup,
        tela.btn_restore,
        tela.btn_pasta_backups,
        tela.btn_selecionar_logo,
        tela.btn_remover_logo,
        tela.btn_descartar,
        tela.btn_salvar,
    ):
        assert botao.width() >= botao.sizeHint().width(), botao.text()
    assert tela.btn_backup.property("class") == "primary"
    assert tela.btn_restore.property("class") == "secondary"
    assert tela.btn_salvar.property("class") == "primary"
    assert tela.btn_remover_logo.property("class") == "secondary"
    for campo in (tela.cnpj_edit, tela.telefone_edit):
        largura_texto = campo.fontMetrics().horizontalAdvance(campo.text())
        assert campo.width() > largura_texto


def test_endereco_antigo_vai_para_o_logradouro(ambiente: Ambiente) -> None:
    ambiente.empresa.endereco = "RUA DAS FLORES, 123 - CENTRO"
    tela = _tela(ambiente)

    assert tela.logradouro_edit.text() == "RUA DAS FLORES, 123 - CENTRO"
    assert tela.ajuda_endereco.isVisible()
    assert tela.ajuda_endereco.text() == AJUDA_ENDERECO_ANTIGO
    assert not tela.ha_alteracoes_pendentes()


def test_campos_longos_mostram_o_comeco_do_texto(ambiente: Ambiente) -> None:
    """Num campo estreito (150% no Windows) aparece o começo, não o fim."""
    ambiente.empresa.endereco = "RUA DAS FLORES, 123 - CENTRO - SANTO ANTÔNIO DE PÁDUA"
    tela = _tela(ambiente)

    for campo in (tela.nome_edit, tela.email_edit, tela.logradouro_edit):
        assert campo.cursorPosition() == 0


def test_salvar_monta_o_endereco_e_guarda_os_digitos(ambiente: Ambiente) -> None:
    ambiente.empresa.endereco = "RUA DAS FLORES, 123 - CENTRO"
    tela = _tela(ambiente)
    nomes: list[str] = []
    tela.empresa_alterada.connect(nomes.append)

    tela.cnpj_edit.setText("99888777000166")
    tela.logradouro_edit.setText("RUA DAS FLORES")
    tela.numero_edit.setText("123")
    tela.complemento_edit.setText("SALA 2")
    tela.bairro_edit.setText("CENTRO")
    tela.cidade_edit.setText("SÃO PAULO")
    tela.uf_combo.setCurrentIndex(tela.uf_combo.findData("SP"))
    tela.cep_edit.setText("01234567")
    assert tela.salvar_configuracoes()

    empresa = ambiente.empresa
    assert empresa.cnpj == "99888777000166"
    assert empresa.cep == "01234-567"
    assert empresa.uf == "SP"
    assert empresa.endereco == (
        "RUA DAS FLORES, 123, SALA 2 - CENTRO - SÃO PAULO/SP - CEP 01234-567"
    )
    assert len(ambiente.salvos) == 1
    assert nomes == ["EMPRESA DE TESTE"]
    assert tela.cnpj_edit.text() == "99.888.777/0001-66"
    assert not tela.ajuda_endereco.isVisible()
    assert tela.barra_salvar.isHidden()
    assert ambiente.mensagens[-1][0] == "Configurações salvas"


def test_nome_obrigatorio(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    tela.nome_edit.setText("  ")

    assert not tela.salvar_configuracoes()
    assert ambiente.salvos == []
    assert "obrigatório" in ambiente.mensagens[-1][1]
    assert tela.barra_salvar.isVisible()


def test_logo_mostra_troca_e_remove(
    ambiente: Ambiente, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tela = _tela(ambiente)
    assert tela.logo_label.text() == "Sem logo"
    assert tela.logo_label.width() == tela.logo_label.height()
    assert not tela.btn_remover_logo.isEnabled()

    arquivo = tmp_path / "logo.png"
    arquivo.write_bytes(_png("#A82019"))
    monkeypatch.setattr(
        config_view.QFileDialog,
        "getOpenFileName",
        lambda *_args: (str(arquivo), ""),
    )
    tela.btn_selecionar_logo.click()
    pixmap = tela.logo_label.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert pixmap.toImage().pixelColor(5, 5) == QColor("#A82019")
    assert tela.btn_remover_logo.isEnabled()
    assert tela.barra_salvar.isVisible()

    assert tela.salvar_configuracoes()
    assert ambiente.empresa.logo == arquivo.read_bytes()

    tela.btn_remover_logo.click()
    assert tela.logo_label.text() == "Sem logo"
    assert not tela.btn_remover_logo.isEnabled()
    assert tela.salvar_configuracoes()
    assert ambiente.empresa.logo is None


def test_arquivo_que_nao_e_imagem_e_recusado(
    ambiente: Ambiente, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tela = _tela(ambiente)
    arquivo = tmp_path / "texto.png"
    arquivo.write_text("não é imagem", encoding="utf-8")
    monkeypatch.setattr(
        config_view.QFileDialog,
        "getOpenFileName",
        lambda *_args: (str(arquivo), ""),
    )
    tela.btn_selecionar_logo.click()

    assert ambiente.mensagens[-1][0] == "Imagem inválida"
    assert tela.logo_label.text() == "Sem logo"
    assert tela.barra_salvar.isHidden()


@pytest.mark.parametrize("reiniciar", [True, False])
def test_trocar_tema_salva_e_oferece_reiniciar(
    ambiente: Ambiente, monkeypatch: pytest.MonkeyPatch, reiniciar: bool
) -> None:
    tela = _tela(ambiente)
    reinicios: list[bool] = []
    monkeypatch.setattr(tela, "_reiniciar_sistema", lambda: reinicios.append(True))
    ambiente.respostas.append(
        QMessageBox.StandardButton.Yes if reiniciar else QMessageBox.StandardButton.No
    )

    tela.tema_escuro.setChecked(True)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()

    assert Config(ambiente.config.config_file).obter_tema() == "dark"
    assert ambiente.salvos == []  # a empresa não mudou
    assert reinicios == ([True] if reiniciar else [])
    if not reiniciar:
        assert "próxima abertura" in ambiente.mensagens[-1][1]
    assert tela.barra_salvar.isHidden()


def test_falha_ao_salvar_tema_mantem_a_escolha_e_a_barra(
    ambiente: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    tela = _tela(ambiente)
    monkeypatch.setattr(ambiente.config, "salvar_tema", lambda _tema: False)

    tela.tema_escuro.setChecked(True)
    tela.prazo_devolucao_spin.setValue(12)
    assert not tela.salvar_configuracoes()

    assert ambiente.config.obter_prazo_devolucao() == 12
    assert ambiente.config.obter_tema() == "light"
    assert tela.tema_escuro.isChecked()
    assert tela.barra_salvar.isVisible()
    assert "o tema" in ambiente.mensagens[-1][1]


@pytest.mark.parametrize(
    ("resposta", "permite_sair", "pendente_depois"),
    [("cancelar", False, True), ("descartar", True, False), ("salvar", True, False)],
)
def test_sair_com_alteracoes_pergunta(
    ambiente: Ambiente,
    monkeypatch: pytest.MonkeyPatch,
    resposta: str,
    permite_sair: bool,
    pendente_depois: bool,
) -> None:
    tela = _tela(ambiente)
    perguntas: list[str] = []

    def perguntar(_pai: QWidget) -> str:
        perguntas.append(resposta)
        return resposta

    monkeypatch.setattr(config_view, "perguntar_saida", perguntar)
    assert tela.confirmar_saida()
    assert perguntas == []  # sem alterações, não pergunta

    tela.nome_edit.setText("NOVO NOME")
    assert tela.confirmar_saida() is permite_sair
    assert perguntas == [resposta]
    assert tela.ha_alteracoes_pendentes() is pendente_depois
    assert (ambiente.empresa.nome == "NOVO NOME") is (resposta == "salvar")


def test_trocar_de_tela_respeita_o_cancelamento(ambiente: Ambiente) -> None:
    from mainerp.ui.views.main_window import MainWindow

    class TelaConfig(QWidget):
        def __init__(self) -> None:
            super().__init__()
            self.permitir = False

        def confirmar_saida(self) -> bool:
            return self.permitir

    pilha = QStackedWidget()
    outra, config = QWidget(), TelaConfig()
    pilha.addWidget(outra)
    pilha.addWidget(config)
    pilha.setCurrentWidget(config)
    botoes = [SimpleNamespace(setChecked=lambda _v: None) for _ in range(2)]
    janela = SimpleNamespace(
        stacked_widget=pilha,
        config_view=config,
        nav_buttons=botoes,
        recebimento_view=None,
        produto_view=None,
        venda_view=None,
        devolucao_view=None,
        estoque_view=None,
        cliente_view=None,
        fornecedor_view=None,
        pedido_view=None,
    )

    MainWindow._selecionar_aba(cast(MainWindow, janela), 0)
    assert pilha.currentWidget() is config

    config.permitir = True
    MainWindow._selecionar_aba(cast(MainWindow, janela), 0)
    assert pilha.currentWidget() is outra


def test_informacoes_de_backup(
    ambiente: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    ambiente.backups.mkdir()
    for dia in ("20261201", "20261202"):
        (ambiente.backups / f"backup_automatico_{dia}.db").write_bytes(b"")
    (ambiente.backups / "pre_migracao_v4_para_v5.db").write_bytes(b"")
    monkeypatch.setattr(
        config_view,
        "ultimo_backup",
        lambda: (datetime(2026, 12, 2, 9, 14), "automático"),
    )
    monkeypatch.setattr(
        config_view.BackupConfig,
        "get_last_backup_date",
        classmethod(lambda cls: datetime(2026, 11, 20, 21, 16)),
    )
    tela = _tela(ambiente)

    assert tela.ultimo_backup_label.text() == "02/12/2026 09:14 · automático"
    assert tela.copias_automaticas_label.text().startswith("2 guardadas")
    assert tela.ultimo_manual_label.text() == "20/11/2026 21:16"


def test_sem_backups(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)

    assert tela.ultimo_backup_label.text() == "Nenhum backup encontrado"
    assert tela.copias_automaticas_label.text().startswith("0 guardadas")
    assert tela.ultimo_manual_label.text() == "Nenhum"


@pytest.mark.parametrize(
    ("partes", "esperado"),
    [
        ({}, ""),
        ({"logradouro": "RUA A"}, "RUA A"),
        (
            {"logradouro": "RUA A", "numero": "10", "cidade": "SANTOS", "uf": "SP"},
            "RUA A, 10 - SANTOS/SP",
        ),
        ({"bairro": "CENTRO", "cep": "11010000"}, "CENTRO - CEP 11010-000"),
        ({"cidade": " SANTOS ", "cep": "123"}, "SANTOS - CEP 123"),
    ],
)
def test_endereco_montado(partes: dict[str, str], esperado: str) -> None:
    assert Empresa(**partes).endereco_montado() == esperado


def test_formatar_cep() -> None:
    assert formatar_cep("01234567") == "01234-567"
    assert formatar_cep("01234-567") == "01234-567"
    assert formatar_cep(" 0123 ") == "0123"
    assert formatar_cep("") == ""


def test_empresa_guarda_e_le_as_partes_do_endereco(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    banco = Database(str(tmp_path / "empresa.db"))
    monkeypatch.setattr(empresa_model, "obter_database", lambda: banco)
    try:
        empresa = Empresa(nome="LOJA", logradouro="RUA A", numero="10", uf="SP")
        empresa.endereco = empresa.endereco_montado()
        empresa.salvar()

        lida = Empresa.buscar()
        assert (lida.nome, lida.logradouro, lida.numero, lida.uf) == (
            "LOJA",
            "RUA A",
            "10",
            "SP",
        )
        assert lida.endereco == "RUA A, 10 - SP"
        assert lida.bairro == ""
        assert lida.logo is None

        lida.bairro = "CENTRO"
        lida.salvar()
        assert Empresa.buscar().bairro == "CENTRO"
    finally:
        banco.close_connection()


def test_prazo_tem_recuo_e_largura_de_tres_digitos(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    campo = tela.prazo_devolucao_spin
    editor = campo.findChild(QLineEdit)
    assert editor is not None
    assert editor.textMargins().left() > 0

    campo.setValue(365)
    ambiente.app.processEvents()
    largura_texto = editor.fontMetrics().horizontalAdvance("365")
    margens = editor.textMargins()
    assert editor.width() - margens.left() - margens.right() >= largura_texto
    assert campo.width() < 3 * largura_texto + 40


def test_estoque_negativo_marca_e_desmarca_sem_aviso(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    assert not tela.estoque_negativo_check.isChecked()

    tela.estoque_negativo_check.setChecked(True)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_permitir_estoque_negativo() is True
    assert tela.barra_salvar.isHidden()

    # Desmarcar não depende dos produtos que já estão negativos.
    tela.estoque_negativo_check.setChecked(False)
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_permitir_estoque_negativo() is False
    assert [titulo for titulo, _ in ambiente.mensagens] == [
        "Configurações salvas",
        "Configurações salvas",
    ]


def test_campos_obrigatorios_de_clientes(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    checks = tela.obrigatorio_checks
    assert list(checks) == ["cpf_cnpj", "email", "telefone"]
    assert not any(check.isChecked() for check in checks.values())

    checks["telefone"].setChecked(True)
    checks["cpf_cnpj"].setChecked(True)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_campos_obrigatorios_cliente() == {
        "cpf_cnpj",
        "telefone",
    }
    assert tela.barra_salvar.isHidden()

    outra = _tela(ambiente)
    assert [c.isChecked() for c in outra.obrigatorio_checks.values()] == [
        True,
        False,
        True,
    ]


def test_campos_obrigatorios_de_produtos(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    checks = tela.produto_obrigatorio_checks
    assert list(checks) == ["cor", "tamanho"]
    # Padrão: cor e tamanho exigidos, como antes da opção.
    assert all(check.isChecked() for check in checks.values())

    checks["cor"].setChecked(False)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_campos_obrigatorios_produto() == {"tamanho"}
    assert ambiente.config.obter_campos_obrigatorios_cliente() == frozenset()

    outra = _tela(ambiente)
    assert [c.isChecked() for c in outra.produto_obrigatorio_checks.values()] == [
        False,
        True,
    ]


def test_listas_de_produtos_abrem_a_janela_de_cada_uma(
    ambiente: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    abertas: list[object] = []

    class Janela:
        def __init__(self, modelo: object, _pai: QWidget) -> None:
            abertas.append(modelo)

        def exec(self) -> None: ...

        def deleteLater(self) -> None: ...

    monkeypatch.setattr(config_view, "OpcoesProdutoDialog", Janela)
    tela = _tela(ambiente)
    botoes = tela.botoes_listas.values()
    assert [b.text() for b in botoes] == [
        "Cores",
        "Tamanhos",
        "Grupos",
        "Subgrupos",
        "Coleções",
    ]
    for botao in botoes:
        botao.click()
    assert abertas == [Cor, Tamanho, Grupo, Subgrupo, Colecao]
    assert not tela.barra_salvar.isVisible()


def test_markup_minimo(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    assert not tela.markup_minimo_check.isChecked()
    assert not tela.markup_minimo_spin.isEnabled()

    tela.markup_minimo_check.setChecked(True)
    assert tela.markup_minimo_spin.isEnabled()
    tela.markup_minimo_spin.setValue(82.5)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_markup_minimo() == 82.5
    assert tela.markup_minimo_check.isChecked()
    assert tela.markup_minimo_spin.value() == 82.5

    # Desmarcar desativa a exigência; o valor do campo sozinho não muda nada.
    tela.markup_minimo_check.setChecked(False)
    tela.markup_minimo_spin.setValue(10)
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_markup_minimo() is None
    assert tela.barra_salvar.isHidden()


def test_dados_invalidos_impedem_salvar_a_empresa(
    ambiente: Ambiente, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    banco = Database(str(tmp_path / "empresa.db"))
    monkeypatch.setattr(empresa_model, "obter_database", lambda: banco)
    empresa = ambiente.empresa
    empresa.salvar = lambda: Empresa.salvar(empresa)
    tela = _tela(ambiente)
    try:
        # O CNPJ gravado (12.345.678/0001-99) é inválido: editar exige corrigir.
        tela.email_edit.setText("novo@empresa.com")
        assert not tela.salvar_configuracoes()
        assert ambiente.mensagens[-1] == (
            "Dados da empresa",
            "CNPJ inválido. Confira os caracteres digitados.",
        )
        assert tela.focusWidget() is tela.cnpj_edit
        assert (empresa.cnpj, empresa.email) == (
            "12345678000199",
            "contato@empresa.com",
        )
        assert tela.barra_salvar.isVisible()

        tela.cnpj_edit.setText("12.abc.345/01de-35")
        for campo, valor, mensagem in (
            (tela.telefone_edit, "1234", "Telefone inválido"),
            (tela.email_edit, "novo@empresa", "E-mail inválido"),
        ):
            anterior = campo.text()
            campo.setText(valor)
            assert not tela.salvar_configuracoes()
            assert ambiente.mensagens[-1][1].startswith(mensagem)
            assert tela.focusWidget() is campo
            campo.setText(anterior)

        tela.telefone_edit.setText("(11) 3333-4444")
        assert tela.salvar_configuracoes()
        with banco.transacao() as cursor:
            cursor.execute("SELECT cnpj, telefone, email FROM empresa")
            assert cursor.fetchone() == (
                "12ABC34501DE35",
                "1133334444",
                "novo@empresa.com",
            )
        assert tela.telefone_edit.text() == "(11) 3333-4444"
        assert tela.cnpj_edit.text() == "12.ABC.345/01DE-35"
        assert tela.barra_salvar.isHidden()
    finally:
        banco.close_connection()


def _imagem(caminho: Path, largura: int, altura: int, transparente: bool) -> None:
    formato = (
        QImage.Format.Format_ARGB32 if transparente else QImage.Format.Format_RGB32
    )
    imagem = QImage(largura, altura, formato)
    imagem.fill(QColor(0, 0, 255, 0) if transparente else QColor("#A82019"))
    assert imagem.save(str(caminho), "PNG")


@pytest.mark.parametrize(
    ("transparente", "assinatura"), [(False, b"\xff\xd8"), (True, b"\x89PNG")]
)
def test_logo_grande_e_reduzido_ao_salvar(
    tmp_path: Path, transparente: bool, assinatura: bytes
) -> None:
    arquivo = tmp_path / "logo.png"
    _imagem(arquivo, 2400, 1200, transparente)

    dados = config_view.preparar_logo(str(arquivo))

    assert dados.startswith(assinatura)
    imagem = QImage()
    assert imagem.loadFromData(dados)
    assert (imagem.width(), imagem.height()) == (config_view.LOGO_MAXIMO, 300)


def test_logo_pequeno_e_gravado_como_esta(tmp_path: Path) -> None:
    arquivo = tmp_path / "logo.png"
    _imagem(arquivo, config_view.LOGO_MAXIMO, 200, False)
    assert config_view.preparar_logo(str(arquivo)) == arquivo.read_bytes()


@pytest.mark.parametrize("problema", ["apagado", "trocado"])
def test_logo_que_mudou_depois_de_escolhido_nao_e_salvo(
    ambiente: Ambiente, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problema: str
) -> None:
    tela = _tela(ambiente)
    arquivo = tmp_path / "logo.png"
    arquivo.write_bytes(_png("#A82019"))
    monkeypatch.setattr(
        config_view.QFileDialog,
        "getOpenFileName",
        lambda *_args: (str(arquivo), ""),
    )
    tela.btn_selecionar_logo.click()
    if problema == "apagado":
        arquivo.unlink()
    else:
        arquivo.write_text("não é imagem", encoding="utf-8")

    assert not tela.salvar_configuracoes()

    titulo, texto = ambiente.mensagens[-1]
    assert titulo == "Logo inválido"
    assert "Escolha o logo novamente" in texto
    assert ambiente.salvos == []
    assert ambiente.empresa.logo is None
    assert tela.barra_salvar.isVisible()


# ========== ÍNDICE E BUSCA ==========


def _itens_do_indice(tela: ConfigView, so_visiveis: bool = False) -> list[str]:
    itens = [tela.indice.item(linha) for linha in range(tela.indice.count())]
    return [
        item.text()
        for item in itens
        if item is not None and not (so_visiveis and item.isHidden())
    ]


def _barra(tela: ConfigView) -> QScrollBar:
    barra = tela.scroll_area.verticalScrollBar()
    assert barra is not None
    return barra


def test_acesso_web_desligado_por_padrao_e_avisa_quem_abre(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    avisos: list[bool] = []
    tela.acesso_web_alterado.connect(lambda: avisos.append(True))
    assert not tela.acesso_web_check.isChecked()

    tela.prazo_devolucao_spin.setValue(12)
    assert tela.salvar_configuracoes()
    assert avisos == []

    tela.acesso_web_check.setChecked(True)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()
    assert avisos == [True]
    assert Config(ambiente.config.config_file).obter_acesso_web() == AcessoWeb(True)


def test_acesso_web_confere_o_login_da_cloudflare(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    tela.acesso_web_check.setChecked(True)
    tela.web_endereco_edit.setText("HTTPS://PLUMA.EXEMPLO.COM.BR/")
    assert not tela.salvar_configuracoes()
    assert "equipe da Cloudflare" in ambiente.mensagens[-1][1]

    tela.web_equipe_edit.setText("MINHA-LOJA.CLOUDFLAREACCESS.COM")
    tela.web_codigo_edit.setText("123")
    assert not tela.salvar_configuracoes()
    assert "64 letras e números" in ambiente.mensagens[-1][1]
    assert ambiente.config.obter_acesso_web() == AcessoWeb()

    tela.web_codigo_edit.setText("AB" * 32)
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_acesso_web() == AcessoWeb(
        True, "pluma.exemplo.com.br", "minha-loja", "ab" * 32
    )
    assert tela.barra_salvar.isHidden()


def test_janela_principal_abre_o_acesso_web_so_se_ligado(
    ambiente: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    aberturas: list[bool] = []
    monkeypatch.setattr(main_window, "obter_config", lambda: ambiente.config)
    monkeypatch.setattr(servico, "iniciar", lambda: aberturas.append(True))
    janela = cast(main_window.MainWindow, None)

    main_window.MainWindow.iniciar_acesso_web(janela)
    assert aberturas == []

    assert ambiente.config.salvar_acesso_web(AcessoWeb(ligado=True))
    main_window.MainWindow.iniciar_acesso_web(janela)
    assert aberturas == [True]

    def porta_ocupada() -> None:
        raise OSError("porta em uso")

    monkeypatch.setattr(servico, "iniciar", porta_ocupada)
    main_window.MainWindow.iniciar_acesso_web(janela)
    assert "porta 8000" in ambiente.mensagens[-1][1]


@pytest.mark.parametrize(
    "valor",
    [
        True,
        {"enabled": "sim"},
        {"enabled": True, "hostname": "pluma.exemplo.com.br"},
        {"enabled": True, "hostname": "a.com", "team": "x/y", "audience": "a" * 64},
        {"enabled": True, "hostname": 1},
    ],
)
def test_acesso_web_invalido_no_arquivo_fica_desligado(
    ambiente: Ambiente, valor: object
) -> None:
    ambiente.config.config["web"] = {"access": valor}
    assert ambiente.config.obter_acesso_web() == AcessoWeb()


def test_indice_lista_as_secoes_na_ordem_da_pagina(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)

    assert _itens_do_indice(tela) == [
        "Empresa",
        "Produtos e estoque",
        "Clientes e vendas",
        "Aparência",
        "Acesso pelo navegador",
        "Backup",
    ]
    titulos = [
        rotulo
        for rotulo in tela.findChildren(QLabel)
        if rotulo.property("class") == "config-section-title"
    ]
    assert [rotulo.text() for rotulo in titulos] == _itens_do_indice(tela)
    alturas = [rotulo.y() for rotulo in titulos]
    assert alturas == sorted(alturas)
    assert tela.indice.currentRow() == 0
    # O nome mais longo cabe inteiro no índice.
    metricas = tela.indice.fontMetrics()
    assert tela.indice.width() > metricas.horizontalAdvance("Produtos e estoque")


def test_indice_rola_ate_a_secao_e_acompanha_a_rolagem(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)
    barra = _barra(tela)
    assert barra.maximum() > 0

    tela.indice.setCurrentRow(2)
    ambiente.app.processEvents()
    assert barra.value() == min(tela._secoes[2].titulo.y(), barra.maximum())
    assert tela.indice.currentRow() == 2

    barra.setValue(0)
    assert tela.indice.currentRow() == 0
    barra.setValue(tela._secoes[1].titulo.y())
    assert tela.indice.currentRow() == 1
    barra.setValue(barra.maximum())
    assert tela.indice.currentRow() == tela.indice.count() - 1


@pytest.mark.parametrize(
    ("busca", "secoes"),
    [
        ("markup", ["Produtos e estoque"]),
        ("APARENCIA", ["Aparência"]),  # sem acento e em maiúsculas
        ("backup", ["Backup"]),
        ("campos obrigatórios", ["Produtos e estoque", "Clientes e vendas"]),
        ("tamanho", ["Produtos e estoque"]),
        ("prazo dias", ["Clientes e vendas"]),
    ],
)
def test_busca_mostra_so_os_cartoes_encontrados(
    ambiente: Ambiente, busca: str, secoes: list[str]
) -> None:
    tela = _tela(ambiente)

    tela.busca.setText(busca)

    assert _itens_do_indice(tela, so_visiveis=True) == secoes
    for secao in tela._secoes:
        mostrada = secao.item.text() in secoes
        assert secao.titulo.isVisibleTo(tela) is mostrada
        assert any(c.isVisibleTo(tela) for c in secao.cartoes) is mostrada
    assert not tela.sem_resultado.isVisibleTo(tela)
    assert _barra(tela).value() == 0
    assert tela.indice.currentItem() is not None
    assert tela.indice.currentRow() == _itens_do_indice(tela).index(secoes[0])


def test_busca_separa_os_cartoes_da_mesma_secao(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)

    tela.busca.setText("estoque negativo")

    assert tela.estoque_negativo_check.isVisibleTo(tela)
    assert not tela.markup_minimo_check.isVisibleTo(tela)


def test_busca_sem_resultado_e_limpar_mostra_tudo(ambiente: Ambiente) -> None:
    tela = _tela(ambiente)

    tela.busca.setText("xyzw")
    assert tela.sem_resultado.isVisibleTo(tela)
    assert _itens_do_indice(tela, so_visiveis=True) == []

    tela.busca.clear()
    assert not tela.sem_resultado.isVisibleTo(tela)
    assert _itens_do_indice(tela, so_visiveis=True) == _itens_do_indice(tela)
    assert all(
        cartao.isVisibleTo(tela) for secao in tela._secoes for cartao in secao.cartoes
    )


def test_alteracao_em_cartao_escondido_pela_busca_continua_valendo(
    ambiente: Ambiente,
) -> None:
    tela = _tela(ambiente)
    tela.prazo_devolucao_spin.setValue(12)

    tela.busca.setText("markup")
    assert not tela.prazo_devolucao_spin.isVisibleTo(tela)
    assert tela.barra_salvar.isVisible()
    assert tela.salvar_configuracoes()
    assert ambiente.config.obter_prazo_devolucao() == 12


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("(11) 98765-4321", "11987654321"),
        ("01310-100", "01310100"),
        ("", ""),
        (None, ""),
        ("abc", ""),
    ],
)
def test_apenas_digitos(texto: str | None, esperado: str) -> None:
    assert apenas_digitos(texto) == esperado
