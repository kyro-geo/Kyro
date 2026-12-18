"""Encryption of Google refresh tokens at rest (D-052).

AES-256-GCM with a key that is never in the database. The brand's ID is bound to each ciphertext
as associated data, so a token copied to another brand's row cannot be decrypted. Each ciphertext
names its key, so a new key can be added first and the old one removed once nothing uses it.
"""

import base64
import binascii
import secrets
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12
KEY_BYTES = 32


class TokenKeyError(ValueError):
    """The configured keys are malformed. The message never contains a key."""


class TokenUnreadableError(Exception):
    """The ciphertext was not made by a configured key for this brand."""


def new_key() -> str:
    """A fresh key in the configuration's format, for `scripts/new_token_key.py`."""
    return base64.urlsafe_b64encode(secrets.token_bytes(KEY_BYTES)).decode()


class TokenBox:
    """`keys` is "id:key,id:key": the first encrypts, every one decrypts. Keys are 32 bytes in
    URL-safe base64."""

    def __init__(self, keys: str) -> None:
        self._keys: dict[str, AESGCM] = {}
        self._current = ""
        for number, entry in enumerate(part.strip() for part in keys.split(",") if part.strip()):
            key_id, separator, encoded = entry.partition(":")
            if not separator or not key_id or len(key_id) > 50 or key_id in self._keys:
                raise TokenKeyError(f"GOOGLE_TOKEN_KEYS entry {number + 1} needs a unique id:key")
            try:
                raw = base64.b64decode(encoded.encode(), altchars=b"-_", validate=True)
            except (binascii.Error, ValueError):
                raw = b""
            if len(raw) != KEY_BYTES:
                raise TokenKeyError(f"GOOGLE_TOKEN_KEYS entry {number + 1} is not a 32-byte key")
            self._keys[key_id] = AESGCM(raw)
            self._current = self._current or key_id
        if not self._keys:
            raise TokenKeyError("GOOGLE_TOKEN_KEYS is empty")

    def seal(self, brand_id: UUID, token: str) -> tuple[str, bytes]:
        """Returns the key's ID and nonce + ciphertext + tag."""
        nonce = secrets.token_bytes(NONCE_BYTES)
        sealed = self._keys[self._current].encrypt(nonce, token.encode(), brand_id.bytes)
        return self._current, nonce + sealed

    def open(self, brand_id: UUID, key_id: str, ciphertext: bytes) -> str:
        key = self._keys.get(key_id)
        if key is None or len(ciphertext) <= NONCE_BYTES:
            raise TokenUnreadableError
        try:
            plain = key.decrypt(ciphertext[:NONCE_BYTES], ciphertext[NONCE_BYTES:], brand_id.bytes)
        except InvalidTag:
            raise TokenUnreadableError from None
        return plain.decode()

    def is_current(self, key_id: str) -> bool:
        return key_id == self._current
