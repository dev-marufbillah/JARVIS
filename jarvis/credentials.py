from __future__ import annotations

import keyring


SERVICE_NAME = "JARVIS AI Provider"
USERNAME = "cloud-api-key"


def save_api_key(value: str) -> None:
    keyring.set_password(SERVICE_NAME, USERNAME, value)


def get_api_key() -> str | None:
    return keyring.get_password(SERVICE_NAME, USERNAME)


def delete_api_key() -> None:
    try:
        keyring.delete_password(SERVICE_NAME, USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass
