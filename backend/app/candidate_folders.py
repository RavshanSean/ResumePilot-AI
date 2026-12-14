"""Owner-scoped manual review folder index; no automatic hiring decisions."""
from app.auth import connection

CATEGORIES = ('Review First', 'Needs Review')



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize_folders():
    if _postgres_runtime():
        return
    with connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS candidate_folder_entries (
            user_id TEXT NOT NULL, request_id TEXT NOT NULL,
            position INTEGER NOT NULL CHECK(position>=0),
            category TEXT NOT NULL CHECK(category IN ('Review First','Needs Review')),
            PRIMARY KEY(user_id,request_id,position),
            FOREIGN KEY(user_id,request_id) REFERENCES analysis_batches(user_id,request_id) ON DELETE CASCADE)''')
        db.execute('CREATE INDEX IF NOT EXISTS candidate_folder_page ON candidate_folder_entries(user_id,category,request_id,position)')


def set_review_category(user_id, request_id, position, category):
    import json
    if type(position) is not int or position < 0 or category not in CATEGORIES:
        raise ValueError('Invalid review entry.')
    initialize_folders()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT response_json FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id,request_id)).fetchone()
        if row is None or row[0] is None:
            raise LookupError('Analysis unavailable.')
        payload = json.loads(row[0])
        # Only worker result lists have stable input positions. Failed entries are excluded.
        if not isinstance(payload,list) or position >= len(payload) or not isinstance(payload[position],dict) or 'error' in payload[position]:
            raise ValueError('Candidate unavailable.')
        db.execute('''INSERT INTO candidate_folder_entries VALUES (?,?,?,?)
            ON CONFLICT(user_id,request_id,position) DO UPDATE SET category=excluded.category''', (user_id,request_id,position,category))


def list_folder(user_id, category, *, limit=50, after=None):
    if category not in CATEGORIES or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid folder page.')
    args = [user_id,category]
    predicate = ''
    if after is not None:
        if not isinstance(after,(list,tuple)) or len(after)!=2 or not isinstance(after[0],str) or type(after[1]) is not int or after[1]<0:
            raise ValueError('Invalid cursor.')
        predicate = ' AND (request_id>? OR (request_id=? AND position>?))'
        args.extend([after[0],after[0],after[1]])
    initialize_folders()
    with connection() as db:
        rows = db.execute('SELECT request_id,position,category FROM candidate_folder_entries WHERE user_id=? AND category=?'+predicate+' ORDER BY request_id,position LIMIT ?', (*args,limit+1)).fetchall()
    items = [dict(r) for r in rows[:limit]]
    return {'items':items,'next_cursor':[items[-1]['request_id'],items[-1]['position']] if len(rows)>limit else None}
