"""Bounded, best-effort browser analytics. No raw IP or referrer storage."""
import re, time, hashlib, sqlite3
from fastapi import APIRouter, Request, Response
from app.auth import connection
router=APIRouter()
SOURCES={'direct','search','social','other'}
CAP=100000


def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize_audience():
    if _postgres_runtime():
        return
    with connection() as db:
        db.execute('CREATE TABLE IF NOT EXISTS audience_daily(day INTEGER, browser TEXT, source TEXT, last_seen INTEGER, views INTEGER, PRIMARY KEY(day,browser))')
        db.execute('CREATE TABLE IF NOT EXISTS audience_counts(day INTEGER PRIMARY KEY, browsers INTEGER NOT NULL)')
        db.execute('CREATE INDEX IF NOT EXISTS audience_seen ON audience_daily(last_seen)')

def record(browser, source, event, now):
    day=now//86400
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM audience_daily WHERE day<?',(day-29,))
        db.execute('DELETE FROM audience_counts WHERE day<?',(day-29,))
        db.execute('INSERT OR IGNORE INTO audience_counts VALUES (?,0)',(day,))
        row=db.execute('SELECT last_seen FROM audience_daily WHERE day=? AND browser=?',(day,browser)).fetchone()
        if row is None:
            if not db.execute('UPDATE audience_counts SET browsers=browsers+1 WHERE day=? AND browsers<?',(day,CAP)).rowcount: return
            db.execute('INSERT INTO audience_daily VALUES (?,?,?,?,?)',(day,browser,source,now,int(event=='view')))
        elif now-row[0]>=10:
            db.execute('UPDATE audience_daily SET last_seen=?,views=CASE WHEN views>=8640 THEN 8640 ELSE views+? END WHERE day=? AND browser=?',(now,int(event=='view'),day,browser))

@router.post('/api/audience/ping',status_code=204,include_in_schema=False)
def ping(request: Request):
    h=request.headers
    if h.get('sec-fetch-site')!='same-origin' or h.get('content-length','0')!='0': return Response(status_code=204)
    browser=h.get('x-audience-id',''); source=h.get('x-audience-source',''); event=h.get('x-audience-event','')
    if not re.fullmatch('[a-f0-9]{32}',browser) or source not in SOURCES or event not in {'view','heartbeat'}: return Response(status_code=204)
    try: record(hashlib.sha256(browser.encode()).hexdigest(),source,event,int(time.time()))
    except sqlite3.Error: pass
    return Response(status_code=204,headers={'Cache-Control':'no-store'})
