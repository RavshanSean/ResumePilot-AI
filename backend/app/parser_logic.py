import io
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import fitz
import pymupdf
from docx import Document
MAX_SIZE=10*1024*1024
MAX_PDF_PAGES=100
MAX_EXTRACTED_CHARS=100000

def parse_resume(filename: str, data: bytes) -> str:
    """Extract readable text from a PDF or DOCX resume."""

    extension = Path(filename).suffix.lower()

    if extension not in {".pdf", ".docx"}:
        raise ValueError("Only PDF and DOCX files are supported.")

    if not data or len(data) > MAX_SIZE:
        raise ValueError(
            "Files must be nonempty and no larger than 10 MB."
        )

    try:
        if extension == ".pdf":
            with pymupdf.open(stream=data, filetype="pdf") as document:
                if document.needs_pass:
                    raise ValueError("Password-protected PDFs are not supported.")
                if len(document) > MAX_PDF_PAGES:
                    raise ValueError("PDF has too many pages (maximum 100).")
                chunks = []
                total = 0
                for page in document:
                    text = page.get_text()
                    total += len(text) + 1
                    if total > MAX_EXTRACTED_CHARS:
                        raise ValueError("Resume text exceeds the 100,000-character limit.")
                    chunks.append(text)
                result = "\n".join(chunks)
        else:
            document = Document(io.BytesIO(data))
            chunks = []
            total = 0
            # Do not accumulate unbounded extracted text from compressed DOCX files.
            for paragraph in document.paragraphs:
                text = paragraph.text
                total += len(text) + 1
                if total > MAX_EXTRACTED_CHARS:
                    raise ValueError("Resume text exceeds the 100,000-character limit.")
                chunks.append(text)
            for table in document.tables:
                for row in table.rows:
                    text = " ".join(cell.text for cell in row.cells)
                    total += len(text) + 1
                    if total > MAX_EXTRACTED_CHARS:
                        raise ValueError("Resume text exceeds the 100,000-character limit.")
                    chunks.append(text)
            result = "\n".join(chunks)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "Unable to read this document. "
            "Check that it is a valid, unencrypted PDF or DOCX."
        ) from exc

    if not result.strip():
        raise ValueError(
            "No readable text found. "
            "Scanned PDFs require OCR, which is not available yet."
        )

    return result.strip()


def extract_text(filename, data):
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

