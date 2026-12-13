"""Opt-in authenticated bulk upload endpoints; no analysis or billing."""
import os
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, StrictInt, Field
from starlette.concurrency import run_in_threadpool
from app.auth import current_user
from app.bulk_sessions import create_session, initialize_bulk_sessions
from app.bulk_storage import store_chunk
from app.bulk_completion import upload_status
from app.bulk_upload import MAX_CHUNK_BYTES, MAX_FILE_BYTES

router = APIRouter(prefix='/api/bulk', tags=['bulk'])

class Manifest(BaseModel):
    sizes: list[StrictInt] = Field(min_length=1, max_length=10000)


def enabled():
    if os.getenv('RESUMEPILOT_ENABLE_BULK_UPLOAD') != '1':
        raise HTTPException(503, 'Bulk upload disabled.')


@router.post('/sessions', status_code=201)
def start(body: Manifest, user=Depends(current_user)):
    enabled()
    try:
        return create_session(user['id'], body.sizes)
    except ValueError:
        raise HTTPException(400, 'Invalid upload manifest.') from None


@router.get('/sessions/{session_id}')
def status(session_id: str, user=Depends(current_user)):
    enabled()
    initialize_bulk_sessions()
    try:
        return upload_status(user['id'], session_id)
    except LookupError:
        raise HTTPException(404, 'Session unavailable.') from None


@router.post('/sessions/{session_id}/chunks/{index}', status_code=201)
async def chunk(session_id: str, index: int, files: list[UploadFile] = File(...), user=Depends(current_user)):
    uploads = []
    total = 0
    try:
        enabled()
        if not 1 <= len(files) <= 30:
            raise HTTPException(400, 'Invalid chunk count.')
        for f in files:
            data = await f.read(min(MAX_FILE_BYTES, MAX_CHUNK_BYTES-total)+1)
            total += len(data)
            if not data or len(data)>MAX_FILE_BYTES or total>MAX_CHUNK_BYTES:
                raise HTTPException(413, 'Chunk size exceeded.')
            uploads.append((f.filename or '', data))
        try:
            from app.upload_security import validate_resume_upload
            for name, data in uploads:
                await run_in_threadpool(validate_resume_upload, name, data)
            ids = await run_in_threadpool(store_chunk, user['id'], session_id, index, uploads)
        except LookupError:
            raise HTTPException(404, 'Session unavailable.') from None
        except ValueError:
            raise HTTPException(400, 'Invalid or duplicate chunk.') from None
        return {'uploaded_count': len(ids)}
    finally:
        for f in files:
            await f.close()
