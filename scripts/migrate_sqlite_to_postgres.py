"""One-time copy of academy SQLite data into the configured PostgreSQL database.
Run locally after setting DATABASE_URL. The target tables must already exist
(start the app once against PostgreSQL before running this script).
"""
import os, sqlite3, sys
import psycopg
from psycopg.rows import dict_row

source = os.getenv('SQLITE_SOURCE', 'data/academy.db')
target = os.getenv('DATABASE_URL')
if not target:
    raise SystemExit('DATABASE_URL is required')
if not os.path.exists(source):
    raise SystemExit(f'SQLite source not found: {source}')

sqlite = sqlite3.connect(source)
sqlite.row_factory = sqlite3.Row
pg = psycopg.connect(target, row_factory=dict_row)
try:
    with pg.transaction():
        for table in ('users', 'progress', 'lesson_overrides', 'lab_attempts', 'audit_logs'):
            rows = sqlite.execute(f'SELECT * FROM {table}').fetchall()
            if not rows:
                continue
            columns = rows[0].keys()
            col_sql = ','.join(f'"{c}"' for c in columns)
            placeholders = ','.join(['%s'] * len(columns))
            for row in rows:
                values = tuple(row[c] for c in columns)
                # Preserve existing primary IDs and make the operation repeat-safe.
                conflict = ' ON CONFLICT DO NOTHING'
                pg.execute(f'INSERT INTO {table} ({col_sql}) VALUES ({placeholders}){conflict}', values)
        for table in ('users', 'lab_attempts', 'audit_logs'):
            pg.execute(
                f"SELECT setval(pg_get_serial_sequence('{table}','id'), "
                f"COALESCE((SELECT MAX(id) FROM {table}), 1), true)"
            )
    print('Migration completed. Verify row counts and login before switching traffic.')
finally:
    pg.close()
    sqlite.close()
