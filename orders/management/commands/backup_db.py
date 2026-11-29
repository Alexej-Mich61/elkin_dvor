"""Резервное копирование базы SQLite (этап 8).

Копия снимается Online Backup API SQLite (`sqlite3.Connection.backup`) —
штатным механизмом «горячего» копирования: согласованный снимок получается,
пока Django работает и пишет в базу, останавливать сервис не нужно. При
кратковременной блокировке источника API ждёт (параметр sleep), а не падает.
Рассматривавшийся `VACUUM INTO` тоже даёт согласованную копию, но backup API
спроектирован именно для параллельной работы с пишущими соединениями.

Снимок проверяется `PRAGMA integrity_check` (копия обязана открываться и
быть целой), затем сжимается gzip из стандартной библиотеки — внешние
архиваторы (zstd и т.п.) не нужны ни на Windows, ни на Linux. Хранятся
последние `--keep` архивов, остальные удаляются.

Копии складываются в `backups/` рядом с проектом (тот же сервер; выгрузка
на S3 — отдельной настройкой позже). Регулярный запуск — планировщиком ОС:
cron на сервере (пример в readme.md), Планировщик заданий на Windows.
"""
import gzip
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

DEFAULT_KEEP = 30


def backup_sqlite(db_path, output_dir, keep=DEFAULT_KEEP):
    """Снимает согласованную копию SQLite-базы и возвращает путь к архиву.

    Работает при запущенном сервере: снимок делается Online Backup API,
    останавливать Django не требуется.
    """
    db_path = Path(db_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archive_path = output_dir / f"{db_path.stem}-{timestamp}.sqlite3.gz"

    # Сначала снимаем сырой снимок во временный файл в том же каталоге,
    # проверяем его целостность и только потом сжимаем. При любой ошибке
    # временный файл и недописанный архив удаляются.
    fd, tmp_name = tempfile.mkstemp(
        prefix=".backup-", suffix=".sqlite3", dir=output_dir
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        source = sqlite3.connect(db_path)
        try:
            target = sqlite3.connect(tmp_path)
            try:
                # pages=-1 — скопировать всё за один проход; при занятости
                # источника API ждёт sleep секунд и повторяет попытку.
                source.backup(target, pages=-1, sleep=0.250)
            finally:
                target.close()
        finally:
            source.close()

        _verify_integrity(tmp_path)

        with open(tmp_path, "rb") as raw, gzip.open(
            archive_path, "wb", compresslevel=9
        ) as packed:
            shutil.copyfileobj(raw, packed)
    except Exception:
        archive_path.unlink(missing_ok=True)
        raise
    finally:
        tmp_path.unlink(missing_ok=True)

    # В базе персональные данные заказов — права «владелец и группа».
    # На Windows chmod на такие права не влияет, поэтому только для POSIX.
    if os.name == "posix":
        os.chmod(archive_path, 0o640)

    _rotate(output_dir, db_path.stem, keep)
    return archive_path


def _verify_integrity(db_file):
    """PRAGMA integrity_check по снятой копии: архив обязан восстанавливаться."""
    conn = sqlite3.connect(db_file)
    try:
        (result,) = conn.execute("PRAGMA integrity_check").fetchone()
    finally:
        conn.close()
    if result != "ok":
        raise RuntimeError(f"integrity_check копии не прошёл: {result}")


def _rotate(output_dir, stem, keep):
    """Оставляет keep самых свежих архивов, старшие удаляет."""
    archives = sorted(Path(output_dir).glob(f"{stem}-*.sqlite3.gz"))
    for old in archives[:-keep]:
        old.unlink()


class Command(BaseCommand):
    help = (
        "Снимает резервную копию SQLite без остановки сайта (Online Backup API), "
        "проверяет её integrity_check, сжимает gzip и ротирует старые архивы."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default=str(settings.BASE_DIR / "backups"),
            help="Каталог для архивов (по умолчанию backups/ рядом с проектом).",
        )
        parser.add_argument(
            "--keep",
            type=int,
            default=DEFAULT_KEEP,
            help=f"Сколько последних архивов хранить (по умолчанию {DEFAULT_KEEP}).",
        )

    def handle(self, *args, **options):
        if settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError(
                "backup_db работает только с SQLite; для другой СУБД используйте "
                "её штатные средства копирования (pg_dump и т.п.)."
            )
        keep = options["keep"]
        if keep < 1:
            raise CommandError("--keep должен быть не меньше 1.")

        archive = backup_sqlite(
            settings.DATABASES["default"]["NAME"], options["output_dir"], keep
        )
        size_kb = archive.stat().st_size / 1024
        self.stdout.write(
            self.style.SUCCESS(
                f"Резервная копия создана и проверена: {archive} ({size_kb:.0f} КБ)"
            )
        )
