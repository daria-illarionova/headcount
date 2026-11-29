from django.db import models

from clubs.models import Club


class ActivityType(models.TextChoices):
    TENNIS_DOUBLES = "tennis_doubles", "Tennis doubles"
    RUN_CLUB = "run_club", "Run club"
    MAT_PILATES = "mat_pilates", "Mat Pilates"


PARTNER_REQUIRED = {ActivityType.TENNIS_DOUBLES}


class Session(models.Model):
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="sessions")
    activity_type = models.CharField(max_length=30, choices=ActivityType.choices)
    title = models.CharField(max_length=100)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    capacity = models.PositiveIntegerField()
    booking_opens_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("starts_at", "id")

    def __str__(self) -> str:
        return f"{self.title} ({self.starts_at:%Y-%m-%d %H:%M})"

    @property
    def requires_partner(self) -> bool:
        return self.activity_type in PARTNER_REQUIRED
