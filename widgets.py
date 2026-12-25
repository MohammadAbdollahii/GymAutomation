from datetime import date
from pathlib import Path

import qtawesome as qta
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout, QWidget,
)

from utils import (
    MONTHS, fa, format_jalali, jalali_first_weekday, jalali_to_gregorian, month_length,
    parse_jalali_date, shift_month, to_jalali,
)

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


class JalaliCalendarPopup(QWidget):
    """A small Jalali month calendar (Saturday-first). Emits picked(year, month, day) on a day click."""

    picked = Signal(int, int, int)
    WEEKDAYS = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")

    def __init__(self, selected=None, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setObjectName("jalaliCalendar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._today = to_jalali(date.today())
        self._selected = selected or self._today
        self._year, self._month = self._selected[:2]

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        prev_btn = QPushButton(objectName="jalaliPrev")
        prev_btn.setIcon(qta.icon("mdi6.chevron-right", color="#EDEDF2"))
        prev_btn.setIconSize(QSize(18, 18))
        prev_btn.setToolTip("ماه قبل")
        prev_btn.setAccessibleName("ماه قبل")
        prev_btn.setCursor(Qt.PointingHandCursor)
        prev_btn.setFocusPolicy(Qt.NoFocus)
        prev_btn.clicked.connect(lambda: self._shift(-1))
        self._title = QLabel(objectName="jalaliMonthTitle", alignment=Qt.AlignCenter)
        next_btn = QPushButton(objectName="jalaliNext")
        next_btn.setIcon(qta.icon("mdi6.chevron-left", color="#EDEDF2"))
        next_btn.setIconSize(QSize(18, 18))
        next_btn.setToolTip("ماه بعد")
        next_btn.setAccessibleName("ماه بعد")
        next_btn.setCursor(Qt.PointingHandCursor)
        next_btn.setFocusPolicy(Qt.NoFocus)
        next_btn.clicked.connect(lambda: self._shift(1))
        header.addWidget(prev_btn)
        header.addWidget(self._title, 1)
        header.addWidget(next_btn)
        lay.addLayout(header)

        self._grid = QGridLayout()
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(4)
        self._day_buttons = []
        for col, name in enumerate(self.WEEKDAYS):
            label = QLabel(name, objectName="jalaliWeekday", alignment=Qt.AlignCenter)
            self._grid.addWidget(label, 0, col)
        lay.addLayout(self._grid)

        today_btn = QPushButton("امروز")
        today_btn.setProperty("action", True)
        today_btn.setCursor(Qt.PointingHandCursor)
        today_btn.setFocusPolicy(Qt.NoFocus)
        today_btn.clicked.connect(self._pick_today)
        lay.addWidget(today_btn)

        self._build_days()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor("#1B1B20"))
        painter.setPen(QPen(QColor("#4A4A55")))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 14, 14)

    def _shift(self, months):
        self._year, self._month = shift_month(self._year, self._month, months)
        self._build_days()

    def _build_days(self):
        self._title.setText(f"{MONTHS[self._month - 1]} {fa(self._year)}")
        for btn in self._day_buttons:
            self._grid.removeWidget(btn)
            btn.setParent(None)
            btn.deleteLater()
        self._day_buttons = []
        offset = jalali_first_weekday(self._year, self._month)
        days = month_length(self._year, self._month)
        for cell in range(((offset + days + 6) // 7) * 7):
            day = cell - offset + 1
            if not 1 <= day <= days:
                continue
            btn = QPushButton(fa(day), objectName="jalaliDay")
            btn.setProperty("day", day)
            btn.setFixedSize(38, 34)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)
            if (self._year, self._month, day) == self._selected:
                btn.setProperty("selected", True)
            if (self._year, self._month, day) == self._today:
                btn.setProperty("today", True)
            btn.clicked.connect(lambda _=False, d=day: self._pick(d))
            self._day_buttons.append(btn)
            self._grid.addWidget(btn, 1 + cell // 7, cell % 7)

    def _pick(self, day):
        self.picked.emit(self._year, self._month, day)
        self.close()

    def _pick_today(self):
        self.picked.emit(*self._today)
        self.close()


class JalaliDateEdit(QLineEdit):
    """A line edit for a Jalali date that can also be typed by hand.

    The calendar button inside the field opens a Jalali month popup; picking a day fills the text
    (Persian digits) and emits date_chosen. date() parses the current text via parse_jalali_date."""

    date_chosen = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._popup = None
        self.setClearButtonEnabled(False)
        self._button = QPushButton(self)
        self._button.setIcon(qta.icon("mdi6.calendar-month-outline", color="#FFD84D"))
        self._button.setIconSize(QSize(18, 18))
        self._button.setFixedSize(30, 30)
        self._button.setFlat(True)
        self._button.setCursor(Qt.PointingHandCursor)
        self._button.setToolTip("انتخاب از تقویم")
        self._button.setAccessibleName("تقویم")
        self._button.setFocusPolicy(Qt.NoFocus)
        self._button.clicked.connect(self.show_calendar)

    @property
    def calendar(self):
        """The currently open JalaliCalendarPopup, or None."""
        return self._popup

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_button()

    def _place_button(self):
        rtl = self.layoutDirection() == Qt.RightToLeft
        self._button.move(4 if rtl else max(0, self.width() - 34), max(0, (self.height() - 30) // 2))
        if hasattr(self, "setTextMargins"):
            self.setTextMargins(36 if rtl else 6, 0, 6 if rtl else 36, 0)

    def date(self):
        """The typed/picked date as a Gregorian date (raises ValueError if the text is not a Jalali date)."""
        return parse_jalali_date(self.text())

    def _selected_jalali(self):
        try:
            return to_jalali(parse_jalali_date(self.text()))
        except ValueError:
            return to_jalali(date.today())

    def show_calendar(self):
        if self._popup is not None and self._popup.isVisible():
            self._popup.close()
            return
        popup = JalaliCalendarPopup(self._selected_jalali())
        popup.picked.connect(self._on_picked)
        popup.destroyed.connect(lambda *_: setattr(self, "_popup", None))
        self._popup = popup
        popup.adjustSize()
        rtl = self.layoutDirection() == Qt.RightToLeft
        bottom_left = self.mapToGlobal(self.rect().bottomLeft())
        top_right = self.mapToGlobal(self.rect().topRight())
        x = top_right.x() - popup.width() + 1 if rtl else bottom_left.x()
        y = bottom_left.y() + 4
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left(), min(x, geo.right() - popup.width() + 1))
            if y + popup.height() > geo.bottom():
                y = max(geo.top(), self.mapToGlobal(self.rect().topLeft()).y() - popup.height() - 4)
        popup.move(x, y)
        popup.show()
        popup.raise_()

    def _on_picked(self, jy, jm, jd):
        self.setText(fa(format_jalali(jalali_to_gregorian(jy, jm, jd))))
        self.setFocus()
        self.date_chosen.emit()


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