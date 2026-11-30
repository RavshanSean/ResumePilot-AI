import pytest
from app.ai_response import validate_evidence


def test_valid_evidence():
    result = {'evidence': [{'requirement': 'Python', 'quote': 'Built Python APIs'}]}
    assert validate_evidence(result, 'Built Python APIs') == result
    assert validate_evidence({'evidence': []}, 'Resume') == {'evidence': []}


@pytest.mark.parametrize('result', [None, [], {}, {'evidence': [], 'reject': True},
    {'evidence': 'Python'}, {'evidence': [{'requirement': 'Python', 'quote': 'invented'}]},
    {'evidence': [{'requirement': 'Python', 'quote': ''}]},
    {'evidence': [{'requirement': True, 'quote': 'Python'}]},
    {'evidence': [{'requirement': 'Python', 'quote': 'Python', 'score': 100}]},
    {'evidence': [{'requirement': 'Python', 'quote': 'Python'}] * 51}])
def test_invalid_evidence(result):
    with pytest.raises(ValueError):
        validate_evidence(result, 'Python')
