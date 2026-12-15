from app import storage_inventory as inv
from app import temporary_storage as storage
from test_storage_maintenance import lifecycle, environment


def test_inventory_preserves_files(lifecycle):
    _, uid, _, _ = lifecycle
    fid = storage.store_resume(uid, "a.pdf", b"synthetic")
    root = storage.storage_root()
    orphan = root / ("a"*48 + ".upload")
    orphan.write_bytes(b"synthetic orphan")
    import os
    os.utime(orphan, (1,1))
    result = inv.inventory("local")
    assert result["live"] == 1
    assert result["orphan_candidates"] == 1
    assert orphan.exists()
    assert inv.snapshot()["live"]["local"]["bytes"] == 9
    storage.delete_resume(uid,fid)
    assert inv.inventory("local")["pending"] == 1


def test_inventory_limit(lifecycle):
    root = storage.storage_root()
    for c in "ab":
        (root / (c*48 + ".upload")).write_bytes(b"x")
    result = inv.inventory("local",limit=1)
    assert result["scanned"] == 1
    assert result["truncated"]
