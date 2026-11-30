"""Validate evidence-only AI output before downstream integration."""


def validate_evidence(result, resume_text):
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError('Invalid resume text.')
    if type(result) is not dict or set(result) != {'evidence'}:
        raise ValueError('Unexpected response fields.')
    evidence = result['evidence']
    if type(evidence) is not list or len(evidence) > 50:
        raise ValueError('Invalid evidence list.')
    clean = []
    for item in evidence:
        if type(item) is not dict or set(item) != {'requirement', 'quote'}:
            raise ValueError('Invalid evidence item.')
        requirement, quote = item['requirement'], item['quote']
        if type(requirement) is not str or not requirement.strip() or len(requirement) > 500:
            raise ValueError('Invalid requirement.')
        if type(quote) is not str or not quote.strip() or len(quote) > 1000 or quote not in resume_text:
            raise ValueError('Evidence must appear in resume text.')
        clean.append({'requirement': requirement, 'quote': quote})
    return {'evidence': clean}
