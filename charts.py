from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from utils import fa

TEAL = QColor("#FFC400")
TEAL_LIGHT = QColor("#FFD84D")
MUTED = QColor("#A1A1AA")
GRID = QColor("#3A3A40")
TRACK = QColor("#2A2A2E")
TEXT = QColor("#F5F5F0")


def kpi_card(title, center=True):
    frame = QFrame(objectName="card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(4)
    align = Qt.AlignCenter if center else Qt.AlignLeading
    heading = QLabel(title, objectName="muted", alignment=align)
    value = QLabel("—", styleSheet="font-size:22px; font-weight:bold;", alignment=align)
    sub = QLabel("", objectName="muted", alignment=align)
    sub.setWordWrap(True)
    for w in (heading, value, sub):
        lay.addWidget(w)
    return frame, value, sub


def chart_card(title, widget):
    frame = QFrame(objectName="card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(8)
    heading = QLabel(title, styleSheet="font-weight:bold;")
    lay.addWidget(heading)
    lay.addWidget(widget, 1)
    return frame, heading


def _fmt(value, unit):
    text = f"{value / unit:.1f}"
    if text.endswith(".0"):
        text = text[:-2]
    return fa(text.replace(".", "٫"))


def _empty(painter, rect):
    painter.setPen(MUTED)
    painter.drawText(rect, Qt.AlignCenter, "هنوز داده‌ای ثبت نشده است")


class BarChart(QWidget):
    """Vertical bars. The first item sits at the right edge (RTL), the last is highlighted."""

    def __init__(self):
        super().__init__()
        self.labels, self.values, self.unit = [], [], 1_000_000
        self.highlight = None
        self.setMinimumHeight(200)

    def set_data(self, labels, values, unit, highlight=None):
        self.labels, self.values, self.unit = list(labels), list(values), unit
        self.highlight = highlight
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if not self.values or max(self.values) <= 0:
            _empty(p, QRectF(0, 0, w, h))
            return
        font = QFont(self.font())
        font.setPointSize(9)
        p.setFont(font)
        top, bottom = 24, 26
        plot_h = h - top - bottom
        vmax = max(self.values)
        n = len(self.values)
        hl = self.highlight if self.highlight is not None else n - 1
        slot = (w - 16) / n
        bar_w = min(slot * 0.55, 54)
        p.setPen(QPen(GRID, 1))
        p.drawLine(QPointF(8, top + plot_h), QPointF(w - 8, top + plot_h))
        for i, (label, v) in enumerate(zip(self.labels, self.values)):
            cx = w - 8 - slot * (i + 0.5)
            bar_h = max(plot_h * v / vmax, 2 if v else 0)
            rect = QRectF(cx - bar_w / 2, top + plot_h - bar_h, bar_w, bar_h)
            path = QPainterPath()
            path.addRoundedRect(rect, 5, 5)
            p.fillPath(path, TEAL_LIGHT if i == hl else TEAL)
            p.setPen(TEXT)
            p.drawText(QRectF(cx - slot / 2, rect.top() - 20, slot, 18), Qt.AlignCenter, _fmt(v, self.unit))
            p.setPen(MUTED)
            p.drawText(QRectF(cx - slot / 2, top + plot_h + 4, slot, 18), Qt.AlignCenter, label)


class LineChart(QWidget):
    """Cumulative revenue: current month (filled) against the previous month (dashed)."""

    def __init__(self):
        super().__init__()
        self.current, self.previous, self.days = [], [], 30
        self.setMinimumHeight(200)

    def set_data(self, current, previous, days):
        self.current, self.previous, self.days = list(current), list(previous), days
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        vmax = max(self.current + self.previous + [0])
        if vmax <= 0:
            _empty(p, QRectF(0, 0, w, h))
            return
        font = QFont(self.font())
        font.setPointSize(9)
        p.setFont(font)
        left, right, top, bottom = 10, 10, 30, 24
        pw, ph = w - left - right, h - top - bottom

        def point(day, value):
            x = w - right - (day - 1) / max(self.days - 1, 1) * pw
            return QPointF(x, top + ph - ph * value / vmax)

        p.setPen(QPen(GRID, 1, Qt.PenStyle.DashLine))
        for k in range(5):
            y = top + ph * k / 4
            p.drawLine(QPointF(left, y), QPointF(w - right, y))

        p.setPen(MUTED)
        for day in (1, 5, 10, 15, 20, 25, self.days):
            x = point(day, 0).x()
            p.drawText(QRectF(x - 14, top + ph + 4, 28, 18), Qt.AlignCenter, fa(day))

        if self.previous:
            path = QPainterPath(point(1, self.previous[0]))
            for day, v in enumerate(self.previous[1:], start=2):
                path.lineTo(point(day, v))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(MUTED, 1.6, Qt.PenStyle.DashLine))
            p.drawPath(path)

        if self.current:
            line = QPainterPath(point(1, self.current[0]))
            for day, v in enumerate(self.current[1:], start=2):
                line.lineTo(point(day, v))
            area = QPainterPath(line)
            area.lineTo(point(len(self.current), 0))
            area.lineTo(point(1, 0))
            area.closeSubpath()
            p.fillPath(area, QColor(255, 196, 0, 55))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(TEAL_LIGHT, 2.5))
            p.drawPath(line)
            p.setBrush(TEAL_LIGHT)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(point(len(self.current), self.current[-1]), 4.5, 4.5)

        p.setPen(TEAL_LIGHT)
        p.drawText(QRectF(w - 110, 2, 100, 18), Qt.AlignRight | Qt.AlignVCenter, "● این ماه")
        p.setPen(MUTED)
        p.drawText(QRectF(w - 220, 2, 100, 18), Qt.AlignRight | Qt.AlignVCenter, "● ماه قبل")


class HBars(QWidget):
    """Share of each item, one row per item."""

    ROW_H = 40

    def __init__(self):
        super().__init__()
        self.rows = []
        self.setMinimumHeight(120)

    def set_data(self, rows):
        self.rows = list(rows)
        self.setMinimumHeight(max(120, len(self.rows) * self.ROW_H))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        total = sum(v for _, v in self.rows)
        if total <= 0:
            _empty(p, QRectF(0, 0, w, h))
            return
        for i, (label, v) in enumerate(self.rows):
            y = i * self.ROW_H
            share = v / total
            p.setPen(TEXT)
            p.drawText(QRectF(0, y, w, 18), Qt.AlignRight | Qt.AlignVCenter, label)
            p.setPen(MUTED)
            p.drawText(QRectF(0, y, w, 18), Qt.AlignLeft | Qt.AlignVCenter, fa(f"{share * 100:.0f}") + "٪")
            track = QPainterPath()
            track.addRoundedRect(QRectF(0, y + 24, w, 8), 4, 4)
            p.fillPath(track, TRACK)
            fill = QPainterPath()
            fill.addRoundedRect(QRectF(w - w * share, y + 24, max(w * share, 8), 8), 4, 4)
            p.fillPath(fill, TEAL)