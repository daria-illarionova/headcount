from rest_framework import serializers

from bookings.models import Booking
from scheduling.models import Session


class SessionSummarySerializer(serializers.ModelSerializer[Session]):
    class Meta:
        model = Session
        fields = ("id", "title", "starts_at", "ends_at")
        read_only_fields = fields


class BookingSerializer(serializers.ModelSerializer[Booking]):
    """Response shape: the spec's Booking schema."""

    session_id = serializers.IntegerField(read_only=True)
    session = SessionSummarySerializer(read_only=True)
    member_id = serializers.IntegerField(read_only=True)
    partner_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "session_id",
            "session",
            "member_id",
            "partner_id",
            "status",
            "spots_held",
            "partner_confirm_by",
            "created_at",
            "cancelled_at",
        )
        read_only_fields = fields


class BookingCreateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Request shape: the spec's BookingCreate schema."""

    partner_id = serializers.IntegerField(required=False, allow_null=True)
