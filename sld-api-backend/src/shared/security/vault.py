# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import bcrypt
from cryptography.fernet import Fernet

from config.api import settings


def vault_encrypt(func):
    def wrap(*args, **kwargs):
        key = settings.SECRET_VAULT
        f = Fernet(key)
        data = func(*args, **kwargs)
        token = f.encrypt(bytes(data, "utf-8"))
        return token.decode("utf-8")

    return wrap


def vault_decrypt(func):
    def wrap(*args, **kwargs):
        key = settings.SECRET_VAULT
        f = Fernet(key)
        data = func(*args, **kwargs)
        token = f.decrypt(bytes(data, "utf-8"))
        return token.decode("utf-8")

    return wrap


@vault_encrypt
def encrypt(secreto):
    """Encrypt a string with the vault key. Shared by all provider repositories."""
    return secreto


@vault_decrypt
def decrypt(secreto):
    """Decrypt a vault-encrypted string. Shared by all provider repositories."""
    return secreto


def merge_encrypted_extra_variables(current_encrypted: dict | None, updated: dict) -> dict:
    """Merge user-supplied extra_variables into the stored (encrypted) ones.

    Shared by the aws/gcp/azure provider update repositories. Decrypts the
    stored values, drops keys no longer present in the update, applies the new
    non-masked ("***") values, and returns the re-encrypted dict.
    """
    current = {key: decrypt(value) for key, value in (current_encrypted or {}).items()}
    current = {key: value for key, value in current.items() if key in updated}
    for key, value in updated.items():
        if key and value and "***" not in value:
            current[key] = value
    return {key: encrypt(value) for key, value in current.items()}


def get_password_hash(password: str) -> str:
    # bcrypt only considers the first 72 bytes of the password.
    hashed = bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt())
    return hashed.decode("utf-8")
