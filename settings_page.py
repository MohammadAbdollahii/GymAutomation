from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
    QTabWidget,
    QVBoxLayout, QWidget,
)

import qtawesome as qta

import backup
import branding
import db
from utils import fa, jdt
from widgets import RecoveryCodeDialog, polish_spin, set_status

DEFAULT_CLUB_NAME = "PADRA GYM"


def section(title):
    card = QFrame(objectName="card")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)
    lay.addWidget(QLabel(title, objectName="sectionTitle"))
    return card, lay


def say(label, text, error=False):
    set_status(label, error)
    label.setText(text)


def muted(text=""):
    label = QLabel(text, objectName="muted")
    label.setWordWrap(True)
    return label


class LogoDropFrame(QFrame):
    """Dashed drop target for the club logo; click or drop an image file on it."""

    clicked = Signal()
    logo_dropped = Signal(str)
    _SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")

    def __init__(self, parent=None):
        super().__init__(parent, objectName="logoDrop")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)

    def _image_path(self, urls):
        for url in urls:
            if url.isLocalFile() and url.toLocalFile().lower().endswith(self._SUFFIXES):
                return url.toLocalFile()
        return None

    def _set_dragging(self, on):
        self.setProperty("dragging", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and self._image_path(event.mimeData().urls()):
            event.acceptProposedAction()
            self._set_dragging(True)

    def dragLeaveEvent(self, event):
        self._set_dragging(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self._set_dragging(False)
        path = self._image_path(event.mimeData().urls()) if event.mimeData().hasUrls() else None
        if path:
            self.logo_dropped.emit(path)
            event.acceptProposedAction()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class PinDialog(QDialog):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(10)
        lay.addWidget(QLabel(title, styleSheet="font-weight:bold;"))
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin.setPlaceholderText("رمز حساب و کتاب")
        self.pin.setAccessibleName("رمز حساب و کتاب")
        self.pin.returnPressed.connect(self.accept)
        lay.addWidget(self.pin)
        row = QHBoxLayout()
        ok = QPushButton("تأیید")
        ok.setProperty("primary", True)
        ok.clicked.connect(self.accept)
        cancel = QPushButton("انصراف")
        cancel.setProperty("action", True)
        cancel.clicked.connect(self.reject)
        row.addWidget(ok)
        row.addWidget(cancel)
        lay.addLayout(row)
        self.pin.setFocus()

    def value(self):
        return self.pin.text()


class ResetDialog(QDialog):
    """Asks for the section name and the management (accounting) password before anything is deleted."""

    MAX_TRIES = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("پاک‌سازی اطلاعات")
        self.setMinimumWidth(440)
        self.fails = 0
        self.too_many = False
        self.section_name = db.SECTIONS.get(db.SECTION, db.SECTION)
        counts = db.data_counts()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(10)
        lay.addWidget(QLabel(f"پاک‌سازی اطلاعات بخش {self.section_name}",
                             styleSheet="font-size:16px; font-weight:bold; color:#f87171;"))
        lay.addWidget(muted(
            f"این‌ها برای همیشه پاک می‌شوند: {fa(counts['members'])} عضو، {fa(counts['guests'])} مهمان، "
            f"{fa(counts['visits'])} تردد، {fa(counts['payments'])} پرداخت و همه‌ی عکس‌ها. "
            "قبل از پاک شدن یک نسخه‌ی پشتیبان ذخیره می‌شود و بازگشت فقط با همان فایل ممکن است."))
        lay.addWidget(muted(f"برای تأیید، نام بخش را بنویسید: {self.section_name}"))
        self.confirm_name = QLineEdit()
        self.confirm_name.setPlaceholderText("نام بخش")
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin.setPlaceholderText("رمز حساب و کتاب")
        for field in (self.confirm_name, self.pin):
            field.setStyleSheet("padding:8px 10px;")
            field.textChanged.connect(self.check)
            field.returnPressed.connect(self.submit)
            lay.addWidget(field)
        self.err = QLabel(styleSheet="color:#f87171;")
        lay.addWidget(self.err)
        row = QHBoxLayout()
        self.ok = QPushButton("پاک‌سازی")
        self.ok.setProperty("danger", True)
        self.ok.setEnabled(False)
        self.ok.clicked.connect(self.submit)
        cancel = QPushButton("انصراف")
        cancel.setProperty("action", True)
        cancel.clicked.connect(self.reject)
        row.addWidget(self.ok)
        row.addWidget(cancel)
        lay.addLayout(row)
        self.confirm_name.setFocus()

    def check(self):
        self.ok.setEnabled(self.confirm_name.text().strip() == self.section_name and bool(self.pin.text()))

    def submit(self):
        if not self.ok.isEnabled():
            return
        if db.check_pin(self.pin.text()):
            self.accept()
            return
        self.fails += 1
        self.pin.clear()
        if self.fails >= self.MAX_TRIES:
            self.too_many = True
            self.reject()
        else:
            self.err.setText("رمز اشتباه است")


class SettingsPage(QWidget):
    club_name_changed = Signal(str)
    logo_changed = Signal()

    def __init__(self):
        super().__init__()
        self._pw_fails = 0
        self._rk_fails = 0
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)
        root.addWidget(QLabel("تنظیمات", objectName="pageTitle"))

        tabs = QTabWidget(objectName="settingsTabs")
        tabs.tabBar().setObjectName("settingsTabs")
        tabs.addTab(self._tab_page([self.build_club()], [self.build_logo()],
                                   right_align=True, equal_height=True, max_width=1050),
                    qta.icon("mdi6.dumbbell", color="#C9C9D1"), "باشگاه")
        tabs.addTab(self._tab_page([self.build_reception()], [self.build_guest()]),
                    qta.icon("mdi6.door-open", color="#C9C9D1"), "پذیرش و مهمان")
        tabs.addTab(self._tab_page([self.build_section_passwords()],
                                   [self.build_password(), self.build_recovery()]),
                    qta.icon("mdi6.lock-outline", color="#C9C9D1"), "امنیت")
        tabs.addTab(self._tab_page([self.build_backup()],
                                   [self.build_data(), self.build_reset()]),
                    qta.icon("mdi6.database-outline", color="#C9C9D1"), "پشتیبان و داده‌ها")
        root.addWidget(tabs, 1)
        self.refresh()

    @staticmethod
    def _tab_page(*columns, right_align=False, equal_height=False, max_width=1180):
        """One tab page: separator line + a scrollable row of card columns.

        Columns are centered by default; `right_align` hugs the row to the
        right edge instead. `equal_height` stretches every card to the row
        height so side-by-side cards line up.
        """
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        # let the tab pane's subtle gradient show through around the cards
        scroll.viewport().setAutoFillBackground(False)
        inner = QWidget()
        vlay = QVBoxLayout(inner)
        vlay.setContentsMargins(0, 0, 0, 0)
        vlay.setSpacing(0)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet("background:#25252D; border:none;")
        vlay.addWidget(line)
        outer = QHBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        row = QWidget()
        row.setMaximumWidth(max_width)
        row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(16, 16, 16, 16)
        row_lay.setSpacing(20)
        for cards in columns:
            col_lay = QVBoxLayout()
            col_lay.setSpacing(14)
            for card in cards:
                SettingsPage._center_buttons(card.layout())
                if equal_height:
                    card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
                col_lay.addWidget(card)
            col_lay.addStretch()
            row_lay.addLayout(col_lay, 1)
        if right_align:
            outer.addWidget(row, 8, Qt.AlignTop)
            outer.addStretch(1)
        else:
            outer.addStretch(1)
            outer.addWidget(row, 8, Qt.AlignTop)
            outer.addStretch(1)
        vlay.addLayout(outer)
        scroll.setWidget(inner)
        return scroll

    @staticmethod
    def _center_buttons(layout):
        """Center every button of a settings card horizontally.

        Card buttons live in vertical layouts, so a center alignment makes
        each one sit in the middle of its card instead of hugging the edge.
        """
        if layout is None:
            return
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if widget is not None:
                if isinstance(widget, QPushButton) and isinstance(layout, QVBoxLayout):
                    item.setAlignment(Qt.AlignCenter)
            elif item.layout() is not None:
                SettingsPage._center_buttons(item.layout())

    # ---- cards ----
    def build_backup(self):
        card, lay = section("پشتیبان‌گیری")
        lay.addWidget(muted("تمام اطلاعات باشگاه (اعضا، پرداخت‌ها، عکس‌ها) توی یک فایل ذخیره می‌شه. "
                            "نسخه‌ها به‌طور پیش‌فرض داخل پوشه‌ی backup (کنار اطلاعات برنامه) ذخیره می‌شن. "
                            "چون این پوشه روی همان دیسک است، یک کپی هم روی فلش، هارد جدا یا پوشه‌ی همگام با "
                            "فضای ابری نگه دارید، یا پوشه‌ی پشتیبان را همان‌جا بگذارید."))
        self.folder_label = muted()
        lay.addWidget(self.folder_label)
        pick = QPushButton("انتخاب پوشه‌ی پشتیبان")
        pick.setProperty("action", True)
        pick.clicked.connect(self.choose_folder)
        lay.addWidget(pick)
        default_btn = QPushButton("بازگشت به پوشه‌ی پیش‌فرض (backup)")
        default_btn.setProperty("action", True)
        default_btn.clicked.connect(self.use_default_folder)
        open_btn = QPushButton("باز کردن پوشه‌ی پشتیبان")
        open_btn.setProperty("action", True)
        open_btn.clicked.connect(self.open_folder)
        lay.addWidget(default_btn)
        lay.addWidget(open_btn)
        self.auto = QCheckBox("پشتیبان‌گیری خودکار هنگام بستن برنامه")
        self.auto.toggled.connect(lambda on: db.set_setting("auto_backup", "1" if on else "0"))
        lay.addWidget(self.auto)
        self.last_label = muted()
        lay.addWidget(self.last_label)
        now_btn = QPushButton("پشتیبان‌گیری الان")
        now_btn.setProperty("primary", True)
        now_btn.clicked.connect(self.backup_now)
        restore_btn = QPushButton("بازیابی از پشتیبان")
        restore_btn.setProperty("danger", True)
        restore_btn.clicked.connect(self.restore)
        lay.addWidget(now_btn)
        lay.addWidget(restore_btn)
        self.backup_msg = muted()
        lay.addWidget(self.backup_msg)
        return card

    def build_data(self):
        card, lay = section("محل ذخیره‌ی اطلاعات")
        for title, path in (("پایگاه داده", db.DB_PATH), ("عکس‌ها", db.PHOTO_DIR)):
            lay.addWidget(muted(title))
            label = QLabel(str(path))
            label.setWordWrap(True)
            label.setLayoutDirection(Qt.LeftToRight)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(label)
        return card

    def build_club(self):
        card, lay = section("اطلاعات باشگاه")
        lay.addWidget(QLabel("نام باشگاه", objectName="fieldLabel"))
        self.club_name = QLineEdit(objectName="clubNameEdit")
        self.club_name.setPlaceholderText("مثلاً باشگاه پادرا")
        self.club_name.setStyleSheet("padding:8px 10px;")
        self.club_name.setClearButtonEnabled(True)
        self.club_name.setToolTip("نامی که در بالای نوار کناری و صفحه‌ی شروع نمایش داده می‌شود")
        self.club_name.textChanged.connect(self._club_name_edited)
        lay.addWidget(self.club_name)
        hint = QLabel("این نام در سایدبار برنامه و بالای فیش‌های چاپی نمایش داده می‌شود.",
                     objectName="hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        lay.addSpacing(6)
        lay.addWidget(QLabel("پیش‌نمایش در منوی برنامه", objectName="hint"))
        preview = QFrame(objectName="sidebarPreview")
        pv = QVBoxLayout(preview)
        pv.setContentsMargins(12, 12, 12, 12)
        pv.setSpacing(6)
        self.preview_logo = QLabel(alignment=Qt.AlignCenter)
        self.preview_name = QLabel(alignment=Qt.AlignCenter, objectName="previewName")
        pv.addWidget(self.preview_logo)
        pv.addWidget(self.preview_name)
        lay.addWidget(preview)
        lay.addStretch()
        self.club_save_btn = QPushButton("ذخیره")
        self.club_save_btn.setProperty("primary", True)
        self.club_save_btn.clicked.connect(self.save_club)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(self.club_save_btn)
        lay.addLayout(btn_row)
        self.club_msg = muted()
        lay.addWidget(self.club_msg)
        return card

    def build_reset(self):
        card, lay = section("پاک‌سازی اطلاعات")
        lay.addWidget(muted("همه‌ی اعضا، مهمان‌ها، تردد، پرداخت‌ها و عکس‌های همین بخش پاک می‌شود. "
                            "پلن‌ها، تنظیمات، لوگو و رمزها می‌مانند و بخش دیگر هیچ تغییری نمی‌کند. "
                            "فقط با رمز حساب و کتاب (مدیریت) انجام می‌شود."))
        self.reset_counts = muted()
        lay.addWidget(self.reset_counts)
        self.reset_btn = QPushButton("پاک‌سازی اطلاعات این بخش")
        self.reset_btn.setProperty("danger", True)
        self.reset_btn.clicked.connect(self.reset_data)
        self.reset_msg = muted()
        lay.addWidget(self.reset_btn)
        lay.addWidget(self.reset_msg)
        return card

    def build_recovery(self):
        card, lay = section("کلید بازیابی رمز")
        lay.addWidget(muted("اگر رمز ورود این بخش فراموش شد، با کلید بازیابی می‌توانید بدون از دست رفتن "
                            "اطلاعات رمز جدید بسازید. ساخت کلید جدید با رمز حساب و کتاب (مدیریت) انجام می‌شود "
                            "و کلید قبلی را باطل می‌کند."))
        self.recovery_state = muted()
        lay.addWidget(self.recovery_state)
        self.recovery_btn = QPushButton("ساخت کلید بازیابی جدید")
        self.recovery_btn.setProperty("action", True)
        self.recovery_btn.clicked.connect(self.make_recovery_key)
        self.recovery_msg = muted()
        lay.addWidget(self.recovery_btn)
        lay.addWidget(self.recovery_msg)
        return card

    def build_logo(self):
        card, lay = section("لوگوی باشگاه")
        self.logo_drop = LogoDropFrame()
        self.logo_drop.setMinimumHeight(190)
        self.logo_drop.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        dl = QVBoxLayout(self.logo_drop)
        dl.setContentsMargins(16, 16, 16, 16)
        dl.setSpacing(10)
        self.logo_preview = QLabel(alignment=Qt.AlignCenter)
        self.logo_preview.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        dl.addWidget(self.logo_preview, 1, Qt.AlignCenter)
        caption = QLabel("فایل لوگو را اینجا رها کنید یا برای انتخاب کلیک کنید",
                         objectName="hint", alignment=Qt.AlignCenter)
        caption.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        dl.addWidget(caption)
        self.logo_drop.clicked.connect(self.pick_logo)
        self.logo_drop.logo_dropped.connect(self._logo_dropped)
        lay.addWidget(self.logo_drop, 1)
        help_row = QHBoxLayout()
        help_row.setSpacing(8)
        icon = QLabel()
        icon.setPixmap(qta.icon("mdi6.information-outline", color="#8E8E98").pixmap(18, 18))
        icon.setAlignment(Qt.AlignTop)
        help_row.addWidget(icon)
        help_row.addWidget(muted("بهترین فایل: PNG با پس‌زمینه‌ی شفاف و رنگ روشن (زرد یا سفید)، "
                                 "حداقل ۵۱۲ پیکسل. لوگوی تیره روی زمینه‌ی مشکی برنامه دیده نمی‌شود."), 1)
        lay.addLayout(help_row)
        pick = QPushButton("انتخاب لوگو")
        pick.setProperty("primary", True)
        pick.clicked.connect(self.pick_logo)
        reset = QPushButton("بازگشت به لوگوی پیش‌فرض")
        reset.setProperty("ghost", True)
        reset.clicked.connect(self.reset_logo)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addWidget(pick, 1)
        btn_row.addWidget(reset, 1)
        lay.addLayout(btn_row)
        self.logo_msg = muted()
        lay.addWidget(self.logo_msg)
        return card

    def build_reception(self):
        card, lay = section("پذیرش")
        lay.addWidget(muted("مدت نمایش اطلاعات عضو بعد از اسکن کارت"))
        self.seconds = polish_spin(QSpinBox())
        self.seconds.setRange(3, 60)
        self.seconds.setSuffix(" ثانیه")
        save = QPushButton("ذخیره")
        save.setProperty("primary", True)
        save.clicked.connect(self.save_seconds)
        self.reception_msg = muted()
        self.debt_limit = polish_spin(QSpinBox())
        self.debt_limit.setRange(0, 1_000_000_000)
        self.debt_limit.setSingleStep(100_000)
        self.debt_limit.setSuffix(" تومان")
        for w in (self.seconds,
                  muted("سقف بدهی مجاز برای ورود: عضوی که بدهی‌اش تا این مبلغ باشد می‌تواند وارد شود، "
                        "بیشتر از آن ورودش رد می‌شود"),
                  self.debt_limit, save, self.reception_msg):
            lay.addWidget(w)
        return card

    def build_guest(self):
        card, lay = section("ورود مهمان")
        lay.addWidget(muted("مبلغ پیش‌فرض ورود مهمان (برای جلسه‌ی آزمایشی رایگان، صفر بگذارید)"))
        self.guest_price = polish_spin(QSpinBox())
        self.guest_price.setRange(0, 1_000_000_000)
        self.guest_price.setSingleStep(10_000)
        self.guest_price.setSuffix(" تومان")
        lay.addWidget(self.guest_price)
        lay.addWidget(muted("مهمان کارت ندارد؛ بعد از این مدت دیگر «حاضر در سالن» حساب نمی‌شود"))
        self.guest_hours = polish_spin(QSpinBox())
        self.guest_hours.setRange(1, 12)
        self.guest_hours.setSuffix(" ساعت")
        lay.addWidget(self.guest_hours)
        save = QPushButton("ذخیره")
        save.setProperty("primary", True)
        save.clicked.connect(self.save_guest)
        self.guest_msg = muted()
        lay.addWidget(save)
        lay.addWidget(self.guest_msg)
        return card

    def build_section_passwords(self):
        card, lay = section("رمز ورود بخش‌ها")
        lay.addWidget(muted("رمز ورود هر بخش را از اینجا عوض کنید. برای تغییر، رمز فعلی همان بخش لازم است "
                            "و هیچ اطلاعاتی از بخش دیگر خوانده نمی‌شود."))
        self.sp = {}
        for key in ("men", "women"):
            title = f"بخش {db.SECTIONS[key]}" + (" (بخش فعلی)" if key == db.SECTION else "")
            lay.addWidget(QLabel(title, objectName="sectionTitle"))
            fields = []
            for text in ("رمز فعلی", "رمز جدید", "تکرار رمز جدید"):
                field = QLineEdit()
                field.setEchoMode(QLineEdit.EchoMode.Password)
                field.setPlaceholderText(text)
                field.setAccessibleName(text)
                field.setStyleSheet("padding:8px 10px;")
                lay.addWidget(field)
                fields.append(field)
            btn = QPushButton(f"تغییر رمز بخش {db.SECTIONS[key]}")
            btn.setProperty("action", True)
            btn.clicked.connect(lambda _=False, k=key: self.change_section_password(k))
            msg = muted()
            lay.addWidget(btn)
            lay.addWidget(msg)
            self.sp[key] = (fields, btn, msg)
        return card

    def change_section_password(self, key):
        fields, _btn, msg = self.sp[key]
        old, new, again = (f.text() for f in fields)
        if len(new) < 4:
            say(msg, "رمز جدید باید حداقل ۴ کاراکتر باشد", error=True)
            return
        if new != again:
            say(msg, "تکرار رمز با رمز جدید یکی نیست", error=True)
            return
        try:
            db.change_login(key, old, new)
        except ValueError as e:
            self._pw_fails += 1
            say(msg, str(e), error=True)
            if self._pw_fails >= 5:
                self.lock_section_passwords()
            return
        self._pw_fails = 0
        for f in fields:
            f.clear()
        say(msg, f"رمز بخش {db.SECTIONS[key]} عوض شد")

    def lock_section_passwords(self):
        for _fields, btn, msg in self.sp.values():
            btn.setEnabled(False)
            say(msg, "تعداد تلاش‌ها زیاد بود. ۳۰ ثانیه صبر کنید.", error=True)
        QTimer.singleShot(30_000, self.unlock_section_passwords)

    def unlock_section_passwords(self):
        self._pw_fails = 0
        for _fields, btn, msg in self.sp.values():
            btn.setEnabled(True)
            msg.setText("")

    def build_password(self):
        card, lay = section("رمز حساب و کتاب")
        self.pin_old = QLineEdit()
        self.pin_new = QLineEdit()
        self.pin_again = QLineEdit()
        for field, text in ((self.pin_old, "رمز فعلی"), (self.pin_new, "رمز جدید"),
                            (self.pin_again, "تکرار رمز جدید")):
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(text)
            field.setAccessibleName(text)
            field.setStyleSheet("padding:8px 10px;")
            lay.addWidget(field)
        self.pin_btn = QPushButton()
        self.pin_btn.setProperty("primary", True)
        self.pin_btn.clicked.connect(self.save_pin)
        self.pin_msg = muted()
        lay.addWidget(self.pin_btn)
        lay.addWidget(self.pin_msg)
        return card

    # ---- state ----
    def on_show(self):
        self.refresh()

    def refresh(self):
        custom = db.get_setting("backup_folder")
        shown = custom or str(backup.default_folder())
        kind = "پوشه‌ی انتخابی" if custom else "پوشه‌ی پیش‌فرض"
        self.folder_label.setText(f"{kind}: \u2066{shown}\u2069")
        self.auto.blockSignals(True)
        self.auto.setChecked(db.get_setting("auto_backup", "1") == "1")
        self.auto.blockSignals(False)
        last = db.get_setting("last_backup")
        self.last_label.setText(f"آخرین پشتیبان: {jdt(last)}" if last else "هنوز پشتیبانی گرفته نشده است")
        self.club_name.setText(db.get_setting("club_name", DEFAULT_CLUB_NAME))
        pix = branding.logo_pixmap()
        self.logo_preview.setPixmap(pix.scaledToHeight(100, Qt.SmoothTransformation))
        self.preview_logo.setPixmap(pix.scaledToHeight(52, Qt.SmoothTransformation))
        self.preview_name.setText(self.club_name.text().strip() or DEFAULT_CLUB_NAME)
        self._update_club_save_state()
        self.seconds.setValue(int(db.get_setting("reset_seconds", "5")))
        self.debt_limit.setValue(db.debt_limit())
        self.guest_price.setValue(int(db.get_setting("guest_price", "0")))
        self.guest_hours.setValue(int(db.get_setting("guest_hours", "2")))
        counts = db.data_counts()
        text = (f"الان: {fa(counts['members'])} عضو، {fa(counts['guests'])} مهمان، "
                f"{fa(counts['visits'])} تردد، {fa(counts['payments'])} پرداخت")
        last_reset = db.get_setting("last_reset")
        if last_reset:
            text += f"\nآخرین پاک‌سازی: {jdt(last_reset)}"
        self.reset_counts.setText(text)
        self.recovery_state.setText("وضعیت: کلید بازیابی ساخته شده است" if db.has_recovery()
                                    else "وضعیت: هنوز کلید بازیابی ساخته نشده است")
        has_pin = db.has_pin()
        self.pin_old.setVisible(has_pin)
        self.pin_btn.setText("تغییر رمز" if has_pin else "ساخت رمز")

    # ---- actions ----
    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "انتخاب پوشه‌ی پشتیبان", str(backup.target_folder()))
        if folder:
            db.set_setting("backup_folder", folder)
            self.refresh()
        return folder

    def use_default_folder(self):
        db.set_setting("backup_folder", "")
        self.refresh()
        say(self.backup_msg, "پوشه‌ی پیش‌فرض (backup) فعال شد")

    def open_folder(self):
        folder = backup.target_folder()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def backup_now(self):
        try:
            path = backup.make_backup(backup.target_folder())
        except OSError as e:
            say(self.backup_msg, f"پشتیبان‌گیری انجام نشد: {e}", error=True)
            return
        self.refresh()
        say(self.backup_msg, f"ذخیره شد: {path.name}")

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "انتخاب فایل پشتیبان", str(backup.target_folder()),
                                              "Backup (*.zip)")
        if not path:
            return
        box = QMessageBox(self)
        box.setWindowTitle("بازیابی از پشتیبان")
        box.setText("اطلاعات فعلی با این پشتیبان جایگزین می‌شود. قبل از آن یک نسخه از اطلاعات فعلی "
                    "در پوشه‌ی backup (زیرپوشه‌ی before-restore) ذخیره می‌شود.\nادامه می‌دهید؟")
        yes = box.addButton("بازیابی", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("انصراف", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        try:
            backup.restore(path)
        except (ValueError, OSError) as e:
            say(self.backup_msg, str(e), error=True)
            return
        QMessageBox.information(self, "بازیابی انجام شد", "اطلاعات بازیابی شد. برنامه بسته می‌شود؛ دوباره آن را باز کنید.")
        QApplication.quit()

    def pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب لوگو", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if path:
            self._apply_logo_file(path)

    def _logo_dropped(self, path):
        self._apply_logo_file(path)

    def _apply_logo_file(self, path):
        try:
            branding.set_custom_logo(path)
        except (ValueError, OSError) as e:
            say(self.logo_msg, str(e), error=True)
            return
        self.refresh()
        self.logo_changed.emit()
        say(self.logo_msg, "لوگو ذخیره شد")

    def reset_logo(self):
        branding.clear_custom_logo()
        self.refresh()
        self.logo_changed.emit()
        say(self.logo_msg, "لوگوی پیش‌فرض برگشت")

    def make_recovery_key(self):
        if not db.has_pin():
            say(self.recovery_msg, "اول از کارت «رمز حساب و کتاب» همین صفحه یک رمز بسازید.", error=True)
            return
        dialog = PinDialog("رمز حساب و کتاب را وارد کنید", self)
        if not dialog.exec():
            return
        if not db.check_pin(dialog.value()):
            self._rk_fails += 1
            say(self.recovery_msg, "رمز اشتباه است", error=True)
            if self._rk_fails >= 5:
                self.recovery_btn.setEnabled(False)
                say(self.recovery_msg, "تعداد تلاش‌ها زیاد بود. ۳۰ ثانیه صبر کنید.", error=True)
                QTimer.singleShot(30_000, self._unlock_recovery_button)
            return
        self._rk_fails = 0
        RecoveryCodeDialog(db.make_recovery_code(), self).exec()
        self.refresh()
        say(self.recovery_msg, "کلید جدید ساخته شد و کلید قبلی باطل شد")

    def _unlock_recovery_button(self):
        self._rk_fails = 0
        self.recovery_btn.setEnabled(True)
        self.recovery_msg.setText("")

    def reset_data(self):
        if not db.has_pin():
            say(self.reset_msg, "اول از کارت «رمز حساب و کتاب» همین صفحه یک رمز بسازید.", error=True)
            return
        dialog = ResetDialog(self)
        if not dialog.exec():
            if dialog.too_many:
                self.reset_btn.setEnabled(False)
                say(self.reset_msg, "تعداد تلاش‌ها زیاد بود. ۳۰ ثانیه صبر کنید.", error=True)
                QTimer.singleShot(30_000, lambda: (self.reset_btn.setEnabled(True), self.reset_msg.setText("")))
            return
        try:
            saved = backup.make_backup(backup.safety_folder("before-reset"))
            db.reset_data()
        except OSError as e:
            say(self.reset_msg, f"انجام نشد: {e}", error=True)
            return
        QMessageBox.information(
            self, "پاک‌سازی انجام شد",
            f"اطلاعات این بخش پاک شد. نسخه‌ی پشتیبان قبل از پاک‌سازی: {saved}\n"
            "برنامه بسته می‌شود؛ دوباره آن را باز کنید.")
        QApplication.quit()

    def _club_name_edited(self, text):
        self.preview_name.setText(text.strip() or DEFAULT_CLUB_NAME)
        self._update_club_save_state()

    def _update_club_save_state(self):
        saved = db.get_setting("club_name", DEFAULT_CLUB_NAME)
        current = self.club_name.text().strip()
        self.club_save_btn.setEnabled(bool(current) and current != saved)

    def save_club(self):
        name = self.club_name.text().strip()
        if not name:
            say(self.club_msg, "نام باشگاه را وارد کنید", error=True)
            return
        db.set_setting("club_name", name)
        self.club_name_changed.emit(name)
        say(self.club_msg, "ذخیره شد")
        self._update_club_save_state()

    def save_seconds(self):
        db.set_setting("reset_seconds", str(self.seconds.value()))
        db.set_setting("debt_limit", str(self.debt_limit.value()))
        say(self.reception_msg, "ذخیره شد")

    def save_guest(self):
        db.set_setting("guest_price", str(self.guest_price.value()))
        db.set_setting("guest_hours", str(self.guest_hours.value()))
        say(self.guest_msg, "ذخیره شد")

    def save_pin(self):
        if db.has_pin() and not db.check_pin(self.pin_old.text()):
            say(self.pin_msg, "رمز فعلی اشتباه است", error=True)
        elif len(self.pin_new.text()) < 4:
            say(self.pin_msg, "رمز باید حداقل ۴ کاراکتر باشد", error=True)
        elif self.pin_new.text() != self.pin_again.text():
            say(self.pin_msg, "تکرار رمز با رمز جدید یکی نیست", error=True)
        else:
            db.set_pin(self.pin_new.text())
            for field in (self.pin_old, self.pin_new, self.pin_again):
                field.clear()
            self.refresh()
            say(self.pin_msg, "رمز ذخیره شد")