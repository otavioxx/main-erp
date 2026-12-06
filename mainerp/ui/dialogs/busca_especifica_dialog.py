"""Janela simples para a busca específica das listagens (código, CPF, número...)."""

from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)


class BuscaEspecificaDialog(QDialog):
    """Diálogo simples para busca específica"""

    def __init__(self, titulo, placeholder="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setModal(True)
        self.setFixedWidth(300)

        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        # Campo de entrada
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(placeholder)
        self.input_field.returnPressed.connect(self.accept)
        layout.addWidget(self.input_field)

        # Botões
        btn_layout = QHBoxLayout()
        btn_buscar = QPushButton("Buscar")
        btn_buscar.setProperty("class", "primary")
        btn_buscar.clicked.connect(self.accept)
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("class", "secondary")
        btn_cancelar.clicked.connect(self.reject)

        # Padrão dos diálogos: confirmar à esquerda de Cancelar, à direita.
        btn_layout.addStretch()
        btn_layout.addWidget(btn_buscar)
        btn_layout.addWidget(btn_cancelar)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def get_valor(self):
        """Retorna o valor digitado"""
        return self.input_field.text().strip()
