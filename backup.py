import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

import db

KEEP = 30


def _prefix():
    return f"gym-backup-{db.SECTION}-"


def default_folder():
    """backup/<section> next to the app's data. One subfolder per section keeps the two apart."""
    return db.BASE / "backup" / db.SECTION


def target_folder():
    custom = db.get_setting("backup_folder")
    return Path(custom) if custom else default_folder()


def safety_folder(kind):
    """Copies made automatically before a restore or a reset; kept inside backup/ and never pruned."""
    return default_folder() / kind


def make_backup(folder):
    """Zip a consistent copy of the database plus all member photos. Returns the zip path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{_prefix()}{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    partial = target.with_suffix(".part")
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "gym.db"
        src, dst = sqlite3.connect(db.DB_PATH), sqlite3.connect(copy)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copy, "gym.db")
            if db.PHOTO_DIR.exists():
                for f in db.PHOTO_DIR.iterdir():
                    if f.is_file():
                        z.write(f, f"photos/{f.name}")
            logo = db.get_setting("logo_file")
            if logo and (db.BASE / "logos" / logo).exists():
                z.write(db.BASE / "logos" / logo, f"logos/{logo}")
    partial.replace(target)
    for old in sorted(folder.glob(f"{_prefix()}*.zip"))[:-KEEP]:
        old.unlink(missing_ok=True)
    db.set_setting("last_backup", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    return target


def auto_backup():
    """On by default (the default folder is backup/); the settings checkbox can turn it off."""
    if db.get_setting("auto_backup", "1") != "1":
        return None
    try:
        return make_backup(target_folder())
    except OSError:
        return None


def restore(zip_path):
    """Replace the current data with a backup. A safety copy of the current data is made first."""
    try:
        archive = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile as e:
        raise ValueError("این فایل پشتیبان معتبر نیست") from e
    with archive as z, tempfile.TemporaryDirectory() as tmp:
        names = z.namelist()
        if "gym.db" not in names:
            raise ValueError("این فایل، پشتیبان این برنامه نیست")
        candidate = Path(tmp) / "gym.db"
        candidate.write_bytes(z.read("gym.db"))
        conn = sqlite3.connect(candidate)
        try:
            conn.execute("SELECT COUNT(*) FROM members").fetchone()
        except sqlite3.DatabaseError as e:
            raise ValueError("فایل پشتیبان خراب است") from e
        finally:
            conn.close()
        conn = sqlite3.connect(candidate)
        try:
            row = conn.execute("SELECT value FROM settings WHERE key='section'").fetchone()
        except sqlite3.DatabaseError:
            row = None
        finally:
            conn.close()
        if row and row[0] != db.SECTION:
            raise ValueError("این پشتیبان مربوط به بخش دیگری است")
        make_backup(safety_folder("before-restore"))
        shutil.copyfile(candidate, db.DB_PATH)
        db.PHOTO_DIR.mkdir(exist_ok=True)
        for name in names:
            if name.startswith("photos/") and not name.endswith("/"):
                (db.PHOTO_DIR / Path(name).name).write_bytes(z.read(name))
            elif name.startswith("logos/") and not name.endswith("/"):
                (db.BASE / "logos").mkdir(exist_ok=True)
                (db.BASE / "logos" / Path(name).name).write_bytes(z.read(name))
    db.init_db()