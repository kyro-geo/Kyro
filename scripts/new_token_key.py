"""Prints a new key for GOOGLE_TOKEN_KEYS (D-052).

Store it in the secret manager; never paste it in chat or commit it. To rotate, put the new entry
first and keep the old one until no token uses it.
"""

import secrets

from kyro_api.google.tokens import new_key

print(f"k{secrets.token_hex(3)}:{new_key()}")
