"""Security regression tests for uploaded resume data."""
import io
import zipfile
import pytest
from app.upload_security import validate_resume_upload


def make_docx(parts=None, *, compression=zipfile.ZIP_DEFLATED):
    files = {'[Content_Types].xml': b'<Types/>', 'word/document.xml': b'<w:document/>'}
    if parts:
        files.update(parts)
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=compression) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return out.getvalue()


def test_valid_pdf_signature():
    validate_resume_upload('resume.PDF', b'%PDF-1.7\nexample')


def test_valid_docx_archive():
    validate_resume_upload('resume.docx', make_docx())


@pytest.mark.parametrize('filename,data', [
    ('../../resume.pdf', b'%PDF-1.7'),
    ('folder\\resume.pdf', b'%PDF-1.7'),
    ('resume.pdf', b'PK\x03\x04not-pdf'),
    ('resume.docx', b'%PDF-1.7'),
    ('resume.docx', b'PK\x03\x04broken'),
    ('resume.docm', b'%PDF-1.7'),
    ('resume.pdf', b''),
    ('resume.pdf', b'%PDF-1.7' + b'x' * (10 * 1024 * 1024)),
])
def test_reject_wrong_type_or_unsafe_name(filename, data):
    with pytest.raises(ValueError):
        validate_resume_upload(filename, data)


@pytest.mark.parametrize('part', [
    '../outside.xml', 'word/embeddings/obj1.bin',
    'word/activeX/activeX1.xml', 'word/vbaProject.bin',
    'word/media/evil.exe',
])
def test_reject_dangerous_archive_parts(part):
    with pytest.raises(ValueError):
        validate_resume_upload('resume.docx', make_docx({part: b'X'}))


def test_reject_compression_bomb():
    with pytest.raises(ValueError, match='compression|decompression'):
        validate_resume_upload('resume.docx', make_docx({'word/large.xml': b'A' * 2_000_000}))


def test_reject_missing_document_parts():
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr('hello.txt', 'hi')
    with pytest.raises(ValueError):
        validate_resume_upload('resume.docx', out.getvalue())


def test_reject_duplicate_members():
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr('[Content_Types].xml', 'x')
        z.writestr('word/document.xml', 'x')
        z.writestr('word/document.xml', 'x')
    with pytest.raises(ValueError):
        validate_resume_upload('resume.docx', out.getvalue())
