"""Bounded logical upload planning; no HTTP or storage integration yet."""
MAX_LOGICAL_FILES = 10000
MAX_CHUNK_FILES = 30
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_CHUNK_BYTES = 32 * 1024 * 1024


def plan_chunks(sizes):
    """Return half-open position ranges without reading any file contents."""
    if not isinstance(sizes, (list, tuple)) or not 1 <= len(sizes) <= MAX_LOGICAL_FILES:
        raise ValueError('Invalid logical upload count.')
    if any(type(n) is not int or not 1 <= n <= MAX_FILE_BYTES for n in sizes):
        raise ValueError('Invalid file size.')
    chunks = []
    start = total = 0
    for i, size in enumerate(sizes):
        if i - start >= MAX_CHUNK_FILES or total + size > MAX_CHUNK_BYTES:
            chunks.append((start, i))
            start, total = i, 0
        total += size
    chunks.append((start, len(sizes)))
    return chunks
