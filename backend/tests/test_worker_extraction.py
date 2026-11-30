from io import BytesIO
import fitz
import pytest
from docx import Document
from app import worker_extraction as extraction


def test_pdf():
    with fitz.open() as doc:
        doc.new_page().insert_text((72, 72), 'Python engineer')
        data = doc.tobytes()
    assert 'Python engineer' in extraction.extract_text('cv.pdf', data)


def test_docx():
    doc = Document()
    doc.add_paragraph('Python engineer')
    doc.add_table(rows=1, cols=1).cell(0, 0).text = 'SQL'
    stream = BytesIO()
    doc.save(stream)
    result = extraction.extract_text('cv.docx', stream.getvalue())
    assert 'Python engineer' in result and 'SQL' in result


@pytest.mark.parametrize('name,data', [('cv.txt', b'text'), ('cv.pdf', b'')])
def test_invalid(name, data):
    with pytest.raises(ValueError):
        extraction.extract_text(name, data)


def test_worker_wiring(monkeypatch):
    monkeypatch.setattr(extraction, 'process_one', lambda fn, **kw: fn is extraction.extract_text)
    assert extraction.process_one_resume_job() is True
