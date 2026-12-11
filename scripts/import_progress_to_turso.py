"""Back up the three local game databases and import them into an empty Turso DB.

Run only during a maintenance window, before the cloud game receives actions.
No configuration files, audio, or approval snapshots are changed.
"""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


NAMES = ('game', 'rehearsal', 'station-game')
TABLES = ('game', 'actions', 'deliveries', 'jobs', 'events', 'rehearsal')


def backup(runtime, destination):
    destination.mkdir(parents=True, exist_ok=False)
    for name in NAMES:
        source = runtime / (name + '.sqlite3')
        if not source.is_file():
            raise FileNotFoundError(source)
        with sqlite3.connect(source) as local:
            with sqlite3.connect(destination / source.name) as copy:
                local.backup(copy)


def rows(connection, table):
    return [tuple(row) for row in connection.execute('SELECT * FROM ' + table + ' ORDER BY 1').fetchall()]


def import_backup(destination, url, token):
    import libsql
    from app.store import Store

    # Create all namespaced schema before opening the import transaction.
    for name in NAMES:
        Store(destination / (name + '.sqlite3'))
    connection = libsql.connect(url, auth_token=token, timeout=15)
    try:
        for name in NAMES:
            prefix = name.replace('-', '_') + '_'
            for table in TABLES:
                if table == 'rehearsal':
                    if name == 'game':
                        continue
                    connection.execute('CREATE TABLE IF NOT EXISTS ' + prefix + table +
                                       ' (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)')
                existing = rows(connection, prefix + table)
                if table == 'game':
                    if len(existing) != 1 or json.loads(existing[0][1]).get('revision') != 0:
                        raise RuntimeError('Целевая база уже содержит прогресс: ' + name)
                elif existing:
                    if table == 'rehearsal' and len(existing) == 1:
                        value = json.loads(existing[0][1])
                        if value.get('step') == 'arrival' and not value.get('done') and not value.get('chat'):
                            continue
                    raise RuntimeError('Целевая база уже содержит данные: ' + name + '/' + table)

        with connection:
            for name in NAMES:
                prefix = name.replace('-', '_') + '_'
                with sqlite3.connect(destination / (name + '.sqlite3')) as local:
                    present = {row[0] for row in local.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    for table in TABLES:
                        if table not in present:
                            continue
                        target = prefix + table
                        connection.execute('DELETE FROM ' + target)
                        source_rows = rows(local, table)
                        if source_rows:
                            placeholders = ','.join('?' for _ in source_rows[0])
                            for row in source_rows:
                                connection.execute('INSERT INTO ' + target + ' VALUES (' + placeholders + ')', row)

        for name in NAMES:
            prefix = name.replace('-', '_') + '_'
            with sqlite3.connect(destination / (name + '.sqlite3')) as local:
                present = {row[0] for row in local.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for table in TABLES:
                    if table in present and rows(connection, prefix + table) != rows(local, table):
                        raise RuntimeError('Не совпала проверка импорта: ' + name + '/' + table)
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, default=Path('.runtime'))
    parser.add_argument('--backup-root', type=Path, default=Path('.runtime/cloud-backups'))
    parser.add_argument('--apply', action='store_true', help='Import to the empty Turso database')
    args = parser.parse_args()
    destination = args.backup_root / datetime.now().strftime('%Y%m%d-%H%M%S')
    backup(args.runtime, destination)
    print('Резервная копия трёх баз:', destination)
    if not args.apply:
        print('Удалённая база не изменена. Для импорта нужен --apply.')
        return
    url = os.environ.get('QUEST_TURSO_DATABASE_URL', '')
    token = os.environ.get('QUEST_TURSO_AUTH_TOKEN', '')
    if not url or not token:
        raise ValueError('Задайте QUEST_TURSO_DATABASE_URL и QUEST_TURSO_AUTH_TOKEN.')
    import_backup(destination, url, token)
    print('Прогресс перенесён и построчно проверен.')


if __name__ == '__main__':
    main()
