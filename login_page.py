from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)
import qtawesome as qta

import branding
import db
from widgets import RecoveryCodeDialog

MAX_TRIES = 5
LOCK_SECONDS = 30


class SectionCard(QPushButton):
    def __init__(self, title, icon_name):
        super().__init__()
        self.setProperty("section", True)
        self.setFixedSize(228, 196)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(title)
        self.setToolTip(f"{title}؛ ورود با رمز")
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(12)
        icon = QLabel(objectName="sectionIcon", alignment=Qt.AlignCenter)
        icon.setFixedSize(68, 68)
        icon.setPixmap(qta.icon(icon_name, color="#FFC400").pixmap(42, 42))
        label = QLabel(title, alignment=Qt.AlignCenter, styleSheet="font-size:18px; font-weight:bold;")
        hint = QLabel("ورود با رمز", objectName="muted", alignment=Qt.AlignCenter)
        for w in (icon, label, hint):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            lay.addWidget(w)


class SectionLogin(QWidget):
    """Start screen: pick the men's or women's section and unlock it with that section's own password."""

    entered = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("مدیریت باشگاه")
        self.resize(760, 520)
        self.section = None
        self.first_time = False
        self.fails = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.build_choose())
        self.stack.addWidget(self.build_password())
        self.stack.addWidget(self.build_recover())
        outer.addWidget(self.stack)
        self.rfails = 0
        self.recover_timer = QTimer(self, singleShot=True, interval=LOCK_SECONDS * 1000)
        self.recover_timer.timeout.connect(self.unlock_recover)
        self.unlock_timer = QTimer(self, singleShot=True, interval=LOCK_SECONDS * 1000)
        self.unlock_timer.timeout.connect(self.unlock_form)

    def build_choose(self):
        page = QWidget(objectName="loginBackdrop")
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(14)
        logo = QLabel(alignment=Qt.AlignCenter)
        logo.setPixmap(branding.logo_pixmap(custom=False).scaledToHeight(170, Qt.SmoothTransformation))
        lay.addWidget(logo)
        lay.addWidget(QLabel("مدیریت باشگاه", objectName="bigTitle", alignment=Qt.AlignCenter))
        lay.addWidget(QLabel("بخش مورد نظر را انتخاب کنید", objectName="muted", alignment=Qt.AlignCenter))
        lay.addSpacing(16)
        row = QHBoxLayout()
        row.setSpacing(18)
        row.setAlignment(Qt.AlignCenter)
        for key, icon in (("men", "mdi6.human-male"), ("women", "mdi6.human-female")):
            card = SectionCard(f"بخش {db.SECTIONS[key]}", icon)
            card.clicked.connect(lambda _=False, k=key: self.choose(k))
            row.addWidget(card)
        lay.addLayout(row)
        lay.addSpacing(10)
        lay.addWidget(QLabel("اطلاعات هر بخش کاملاً جداست و فقط با رمز همان بخش باز می‌شود",
                             objectName="muted", alignment=Qt.AlignCenter))
        lay.addSpacing(6)
        lay.addWidget(QLabel("محل ذخیره‌ی اطلاعات", objectName="muted", alignment=Qt.AlignCenter))
        where = QLabel(str(db.BASE), objectName="pathLabel", alignment=Qt.AlignCenter)
        where.setLayoutDirection(Qt.LeftToRight)
        where.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(where)
        return page

    def build_password(self):
        page = QWidget(objectName="loginBackdrop")
        outer = QVBoxLayout(page)
        outer.addStretch()
        card = QFrame(objectName="card")
        card.setFixedWidth(360)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(10)
        self.pw_title = QLabel(alignment=Qt.AlignCenter, styleSheet="font-size:18px; font-weight:bold;")
        self.pw_hint = QLabel(objectName="muted", alignment=Qt.AlignCenter)
        self.pw_hint.setWordWrap(True)
        self.pw1 = QLineEdit()
        self.pw2 = QLineEdit()
        for field, text in ((self.pw1, "رمز"), (self.pw2, "تکرار رمز")):
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(text)
            field.setAccessibleName(text)
            field.setToolTip(text)
            field.returnPressed.connect(self.submit)
        self.btn = QPushButton()
        self.btn.setProperty("primary", True)
        self.btn.clicked.connect(self.submit)
        self.forgot = QPushButton("رمز را فراموش کرده‌ام", objectName="forgotButton")
        self.forgot.setFlat(True)
        self.forgot.setCursor(Qt.PointingHandCursor)
        self.forgot.clicked.connect(self.show_recover)
        back = QPushButton("بازگشت")
        back.setProperty("action", True)
        back.clicked.connect(self.reset)
        self.err = QLabel(alignment=Qt.AlignCenter, styleSheet="color:#f87171;")
        self.err.setWordWrap(True)
        for w in (self.pw_title, self.pw_hint, self.pw1, self.pw2, self.btn, self.forgot, back, self.err):
            lay.addWidget(w)
        outer.addWidget(card, alignment=Qt.AlignHCenter)
        outer.addStretch()
        return page

    def build_recover(self):
        page = QWidget(objectName="loginBackdrop")
        outer = QVBoxLayout(page)
        outer.addStretch()
        card = QFrame(objectName="card")
        card.setFixedWidth(400)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(10)
        self.r_title = QLabel(alignment=Qt.AlignCenter, styleSheet="font-size:18px; font-weight:bold;")
        self.r_hint = QLabel(objectName="muted", alignment=Qt.AlignCenter)
        self.r_hint.setWordWrap(True)
        self.r_cmd = QLabel()
        self.r_cmd.setWordWrap(True)
        self.r_cmd.setLayoutDirection(Qt.LeftToRight)
        self.r_cmd.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.r_cmd.setStyleSheet("font-family: Consolas, 'Courier New', monospace; font-size:12px;"
                                 "background:#0B0B0C; padding:8px; border-radius:8px;")
        self.code = QLineEdit()
        self.code.setPlaceholderText("کلید بازیابی (مثل XXXX-XXXX-XXXX-XXXX)")
        self.code.setAccessibleName("کلید بازیابی")
        self.code.setToolTip("کلید بازیابی را دقیقاً همان‌طور که یادداشت کرده‌اید وارد کنید")
        self.code.setLayoutDirection(Qt.LeftToRight)
        self.new1 = QLineEdit()
        self.new2 = QLineEdit()
        for field, text in ((self.new1, "رمز جدید"), (self.new2, "تکرار رمز جدید")):
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(text)
            field.setAccessibleName(text)
            field.setToolTip(text)
        for field in (self.code, self.new1, self.new2):
            field.returnPressed.connect(self.submit_recover)
        self.r_btn = QPushButton("بازیابی و ورود")
        self.r_btn.setProperty("primary", True)
        self.r_btn.clicked.connect(self.submit_recover)
        back = QPushButton("بازگشت")
        back.setProperty("action", True)
        back.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.r_err = QLabel(alignment=Qt.AlignCenter, styleSheet="color:#f87171;")
        self.r_err.setWordWrap(True)
        for w in (self.r_title, self.r_hint, self.r_cmd, self.code, self.new1, self.new2, self.r_btn, back, self.r_err):
            lay.addWidget(w)
        outer.addWidget(card, alignment=Qt.AlignHCenter)
        outer.addStretch()
        return page

    def show_recover(self):
        label = db.SECTIONS[self.section]
        has_key = db.has_recovery()
        for field in (self.code, self.new1, self.new2):
            field.clear()
            field.setEnabled(has_key)
        self.r_btn.setEnabled(has_key)
        self.r_err.setText("")
        self.r_title.setText(f"بازیابی رمز بخش {label}")
        if has_key:
            self.r_hint.setText("کلید بازیابی را که هنگام ساخت رمز یادداشت کرده‌اید وارد کنید و رمز جدید بسازید. "
                                "اطلاعات این بخش دست‌نخورده می‌ماند.")
            self.r_cmd.hide()
        else:
            self.r_hint.setText("برای این بخش کلید بازیابی ساخته نشده است. مدیر می‌تواند رمز را با این دستور "
                                "(در پوشه‌ی برنامه) پاک کند؛ اطلاعات از بین نمی‌رود و دفعه‌ی بعد رمز جدید ساخته می‌شود:")
            self.r_cmd.setText(f"python -c \"import db; db.use_section('{self.section}'); db.reset_login()\"")
            self.r_cmd.show()
        self.stack.setCurrentIndex(2)
        self.code.setFocus()

    def submit_recover(self):
        if not self.r_btn.isEnabled():
            return
        new1, new2 = self.new1.text(), self.new2.text()
        if len(new1) < 4:
            self.r_err.setText("رمز جدید باید حداقل ۴ کاراکتر باشد")
            return
        if new1 != new2:
            self.r_err.setText("تکرار رمز با رمز جدید یکی نیست")
            return
        try:
            new_code = db.recover_login(self.code.text(), new1)
        except ValueError as e:
            self.rfails += 1
            self.r_err.setText(str(e))
            if self.rfails >= MAX_TRIES:
                for w in (self.code, self.new1, self.new2, self.r_btn):
                    w.setEnabled(False)
                self.r_err.setText(f"تعداد تلاش‌ها زیاد بود. {LOCK_SECONDS} ثانیه صبر کنید.")
                self.recover_timer.start()
            return
        self.rfails = 0
        RecoveryCodeDialog(new_code, self).exec()
        self.entered.emit(self.section)

    def unlock_recover(self):
        self.rfails = 0
        self.show_recover()

    def reset(self):
        self.stack.setCurrentIndex(0)
        self.pw1.clear()
        self.pw2.clear()
        self.err.setText("")
        self.section = None

    def choose(self, key):
        db.use_section(key)
        self.section = key
        if db.DB_PATH.exists():
            db.init_db()
            self.first_time = not db.has_login()
        else:
            self.first_time = True
        label = db.SECTIONS[key]
        self.pw_title.setText(f"ساخت رمز برای بخش {label}" if self.first_time else f"ورود به بخش {label}")
        self.pw_hint.setText("این رمز فقط برای ورود به همین بخش است و بخش دیگر آن را نمی‌شناسد."
                             if self.first_time else "رمز این بخش را وارد کنید")
        self.pw2.setVisible(self.first_time)
        self.forgot.setVisible(not self.first_time)
        self.btn.setText("ثبت رمز و ورود" if self.first_time else "ورود")
        self.pw1.clear()
        self.pw2.clear()
        self.err.setText("")
        self.stack.setCurrentIndex(1)
        self.pw1.setFocus()

    def submit(self):
        if not self.btn.isEnabled():
            return
        password = self.pw1.text()
        if self.first_time:
            if len(password) < 4:
                self.err.setText("رمز باید حداقل ۴ کاراکتر باشد")
                return
            if password != self.pw2.text():
                self.err.setText("تکرار رمز با رمز اول یکی نیست")
                return
            self.offer_legacy()
            db.init_db()
            db.set_login(password)
            RecoveryCodeDialog(db.make_recovery_code(), self).exec()
        elif not db.check_login(password):
            self.fails += 1
            self.pw1.clear()
            if self.fails >= MAX_TRIES:
                self.lock_form()
            else:
                self.err.setText("رمز اشتباه است")
            return
        self.fails = 0
        self.entered.emit(self.section)

    def offer_legacy(self):
        if not db.legacy_exists() or db.DB_PATH.exists():
            return
        box = QMessageBox(self)
        box.setWindowTitle("اطلاعات قبلی پیدا شد")
        box.setText(f"از نسخه‌ی قبلی برنامه، اطلاعات اعضا روی این کامپیوتر هست. "
                    f"متعلق به بخش {db.SECTIONS[self.section]} است؟\n"
                    "اگر «بله» را بزنید، به همین بخش منتقل می‌شود و بخش دیگر آن را نمی‌بیند.")
        yes = box.addButton("بله، منتقل شود", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("نه، این بخش خالی باشد", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            db.adopt_legacy()

    def lock_form(self):
        self.pw1.setEnabled(False)
        self.btn.setEnabled(False)
        self.err.setText(f"تعداد تلاش‌ها زیاد بود. {LOCK_SECONDS} ثانیه صبر کنید.")
        self.unlock_timer.start()

    def unlock_form(self):
        self.fails = 0
        self.pw1.setEnabled(True)
        self.btn.setEnabled(True)
        self.err.setText("")
        self.pw1.setFocus()