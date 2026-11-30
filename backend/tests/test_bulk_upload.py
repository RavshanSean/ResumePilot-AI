import pytest
from app.bulk_upload import plan_chunks, MAX_FILE_BYTES, MAX_CHUNK_BYTES


@pytest.mark.parametrize('count', [1, 30, 31, 1001, 10000])
def test_complete_ordered_coverage(count):
    sizes = [1024] * count
    chunks = plan_chunks(sizes)
    assert [i for a, b in chunks for i in range(a, b)] == list(range(count))
    assert all(0 < b-a <= 30 for a, b in chunks)


def test_byte_budget():
    sizes = [MAX_FILE_BYTES] * 1001
    chunks = plan_chunks(sizes)
    assert all(sum(sizes[a:b]) <= MAX_CHUNK_BYTES for a, b in chunks)
    assert sum(b-a for a,b in chunks) == len(sizes)


@pytest.mark.parametrize('sizes', [[], [0], [True], [-1], [MAX_FILE_BYTES+1], [1]*10001])
def test_invalid_sizes(sizes):
    with pytest.raises(ValueError):
        plan_chunks(sizes)
