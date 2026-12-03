import pytest

from ghost.database import ConversationStore


def test_conversations_are_private_and_persistent(tmp_path):
    db_path = tmp_path / "ghost-test.sqlite3"
    url = f"sqlite:///{db_path}"
    store = ConversationStore(url)
    store.initialize()

    alice = store.create_user("ALICE@example.com", "hashed-password-a")
    bob = store.create_user("bob@example.com", "hashed-password-b")
    conversation = store.create_conversation(alice, "Mes cours")
    store.add_message(alice, conversation, "user", "Bonjour GHOST")
    store.add_message(alice, conversation, "assistant", "Bonjour !")

    assert store.get_messages(alice, conversation) == [
        {"role": "user", "content": "Bonjour GHOST"},
        {"role": "assistant", "content": "Bonjour !"},
    ]
    assert store.list_conversations(alice)[0]["title"] == "Bonjour GHOST"
    with pytest.raises(LookupError):
        store.get_messages(bob, conversation)
    with pytest.raises(LookupError):
        store.delete_conversation(bob, conversation)

    store.close()
    reopened = ConversationStore(url)
    assert len(reopened.get_messages(alice, conversation)) == 2
    reopened.close()


def test_database_url_is_required():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        ConversationStore("")
