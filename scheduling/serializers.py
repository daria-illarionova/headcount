from typing import Any

from rest_framework import serializers

from bookings.selectors import spots_taken
from scheduling.models import ActivityType, Session


class SessionListQuery(serializers.Serializer[Any]):
    """Query parameters for GET /clubs/{club_id}/sessions."""

    starts_after = serializers.DateTimeField(required=False)
    starts_before = serializers.DateTimeField(required=False)
    activity_type = serializers.ChoiceField(choices=ActivityType.choices, required=False)
    has_spots = serializers.BooleanField(required=False, allow_null=True, default=None)
    sort = serializers.ChoiceField(choices=["starts_at", "-starts_at"], required=False)
    cursor = serializers.CharField(required=False)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)


class SessionSerializer(serializers.ModelSerializer[Session]):
    """Response shape: the spec's Session schema."""

    club_id = serializers.IntegerField(read_only=True)
    spots_left = serializers.SerializerMethodField()
    requires_partner = serializers.BooleanField(read_only=True)

    class Meta:
        model = Session
        fields = (
            "id",
            "club_id",
            "activity_type",
            "title",
            "starts_at",
            "ends_at",
            "capacity",
            "spots_left",
            "requires_partner",
            "booking_opens_at",
            "created_at",
        )
        read_only_fields = fields

    def get_spots_left(self, session: Session) -> int:
        taken = getattr(session, "spots_taken_total", None)
        if taken is None:
            taken = spots_taken(session)
        return session.capacity - taken


class SessionCreateSerializer(serializers.ModelSerializer[Session]):
    """Request shape: the spec's SessionCreate schema."""

    class Meta:
        model = Session
        fields = (
            "activity_type",
            "title",
            "starts_at",
            "ends_at",
            "capacity",
            "booking_opens_at",
        )

    def validate_capacity(self, value: int) -> int:
        if value < 1:
            raise serializers.ValidationError("Must be at least 1.", code="too_small")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError(
                {"ends_at": "Must be after starts_at."}, code="before_start"
            )
        if attrs["booking_opens_at"] >= attrs["starts_at"]:
            raise serializers.ValidationError(
                {"booking_opens_at": "Must be before starts_at."}, code="after_start"
            )
        return attrs
