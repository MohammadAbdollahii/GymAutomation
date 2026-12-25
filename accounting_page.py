from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)
import qtawesome as qta

import db
from charts import BarChart, HBars, LineChart, chart_card, kpi_card
from utils import fa, jdt, money, revenue_stats


class AccountingPage(QWidget):
    """Revenue analytics, locked behind a password. Re-locks whenever the page is left."""

    ALIGN = (Qt.AlignCenter, Qt.AlignLeading | Qt.AlignVCenter, Qt.AlignCenter, Qt.AlignCenter, Qt.AlignCenter)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.build_lock())
        self.stack.addWidget(self.build_content())
        lay.addWidget(self.stack)
        self.lock()

    # ---- lock screen ----
    def build_lock(self):
        page = QWidget(objectName="loginBackdrop")
        outer = QVBoxLayout(page)
        outer.addStretch()
        card = QFrame(objectName="card")
        card.setFixedWidth(340)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(10)
        icon = QLabel(objectName="iconBadge", alignment=Qt.AlignCenter)
        icon.setFixedSize(52, 52)
        icon.setPixmap(qta.icon("mdi6.lock-outline", color="#FFC400").pixmap(28, 28))
        self.lock_title = QLabel(alignment=Qt.AlignCenter, styleSheet="font-size:18px; font-weight:bold;")
        self.lock_hint = QLabel(objectName="muted", alignment=Qt.AlignCenter)
        self.lock_hint.setWordWrap(True)
        self.pin1 = QLineEdit()
        self.pin2 = QLineEdit()
        for field, text in ((self.pin1, "رمز"), (self.pin2, "تکرار رمز")):
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(text)
            field.setAccessibleName(text)
            field.setToolTip(text)
            field.returnPressed.connect(self.submit)
        self.lock_btn = QPushButton()
        self.lock_btn.setProperty("primary", True)
        self.lock_btn.clicked.connect(self.submit)
        self.lock_err = QLabel(alignment=Qt.AlignCenter, styleSheet="color:#f87171;")
        lay.addWidget(icon, alignment=Qt.AlignCenter)
        for w in (self.lock_title, self.lock_hint, self.pin1, self.pin2, self.lock_btn, self.lock_err):
            lay.addWidget(w)
        outer.addWidget(card, alignment=Qt.AlignHCenter)
        outer.addStretch()
        return page

    def lock(self):
        self.stack.setCurrentIndex(0)
        self.pin1.clear()
        self.pin2.clear()
        self.lock_err.setText("")
        if db.has_pin():
            self.lock_title.setText("حساب و کتاب")
            self.lock_hint.setText("برای دیدن درآمد، رمز را وارد کنید")
            self.lock_btn.setText("ورود")
            self.pin2.hide()
        else:
            self.lock_title.setText("ساخت رمز")
            self.lock_hint.setText("این بخش درآمد باشگاه را نشان می‌دهد. یک رمز برای ورود انتخاب کنید (حداقل ۴ کاراکتر).")
            self.lock_btn.setText("ثبت رمز")
            self.pin2.show()

    def submit(self):
        pin = self.pin1.text()
        if db.has_pin():
            if db.check_pin(pin):
                self.unlock()
            else:
                self.lock_err.setText("رمز اشتباه است")
                self.pin1.clear()
            return
        if len(pin) < 4:
            self.lock_err.setText("رمز باید حداقل ۴ کاراکتر باشد")
        elif pin != self.pin2.text():
            self.lock_err.setText("تکرار رمز با رمز اول یکی نیست")
        else:
            db.set_pin(pin)
            self.unlock()

    def unlock(self):
        self.refresh()
        self.stack.setCurrentIndex(1)

    def on_show(self):
        if self.stack.currentIndex() == 0:
            self.pin1.setFocus()

    def on_hide(self):
        self.lock()

    # ---- content ----
    def build_content(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("حساب و کتاب", objectName="pageTitle"))
        header.addStretch()
        lock_btn = QPushButton("قفل کردن")
        lock_btn.setProperty("action", True)
        lock_btn.setCursor(Qt.PointingHandCursor)
        lock_btn.setToolTip("قفل کردن بخش حساب و کتاب")
        lock_btn.clicked.connect(self.lock)
        header.addWidget(lock_btn)
        root.addLayout(header)

        kpis = QHBoxLayout()
        kpis.setSpacing(14)
        self.kpi = {}
        for key, title in (("today", "درآمد امروز"), ("month", "درآمد این ماه"),
                           ("projection", "پیش‌بینی پایان ماه"), ("debt", "بدهی معوق")):
            frame, value, sub = kpi_card(title)
            self.kpi[key] = (value, sub)
            if key == "month":
                self.month_discount = QLabel("", objectName="muted", alignment=Qt.AlignCenter)
                frame.layout().addWidget(self.month_discount)
            kpis.addWidget(frame, 1)
        root.addLayout(kpis)

        self.bars = BarChart()
        self.shares = HBars()
        self.line = LineChart()
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["تاریخ", "نام", "پلن", "مبلغ", "تخفیف"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setMinimumSectionSize(70)
        self.table.setToolTip("آخرین پرداخت‌های ثبت‌شده")
        self.table.setMinimumHeight(220)

        bars_card, self.bars_title = chart_card("درآمد ۶ ماه اخیر", self.bars)
        shares_card, _ = chart_card("سهم پلن‌ها از درآمد این ماه", self.shares)
        line_card, _ = chart_card("درآمد تجمعی این ماه در برابر ماه قبل", self.line)
        table_card, _ = chart_card("آخرین پرداخت‌ها", self.table)

        row1 = QHBoxLayout()
        row1.setSpacing(14)
        row1.addWidget(bars_card, 3)
        row1.addWidget(shares_card, 2)
        row2 = QHBoxLayout()
        row2.setSpacing(14)
        row2.addWidget(line_card, 3)
        row2.addWidget(table_card, 2)
        root.addLayout(row1)
        root.addLayout(row2)

        scroll.setWidget(inner)
        return scroll

    def refresh(self):
        rows = db.all_payments()
        st = revenue_stats(rows, date.today())

        self.kpi["today"][0].setText(money(st["today"]))
        self.kpi["month"][0].setText(money(st["month"]))
        change, sub = st["change"], self.kpi["month"][1]
        if change is None:
            sub.setStyleSheet("")
            sub.setText("مقایسه با ماه قبل ممکن نیست")
        else:
            up = change >= 0
            sub.setStyleSheet(f"color:{'#4ADE80' if up else '#f87171'};")
            sub.setText(f"{'▲' if up else '▼'} {fa(f'{abs(change):.0f}')}٪ نسبت به همین روز ماه قبل")
        self.month_discount.setText(f"تخفیف داده‌شده: {money(st['discounts_month'])}" if st["discounts_month"] else "")
        self.kpi["projection"][0].setText(money(st["projection"]))
        self.kpi["projection"][1].setText("بر اساس میانگین روزانه این ماه")
        debt, count = db.total_debt()
        self.kpi["debt"][0].setText(money(debt))
        self.kpi["debt"][1].setText(f"{fa(count)} عضو بدهکار")

        labels = [name for name, _ in st["months"]]
        values = [v for _, v in st["months"]]
        unit, unit_name = (1_000_000, "میلیون تومان") if max(values) >= 1_000_000 else (1_000, "هزار تومان")
        self.bars_title.setText(f"درآمد ۶ ماه اخیر ({unit_name})")
        self.bars.set_data(labels, values, unit)
        self.shares.set_data(st["plans"])
        self.line.set_data(st["cur_cum"], st["prev_cum"], st["month_len"])

        recent = rows[:8]
        self.table.setRowCount(len(recent))
        for r, p in enumerate(recent):
            values = (jdt(p["at"], time=False), p["name"], p["plan"] or "پرداخت بدهی", money(p["amount"]),
                      money(p["discount"]) if p["discount"] else "—")
            for c, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(self.ALIGN[c])
                self.table.setItem(r, c, item)