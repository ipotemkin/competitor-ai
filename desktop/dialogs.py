"""
Стилизованные модальные окна без QMessageBox: на macOS нативный alert
плохо сочетается с глобальным QSS, а отключение нативных диалогов ломает
QFileDialog.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

_ALERT_QSS = """
QDialog {
    background-color: #1a2234;
    border: 1px solid #334155;
    border-top-left-radius: 0;
    border-top-right-radius: 0;
    border-bottom-left-radius: 12px;
    border-bottom-right-radius: 12px;
}

QLabel#alertIcon {
    background: transparent;
    min-width: 48px;
}

QLabel#alertMessage {
    color: #f1f5f9;
    background: transparent;
    font-size: 14px;
    padding: 8px 0;
}
"""


def show_error_alert(
    parent: QWidget,
    message: str,
    title: str = "Ошибка",
) -> None:
    """Одна кнопка OK."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setModal(True)
    dlg.setMinimumWidth(400)
    layout = QVBoxLayout(dlg)
    msg_row = QHBoxLayout()
    msg_row.setSpacing(16)

    icon_label = QLabel()
    icon_label.setObjectName("alertIcon")
    std = dlg.style().standardIcon(
        QStyle.StandardPixmap.SP_MessageBoxCritical
    )
    if std.isNull():
        icon_label.setText("⚠️")
        icon_label.setStyleSheet("font-size: 36px; background: transparent;")
    else:
        icon_label.setPixmap(std.pixmap(48, 48))
    icon_label.setAlignment(
        Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
    )

    lbl = QLabel(message)
    lbl.setWordWrap(True)
    lbl.setObjectName("alertMessage")
    msg_row.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)
    msg_row.addWidget(lbl, 1)
    layout.addLayout(msg_row)

    row = QHBoxLayout()
    row.addStretch()
    ok = QPushButton("OK")
    ok.setObjectName("primaryButton")
    ok.setDefault(True)
    ok.clicked.connect(dlg.accept)
    row.addWidget(ok)
    layout.addLayout(row)
    dlg.setStyleSheet(_ALERT_QSS)
    dlg.exec()


def confirm_question(
    parent: QWidget,
    message: str,
    title: str = "Подтверждение",
) -> bool:
    """Да / Нет. True, если подтвердили."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setModal(True)
    dlg.setMinimumWidth(400)
    layout = QVBoxLayout(dlg)
    msg_row = QHBoxLayout()
    msg_row.setSpacing(16)

    icon_label = QLabel()
    icon_label.setObjectName("alertIcon")
    std = dlg.style().standardIcon(
        QStyle.StandardPixmap.SP_MessageBoxQuestion
    )
    if std.isNull():
        icon_label.setText("❓")
        icon_label.setStyleSheet("font-size: 36px; background: transparent;")
    else:
        icon_label.setPixmap(std.pixmap(48, 48))
    icon_label.setAlignment(
        Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
    )

    lbl = QLabel(message)
    lbl.setWordWrap(True)
    lbl.setObjectName("alertMessage")
    msg_row.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)
    msg_row.addWidget(lbl, 1)
    layout.addLayout(msg_row)

    row = QHBoxLayout()
    row.addStretch()
    no = QPushButton("Нет")
    no.setObjectName("secondaryButton")
    yes = QPushButton("Да")
    yes.setObjectName("primaryButton")
    yes.setDefault(True)
    yes.clicked.connect(dlg.accept)
    no.clicked.connect(dlg.reject)
    row.addWidget(no)
    row.addWidget(yes)
    layout.addLayout(row)
    dlg.setStyleSheet(_ALERT_QSS)
    code = dlg.exec()
    return code == QDialog.DialogCode.Accepted
