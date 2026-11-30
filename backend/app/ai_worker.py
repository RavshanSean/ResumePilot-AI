"""Opt-in single-job evidence processing; no automatic worker startup."""
import os
from app.ai_analysis import analyze_evidence
from app.worker_execution import execute_one
from app.worker_results import persist_success


def process_one(extract_text, *, transport=None):
    if os.getenv('RESUMEPILOT_ENABLE_AI_WORKER') != '1' or os.getenv('RESUMEPILOT_ENABLE_OPENAI') != '1':
        raise RuntimeError('AI worker disabled.')
    if not callable(extract_text):
        raise TypeError('Text extractor required.')
    def processor(requirements, uploads):
        # Extract all inputs before contacting the provider.
        texts = [extract_text(name, data) for name, data in uploads]
        if any(not isinstance(t, str) or not t.strip() or len(t) > 100000 for t in texts):
            raise ValueError('Invalid extracted resume text.')
        return [analyze_evidence(requirements, t, transport=transport) for t in texts]
    outcome = execute_one(processor, lease_seconds=3600)
    if outcome is None:
        return False
    claim, results = outcome
    if not persist_success(claim, results):
        raise RuntimeError('Worker settlement rejected.')
    return True
