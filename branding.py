import shutil
import sqlite3
import uuid
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QIcon, QPixmap

import qtawesome as qta

import db

ASSETS = Path(__file__).resolve().parent / "assets"
DEFAULT_LOGO = ASSETS / "logo.png"
DEFAULT_ICON = ASSETS / "app.ico"
FALLBACK_ICON = ASSETS / "logo.ico"
FONT_DIR = ASSETS / "fonts"
BUNDLED_FONT_FILES = (
    "Vazirmatn-Regular.ttf",
    "Vazirmatn-Medium.ttf",
    "Vazirmatn-SemiBold.ttf",
    "Vazirmatn-Bold.ttf",
)

_cache = {}


def load_bundled_fonts():
    """Register the bundled Vazirmatn faces. Returns the font family names loaded."""
    families = []
    for name in BUNDLED_FONT_FILES:
        path = FONT_DIR / name
        if path.exists():
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id >= 0:
                families.extend(QFontDatabase.applicationFontFamilies(font_id))
    return families


def reload():
    _cache.clear()


def _fallback():
    return qta.icon("mdi6.dumbbell", color="#FFC400").pixmap(256, 256)


def assets_ok():
    return DEFAULT_LOGO.exists() and (DEFAULT_ICON.exists() or FALLBACK_ICON.exists())


def app_icon():
    for path in (DEFAULT_ICON, FALLBACK_ICON):
        if path.exists():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return QIcon(_fallback())


def _custom_path():
    try:
        name = db.get_setting("logo_file")
    except sqlite3.Error:
        return None
    if not name:
        return None
    path = db.BASE / "logos" / name
    return path if path.exists() else None


def logo_pixmap(custom=True):
    """The current section's logo (or the bundled default). custom=False is for the start screen,
    which is shown before any section is chosen."""
    key = ("custom" if custom else "default", db.SECTION)
    if key not in _cache:
        path = (_custom_path() if custom else None) or DEFAULT_LOGO
        pix = QPixmap(str(path))
        _cache[key] = pix if not pix.isNull() else _fallback()
    return _cache[key]


def set_custom_logo(source):
    folder = db.BASE / "logos"
    folder.mkdir(exist_ok=True)
    name = f"{db.SECTION}-{uuid.uuid4().hex}{Path(source).suffix.lower()}"
    target = folder / name
    shutil.copy(source, target)
    if QPixmap(str(target)).isNull():
        target.unlink(missing_ok=True)
        raise ValueError("این فایل تصویر معتبری نیست")
    db.set_setting("logo_file", name)
    reload()


def clear_custom_logo():
    db.set_setting("logo_file", "")
    reload()