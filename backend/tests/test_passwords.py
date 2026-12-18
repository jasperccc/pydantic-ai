from app.utils.passwords import hash_password, verify_password


def test_hash_and_verify_password():
    stored = hash_password("correct horse battery")
    assert stored.startswith("scrypt$")
    assert stored != "correct horse battery"
    assert verify_password("correct horse battery", stored) is True
    assert verify_password("wrong password", stored) is False


def test_hashes_use_random_salt():
    assert hash_password("same-password") != hash_password("same-password")


def test_verify_rejects_malformed_hash():
    assert verify_password("anything", "not-a-valid-hash") is False
    assert verify_password("anything", "md5$1$2$3$c2FsdA$ZGlnZXN0") is False
