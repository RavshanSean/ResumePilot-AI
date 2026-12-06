from app.storage_security import storage_issues


def test_private_storage(tmp_path):
    root = tmp_path.resolve() / 'private'
    root.mkdir(mode=0o700)
    db = root / 'app.db'
    db.touch(mode=0o600)
    env = {'RESUMEPILOT_DATABASE': str(db), 'RESUMEPILOT_TEMP_STORAGE': str(root)}
    assert storage_issues(env) == []
    db.chmod(0o644)
    assert storage_issues(env)
    db.chmod(0o600)
    root.chmod(0o755)
    assert storage_issues(env)


def test_symlink_and_missing(tmp_path):
    root = tmp_path.resolve() / 'private'
    root.mkdir(mode=0o700)
    link = root / 'link'
    link.symlink_to(root, target_is_directory=True)
    assert storage_issues({'RESUMEPILOT_DATABASE': str(root / 'app.db'), 'RESUMEPILOT_TEMP_STORAGE': str(link)})
    assert storage_issues({})
