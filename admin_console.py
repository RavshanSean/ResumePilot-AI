"""Local-only private read-only administration server. Run via SSH tunnel in future."""
import os, sqlite3, json, secrets, hmac, time, hashlib, base64, struct, html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from pathlib import Path
from getpass import getpass
import threading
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

def data(q):
    with sqlite3.connect(Path(DB).resolve().as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.row_factory=sqlite3.Row; db.execute('PRAGMA query_only=ON'); db.execute('BEGIN')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        def rows(sql,args=()): return [dict(r) for r in db.execute(sql,args)]
        def count(table,where='',args=()): return db.execute('SELECT COUNT(*) FROM '+table+' '+where,args).fetchone()[0] if table in tables else None
        now=int(time.time()); email=q.get('email',[''])[0].strip().lower()[:254]; rid=q.get('request',[''])[0][:64]
        result={'registered_users':count('users'),'active_sessions':count('sessions','WHERE expires_at>?',(now,)), 'failed_requests_24h':count('request_diagnostics',"WHERE created_at>=? AND (status>=400 OR errors!='[]')",(now-86400,)), 'billing_orders':count('billing_orders'),'verified_revenue':None,'ai_cost':None}
        result['customers']=rows('SELECT u.id,u.email,u.email_verified,u.created_at,c.balance FROM users u LEFT JOIN credit_accounts c ON c.user_id=u.id WHERE (?=\'\' OR u.email=? OR u.id=?) ORDER BY u.created_at DESC LIMIT 100',(email,email,email))
        result['requests']=[]
        if 'request_diagnostics' in tables:
            result['requests']=rows("SELECT request_id,created_at,user_id,method,route,status,duration_ms,errors FROM request_diagnostics WHERE created_at>=? AND (?='' OR user_id IN (SELECT id FROM users WHERE email=? OR id=?)) AND (?='' OR request_id=?) AND (?=0 OR status>=400 OR errors!='[]') ORDER BY created_at DESC,rowid DESC LIMIT 100",(now-90*86400,email,email,email,rid,rid,int(q.get('errors',['0'])[0]=='1')))
            for r in result['requests']: r['errors']=json.loads(r['errors'])
        result['ai_usage']=rows("SELECT provider,outcome,COUNT(*) AS events,SUM(input_tokens) AS input_tokens,SUM(output_tokens) AS output_tokens FROM operational_events WHERE kind='ai' AND created_at>=? GROUP BY provider,outcome",(now-30*86400,)) if 'operational_events' in tables else []
        result['support']=rows("SELECT outcome,COUNT(*) AS events FROM operational_events WHERE kind='support' AND created_at>=? GROUP BY outcome",(now-30*86400,)) if 'operational_events' in tables else []
        result['jobs']=rows('SELECT state,COUNT(*) AS jobs FROM analysis_jobs GROUP BY state') if 'analysis_jobs' in tables else []
        return result

PAGE='<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>ResumePilot Administration</title><style>body{background:#0b1120;color:#e5edf9;font:15px system-ui;margin:0}main{max-width:1250px;margin:auto;padding:30px}header{display:flex;justify-content:space-between;align-items:center}h1{font-size:24px}h2{font-size:17px;margin-top:28px}small{color:#94a3b8}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}article,pre,.panel{background:#151e30;border:1px solid #26354c;border-radius:12px;padding:18px}strong{display:block;font-size:26px;margin-top:10px}input,button{background:#1c2b42;color:white;border:1px solid #39516e;border-radius:7px;padding:11px;margin:4px}button{cursor:pointer}table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:left;padding:12px;border-bottom:1px solid #26354c;overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}.scroll{overflow:auto} .bad{color:#fca5a5}.good{color:#86efac}</style></head><body><main><header><div><h1>ResumePilot AI | Administration</h1><small>Private operations console · read-only</small></div><form method="post" action="/logout"><button>Sign out</button></form></header><div id="status"></div><section id="cards"></section><h2>Customer & request search</h2><form id="search"><input id="email" placeholder="Exact email or customer ID"><input id="rid" placeholder="Request ID"><label><input type="checkbox" id="errors"> Errors only</label><button>Search / refresh</button></form><h2>Customers</h2><div class="panel scroll" id="customers"></div><h2>Request diagnostics</h2><div class="panel scroll" id="requests"></div><h2>AI usage · last 30 days</h2><div class="panel scroll" id="ai"></div><h2>Support delivery attempts · last 30 days</h2><div class="panel" id="support"></div><h2>Analysis jobs</h2><div class="panel" id="jobs"></div><h2>Pending integrations</h2><p>Verified revenue, exact AI costs, refunds, account changes, host metrics, alerts and backups are not connected.</p></main><script src="/ui.js"></script></body></html>'
JS="const el=id=>document.getElementById(id);function table(id,rows){const box=el(id);box.replaceChildren();if(!rows.length){box.textContent='No recorded data';return}const t=document.createElement('table'),head=t.insertRow();for(const k of Object.keys(rows[0])){const th=document.createElement('th');th.textContent=k;head.append(th)}for(const r of rows){const tr=t.insertRow();for(const [k,v] of Object.entries(r)){const td=tr.insertCell();td.textContent=k==='created_at'?new Date(v*1000).toLocaleString():typeof v==='object'?JSON.stringify(v,null,2):String(v??'Unavailable');if(k==='status')td.className=v>=400?'bad':'good';if(k==='errors'&&v.length){const d=document.createElement('details'),s=document.createElement('summary'),p=document.createElement('pre');s.textContent='Inspect stack frames';p.textContent=JSON.stringify(v,null,2);d.append(s,p);td.replaceChildren(d)}}}box.append(t)}async function load(){try{const q=new URLSearchParams({email:el('email').value,request:el('rid').value,errors:el('errors').checked?'1':'0'});const r=await fetch('/data?'+q);if(r.status===401){location.reload();return}if(!r.ok)throw Error();const d=await r.json();el('cards').replaceChildren();for(const k of ['registered_users','active_sessions','failed_requests_24h','billing_orders','verified_revenue','ai_cost']){const a=document.createElement('article'),s=document.createElement('small'),v=document.createElement('strong');s.textContent=k.replaceAll('_',' ');v.textContent=d[k]??'Unavailable';a.append(s,v);el('cards').append(a)}table('customers',d.customers);table('requests',d.requests);table('ai',d.ai_usage);table('support',d.support);table('jobs',d.jobs);el('status').textContent='Database reachable · '+new Date().toLocaleTimeString()}catch{el('status').textContent='Unable to load data. Check admin service.'}}el('search').onsubmit=e=>{e.preventDefault();load()};load();"
LOGIN='<html><meta charset="utf-8"><title>Private admin login</title><body style="background:#0b1120;color:white;font:18px system-ui;padding:10%"><h1>ResumePilot Admin</h1><form method="post" action="/login"><p><input type="password" name="password" placeholder="Admin password" required></p><p><input name="otp" placeholder="Authenticator code" required></p><button>Sign in</button></form></body></html>'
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
            try:return self.send_data(200,json.dumps(data(parse_qs(path.query))),'application/json')
            except Exception:return self.send_data(503,'{"error":"Database unavailable"}','application/json')
        return self.send_data(404)
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin') not in ('http://localhost:8081','http://127.0.0.1:8081'):return self.send_data(403)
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
