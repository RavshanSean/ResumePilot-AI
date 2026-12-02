"""Opt-in owner-scoped history and review endpoints."""
import os
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, StrictInt
from app.auth import current_user
from app.analysis_history import list_history, read_history
from app.candidate_folders import list_folder, set_review_category
from app.saved_resumes import list_saved_resumes

router = APIRouter(prefix='/api/library', tags=['library'])


def enabled():
    if os.getenv('RESUMEPILOT_ENABLE_LIBRARY') != '1':
        raise HTTPException(503, 'Library disabled.')


@router.get('/history')
def history(limit: int = Query(50, ge=1, le=100), before_time: int | None = None, before_id: str | None = None, user=Depends(current_user)):
    enabled()
    if (before_time is None) != (before_id is None):
        raise HTTPException(400, 'Incomplete cursor.')
    return list_history(user['id'], limit=limit, before=None if before_time is None else (before_time, before_id))


@router.get('/history/{request_id}')
def detail(request_id: str, user=Depends(current_user)):
    enabled()
    try:
        return read_history(user['id'], request_id)
    except LookupError:
        raise HTTPException(404, 'Analysis unavailable.') from None


@router.get('/folders')
def folder(category: str, limit: int = Query(50, ge=1, le=100), after_id: str | None = None, after_position: int | None = None, user=Depends(current_user)):
    enabled()
    if (after_id is None) != (after_position is None):
        raise HTTPException(400, 'Incomplete cursor.')
    try:
        return list_folder(user['id'], category, limit=limit, after=None if after_id is None else (after_id, after_position))
    except ValueError:
        raise HTTPException(400, 'Invalid folder or cursor.') from None


class Review(BaseModel):
    request_id: str
    position: StrictInt
    category: str


@router.post('/folders/review')
def review(body: Review, user=Depends(current_user)):
    enabled()
    try:
        set_review_category(user['id'], body.request_id, body.position, body.category)
    except LookupError:
        raise HTTPException(404, 'Analysis unavailable.') from None
    except ValueError:
        raise HTTPException(400, 'Invalid review entry.') from None
    return {'updated': True}


@router.get('/originals')
def originals(after: str = '', limit: int = Query(100, ge=1, le=200), user=Depends(current_user)):
    enabled()
    if os.getenv('RESUMEPILOT_ENABLE_SAVED_RESUMES') != '1':
        raise HTTPException(503, 'Saved resumes disabled.')
    return {'items': list_saved_resumes(user['id'], after=after, limit=limit)}
