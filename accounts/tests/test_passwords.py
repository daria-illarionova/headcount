"""Real password hashing settings, tested against the project's own list."""

from typing import Any

import pytest
from django.contrib.auth.hashers import check_password, identify_hasher, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

import config.settings as project_settings
from accounts.models import User

ARGON2 = "django.contrib.auth.hashers.Argon2PasswordHasher"


def test_argon2_hashes_new_passwords() -> None:
    assert project_settings.PASSWORD_HASHERS[0] == ARGON2


def test_argon2_round_trip(settings: Any) -> None:
    settings.PASSWORD_HASHERS = project_settings.PASSWORD_HASHERS

    encoded = make_password("tangerine kayak harbour")

    assert encoded.startswith("argon2$argon2id$")
    assert check_password("tangerine kayak harbour", encoded)
    assert not check_password("tangerine kayak harbor", encoded)


def test_same_password_gets_a_different_salt(settings: Any) -> None:
    settings.PASSWORD_HASHERS = project_settings.PASSWORD_HASHERS

    assert make_password("same password") != make_password("same password")


@pytest.mark.django_db
def test_login_upgrades_an_old_pbkdf2_hash(settings: Any, member: User) -> None:
    settings.PASSWORD_HASHERS = project_settings.PASSWORD_HASHERS
    member.password = make_password("old secret phrase", hasher="pbkdf2_sha256")
    member.save()

    assert member.check_password("old secret phrase")

    member.refresh_from_db()
    assert identify_hasher(member.password).algorithm == "argon2"


def test_short_common_password_is_rejected() -> None:
    with pytest.raises(ValidationError):
        validate_password("password123")
