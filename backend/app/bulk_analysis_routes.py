"""Experimental authenticated scheduling and progress endpoints."""
import os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.auth import current_user
from app.bulk_scheduler import schedule_bulk
from app.bulk_progress import bulk_progress

router = APIRouter(prefix='/api/bulk', tags=['bulk-analysis'])

class AnalysisRequest(BaseModel):
    requirements: str = Field(min_length=1, max_length=20000)


def enabled():
    if os.getenv('RESUMEPILOT_ENABLE_BULK_UPLOAD') != '1' or os.getenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER') != '1':
        raise HTTPException(503, 'Bulk analysis disabled.')


@router.post('/sessions/{session_id}/schedule', status_code=202)
def schedule(session_id: str, body: AnalysisRequest, user=Depends(current_user)):
    enabled()
    try:
        ids = schedule_bulk(user['id'], session_id, body.requirements)
    except LookupError:
        raise HTTPException(404, 'Session unavailable.') from None
    except ValueError:
        raise HTTPException(400, 'Invalid or incomplete upload. Check progress before retrying.') from None
    return {'newly_scheduled_chunks': len(ids)}


@router.post('/sessions/{session_id}/progress')
def progress(session_id: str, body: AnalysisRequest, user=Depends(current_user)):
    enabled()
    try:
        return bulk_progress(user['id'], session_id, body.requirements)
    except LookupError:
        raise HTTPException(404, 'Session unavailable.') from None
    except ValueError:
        raise HTTPException(400, 'Invalid requirements.') from None
