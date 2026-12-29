"""Opt-in single-job evidence processing; no automatic worker startup."""
import os
from app.ai_analysis import analyze_evidence
from app.worker_execution import execute_one, check_worker_lease
from app.worker_results import persist_success
from app.worker_partial import persist_outcomes
from app.openai_provider import ProviderError
from app.provider_cost import InputCostLimitError


class ProviderBatchFailed(RuntimeError):
    pass


def process_one(extract_text, *, transport=None, lease_seconds=3600, stop_on_provider_failure=False):
    if os.getenv('RESUMEPILOT_ENABLE_AI_WORKER') != '1' or os.getenv('RESUMEPILOT_ENABLE_OPENAI') != '1':
        raise RuntimeError('AI worker disabled.')
    if not callable(extract_text):
        raise TypeError('Text extractor required.')
    provider_failed = False
    def processor(requirements, uploads):
        nonlocal provider_failed
        outcomes = []
        for name, data in uploads:
            check_worker_lease()
            try:
                text = extract_text(name, data)
                if not isinstance(text, str) or not text.strip() or len(text) > 100000:
                    raise ValueError('Invalid extracted resume text.')
            except Exception:
                outcomes.append({'error': 'analysis_failed'})
                continue
            check_worker_lease()
            try:
                outcomes.append({'result': analyze_evidence(requirements, text, transport=transport)})
            except InputCostLimitError:
                outcomes.append({'error': 'analysis_failed'})
                continue
            except (ProviderError, ValueError):
                provider_failed = True
                # Stop contacting the provider after a failure; no automatic retries.
                outcomes.append({'error': 'analysis_failed'})
                outcomes.extend({'error': 'analysis_failed'} for _ in range(len(uploads)-len(outcomes)))
                break
        return outcomes
    outcome = execute_one(processor, lease_seconds=lease_seconds)
    if outcome is None:
        return False
    claim, results = outcome
    if all("result" in item for item in results):
        settled = persist_success(claim, [item["result"] for item in results])
    else:
        settled = persist_outcomes(claim, results)
    if not settled:
        raise RuntimeError('Worker settlement rejected.')
    from app.post_completion import synchronize_completed
    synchronize_completed(claim)
    if stop_on_provider_failure and provider_failed:
        raise ProviderBatchFailed('Provider failed; worker paused after settlement.')
    return True
