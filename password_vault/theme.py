"""Quiet light styling and local vector-painted icons; no external assets."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QListWidget, QStyle, QStyledItemDelegate, QWidget

ACCENT = "#4b63dc"
MUTED = "#68768e"
TEXT = "#26324a"
SUMMARY_ROLE = int(Qt.ItemDataRole.UserRole) + 1

STYLES = """
QWidget { color: #26324a; font-size: 13px; }
QMainWindow, QDialog { background: #fafbfe; }
QWidget#vaultRoot, QWidget#mainPanel { background: #fafbfe; }
QFrame#sidebar { background: #f3f5fa; border: 0; border-right: 1px solid #e5eaf3; }
QFrame#toolbar, QFrame#listPanel, QFrame#statusBar { background: #ffffff; border: 0; }
QFrame#toolbar { border-bottom: 1px solid #e5eaf3; }
QFrame#listPanel { border-right: 1px solid #e5eaf3; }
QFrame#statusBar { border-top: 1px solid #e5eaf3; }
QFrame#unlockCard { background: #ffffff; border: 1px solid #e5eaf3; border-radius: 16px; }
QFrame#fieldCard { background: #ffffff; border: 1px solid #e3e8f1; border-radius: 9px; }
QFrame#infoPanel { background: #f0f3fb; border: 1px solid #e3e8f1; border-radius: 10px; }
QLabel { background: transparent; border: 0; }
QLabel[role="title"] { font-size: 25px; font-weight: 600; }
QLabel[role="detailTitle"] { font-size: 22px; font-weight: 600; }
QLabel[role="brand"] { font-size: 21px; font-weight: 700; }
QLabel[role="muted"] { color: #68768e; font-size: 12px; }
QLabel[role="caption"] { color: #68768e; font-size: 11px; }
QLabel[role="fieldLabel"] { color: #5b6980; font-size: 12px; font-weight: 600; }
QLabel[role="eyebrow"] { color: #68768e; font-size: 10px; font-weight: 600; }
QLabel[role="error"] { color: #a6404b; font-size: 12px; }
QLabel[role="success"] { color: #327762; font-size: 11px; }
QLabel[role="avatar"] {
    background: #eee9fb; color: #7354bc; border-radius: 12px;
    font-size: 20px; font-weight: 600;
}
QPushButton {
    border: 1px solid #dfe5ef; border-radius: 8px; background: #ffffff;
    color: #35425a; padding: 9px 13px; min-height: 18px; font-weight: 500;
}
QPushButton:hover { background: #f0f3fc; border-color: #c4cfeb; }
QPushButton:pressed { background: #e9edfb; }
QPushButton:focus { border: 2px solid #7186df; padding: 8px 12px; }
QPushButton:disabled {
    color: #8993a5; background: #f1f3f7; border-color: #e5e9f1;
}
QPushButton[variant="primary"] { background: #4b63dc; border-color: #4b63dc; color: white; }
QPushButton[variant="primary"]:hover { background: #3e54c5; border-color: #3e54c5; }
QPushButton[variant="primary"]:pressed { background: #3449b7; }
QPushButton[variant="primary"]:disabled {
    background: #d9dfef; color: #7c88a4; border-color: #d9dfef;
}
QPushButton[variant="danger"] {
    background: transparent; border-color: transparent; color: #a6404b;
}
QPushButton[variant="danger"]:hover { background: #fbeff1; border-color: #f0d5da; }
QPushButton[variant="quiet"] { background: transparent; border-color: transparent; color: #596983; }
QPushButton[variant="quiet"]:hover { background: #e9edfa; }
QPushButton[variant="nav"] {
    background: transparent; border: 1px solid transparent; text-align: left;
    border-radius: 9px; color: #596983; padding: 11px 12px; min-height: 20px;
}
QPushButton[variant="nav"]:hover { background: #e9edf6; }
QPushButton[variant="nav"]:checked { background: #e7ecff; color: #4056c5; font-weight: 600; }
QPushButton[variant="nav"]:focus { border: 1px solid #7186df; }
QPushButton[variant="nav"]:disabled { color: #9ba4b5; background: transparent; }
QPushButton[variant="icon"], QToolButton[variant="icon"] {
    padding: 6px; border: 1px solid transparent; background: transparent; min-height: 16px;
}
QPushButton[variant="icon"]:hover, QToolButton[variant="icon"]:hover,
QToolButton[variant="icon"]:checked { background: #e9edff; border-color: #d5def8; }
QPushButton[variant="icon"]:focus, QToolButton[variant="icon"]:focus { border-color: #7186df; }
QLineEdit, QSpinBox {
    background: #ffffff; color: #26324a; border: 1px solid #dfe5ef; border-radius: 8px;
    padding: 10px 12px; min-height: 20px; selection-background-color: #dbe3ff;
    selection-color: #26324a;
}
QLineEdit:focus, QSpinBox:focus { border: 2px solid #7186df; padding: 9px 11px; }
QLineEdit:disabled, QSpinBox:disabled { color: #8c97a9; background: #f3f5f9; }
QLineEdit#searchInput { background: #f7f9fd; }
QLineEdit[embedded="true"] { border: 1px solid transparent; background: transparent; padding: 4px; }
QLineEdit[embedded="true"]:focus { border: 1px solid #7186df; padding: 4px; }
QLineEdit#websiteValue { color: #465ecf; }
QCheckBox { spacing: 8px; padding: 4px 0; }
QCheckBox:disabled { color: #8c97a9; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #adbad0; }
QCheckBox::indicator:checked { background: #4b63dc; border: 2px solid #c2ccf6; }
QCheckBox::indicator:focus { border: 2px solid #7186df; }
QListWidget { background: #ffffff; border: none; outline: none; padding: 5px; }
QListWidget:focus { border: 1px solid #7186df; border-radius: 8px; }
QSplitter::handle { background: #e5eaf3; width: 1px; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 3px 0; }
QScrollBar::handle:vertical { background: #cbd3e2; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QSlider::groove:horizontal { background: #e3e8f3; height: 5px; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #4b63dc; border-radius: 2px; }
QSlider::handle:horizontal {
    background: #4b63dc; width: 16px; margin: -6px 0; border-radius: 8px; border: 2px solid white;
}
QSlider:focus::groove:horizontal { border: 1px solid #7186df; }
QToolTip { background: #26324a; color: white; border: 0; padding: 6px; }
"""


def apply_theme(widget: QWidget):
    palette = widget.palette()
    for role, value in (
        (QPalette.ColorRole.Window, "#fafbfe"),
        (QPalette.ColorRole.WindowText, TEXT),
        (QPalette.ColorRole.Base, "#ffffff"),
        (QPalette.ColorRole.Text, TEXT),
        (QPalette.ColorRole.Button, "#ffffff"),
        (QPalette.ColorRole.ButtonText, TEXT),
        (QPalette.ColorRole.Highlight, "#e7ecff"),
        (QPalette.ColorRole.HighlightedText, TEXT),
        (QPalette.ColorRole.PlaceholderText, MUTED),
    ):
        palette.setColor(role, QColor(value))
    widget.setPalette(palette)
    widget.setStyleSheet(STYLES)


def icon(name: str, color=MUTED) -> QIcon:
    result = QIcon()
    for size in (16, 20, 24, 32, 48):
        pixmap = QPixmap(size * 2, size * 2)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 24, size / 24)
        painter.setPen(
            QPen(
                QColor(color),
                1.7,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        if name in {"lock", "logins"}:
            painter.drawRoundedRect(QRectF(5, 10, 14, 11), 2.5, 2.5)
            if name == "lock":
                path.moveTo(8, 10)
                path.lineTo(8, 7)
                path.cubicTo(8, 1.5, 16, 1.5, 16, 7)
                path.lineTo(16, 10)
            painter.drawEllipse(QPointF(12, 15), 1.1, 1.1)
        elif name == "shield":
            path.moveTo(12, 3)
            path.lineTo(4.5, 6)
            path.lineTo(4.5, 12)
            path.cubicTo(4.5, 16.5, 12, 21, 12, 21)
            path.cubicTo(12, 21, 19.5, 16.5, 19.5, 12)
            path.lineTo(19.5, 6)
            path.closeSubpath()
            path.moveTo(8.5, 12)
            path.lineTo(11, 14.5)
            path.lineTo(15.5, 10)
        elif name == "copy":
            painter.drawRoundedRect(QRectF(8, 8, 12, 12), 2, 2)
            path.moveTo(15, 8)
            path.lineTo(15, 4)
            path.lineTo(4, 4)
            path.lineTo(4, 15)
            path.lineTo(8, 15)
        elif name == "eye":
            path.moveTo(2, 12)
            path.cubicTo(7, 3, 17, 3, 22, 12)
            path.cubicTo(17, 21, 7, 21, 2, 12)
            painter.drawEllipse(QPointF(12, 12), 3, 3)
        elif name == "search":
            painter.drawEllipse(QPointF(10, 10), 6, 6)
            painter.drawLine(QPointF(15, 15), QPointF(21, 21))
        elif name in {"edit", "generator"}:
            path.moveTo(15, 3)
            path.lineTo(21, 9)
            path.lineTo(9, 21)
            path.lineTo(3, 21)
            path.lineTo(3, 15)
            path.closeSubpath()
            path.moveTo(12.5, 5.5)
            path.lineTo(18.5, 11.5)
            if name == "generator":
                painter.drawLine(QPointF(4, 2), QPointF(4, 8))
                painter.drawLine(QPointF(1, 5), QPointF(7, 5))
        elif name == "backup":
            path.moveTo(12, 16)
            path.lineTo(12, 3)
            path.moveTo(7, 8)
            path.lineTo(12, 3)
            path.lineTo(17, 8)
            path.moveTo(4, 15)
            path.lineTo(4, 21)
            path.lineTo(20, 21)
            path.lineTo(20, 15)
        elif name == "settings":
            painter.drawLine(QPointF(3, 7), QPointF(21, 7))
            painter.drawLine(QPointF(3, 17), QPointF(21, 17))
            painter.setBrush(QColor("#f3f5fa"))
            painter.drawEllipse(QPointF(9, 7), 3, 3)
            painter.drawEllipse(QPointF(15, 17), 3, 3)
        elif name == "plus":
            painter.drawLine(QPointF(12, 5), QPointF(12, 19))
            painter.drawLine(QPointF(5, 12), QPointF(19, 12))
        painter.drawPath(path)
        painter.end()
        result.addPixmap(pixmap)
    return result


class LoginList(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.empty_text = "No logins yet.\nAdd your first login to get started."
        self.setMouseTracking(True)
        self.setItemDelegate(LoginDelegate(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSpacing(2)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.count():
            painter = QPainter(self.viewport())
            painter.setPen(QColor(MUTED))
            painter.drawText(
                self.viewport().rect().adjusted(12, 20, -12, -20),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self.empty_text,
            )
            painter.end()


class LoginDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(260, 78)

    def paint(self, painter, option, index):
        summary = index.data(SUMMARY_ROLE)
        if summary is None:
            return super().paint(painter, option, index)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect.adjusted(3, 2, -3, -2)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.setPen(QPen(QColor("#d6def8" if selected else "#ffffff"), 1))
        painter.setBrush(QColor("#e9edff" if selected else "#f5f7fc" if hover else "#ffffff"))
        painter.drawRoundedRect(rect, 10, 10)
        avatar = QRectF(rect.left() + 11, rect.center().y() - 18, 36, 36)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#eee9fb"))
        painter.drawRoundedRect(avatar, 10, 10)
        painter.setPen(QColor("#7354bc"))
        font = QFont(option.font)
        font.setPixelSize(15)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.drawText(avatar, Qt.AlignmentFlag.AlignCenter, summary.title[:1].upper())
        left = int(avatar.right()) + 11
        width = max(0, rect.right() - left - 12)
        font.setPixelSize(13)
        painter.setFont(font)
        painter.setPen(QColor(TEXT))
        title = painter.fontMetrics().elidedText(summary.title, Qt.TextElideMode.ElideRight, width)
        painter.drawText(left, rect.center().y() - 3, title)
        font.setPixelSize(11)
        font.setWeight(QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor("#a6404b" if summary.reused else MUTED))
        subtitle = "Reused password" if summary.reused else summary.username or "No username"
        subtitle = painter.fontMetrics().elidedText(subtitle, Qt.TextElideMode.ElideRight, width)
        painter.drawText(left, rect.center().y() + 17, subtitle)
        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#7186df"), 1.5))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 9, 9)
        painter.restore()
