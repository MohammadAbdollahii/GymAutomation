from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
CHEVRON_DOWN = ASSETS_DIR / "chevron-down.png"
CHEVRON_UP = ASSETS_DIR / "chevron-up.png"


def polish_combo(combo):
    """Give a combo box a visible chevron (the stylesheet alone does not draw one on every platform)."""
    if CHEVRON_DOWN.exists():
        combo.setStyleSheet(
            f"QComboBox::down-arrow {{ image: url({CHEVRON_DOWN.as_posix()}); width:14px; height:14px; }}"
        )
    return combo


def polish_spin(spin):
    """Give a spin box visible up/down arrows (the stylesheet alone does not draw them on every platform)."""
    if CHEVRON_UP.exists() and CHEVRON_DOWN.exists():
        spin.setStyleSheet(
            f"QSpinBox::up-arrow {{ image: url({CHEVRON_UP.as_posix()}); width:16px; height:16px; }}"
            f"QSpinBox::down-arrow {{ image: url({CHEVRON_DOWN.as_posix()}); width:16px; height:16px; }}"
        )
    return spin


def set_status(label, error=False):
    """Switch a status label between the muted and error looks defined in the app QSS."""
    label.setObjectName("errorLabel" if error else "muted")
    label.style().unpolish(label)
    label.style().polish(label)
    label.update()


class MarqueeLabel(QWidget):
    """One line of text. Centered when it fits; when it is too wide it slides back and forth so the
    whole name can be read (it pauses at both ends)."""

    PAUSE_TICKS = 45
    STEP = 1.2

    def __init__(self, text="", color="#F5F5F0"):
        super().__init__()
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._text = text
        self._color = QColor(color)
        self._offset = 0.0
        self._direction = 1
        self._wait = self.PAUSE_TICKS
        font = QFont(self.font())
        font.setPointSize(11)
        font.setBold(True)
        self.setFont(font)
        self.setFixedHeight(QFontMetrics(font).height() + 8)
        self._timer = QTimer(self, interval=30)
        self._timer.timeout.connect(self._tick)

    def setText(self, text):
        self._text = text
        self._restart()

    def text(self):
        return self._text

    def _text_width(self):
        return QFontMetrics(self.font()).horizontalAdvance(self._text)

    def _overflow(self):
        return max(0, self._text_width() - self.width())

    def _is_rtl(self):
        return any("\u0600" <= ch <= "\u06ff" for ch in self._text)

    def _restart(self):
        self._offset, self._direction, self._wait = 0.0, 1, self.PAUSE_TICKS
        if self._overflow() > 0:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._restart()

    def _tick(self):
        if self._wait > 0:
            self._wait -= 1
            return
        limit = self._overflow()
        self._offset += self._direction * self.STEP
        if self._offset >= limit:
            self._offset, self._direction, self._wait = limit, -1, self.PAUSE_TICKS
        elif self._offset <= 0:
            self._offset, self._direction, self._wait = 0.0, 1, self.PAUSE_TICKS
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(self._color)
        width, text_width = self.width(), self._text_width()
        if text_width <= width:
            painter.drawText(self.rect(), Qt.AlignCenter, self._text)
            return
        # Persian/Arabic starts at the right edge, so its hidden end is on the left: slide rightwards.
        x = width - text_width + self._offset if self._is_rtl() else -self._offset
        painter.drawText(QRectF(x, 0, text_width + 4, self.height()), Qt.AlignLeft | Qt.AlignVCenter, self._text)


class RecoveryCodeDialog(QDialog):
    """Shows a recovery key once. Continue stays disabled until the person confirms they wrote it down."""

    def __init__(self, code, parent=None):
        super().__init__(parent)
        self.setWindowTitle("کلید بازیابی")
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 22)
        lay.setSpacing(12)
        lay.addWidget(QLabel("کلید بازیابی این بخش", styleSheet="font-size:16px; font-weight:bold;"))
        info = QLabel("این کلید فقط همین یک بار نشان داده می‌شود. آن را روی کاغذ بنویسید و جای امن "
                      "(نه روی همین کامپیوتر) نگه دارید. اگر رمز ورود را فراموش کردید، با همین کلید "
                      "رمز جدید می‌سازید و هیچ اطلاعاتی از بین نمی‌رود. هرکس این کلید را داشته باشد "
                      "می‌تواند رمز این بخش را عوض کند.", objectName="muted")
        info.setWordWrap(True)
        lay.addWidget(info)
        label = QLabel(code, alignment=Qt.AlignCenter)
        label.setLayoutDirection(Qt.LeftToRight)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        label.setStyleSheet("font-family: Consolas, 'Courier New', monospace; font-size:24px; font-weight:bold;"
                            "color:#FFC400; padding:14px; background:#0B0B0C; border:1px solid #665200; border-radius:10px;")
        lay.addWidget(label)
        copy = QPushButton("کپی")
        copy.setProperty("action", True)
        copy.clicked.connect(lambda: QApplication.clipboard().setText(code))
        lay.addWidget(copy)
        self.ack = QCheckBox("کلید را یادداشت کردم")
        lay.addWidget(self.ack)
        self.go = QPushButton("ادامه")
        self.go.setProperty("primary", True)
        self.go.setEnabled(False)
        self.ack.toggled.connect(self.go.setEnabled)
        self.go.clicked.connect(self.accept)
        lay.addWidget(self.go)