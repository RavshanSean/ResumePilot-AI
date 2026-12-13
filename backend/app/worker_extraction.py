"""Bounded text extraction for opt-in worker; no automatic startup."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import fitz
from docx import Document
from app.ai_worker import process_one


def extract_text(filename, data):
    from app.parser_client import remote_extract
    return remote_extract(filename, data, worker=True)


def process_one_resume_job(*, transport=None):
    return process_one(extract_text, transport=transport)
