"""Small, theme-independent controls for the desktop viewer."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabBar,
)

_PATHS = {
    "compare": "M3 4H10V20H3Z M14 4H21V20H14Z",
    "link": "M9 15L15 9 M10 7L13 4A5 5 0 0 1 20 11L17 14 M14 17L11 20A5 5 0 0 1 4 13L7 10",
    "open": "M3 17V5H9L12 8H20V11 M3 19L6 11H22L19 19Z",
    "close": "M6 6L18 18 M18 6L6 18",
    "iso": "M12 2L21 7V17L12 22L3 17V7Z M3 7L12 12L21 7 M12 12V22",
    "front": "M4 4H20V20H4Z M8 8H16V16H8Z",
    "side": "M4 4H20V20H4Z M15 4V20 M18 7V17",
    "top": "M4 4H20V20H4Z M4 9H20 M7 6.5H17",
    "fit": "M3 9V3H9 M15 3H21V9 M21 15V21H15 M9 21H3V15 M8 8H16V16H8Z",
}


def icon(key, color="#486078"):
    width = 24 if key == "close" else 30
    svg = f'<svg width="{2 * width}" height="48" viewBox="0 0 {width} 24" xmlns="http://www.w3.org/2000/svg"><path d="{_PATHS[key]}" fill="none" stroke="{color}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/></svg>'
    image = QPixmap()
    image.loadFromData(svg.encode(), "SVG")
    return QIcon(image)


def label(text, name=""):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setObjectName(name)
    return item


def button(text, action=None, name="", symbol=None):
    item = QPushButton(text)
    item.setObjectName(name)
    item.setCursor(Qt.PointingHandCursor)
    if symbol:
        item.setIcon(icon(symbol, "white" if name == "open" else "#486078"))
        item.setIconSize(QSize(21, 17))
    if action:
        item.clicked.connect(action)
    return item


class FileTabs(QTabBar):
    def tabInserted(self, index):
        super().tabInserted(index)
        close = button("", name="close", symbol="close")
        close.setAccessibleName("Close tab")
        close.setToolTip("Close tab")
        close.setFixedSize(20, 20)
        close.setIconSize(QSize(13, 13))
        side = QTabBar.RightSide
        self.setTabButton(index, side, close)

        def request_close():
            for i in range(self.count()):
                if self.tabButton(i, side) is close:
                    self.tabCloseRequested.emit(i)
                    return

        close.clicked.connect(request_close)


class Switch(QCheckBox):
    """A full-width, keyboard-accessible option with the state on the right."""

    def __init__(self, text):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(26)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QColor("#273e53" if self.isEnabled() else "#8696a5"))
        painter.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        x, y = self.width() - 35, self.height() / 2 - 9
        painter.setPen(QColor("#1c827c") if self.hasFocus() else Qt.NoPen)
        painter.setBrush(QColor("#087f78" if self.isChecked() else "#bccbd5"))
        painter.drawRoundedRect(QRectF(x, y, 34, 18), 9, 9)
        painter.setPen(Qt.NoPen)
        painter.setBrush(Qt.white)
        painter.drawEllipse(
            QPointF(x + (25 if self.isChecked() else 9), y + 9), 6.5, 6.5
        )


class Selector(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QColor("#425c70" if self.isEnabled() else "#99a8b5"))
        x, y = self.width() - 17, self.height() // 2
        painter.drawLine(x - 4, y - 2, x, y + 2)
        painter.drawLine(x, y + 2, x + 4, y - 2)


class GeometryInfo(QFrame):
    def __init__(self):
        super().__init__(objectName="info")
        layout = QGridLayout(self)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(5)
        header = QHBoxLayout()
        self.name = label("", "model")
        self.family = label("", "family")
        header.addWidget(self.name, 1)
        header.addWidget(self.family)
        layout.addLayout(header, 0, 0, 1, 2)
        self.counts = []
        for col, caption in enumerate(("Preview points", "Preview cells")):
            layout.setColumnStretch(col, 1)
            layout.addWidget(label(caption, "metric"), 1, col)
            count = label("", "count")
            count.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.counts.append(count)
            layout.addWidget(count, 2, col)
        self.range = label("", "metric")
        self.range.setWordWrap(True)
        layout.addWidget(self.range, 3, 0, 1, 2)

    def display(self, scene):
        self.setVisible(scene is not None)
        if not scene:
            return
        self.name.setText(scene.kind)
        self.family.setText(scene.family.upper())
        for item, value in zip(self.counts, (scene.points, scene.cells)):
            item.setText(f"{value:,}")
        self.range.setVisible(scene.limits is not None)
        if scene.limits is not None:
            low, high = scene.limits
            self.range.setText(f"Blue to orange: {low:.4g} to {high:.4g}")
