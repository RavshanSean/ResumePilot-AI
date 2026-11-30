"""Evidence-only provider integration; not enabled in the worker."""
from app.openai_provider import analyze_json
from app.ai_response import validate_evidence


def analyze_evidence(requirements, resume_text, *, transport=None):
    result = analyze_json(requirements, resume_text, transport=transport)
    clean = validate_evidence(result, resume_text)
    for item in clean['evidence']:
        if item['requirement'] not in requirements:
            raise ValueError('Requirement must appear in job requirements.')
    return clean
