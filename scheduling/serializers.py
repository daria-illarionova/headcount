from typing import Any

from rest_framework import serializers

from bookings.services import spots_taken
from scheduling.models import Session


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
        # subtract held spots once bookings exist
        return session.capacity - spots_taken(session)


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
