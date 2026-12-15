# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Chat history and companion looks: private to each user."""

import pytest
from pydantic import ValidationError

from src.assistant.application import conversations
from src.assistant.application.conversation_dto import ConversationIn
from src.assistant.application.look_dto import LookIo
from src.assistant.domain.look import Look
from src.assistant.infrastructure.sql_conversations import SqlConversations
from src.assistant.infrastructure.sql_looks import SqlLooks

MESSAGE = [{"id": "m1", "role": "user", "content": "hi"}]


def test_conversations_are_private_and_capped(v1_db):
    store = SqlConversations(v1_db)
    for n in range(9):
        conversations.save_conversation(store, 1, f"c{n}", f"chat {n}", MESSAGE)
    conversations.save_conversation(store, 2, "c0", "theirs", MESSAGE)
    mine = conversations.list_conversations(store, 1)
    assert [c.id for c in mine] == [f"c{n}" for n in range(8, 1, -1)]  # newest 7 kept
    assert conversations.get_conversation(store, 2, "c0").title == "theirs"
    with pytest.raises(LookupError):
        conversations.get_conversation(store, 2, "c5")
    with pytest.raises(LookupError):
        conversations.delete_conversation(store, 2, "c5")
    conversations.delete_conversation(store, 1, "c5")
    assert len(conversations.list_conversations(store, 1)) == 6


def test_saving_again_replaces(v1_db):
    store = SqlConversations(v1_db)
    conversations.save_conversation(store, 1, "c", "first", MESSAGE)
    conversations.save_conversation(store, 1, "c", "second", MESSAGE * 2)
    found = conversations.get_conversation(store, 1, "c")
    assert found.title == "second" and len(found.messages) == 2


def test_conversation_size_caps():
    with pytest.raises(ValidationError):
        ConversationIn(title="t", messages=[{"id": "m", "role": "system", "content": "x"}])
    with pytest.raises(ValidationError):
        ConversationIn(
            title="t",
            messages=[{"id": f"m{i}", "role": "user", "content": "x" * 16_000} for i in range(13)],
        )


def test_looks_default_and_per_user(v1_db):
    looks = SqlLooks(v1_db)
    assert looks.get(1) == Look()
    looks.put(1, LookIo(avatar="mint").look())
    assert looks.get(1) == Look("mint") and looks.get(2) == Look()
    looks.put(1, Look("purple"))
    assert looks.get(1) == Look("purple")


def test_a_retired_mascot_body_reads_as_the_default(v1_db):
    from src.assistant.infrastructure.models import LookRow

    v1_db.add(LookRow(user_id=3, type="pill", color="#aabbcc"))
    v1_db.commit()
    assert SqlLooks(v1_db).get(3) == Look()


def test_look_avatar_is_checked():
    with pytest.raises(ValidationError):
        LookIo(avatar="dragon")
    # An older client sends the retired fields: they are ignored, the default stands.
    assert LookIo.model_validate({"type": "cat", "color": "theme"}).look() == Look()


def test_old_look_rows_gain_wear_columns(blank):
    from sqlalchemy import text

    from src.assistant.infrastructure.look_migration import add_look_wear_columns

    with blank.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE assistant_looks (user_id INTEGER PRIMARY KEY, type VARCHAR(20), color VARCHAR(7))"
            )
        )
        conn.execute(text("INSERT INTO assistant_looks VALUES (1, 'cat', 'theme')"))
        add_look_wear_columns(conn)
        add_look_wear_columns(conn)  # idempotent: a second boot finds them there
        row = conn.execute(text("SELECT finish, accessory FROM assistant_looks")).one()
    assert tuple(row) == ("flat", "none")
