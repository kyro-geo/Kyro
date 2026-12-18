"""Refresh tokens are encrypted at rest, bound to their brand, and keys can be rotated (D-052)."""

from uuid import uuid4

import pytest
from kyro_api.google.tokens import TokenBox, TokenKeyError, TokenUnreadableError, new_key

TOKEN = "1//refresh-token-made-up-for-tests"  # noqa: S105


def test_a_token_comes_back_only_for_its_own_brand() -> None:
    box = TokenBox(f"k1:{new_key()}")
    brand = uuid4()
    key_id, sealed = box.seal(brand, TOKEN)
    assert key_id == "k1"
    assert TOKEN.encode() not in sealed
    assert box.open(brand, key_id, sealed) == TOKEN
    with pytest.raises(TokenUnreadableError):
        box.open(uuid4(), key_id, sealed)


def test_each_seal_uses_a_new_nonce() -> None:
    box = TokenBox(f"k1:{new_key()}")
    brand = uuid4()
    assert box.seal(brand, TOKEN)[1] != box.seal(brand, TOKEN)[1]


def test_a_changed_byte_is_refused() -> None:
    box = TokenBox(f"k1:{new_key()}")
    brand = uuid4()
    _, sealed = box.seal(brand, TOKEN)
    broken = sealed[:-1] + bytes([sealed[-1] ^ 1])
    with pytest.raises(TokenUnreadableError):
        box.open(brand, "k1", broken)
    with pytest.raises(TokenUnreadableError):
        box.open(brand, "k1", sealed[:12])


def test_rotation_new_key_first_old_key_still_opens() -> None:
    old, new = new_key(), new_key()
    brand = uuid4()
    key_id, sealed = TokenBox(f"old:{old}").seal(brand, TOKEN)
    rotated = TokenBox(f"new:{new},old:{old}")
    assert rotated.open(brand, key_id, sealed) == TOKEN
    assert not rotated.is_current(key_id)
    assert rotated.seal(brand, TOKEN)[0] == "new"
    with pytest.raises(TokenUnreadableError):
        TokenBox(f"new:{new}").open(brand, key_id, sealed)


@pytest.mark.parametrize(
    "keys",
    ["", " , ", "no-separator", ":abc", "k1:not-base64!!", "k1:c2hvcnQ=", "k:{k},k:{k}"],
)
def test_bad_configuration_is_refused_without_echoing_it(keys: str) -> None:
    keys = keys.format(k=new_key())
    with pytest.raises(TokenKeyError) as caught:
        TokenBox(keys)
    secret = keys.partition(":")[2]
    assert not secret or secret not in str(caught.value)
