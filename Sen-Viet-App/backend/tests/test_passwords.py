from app.auth.passwords import burn_hash, hash_password, verify_password


def test_hash_and_verify():
    hashed = hash_password("mat-khau-1")
    assert hashed != "mat-khau-1" and hashed.startswith("$argon2id$")
    assert verify_password(hashed, "mat-khau-1") is True
    assert verify_password(hashed, "sai") is False


def test_hashes_use_unique_salt():
    assert hash_password("x" * 8) != hash_password("x" * 8)


def test_verify_rejects_garbage_hash():
    assert verify_password("not-a-hash", "mat-khau-1") is False


def test_burn_hash_does_not_raise():
    burn_hash("bat-ky-gi")
