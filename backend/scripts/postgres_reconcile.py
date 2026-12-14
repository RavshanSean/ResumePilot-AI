import sqlite3
from collections import Counter
import psycopg
from psycopg import sql
from app.postgres_connection import configuration

def main():
    src = sqlite3.connect('file:/audit/source.sqlite?mode=ro', uri=True)
    differences = 0
    with src, psycopg.connect(**configuration()) as pg:
        pg.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        pg.execute('SET LOCAL search_path TO migration_rehearsal, pg_catalog')
        tables = src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        for (table,) in tables:
            ident = '"' + table.replace('"','""') + '"'
            cols = [r[1] for r in src.execute('PRAGMA table_info('+ident+')')]
            selection = ','.join('"'+c.replace('"','""')+'"' for c in cols)
            left = Counter(src.execute('SELECT '+selection+' FROM '+ident))
            right = Counter(pg.execute(sql.SQL('SELECT {} FROM {}').format(sql.SQL(',').join(map(sql.Identifier,cols)),sql.Identifier(table))))
            missing = sum((left-right).values())
            extra = sum((right-left).values())
            differences += missing+extra
            print(f'{table}: source={left.total()} postgres={right.total()} source_only={missing} postgres_only={extra} '+('MATCH' if not missing and not extra else 'DIFFERENT'))
    src.close()
    print('TOTAL UNMATCHED ROWS:', differences)
    print('READ-ONLY COMPARISON COMPLETE. NO CUTOVER PERFORMED.')

if __name__ == '__main__':
    main()
