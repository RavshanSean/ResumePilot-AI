import pytest
from app.worker_extraction import extract_text
from app.upload_security import validate_resume_upload

@pytest.mark.parametrize("name,data", [("fake.pdf", b"not pdf"), ("fake.docx", b"not zip"), ("../resume.pdf", b"%PDF-1.7")])
def test_worker_rejects_invalid_upload(name, data):
    with pytest.raises(ValueError):
        extract_text(name, data)

@pytest.mark.parametrize("name,data", [("fake.pdf", b"not pdf"), ("fake.docx", b"not zip")])
def test_shared_validator_rejects_disguised_files(name, data):
    with pytest.raises(ValueError):
        validate_resume_upload(name, data)
