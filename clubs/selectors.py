"""
Read queries for club membership, where "what's this user's role?" is asked.
Other apps ask here instead of querying Membership.
"""

from typing import Any

from clubs.models import Membership, Role


def role_in_club(user: Any, club_id: int) -> Role | None:
    """The user's role in this club, or None if they are not a member (or not logged in)."""
    if not getattr(user, "is_authenticated", False):
        return None
    role = (
        Membership.objects.filter(club_id=club_id, user_id=user.pk)
        .values_list("role", flat=True)
        .first()
    )
    return Role(role) if role is not None else None


def is_member(user: Any, club_id: int) -> bool:
    return role_in_club(user, club_id) is not None
