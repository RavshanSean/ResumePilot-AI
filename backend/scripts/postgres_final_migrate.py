import os, sqlite3, hashlib, pickle
from collections import Counter
import psycopg
from psycopg import sql
from app.postgres_connection import configuration

cfg=configuration()
assert cfg['dbname']=='resumepilot_cutover', 'Wrong destination database'
assert cfg['user']=='resumepilot', 'Migration owner required'
source=sqlite3.connect('file:/source/staging.sqlite?mode=ro',uri=True)
source.execute('BEGIN')
assert source.execute('PRAGMA quick_check').fetchall()==[('ok',)]
assert not source.execute('PRAGMA foreign_key_check').fetchone()
def qi(s): return '"'+s.replace('"','""')+'"'
def digest(rows):
    return Counter(hashlib.sha256(pickle.dumps(tuple(r),protocol=4)).digest() for r in rows)
with psycopg.connect(**cfg) as db:
    db.execute('SET LOCAL search_path TO migration_rehearsal, pg_catalog')
    tables={r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    dest={r[0] for r in db.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=current_schema() AND table_type='BASE TABLE'")}
    assert tables<=dest and len(dest)==34
    for t in dest:
        assert db.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(t))).fetchone()[0]==0, 'Destination not empty'
    deps={t:{r[2] for r in source.execute('PRAGMA foreign_key_list('+qi(t)+')')} for t in tables}
    done=set()
    while done!=tables:
        ready=sorted(t for t in tables-done if deps[t]<=done)
        assert ready, 'Foreign key dependency cycle'
        for t in ready:
            cols=[r[1] for r in source.execute('PRAGMA table_info('+qi(t)+')')]
            fields=sql.SQL(',').join(map(sql.Identifier,cols))
            query=sql.SQL('SELECT {} FROM {}').format(fields,sql.Identifier(t))
            rows=source.execute('SELECT '+','.join(map(qi,cols))+' FROM '+qi(t)).fetchall()
            if rows:
                with db.cursor() as cur:
                    cur.executemany(sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(sql.Identifier(t),fields,sql.SQL(',').join(sql.Placeholder()*len(cols))),rows)
            assert digest(rows)==digest(db.execute(query)), 'Record mismatch: '+t
            print('PASS:',t,len(rows),flush=True)
            done.add(t)
    for t,c in db.execute("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema=current_schema() AND (is_identity='YES' OR column_default LIKE 'nextval(%')"):
        seq=db.execute('SELECT pg_get_serial_sequence(%s,%s)',('migration_rehearsal.'+t,c)).fetchone()[0]
        if seq:
            maximum=db.execute(sql.SQL('SELECT max({}) FROM {}').format(sql.Identifier(c),sql.Identifier(t))).fetchone()[0]
            if maximum is not None: db.execute('SELECT setval(%s::regclass,%s,true)',(seq,maximum))
    db.execute('GRANT USAGE ON SCHEMA migration_rehearsal TO resumepilot_app')
    db.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA migration_rehearsal TO resumepilot_app')
    db.execute('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA migration_rehearsal TO resumepilot_app')
source.close()
print('ALL MIGRATION RECORD CHECKS PASSED; APPLICATION NOT SWITCHED')
