import json
import pytest
from app.auth import connection
from app.candidate_folders import set_review_category, list_folder
from test_async_failure_recovery import environment


def test_folder_pagination_and_ownership(environment):
    client, uid, headers, tmp = environment
    with connection() as db:
        db.executemany("INSERT INTO analysis_batches(user_id,request_id,fingerprint,state,response_json,created_at,completed_at) VALUES(?,?,?,'completed',?,1,2)", [(uid,f'job-{i:04}', 'test',json.dumps([{'evidence':[]}]*30)) for i in range(68)])
    for i in range(68):
        for p in range(30):
            set_review_category(uid,f'job-{i:04}',p,'Review First' if i<34 else 'Needs Review')
    for category in ('Review First','Needs Review'):
        cursor=None
        seen=set()
        while True:
            page=list_folder(uid,category,limit=100,after=cursor)
            for item in page['items']:
                key=(item['request_id'],item['position'])
                assert key not in seen
                seen.add(key)
            cursor=page['next_cursor']
            if cursor is None: break
        assert len(seen)==1020
        assert list_folder('other',category)['items']==[]
    with pytest.raises(LookupError):
        set_review_category('other','job-0000',0,'Needs Review')
    set_review_category(uid,'job-0000',0,'Needs Review')
    assert list_folder(uid,'Review First',limit=1)['items'][0]['position']==1


def test_invalid_page():
    with pytest.raises(ValueError):
        list_folder('owner','Review First',limit=101)
