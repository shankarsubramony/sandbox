from libs.auth.api_key import hash_api_key


def test_hash_api_key_deterministic():
    assert hash_api_key("dev-provider-key") == hash_api_key("dev-provider-key")
    assert hash_api_key("a") != hash_api_key("b")
