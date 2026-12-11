"""One-time authenticated transfer of the Mac game state to Render."""
import base64
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


NAMES = ('game.sqlite3', 'rehearsal.sqlite3', 'station-game.sqlite3')


def import_archive(encoded, runtime):
    if not isinstance(encoded, str) or len(encoded) > 60000:
        raise ValueError('Неверный архив сохранений.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise ValueError('Неверный архив сохранений.') from exc
    with TemporaryDirectory(dir=runtime) as folder:
        root = Path(folder)
        try:
            with ZipFile(BytesIO(raw)) as archive:
                if set(archive.namelist()) != set(NAMES):
                    raise ValueError('В архиве нужны три сохранения игры.')
                for name in NAMES:
                    info = archive.getinfo(name)
                    if info.file_size > 500000:
                        raise ValueError('Сохранение слишком велико.')
                    data = archive.read(name)
                    if not data.startswith(b'SQLite format 3\x00'):
                        raise ValueError('Неверный формат сохранения.')
                    (root / name).write_bytes(data)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError('Не удалось прочитать архив сохранений.') from exc
        from scripts.import_progress_to_postgres import import_backup
        import_backup(root, os.environ['QUEST_DATABASE_URL'])
    return {'ok': True, 'imported': len(NAMES)}
