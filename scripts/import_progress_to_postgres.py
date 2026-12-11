"""Back up the three Mac states, then import them into an empty Render Postgres DB."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.store import Store
from scripts.import_progress_to_turso import NAMES, TABLES, backup, rows


def import_backup(destination, url):
    import psycopg

    original = os.environ.get('QUEST_DATABASE_URL')
    os.environ['QUEST_DATABASE_URL'] = url
    try:
        for name in NAMES:
            Store(destination / (name + '.sqlite3'))
    finally:
        if original is None:
            os.environ.pop('QUEST_DATABASE_URL', None)
        else:
            os.environ['QUEST_DATABASE_URL'] = original

    for name in NAMES:
        prefix = name.replace('-', '_') + '_'
        with sqlite3.connect(destination / (name + '.sqlite3')) as local:
            present = {row[0] for row in local.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table in TABLES:
                if table not in present:
                    continue
                dest = prefix + table
                source_rows = rows(local, table)
                for attempt in range(4):
                    try:
                        # A fresh connection for each table avoids stale external
                        # connections during a long import over the network.
                        with psycopg.connect(url, connect_timeout=20, sslmode='prefer') as target:
                            if table == 'rehearsal':
                                target.execute('CREATE TABLE IF NOT EXISTS ' + dest +
                                               ' (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)')
                            existing = rows(target, dest)
                            if existing != source_rows:
                                if table == 'game':
                                    if len(existing) != 1 or json.loads(existing[0][1]).get('revision') != 0:
                                        raise RuntimeError('Целевая база уже содержит прогресс: ' + name)
                                elif existing:
                                    if table != 'rehearsal' or len(existing) != 1:
                                        raise RuntimeError('Целевая база уже содержит данные: ' + name + '/' + table)
                                    value = json.loads(existing[0][1])
                                    if value.get('step') != 'arrival' or value.get('done') or value.get('chat'):
                                        raise RuntimeError('Целевая база уже содержит данные: ' + name + '/' + table)
                                target.execute('DELETE FROM ' + dest)
                                if source_rows:
                                    placeholders = '(' + ','.join('%s' for _ in source_rows[0]) + ')'
                                    values = ','.join(placeholders for _ in source_rows)
                                    params = [value for row in source_rows for value in row]
                                    target.execute('INSERT INTO ' + dest + ' VALUES ' + values, params)
                                if table == 'events':
                                    target.execute('SELECT setval(pg_get_serial_sequence(%s, %s), '
                                                   'COALESCE((SELECT MAX(id) FROM ' + dest + '), 0) + 1, false)',
                                                   (dest, 'id'))
                                if rows(target, dest) != source_rows:
                                    raise RuntimeError('Не совпала проверка импорта: ' + name + '/' + table)
                        break
                    except psycopg.OperationalError:
                        if attempt == 3:
                            raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, default=Path('.runtime'))
    parser.add_argument('--backup-root', type=Path, default=Path('.runtime/cloud-backups'))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    destination = args.backup_root / datetime.now().strftime('%Y%m%d-%H%M%S')
    backup(args.runtime, destination)
    print('Резервная копия трёх баз:', destination)
    if args.apply:
        url = os.environ.get('QUEST_DATABASE_URL')
        if not url:
            raise ValueError('Задайте QUEST_DATABASE_URL.')
        import_backup(destination, url)
        print('Прогресс перенесён и построчно проверен.')
    else:
        print('Удалённая база не изменена. Для импорта нужен --apply.')


if __name__ == '__main__':
    main()
