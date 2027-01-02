"""Local-only private read-only administration server. Run via SSH tunnel in future."""
import os, sqlite3, json, secrets, hmac, time, hashlib, base64, struct, html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from pathlib import Path
from getpass import getpass
import threading
from contextlib import contextmanager, closing

from decimal import Decimal

def dashboard_json_value(value):
    if isinstance(value, Decimal) and value.is_finite():
        return format(value, "f")
    raise TypeError(f"Unsupported JSON type: {type(value).__name__}")

def postgres_enabled():
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"

@contextmanager
def admin_database(write=False):
    if postgres_enabled():
        from app.postgres_adapter import connection
        with connection(write=write) as db:
            yield db
    else:
        mode = "rw" if write else "ro"
        with closing(sqlite3.connect(
            Path(DB).resolve().as_uri() + "?mode=" + mode,
            uri=True, timeout=10 if write else 3
        )) as db:
            with db:
                if write:
                    db.execute("PRAGMA foreign_keys=ON")
                else:
                    db.row_factory = sqlite3.Row
                    db.execute("PRAGMA query_only=ON")
                    db.execute("BEGIN")
                yield db

def database_tables(db):
    query = (
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema=current_schema() "
        "AND table_type='BASE TABLE'"
        if postgres_enabled() else
        "SELECT name FROM sqlite_master WHERE type='table'"
    )
    return {r[0] for r in db.execute(query)}
PASSWORD=os.environ.get('ADMIN_PASSWORD','')
TOTP=os.environ.get('ADMIN_TOTP_SECRET','')
DB=os.environ.get('RESUMEPILOT_DATABASE','/data/staging.sqlite')
lock=threading.Lock(); sessions={}; failures=[]
def otp_valid(code):
    if not isinstance(code,str) or len(code)!=6 or not code.isascii() or not code.isdigit(): return False
    key=base64.b32decode(TOTP.upper()+'='*((-len(TOTP))%8))
    for offset in (-1,0,1):
        digest=hmac.new(key,struct.pack('>Q',int(time.time())//30+offset),hashlib.sha1).digest(); i=digest[-1]&15
        if hmac.compare_digest(str((struct.unpack('>I',digest[i:i+4])[0]&0x7fffffff)%1000000).zfill(6),code): return True
    return False


def reporting_sql(statement):
    if not postgres_enabled():
        return statement
    statement = statement.replace(
        "date(created_at,'unixepoch')",
        "to_char(to_timestamp(created_at) AT TIME ZONE 'UTC','YYYY-MM-DD')"
    )
    statement = statement.replace(
        "date(day*86400,'unixepoch')",
        "to_char(to_timestamp(day::bigint*86400) AT TIME ZONE 'UTC','YYYY-MM-DD')"
    )
    statement = statement.replace("instr(", "strpos(")
    statement = statement.replace(
        "round(avg(duration_ms),1)",
        "round(avg(duration_ms)::numeric,1)::double precision"
    )
    statement = statement.replace(
        "ORDER BY rowid DESC",
        "ORDER BY created_at DESC, key DESC"
    )
    if "FROM request_diagnostics" in statement:
        statement = statement.replace(
            "rowid DESC", "request_id DESC"
        )
    if "FROM support_ticket_events" in statement:
        statement = statement.replace(
            "rowid DESC", "id DESC"
        )
    return statement

def operations_snapshot(db):
    import os, shutil, time
    from pathlib import Path
    result = {'health': [], 'analytics': [], 'alerts': []}
    def read(path):
        try: return Path(path).read_text().strip()
        except OSError: return 'Unavailable'
    usage=shutil.disk_usage(Path(DB).parent)
    result['health']=[{'metric':'Database directory free bytes','value':usage.free},{'metric':'Database file bytes','value':(None if postgres_enabled() else Path(DB).stat().st_size)},{'metric':'Container memory bytes','value':read('/sys/fs/cgroup/memory.current')},{'metric':'Container memory limit','value':read('/sys/fs/cgroup/memory.max')},{'metric':'Container CPU accounting','value':read('/sys/fs/cgroup/cpu.stat')},{'metric':'Linux VM uptime seconds','value':read('/proc/uptime').split()[0]}]
    tables=database_tables(db)
    if 'request_diagnostics' in tables:
        result['analytics']=[dict(r) for r in db.execute(reporting_sql("SELECT date(created_at,'unixepoch') AS day, count(*) AS requests, sum(CASE WHEN status>=400 THEN 1 ELSE 0 END) AS failures, round(avg(duration_ms),1) AS average_ms FROM request_diagnostics WHERE created_at>=? GROUP BY day ORDER BY day DESC"),(int(time.time())-30*86400,))]
        failures=db.execute('SELECT count(*) FROM request_diagnostics WHERE status>=500 AND created_at>=?',(int(time.time())-3600,)).fetchone()[0]
        if failures: result['alerts'].append({'severity':'warning','message':f'{failures} HTTP 5xx requests in the last hour'})
    if usage.free < 1024**3: result['alerts'].append({'severity':'warning','message':'Database filesystem has less than 1 GiB free'})
    percent=round(100*usage.used/usage.total,2)
    result['health'].append({'metric':'Filesystem used percent','value':percent})
    if percent>=70:
        result['alerts'].append({'severity':'critical' if percent>=95 else 'warning' if percent>=85 else 'notice','message':f'Filesystem {percent}% used'})
    now=int(time.time())
    result['web_audience']=[]
    result['traffic_sources']=[]
    result['daily_traffic']=[]
    result['returning_browsers']=[]
    if 'audience_daily' in tables:
        result['daily_traffic']=[dict(r) for r in db.execute(reporting_sql("""
            SELECT date(day*86400,'unixepoch') AS date_utc,
                   COUNT(DISTINCT browser) AS estimated_browsers,
                   COALESCE(SUM(views),0) AS document_loads
            FROM audience_daily
            WHERE day>=?
            GROUP BY day ORDER BY day DESC
        """),(now//86400-29,))]

        result['returning_browsers']=[dict(r) for r in db.execute("""
            SELECT COUNT(*) AS observed_browsers,
                   COALESCE(SUM(CASE WHEN active_days>1
                       THEN 1 ELSE 0 END),0) AS returning_browsers,
                   COALESCE(SUM(CASE WHEN active_days=1
                       THEN 1 ELSE 0 END),0) AS single_day_browsers
            FROM (
                SELECT browser,COUNT(DISTINCT day) AS active_days
                FROM audience_daily WHERE day>=?
                GROUP BY browser
            )
        """,(now//86400-29,))]

    if 'audience_daily' in tables:
        for label,days in [('Today UTC',1),('Last 7 UTC days',7),('Last 30 UTC days',30)]:
            row=db.execute('SELECT count(DISTINCT browser),coalesce(sum(views),0) FROM audience_daily WHERE day>=?',(now//86400-days+1,)).fetchone()
            result['web_audience'].append({'period':label,'estimated_browsers':row[0],'document_loads':row[1]})
        result['web_audience'].append({'period':'Seen last 5 minutes','estimated_browsers':db.execute('SELECT count(DISTINCT browser) FROM audience_daily WHERE last_seen>=?',(now-300,)).fetchone()[0],'document_loads':None})
        result['traffic_sources']=[dict(r) for r in db.execute('SELECT source,count(*) AS browser_days FROM audience_daily WHERE day>=? GROUP BY source',(now//86400-29,))]
    result['audience']=[]
    if 'request_diagnostics' in tables:
        for label,seconds in [('Last 5 minutes',300),('Last 24 hours',86400),('Last 30 days',30*86400)]:
            active=db.execute('SELECT count(DISTINCT user_id) FROM request_diagnostics WHERE created_at>=? AND status<400 AND user_id IS NOT NULL',(now-seconds,)).fetchone()[0]
            result['audience'].append({'period':label,'active_authenticated_accounts':active})
    if 'provider_daily_attempts' in tables:
        result['provider_attempts']=[dict(r) for r in db.execute('SELECT day,attempts FROM provider_daily_attempts ORDER BY day DESC LIMIT 30')]
    else: result['provider_attempts']=[]
    return result

def backup_status():
    receipt = os.getenv("RESUMEPILOT_DAILY_BACKUP_RECEIPT")
    if postgres_enabled() and receipt:
        from admin_alert_worker import daily_backup_status
        return [daily_backup_status(Path(receipt), time.time())]
    if postgres_enabled():
        return [{
            'status': 'PostgreSQL automatic backup monitoring pending'
        }]
    import time
    from pathlib import Path
    folder=Path(DB).parent/'private_backups'
    files=sorted(folder.glob('backup-*.sqlite'), reverse=True)
    latest=files[0] if files else None
    age=round((time.time()-latest.stat().st_mtime)/3600,2) if latest else None
    return [{'verified_backup_files':len(files),'latest':latest.name if latest else 'None','age_hours':age,'status':'OK' if age is not None and age<7 else 'WARNING: backup missing or stale'}]

def security_snapshot(db, tables, now):
    def rows(sql, args=()):
        return [dict(r) for r in db.execute(reporting_sql(sql),args)]
    summary={}
    for table,label in [('auth_login_attempts','locked_accounts'),('auth_source_attempts','locked_sources')]:
        summary[label]=db.execute('SELECT COUNT(*) FROM '+table+' WHERE locked_until>?',(now,)).fetchone()[0] if table in tables else None
    events=[]
    if 'request_diagnostics' in tables:
        summary['auth_denials_24h']=db.execute("SELECT COUNT(*) FROM request_diagnostics WHERE created_at>=? AND route LIKE '/api/auth/%' AND status IN (401,403,429)",(now-86400,)).fetchone()[0]
        events=rows("SELECT created_at,request_id,route,status,CASE WHEN status=429 THEN 'Rate limit' ELSE 'Access denied' END AS event FROM request_diagnostics WHERE created_at>=? AND route LIKE '/api/auth/%' AND status IN (401,403,429) ORDER BY created_at DESC LIMIT 50",(now-86400,))
    else:
        summary['auth_denials_24h']=None
    audit=rows('SELECT action,user_id,created_at FROM admin_audit ORDER BY rowid DESC LIMIT 50') if 'admin_audit' in tables else []
    return {'summary':[summary],'events':events,'audit':audit}

def threat_snapshot(db, tables, now):
    warnings=[]
    def rule(name, severity, count, threshold, window):
        if count >= threshold:
            warnings.append(dict(signal=name,severity=severity,count=count,threshold=threshold,window=window))
    for table,label in [('auth_login_attempts','Active account lockouts'),('auth_source_attempts','Active source lockouts')]:
        if table in tables:
            count=db.execute('SELECT COUNT(*) FROM '+table+' WHERE locked_until>?',(now,)).fetchone()[0]
            rule(label,'medium',count,1,'current')
    if 'request_diagnostics' in tables:
        for label,condition,threshold,severity in [('Login denials',"route='/api/auth/login' AND status IN (401,403,429)",10,'high'),('Access denials','status IN (401,403)',30,'medium'),('Rate limiting','status=429',10,'medium'),('Server errors','status>=500',10,'high')]:
            count=db.execute('SELECT COUNT(*) FROM request_diagnostics WHERE created_at>=? AND created_at<=? AND '+condition,(now-300,now)).fetchone()[0]
            rule(label,severity,count,threshold,'5 minutes')
    missing=sorted({'request_diagnostics','auth_login_attempts','auth_source_attempts'}-tables)
    return {'warnings':warnings,'coverage':[{'missing_sources':missing,'evaluation':'On dashboard refresh','status':'Signals detected' if warnings else 'Incomplete coverage' if missing else 'No threshold exceeded'}]}


def notification_health():
    path = Path('/alert-state/state.sqlite')
    result = {
        'channel': 'EmailJS',
        'automatic_limit_31_days': 30,
        'attempts_31_days': None,
        'remaining_attempts': None,
        'last_provider_acceptance_utc': None,
        'last_notified_signals': None,
        'coverage': 'Unavailable'
    }
    try:
        with sqlite3.connect(
            path.resolve().as_uri() + '?mode=ro',
            uri=True, timeout=3
        ) as db:
            db.execute('PRAGMA query_only=ON')
            now = int(time.time())
            count = db.execute(
                'SELECT count(*) FROM attempts WHERE ts>=?',
                (now-31*86400,)
            ).fetchone()[0]
            result['attempts_31_days'] = count
            result['remaining_attempts'] = max(0, 30-count)
            row = db.execute(
                'SELECT alerts,sent FROM state WHERE id=1'
            ).fetchone()
            if row:
                result['last_provider_acceptance_utc'] = (
                    time.strftime(
                        '%Y-%m-%d %H:%M:%S',
                        time.gmtime(row[1])
                    )
                )
                result['last_notified_signals'] = json.loads(row[0])
            result['coverage'] = 'Notification state readable'
    except (OSError, sqlite3.Error, ValueError):
        pass
    return [result]


def data(q):
    with admin_database() as db:
        tables=database_tables(db)
        def rows(sql,args=()): return [dict(r) for r in db.execute(reporting_sql(sql),args)]
        def count(table,where='',args=()): return db.execute('SELECT COUNT(*) FROM '+table+' '+where,args).fetchone()[0] if table in tables else None
        now=int(time.time()); page=max(0,min(100000,int(q.get('page',['0'])[0]))); offset=page*50; profile=q.get('profile',[''])[0][:64]; email=q.get('email',[''])[0].strip().lower()[:254]; rid=q.get('request',[''])[0][:64]
        if profile: email=profile
        result={'registered_users':count('users'),'active_sessions':count('sessions','WHERE expires_at>?',(now,)), 'failed_requests_24h':count('request_diagnostics',"WHERE created_at>=? AND (status>=400 OR errors!='[]')",(now-86400,)), 'billing_orders':count('billing_orders'),'verified_revenue':None,'ai_cost':None}
        result['customers']=rows('SELECT u.id,u.email,u.email_verified,u.created_at,c.balance FROM users u LEFT JOIN credit_accounts c ON c.user_id=u.id WHERE (?=\'\' OR u.email=? OR u.id=?) ORDER BY u.created_at DESC,u.id LIMIT 51 OFFSET ?',(email,email,email,0 if profile else offset))
        result['more_customers']=len(result['customers'])>50; result['customers']=result['customers'][:50]
        result['profile_sessions']=count('sessions','WHERE user_id=? AND expires_at>?',(profile,now)) if profile else None
        result['profile_credits']=rows('SELECT state,COUNT(*) AS operations FROM credit_operations WHERE user_id=? GROUP BY state',(profile,)) if profile and 'credit_operations' in tables else []
        result['profile_orders']=rows('SELECT id,package,credits,amount,currency,state,created_at FROM billing_orders WHERE user_id=? ORDER BY created_at DESC LIMIT 50',(profile,)) if profile and 'billing_orders' in tables else []
        result['requests']=[]; result['more_requests']=False
        from datetime import date, datetime, timezone, timedelta
        def day(key,default,extra=0):
            value=q.get(key,[''])[0]
            return int(datetime.combine(date.fromisoformat(value)+timedelta(days=extra),datetime.min.time(),tzinfo=timezone.utc).timestamp()) if value else default
        start=day('from',0); end=day('to',now+1,1); status=int(q.get('status',['0'])[0] or 0)
        if 'request_diagnostics' in tables:
            result['requests']=rows("SELECT request_id,created_at,user_id,method,route,status,duration_ms,errors FROM request_diagnostics WHERE created_at>=? AND (?='' OR user_id IN (SELECT id FROM users WHERE email=? OR id=?)) AND (?='' OR request_id=?) AND (?=0 OR status>=400 OR errors!='[]') AND (?=0 OR status=?) AND created_at>=? AND created_at<? ORDER BY created_at DESC,rowid DESC LIMIT 51 OFFSET ?",(now-90*86400,email,email,email,rid,rid,int(q.get('errors',['0'])[0]=='1'),status,status,start,end,offset))
            result['more_requests']=len(result['requests'])>50; result['requests']=result['requests'][:50]
            for r in result['requests']: r['errors']=json.loads(r['errors'])
        result['ai_usage']=rows("SELECT provider,outcome,COUNT(*) AS events,SUM(input_tokens) AS input_tokens,SUM(output_tokens) AS output_tokens FROM operational_events WHERE kind='ai' AND created_at>=? GROUP BY provider,outcome",(now-30*86400,)) if 'operational_events' in tables else []
        result['tickets']=[]
        result['ticket_events']=[]
        result['more_tickets']=False

        if q.get('section',[''])[0]=='Support' and 'support_tickets' in tables:
            ticket=q.get('ticket',[''])[0][:32]
            term=q.get('email',[''])[0].strip()[:254]
            result['tickets']=rows(
                "SELECT id,email,category,subject,message,status,"
                "priority,delivery,created_at FROM support_tickets "
                "WHERE (?='' OR id=?) "
                "AND (?='' OR instr(lower(email),lower(?))>0 "
                "OR instr(lower(subject),lower(?))>0 OR id=?) "
                "ORDER BY updated_at DESC,id LIMIT 51 OFFSET ?",
                (ticket,ticket,term,term,term,term,0 if ticket else offset)
            )
            result['more_tickets']=len(result['tickets'])>50
            result['tickets']=result['tickets'][:50]
            if ticket:
                result['ticket_events']=rows(
                    "SELECT action,detail,created_at "
                    "FROM support_ticket_events WHERE ticket_id=? "
                    "ORDER BY created_at DESC,rowid DESC LIMIT 100",
                    (ticket,)
                )

        result['support']=rows("SELECT outcome,COUNT(*) AS events FROM operational_events WHERE kind='support' AND created_at>=? GROUP BY outcome",(now-30*86400,)) if 'operational_events' in tables else []
        result['jobs']=rows('SELECT state,COUNT(*) AS jobs FROM analysis_jobs GROUP BY state') if 'analysis_jobs' in tables else []
        result['audit']=rows('SELECT action,reason,amount,before_value,after_value,created_at FROM admin_audit WHERE user_id=? ORDER BY rowid DESC LIMIT 100',(profile,)) if profile and 'admin_audit' in tables else []
        if 'admin_suspensions' in tables:
            for u in result['customers']: u['suspended']=bool(count('admin_suspensions','WHERE user_id=?',(u['id'],)))
        result.update(operations_snapshot(db))
        result['threats'] = threat_snapshot(db, tables, now)
        result['security'] = security_snapshot(db, tables, now)
        result['api_ingress'] = rows(
            """SELECT status, COUNT(*) AS requests
               FROM request_diagnostics
               WHERE created_at>=? AND status IN (413,429,503)
               GROUP BY status ORDER BY status""",
            (now-86400,)
        ) if 'request_diagnostics' in tables else []

        result['document_security'] = rows(
            """SELECT kind, outcome, COUNT(*) AS count
               FROM operational_events
               WHERE kind IN ('malware_scan','document_parser')
               AND created_at>=?
               GROUP BY kind,outcome""",
            (now-86400,)
        ) if 'operational_events' in tables else []

        result['backups'] = backup_status()
        result['monitoring_signals'] = []
        try:
            from admin_alert_worker import security_signals
            result['monitoring_signals'] = [
                {'signal': signal}
                for signal in security_signals(db, now)
            ]
        except (ImportError, OSError, sqlite3.Error):
            result['monitoring_signals'] = [
                {'signal': 'Monitoring unavailable'}
            ]
        result['notification_status'] = notification_health()

        result['financial_reservations'] = [dict(r) for r in db.execute("SELECT day, round(reserved_microusd/1000000.0,6) AS reserved_usd FROM paid_ai_reservations ORDER BY day DESC LIMIT 31")] if 'paid_ai_reservations' in tables else []
        result['conversion_overview'] = [{'registered_accounts': result['registered_users'], 'accounts_with_paid_orders': db.execute("SELECT count(DISTINCT user_id) FROM billing_orders WHERE state='paid'").fetchone()[0] if 'billing_orders' in tables else 0}]
        return result

PAGE='<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ResumePilot Administration</title><style>*{box-sizing:border-box}body{margin:0;background:#0b1120;color:#e5edf9;font:15px system-ui}main{max-width:1200px;margin:auto;padding:32px}header{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #29364a;padding-bottom:22px;margin-bottom:24px}h1{font-size:26px;margin:0}h2{font-size:18px;margin:24px 0 14px}small,p{color:#a5b2c6}button,input{font:inherit;color:inherit;background:#182438;border:1px solid #34465e;border-radius:9px;padding:12px}button{cursor:pointer}button:hover{border-color:#60a5fa}button:focus-visible,input:focus-visible{outline:2px solid #60a5fa}section{display:grid;gap:14px}.cards{grid-template-columns:repeat(2,1fr)}article,.panel,.tile{background:#151e30;border:1px solid #26354c;border-radius:13px;padding:22px}strong{display:block;font-size:26px;margin-top:12px}.tiles{grid-template-columns:repeat(3,1fr)}.tile{min-height:116px;text-align:center;font-size:17px}.tile svg,article svg{width:28px;height:28px;display:block;margin:0 auto 12px;stroke:#60a5fa;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}article svg{margin:0 0 12px}form.search{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0}input{min-width:0;flex:1}table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:left;padding:12px;border-bottom:1px solid #26354c;overflow-wrap:anywhere}.scroll{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}.bad{color:#fca5a5}.good{color:#86efac}[hidden]{display:none!important}.login{max-width:440px;margin:12vh auto;padding:30px}.login input,.login button{width:100%;margin-top:14px}@media(max-width:650px){main{padding:16px}.tiles{grid-template-columns:repeat(2,1fr)}.cards{grid-template-columns:1fr}header{gap:12px}h1{font-size:20px}}table{min-width:760px}#paging{margin-top:18px}button:disabled{opacity:.4;cursor:default}</style></head><body><main><header><div><h1>ResumePilot AI</h1><small>Administration Center · Private operations</small></div><form method="post" action="/logout"><button>Sign out</button></form></header><p id="status" role="status">Connecting…</p><div id="home"><h2>Business overview</h2><section class="cards" id="cards"></section><form class="search" id="universal"><input id="global" placeholder="Search exact customer email or ID"><button>Search customers</button></form><h2>Management center</h2><section class="tiles" id="tiles"></section></div><div id="detail" hidden><button id="back">← Dashboard</button><h2 id="heading"></h2><p id="note"></p><form class="search" id="search"><input id="email" placeholder="Exact email or customer ID"><input id="rid" placeholder="Request ID"><label><input type="checkbox" id="errors"> Errors only</label><input id="fromDate" type="date" aria-label="From date"><input id="toDate" type="date" aria-label="To date"><input id="statusFilter" type="number" min="100" max="599" placeholder="HTTP status"><button>Search / refresh</button></form><div id="content"></div><div id="paging" hidden><button id="prev">Previous</button> <span id="pageLabel"></span> <button id="next">Next</button></div></div></main><script src="/ui.js"></script></body></html>'
JS="const el=id=>document.getElementById(id);let current='',data=null,seq=0,page=0,profile=null,ticket=null;const names=['Customers','Payments','Credits','System Logs','AI Engine','Security','Support','Database','Server Health','Analytics','Alerts','Settings'];const paths=['M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M17 4a4 4 0 0 1 0 8 M22 21v-2a4 4 0 0 0-3-4','M3 5h18v14H3z M3 10h18','M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18 M12 7v10 M9 9h5 M10 15h5','M3 4h18v16H3z M7 9l3 3-3 3 M13 15h4','M12 3v18 M12 5C3 0 1 13 6 15c-1 6 5 7 6 3 M12 5c9-5 11 8 6 10 1 6-5 7-6 3','M12 2l9 4v6c0 5-9 10-9 10S3 17 3 12V6z M8 12l3 3 5-6','M3 14v-3a9 9 0 0 1 18 0v3 M3 13h4v7H3z M17 13h4v7h-4z','M3 6c0-5 18-5 18 0v12c0 5-18 5-18 0z M3 6c0 5 18 5 18 0 M3 12c0 5 18 5 18 0','M3 3h18v7H3z M3 14h18v7H3z M6 6h1 M6 17h1','M3 20h18 M5 16v-5 M10 16V7 M15 16V4 M20 16V2','M5 17h14l-2-4V8a5 5 0 0 0-10 0v5z M10 21h4','M12 3v3 M12 18v3 M3 12h3 M18 12h3 M6 6l2 2 M16 16l2 2 M6 18l2-2 M16 8l2-2 M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10'];function icon(i){const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');const p=document.createElementNS(s.namespaceURI,'path');p.setAttribute('d',paths[i]);s.append(p);return s}function node(tag,t){const n=document.createElement(tag);n.textContent=t;return n}function table(title,rows){const box=node('div','');box.className='panel scroll';el('content').append(node('h2',title),box);if(!rows.length){box.textContent='No recorded data';return}const t=document.createElement('table'),h=t.insertRow();for(const k of Object.keys(rows[0]))h.append(node('th',k.replaceAll('_',' ')));for(const r of rows){const tr=t.insertRow();for(const [k,v] of Object.entries(r)){const td=tr.insertCell();td.textContent=k==='created_at'?new Date(v*1000).toLocaleString():typeof v==='object'&&v!==null?JSON.stringify(v):String(v??'Unavailable');if(k==='email'&&title==='Customers'){const b=node('button',v);b.onclick=()=>{profile=r.id;page=0;el('email').value=r.id;el('rid').value='';el('heading').textContent='Customer profile';load()};td.replaceChildren(b)}if(k==='status')td.className=v>=400?'bad':'good';if(k==='errors'&&Array.isArray(v)&&v.length){const d=document.createElement('details');d.append(node('summary','Inspect stack frames'),node('pre',JSON.stringify(v,null,2)));td.replaceChildren(d)}}}box.append(t)}function metric(label,value,i){const a=node('article','');a.append(icon(i),node('small',label),node('strong',String(value??'Unavailable')));el('cards').append(a)}function management(d){if(!d.customers.length)return;const u=d.customers[0],box=node('div','');box.className='panel';el('content').append(node('h2','Manage account'),box);for(const [action,label] of [['add','Add credits'],['deduct','Deduct credits'],['suspend','Suspend'],['reactivate','Reactivate'],['logout','Force logout']]){const b=node('button',label);box.append(b);b.onclick=async()=>{let amount=0;if(['add','deduct'].includes(action)){const raw=prompt('Number of credits');if(raw===null)return;amount=Number(raw);if(!Number.isInteger(amount)||amount<1||amount>100000)return alert('Invalid amount')}const reason=prompt('Reason for '+label);if(!reason?.trim()||!confirm(label+' for '+u.email+'?'))return;const password=prompt('Admin password');if(password===null)return;const otp=prompt('Authenticator code');if(otp===null)return;b.disabled=true;try{const r=await fetch('/manage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:u.id,action,amount,reason,password,otp,key:crypto.randomUUID()})});if(!r.ok)throw Error('Action failed: '+r.status);await load()}catch(e){alert(e.message+'; refresh before retrying')}finally{b.disabled=false}}}table('Administrative audit',d.audit||[])}function supportCenter(d){const box=node('div','');box.className='panel';el('content').append(box);if(ticket){const back=node('button','All tickets');back.onclick=()=>{ticket=null;page=0;load()};box.append(back);table('Ticket details',d.tickets);for(const [action,label,values] of [['status','Change status',['Open','In Progress','Resolved','Closed']],['priority','Change priority',['Low','Normal','High','Urgent']],['note','Add private note',[]],['reply_draft','Draft customer reply',[]]]){const b=node('button',label);box.append(b);b.onclick=async()=>{const value=prompt(values.length?values.join(' / '):(action==='reply_draft'?'Customer reply draft (not sent, 500 characters maximum)':'Private note (500 characters maximum)'));if(!value?.trim())return;const password=prompt('Admin password');if(password===null)return;const otp=prompt('Authenticator code');if(otp===null)return;b.disabled=true;try{const r=await fetch('/manage-ticket',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticket_id:ticket,action,value,password,otp,key:crypto.randomUUID()})});if(!r.ok)throw Error('Action failed: '+r.status);await load()}catch(e){alert(e.message)}finally{b.disabled=false}}}table('Ticket history and private notes',d.ticket_events);return}for(const t of d.tickets){const b=node('button',t.subject+' | '+t.status+' | '+t.priority);b.onclick=()=>{ticket=t.id;load()};box.append(b)}table('Support tickets',d.tickets.map(({message,...rest})=>rest))}function render(){if(!data)return;const d=data;el('paging').hidden=!['Customers','System Logs','Security','Alerts','Credits','Support'].includes(current);el('pageLabel').textContent='Page '+(page+1);el('prev').disabled=page===0;el('next').disabled=current==='Support'?(!!ticket||!d.more_tickets):!(current==='Customers'&&!profile||current==='Credits'?d.more_customers:d.more_requests);el('cards').replaceChildren();metric('Registered users',d.registered_users,0);metric('Total revenue',d.verified_revenue??'Not connected',1);metric('AI expenses',d.ai_cost??'Not calculated',4);metric('Database connection','Reachable',7);el('content').replaceChildren();el('note').textContent='Private administration · Changes require password and MFA.';switch(current){case 'Customers':if(profile){const b=node('button','← All customers');b.onclick=()=>open('Customers');el('content').append(b);table('Account details',d.customers);management(d);table('Active sessions',[{count:d.profile_sessions}]);table('Credit operations',d.profile_credits);table('Billing orders',d.profile_orders);table('Customer request history',d.requests)}else{table('Customers',d.customers);el('note').textContent='Select a customer email to open their private activity history.'}break;case 'Credits':table('Credit balances',d.customers.map(({id,email,balance})=>({id,email,balance})));el('note').textContent='Open a customer profile to adjust credits.';break;case 'System Logs':table('Request diagnostics',d.requests);break;case 'Security':table('API ingress denials · last 24 hours',d.api_ingress);table('Document security · last 24 hours',d.document_security);table('Security overview',d.security.summary);table('Recent authentication signals · last 24 hours',d.security.events);table('Administrative actions',d.security.audit);table('Filtered failed authentication requests',d.requests.filter(r=>r.route.startsWith('/api/auth/')&&r.status>=400));el('note').textContent='Authentication denials are signals, not confirmed attacks. Overview is independent of search filters.';break;case 'AI Engine':table('Paid AI reservations USD (not actual charges)',d.financial_reservations);table('Daily provider attempts',d.provider_attempts);table('AI usage · last 30 days',d.ai_usage);table('Analysis jobs',d.jobs);break;case 'Support':supportCenter(d);table('Delivery attempts · last 30 days',d.support);el('note').textContent='Private support management. Notes and reply drafts are not sent automatically.';break;case 'Payments':table('Billing summary',[{orders:d.billing_orders,verified_revenue:d.verified_revenue}]);el('note').textContent='Live Stripe payments and refunds not connected.';break;case 'Analytics':table('Account totals (not attributed conversions)',d.conversion_overview);table('Paid AI reservations USD (not actual charges)',d.financial_reservations);table('Website audience estimates',d.web_audience);table('Traffic sources · browser-days',d.traffic_sources);table('Daily website traffic · UTC',d.daily_traffic);table('Returning browser estimates · last 30 days',d.returning_browsers);table('Authenticated account activity',d.audience);table('Daily requests · last 30 days UTC',d.analytics);table('Overview',[{registered_users:d.registered_users,active_sessions:d.active_sessions,failed_requests_24h:d.failed_requests_24h}]);break;case 'Database':table('Database status',[{connection:'Reachable',access:'Monitoring and account management'}]);table('Automatic backup status',d.backups);el('note').textContent='Restore is manual. Local backups are not offsite disaster recovery.';break;case 'Server Health':table('Automatic backup status',d.backups);table('Container and filesystem metrics',d.health);table('Analysis jobs',d.jobs);el('note').textContent='Metrics describe the admin container and Linux VM, not the physical host or backend container.';break;case 'Alerts':table('Security monitoring signals',d.monitoring_signals);table('Notification history and allowance',d.notification_status);table('API ingress warning counts · last 24 hours',d.api_ingress);table('Document security failures · last 24 hours',d.document_security.filter(r=>r.outcome!=='success'));table('Security detection coverage',d.threats.coverage);table('Security threshold warnings',d.threats.warnings);table('Current operational warnings',d.alerts);table('Recent failed requests',d.requests.filter(r=>r.status>=400||r.errors?.length));el('note').textContent='Dashboard signals evaluated on refresh. Background email notifications run separately.';break;case 'Settings':table('Console configuration',[{access:'Local only',authentication:'Password + TOTP',mode:'Account management'}]);break}}async function load(){const n=++seq;try{const q=new URLSearchParams({section:current,ticket:ticket||'',email:profile||el('email').value,page:String(page),profile:profile||'',from:el('fromDate').value,to:el('toDate').value,status:el('statusFilter').value,request:el('rid').value,errors:el('errors').checked?'1':'0'});const r=await fetch('/data?'+q);if(n!==seq)return;if(r.status===401){location.href='/';return}if(!r.ok)throw Error();data=await r.json();if(n!==seq)return;render();el('status').textContent='Database reachable · '+new Date().toLocaleTimeString()}catch{if(n===seq){data=null;el('content').replaceChildren();el('cards').replaceChildren();el('status').textContent='Unable to load data. Check admin service.'}}}function open(name,email=''){current=name;profile=null;ticket=null;page=0;el('fromDate').value='';el('toDate').value='';el('statusFilter').value='';el('home').hidden=true;el('detail').hidden=false;el('heading').textContent=name;el('email').value=email;el('rid').value='';el('errors').checked=['Security','Alerts'].includes(name);el('search').hidden=!['Customers','Credits','System Logs','Security','Alerts','Support'].includes(name);el('content').replaceChildren();load()}names.forEach((name,i)=>{const b=node('button','');b.className='tile';b.append(icon(i),node('span',name));b.onclick=()=>open(name);el('tiles').append(b)});el('back').onclick=()=>{current='';profile=null;ticket=null;page=0;el('detail').hidden=true;el('home').hidden=false;el('email').value='';el('rid').value='';el('errors').checked=false;load()};el('universal').onsubmit=e=>{e.preventDefault();open('Customers',el('global').value)};el('search').onsubmit=e=>{e.preventDefault();page=0;load()};el('prev').onclick=()=>{if(page>0){page--;load()}};el('next').onclick=()=>{page++;load()};load();"
LOGIN='<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Private admin login</title><style>*{box-sizing:border-box}body{margin:0;background:#0b1120;color:#e5edf9;font:15px system-ui}main{max-width:1200px;margin:auto;padding:32px}header{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #29364a;padding-bottom:22px;margin-bottom:24px}h1{font-size:26px;margin:0}h2{font-size:18px;margin:24px 0 14px}small,p{color:#a5b2c6}button,input{font:inherit;color:inherit;background:#182438;border:1px solid #34465e;border-radius:9px;padding:12px}button{cursor:pointer}button:hover{border-color:#60a5fa}button:focus-visible,input:focus-visible{outline:2px solid #60a5fa}section{display:grid;gap:14px}.cards{grid-template-columns:repeat(2,1fr)}article,.panel,.tile{background:#151e30;border:1px solid #26354c;border-radius:13px;padding:22px}strong{display:block;font-size:26px;margin-top:12px}.tiles{grid-template-columns:repeat(3,1fr)}.tile{min-height:116px;text-align:center;font-size:17px}.tile svg,article svg{width:28px;height:28px;display:block;margin:0 auto 12px;stroke:#60a5fa;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}article svg{margin:0 0 12px}form.search{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0}input{min-width:0;flex:1}table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:left;padding:12px;border-bottom:1px solid #26354c;overflow-wrap:anywhere}.scroll{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}.bad{color:#fca5a5}.good{color:#86efac}[hidden]{display:none!important}.login{max-width:440px;margin:12vh auto;padding:30px}.login input,.login button{width:100%;margin-top:14px}@media(max-width:650px){main{padding:16px}.tiles{grid-template-columns:repeat(2,1fr)}.cards{grid-template-columns:1fr}header{gap:12px}h1{font-size:20px}}</style></head><body><main class="login panel"><h1>ResumePilot Admin</h1><p>Private access · Two-factor authentication</p><form method="post" action="/login"><input type="password" name="password" placeholder="Admin password" autocomplete="current-password" required><input name="otp" placeholder="Authenticator code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" required><button>Sign in</button></form></main></body></html>'

def manage_ticket(payload):
    tid = payload.get("ticket_id")
    action = payload.get("action")
    value = payload.get("value")
    key = payload.get("key")

    if not isinstance(tid, str) or len(tid) != 32:
        raise ValueError("Invalid ticket")
    if not isinstance(key, str) or not 16 <= len(key) <= 80:
        raise ValueError("Invalid action identifier")
    if not isinstance(value, str):
        raise ValueError("Invalid value")

    value = value.strip()

    allowed = {
        "status": ("Open", "In Progress", "Resolved", "Closed"),
        "priority": ("Low", "Normal", "High", "Urgent"),
    }

    if action in allowed:
        if value not in allowed[action]:
            raise ValueError("Invalid selection")
    elif action == "reply_draft":
        if not 1 <= len(value) <= 500:
            raise ValueError("Invalid reply")
    elif action == "note":
        if not 1 <= len(value) <= 500:
            raise ValueError("Invalid note")
    else:
        raise ValueError("Invalid action")

    with admin_database(write=True) as db:
        db.execute("BEGIN IMMEDIATE")

        prior = db.execute(
            "SELECT ticket_id,action,detail "
            "FROM support_ticket_events WHERE id=?",
            (key,)
        ).fetchone()

        if prior:
            if tuple(prior[i] for i in range(3)) != (tid, action, value):
                raise ValueError("Conflicting action")
            return

        if not db.execute(
            "SELECT 1 FROM support_tickets WHERE id=?",
            (tid,)
        ).fetchone():
            raise ValueError("Unknown ticket")

        now = int(time.time())

        if action == "status":
            db.execute(
                "UPDATE support_tickets "
                "SET status=?,updated_at=? WHERE id=?",
                (value,now,tid)
            )
        elif action == "priority":
            db.execute(
                "UPDATE support_tickets "
                "SET priority=?,updated_at=? WHERE id=?",
                (value,now,tid)
            )
        else:
            db.execute(
                "UPDATE support_tickets "
                "SET updated_at=? WHERE id=?",
                (now,tid)
            )

        db.execute(
            "INSERT INTO support_ticket_events VALUES(?,?,?,?,?)",
            (key,tid,action,value,now)
        )


def manage(payload):
    uid=payload.get('user_id'); action=payload.get('action'); reason=payload.get('reason'); key=payload.get('key'); amount=payload.get('amount',0)
    if not isinstance(uid,str) or not 1<=len(uid)<=64 or action not in ('add','deduct','suspend','reactivate','logout') or not isinstance(reason,str) or not 1<=len(reason.strip())<=500 or not isinstance(key,str) or not 16<=len(key)<=80 or type(amount) is not int or (action in ('add','deduct') and not 1<=amount<=100000): raise ValueError('Invalid action')
    with admin_database(write=True) as db:
        db.execute('BEGIN IMMEDIATE')
        if not postgres_enabled():
            db.execute('CREATE TABLE IF NOT EXISTS admin_suspensions(user_id TEXT PRIMARY KEY)')
        if not postgres_enabled():
            db.execute('CREATE TABLE IF NOT EXISTS admin_audit(key TEXT PRIMARY KEY,user_id TEXT,action TEXT,reason TEXT,amount INTEGER,before_value INTEGER,after_value INTEGER,created_at INTEGER)')
        if not postgres_enabled():
            db.execute("CREATE TRIGGER IF NOT EXISTS admin_block_session BEFORE INSERT ON sessions WHEN EXISTS(SELECT 1 FROM admin_suspensions WHERE user_id=NEW.user_id) BEGIN SELECT RAISE(ABORT,'Account suspended'); END")
        if not db.execute('SELECT 1 FROM users WHERE id=?',(uid,)).fetchone(): raise ValueError('Unknown customer')
        prior=db.execute('SELECT user_id,action,reason,amount FROM admin_audit WHERE key=?',(key,)).fetchone()
        if prior:
            if tuple(prior[i] for i in range(4))!=(uid,action,reason,amount): raise ValueError('Conflicting action identifier')
            return
        if action in ('add','deduct'):
            db.execute('INSERT OR IGNORE INTO credit_accounts(user_id,balance) VALUES(?,5)',(uid,))
            before=db.execute('SELECT balance FROM credit_accounts WHERE user_id=?',(uid,)).fetchone()[0]
            after=before+(amount if action=='add' else -amount)
            if not 0<=after<=2147483647: raise ValueError('Invalid resulting balance')
            db.execute('UPDATE credit_accounts SET balance=? WHERE user_id=?',(after,uid))
        else:
            before=int(bool(db.execute('SELECT 1 FROM admin_suspensions WHERE user_id=?',(uid,)).fetchone()))
            after=before
            if action=='suspend':
                db.execute('INSERT OR IGNORE INTO admin_suspensions VALUES(?)',(uid,)); after=1
            if action=='reactivate':
                db.execute('DELETE FROM admin_suspensions WHERE user_id=?',(uid,)); after=0
            if action in ('suspend','logout'): db.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
        db.execute('INSERT INTO admin_audit VALUES(?,?,?,?,?,?,?,?)',(key,uid,action,reason,amount,before,after,int(time.time())))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send_data(self,status,body='',kind='text/html; charset=utf-8',cookie=None,location=None):
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','same-origin'); self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if cookie:self.send_header('Set-Cookie',cookie)
        if location:self.send_header('Location',location)
        self.end_headers(); self.wfile.write(body.encode())
    def token(self):
        from http.cookies import SimpleCookie
        try: return SimpleCookie(self.headers.get('Cookie',''))['admin_session'].value
        except (KeyError,ValueError): return ''
    def authorized(self):
        with lock:return sessions.get(self.token(),0)>time.time()
    def valid_host(self): return self.headers.get('Host') in ('localhost:8081','127.0.0.1:8081')
    def do_GET(self):
        if not self.valid_host():return self.send_data(403)
        path=urlsplit(self.path)
        if not self.authorized():return self.send_data(401 if path.path!='/ ' and path.path!='/' else 200,LOGIN)
        if path.path=='/':return self.send_data(200,PAGE)
        if path.path=='/ui.js':return self.send_data(200,JS,'application/javascript')
        if path.path=='/data':
            try:return self.send_data(200,json.dumps(data(parse_qs(path.query)), default=dashboard_json_value),'application/json')
            except Exception:return self.send_data(503,'{"error":"Database unavailable"}','application/json')
        return self.send_data(404)
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin') not in ('http://localhost:8081','http://127.0.0.1:8081'):return self.send_data(403)
        if self.path in ('/manage','/manage-ticket'):
            if not self.authorized(): return self.send_data(401)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=4096 or self.headers.get('Content-Type')!='application/json': return self.send_data(400)
                payload=json.loads(self.rfile.read(n))
                if not isinstance(payload,dict): return self.send_data(400)
                with lock:
                    now=time.time(); failures[:]=[t for t in failures if t>now-300]
                    if len(failures)>=5:return self.send_data(429)
                    if not hmac.compare_digest(str(payload.pop('password','')).encode(),PASSWORD.encode()) or not otp_valid(payload.pop('otp','')):
                        failures.append(now);return self.send_data(403)
                if self.path=='/manage-ticket':
                    manage_ticket(payload)
                else:
                    manage(payload)
                return self.send_data(200,'{}','application/json')
            except ValueError:return self.send_data(400,'Invalid action or balance','text/plain')
            except Exception:return self.send_data(503,'Action unavailable','text/plain')
        if self.path=='/logout':
            with lock:sessions.pop(self.token(),None)
            return self.send_data(303,cookie='admin_session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/',location='/')
        if self.path!='/login':return self.send_data(404)
        try:n=int(self.headers.get('Content-Length','0'))
        except ValueError:return self.send_data(400)
        if not 0<n<=4096:return self.send_data(400)
        f=parse_qs(self.rfile.read(n).decode('utf-8','replace')); now=time.time()
        with lock:
            failures[:]=[t for t in failures if t>now-300]
            if len(failures)>=5:return self.send_data(429,'Try again in five minutes')
            if not (hmac.compare_digest(f.get('password',[''])[0].encode(),PASSWORD.encode()) and otp_valid(f.get('otp',[''])[0])):
                failures.append(now);return self.send_data(401,LOGIN)
            for k in list(sessions):
                if sessions[k]<=now:del sessions[k]
            token=secrets.token_urlsafe(32);sessions[token]=now+1800
        return self.send_data(303,cookie='admin_session='+token+'; HttpOnly; SameSite=Strict; Path=/; Max-Age=1800',location='/')
if __name__=='__main__':
    if len(PASSWORD)<16 or len(base64.b32decode(TOTP.upper()+'='*((-len(TOTP))%8)))<20:raise SystemExit('Set a 16+ character admin password and 20+ byte TOTP secret')
    ThreadingHTTPServer(('0.0.0.0',8081),Handler).serve_forever()
