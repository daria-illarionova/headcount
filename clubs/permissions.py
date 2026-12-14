"""DRF permission classes for club-scoped roles (ADR 0009)."""

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from clubs.models import MANAGER_ROLES
from clubs.selectors import role_in_club
from common.exceptions import NotFound


class ClubSessionsAccess(BasePermission):
    """Members may read a club's sessions; owners and organizers may also create them."""

    message = "Only the club's owners and organizers can create sessions."

    def has_permission(self, request: Request, view: APIView) -> bool:
        role = role_in_club(request.user, int(view.kwargs["club_id"]))
        if role is None:
            # A non-member of a club gets 404, as if the club didn't exist
            # Hiding clubs a memeber doesn't belong to
            raise NotFound(detail="Club not found.")
        if request.method in SAFE_METHODS:
            return True
        return role in MANAGER_ROLES
