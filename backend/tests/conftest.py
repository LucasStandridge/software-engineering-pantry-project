from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest


"""Shared test setup: a fake Supabase so tests never hit the network."""


USER_A = "00000000-0000-0000-0000-000000000001"
USER_B = "00000000-0000-0000-0000-000000000002"
TOKENS = {"token-a": USER_A, "token-b": USER_B}


def _fake_create_client(url, key):
    client = MagicMock()

    def get_user(token):
        if token not in TOKENS:
            raise Exception("invalid token")
        return SimpleNamespace(user=SimpleNamespace(id=TOKENS[token]))

    client.auth.get_user.side_effect = get_user
    return client


@pytest.fixture(autouse=True)
def fake_supabase():
    with patch("backend.auth.create_client", _fake_create_client):
        yield