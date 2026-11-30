from rest_framework.exceptions import NotAuthenticated
from rest_framework.request import Request

from accounts.models import User


def current_member(request: Request) -> User:
    """Return the logged-in member. Use only in views that require authentication."""
    user = request.user
    if not isinstance(user, User):
        raise NotAuthenticated()
    return user
