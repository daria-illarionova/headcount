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
