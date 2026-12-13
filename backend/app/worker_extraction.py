"""Bounded text extraction for opt-in worker; no automatic startup."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import fitz
from docx import Document
from app.ai_worker import process_one


def extract_text(filename, data):
    from app.upload_security import validate_resume_upload
    validate_resume_upload(filename, data)
    if not isinstance(data, bytes) or not 0 < len(data) <= 10 * 1024 * 1024:
        raise ValueError('Invalid resume size.')
    suffix = Path(filename).suffix.lower()
    parts = []
    total = 0
    def append(text):
        nonlocal total
        total += len(text) + 1
        if total > 100000:
            raise ValueError('Resume text exceeds limit.')
        parts.append(text)
    if suffix == '.pdf':
        with fitz.open(stream=data, filetype='pdf') as doc:
            if doc.needs_pass or len(doc) > 100:
                raise ValueError('Unsupported PDF.')
            for page in doc:
                append(page.get_text())
    elif suffix == '.docx':
        with ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(i.file_size for i in entries) > 50 * 1024 * 1024:
                raise ValueError('DOCX expansion exceeds limit.')
        doc = Document(BytesIO(data))
        for paragraph in doc.paragraphs:
            append(paragraph.text)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    append(cell.text)
    else:
        raise ValueError('Unsupported resume format.')
    text = '\n'.join(parts).strip()
    if not text:
        raise ValueError('No extractable resume text.')
    return text


def process_one_resume_job(*, transport=None):
    return process_one(extract_text, transport=transport)
