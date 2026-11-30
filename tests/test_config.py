from ghost.config import DEFAULT_MODEL


def test_default_model_is_configured():
    assert DEFAULT_MODEL
    assert "/" in DEFAULT_MODEL
