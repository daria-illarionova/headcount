from django.conf import settings
from django.db import models
from django.db.models import Q

from clubs.validators import validate_time_zone


class Club(models.Model):
    name = models.CharField(max_length=100)
    time_zone = models.CharField(max_length=64, validators=[validate_time_zone])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.CheckConstraint(condition=~Q(time_zone=""), name="club_time_zone_not_empty"),
        )

    def __str__(self) -> str:
        return self.name


class Role(models.TextChoices):
    OWNER = "owner"
    ORGANIZER = "organizer"
    MEMBER = "member"


# Roles that may manage a club's sessions.
MANAGER_ROLES = frozenset({Role.OWNER, Role.ORGANIZER})


class Membership(models.Model):
    club = models.ForeignKey(Club, on_delete=models.PROTECT, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("club", "user"), name="membership_one_per_club"),
            models.CheckConstraint(condition=Q(role__in=Role.values), name="membership_role_valid"),
        )

    def __str__(self) -> str:
        return f"{self.user} is {self.role} of {self.club}"
