"""No paid requests; verify multi-connection claims and the shared budget."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from app.auth import connection
from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.credits import balance, ensure_account
from app.job_queue import claim_staged_job, stage_job_inputs
from app.worker_recovery import recover_abandoned_jobs
from app.provider_budget import reserve_provider_attempt

assert os.environ['POSTGRES_DB'].startswith('rp_worker_test_')
now = int(time.time())
with connection() as db:
    assert db.execute('SELECT current_database()').fetchone()[0] == os.environ['POSTGRES_DB']
    assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0
    for uid in ('synthetic-worker-a','synthetic-worker-b'):
        db.execute('INSERT INTO users(id,email,password_hash,created_at) VALUES(?,?,?,?)',
            (uid,uid+'@example.invalid','synthetic',now))
        ensure_account(db,uid)
        db.execute('UPDATE credit_accounts SET balance=100 WHERE user_id=?',(uid,))
uploads = [('cv.pdf',b'synthetic resume')]
for uid in ('synthetic-worker-a','synthetic-worker-b'):
    for i in range(20):
        rid = f'job-{i}'
        claim_and_reserve(uid,rid,fingerprint_batch('Python',uploads),1)
        stage_job_inputs(uid,rid,'Python',uploads,now=now,ttl_seconds=600)
def claim(_):
    return claim_staged_job(lease_seconds=10,now=now+1)
with ThreadPoolExecutor(max_workers=8) as pool:
    claims = [x for x in pool.map(claim,range(50)) if x]
assert len(claims) == 40
assert len({(x['user_id'],x['request_id']) for x in claims}) == 40
assert recover_abandoned_jobs(now=now+10) == {'interrupted':0,'refunded':0}
assert recover_abandoned_jobs(now=now+11) == {'interrupted':40,'refunded':40}
assert recover_abandoned_jobs(now=now+12) == {'interrupted':0,'refunded':0}
assert balance('synthetic-worker-a') == balance('synthetic-worker-b') == 100
print('PASS: 40 PostgreSQL jobs, 8 concurrent claimers, no duplicate claims, exact recovery')
os.environ.update(RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT='3',RESUMEPILOT_BUDGET_MODEL='synthetic',
    RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD='10',RESUMEPILOT_OPENAI_DAILY_MICROUSD='1000',
    RESUMEPILOT_OPENAI_MONTHLY_MICROUSD='1000',RESUMEPILOT_PAID_AI_STOP='0')
def attempt(_):
    try:
        reserve_provider_attempt({'model':'synthetic'})
        return True
    except RuntimeError as exc:
        if 'exhausted' not in str(exc): raise
        return False
with ThreadPoolExecutor(max_workers=8) as pool:
    assert sum(pool.map(attempt,range(16))) == 3
print('PASS: PostgreSQL shared budget concurrency; zero provider calls')
