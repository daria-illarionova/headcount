from django.urls import reverse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from bookings.serializers import BookingCreateSerializer, BookingSerializer
from bookings.services import cancel_booking, create_booking


class SessionBookingCreateView(APIView):
    """POST /v1/sessions/{session_id}/bookings."""

    permission_classes = (IsAuthenticated,)

    def post(self, request: Request, session_id: int) -> Response:
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(
            session_id=session_id,
            member=request.user,  # type: ignore[arg-type]
            partner_id=serializer.validated_data.get("partner_id"),
            now=timezone.now(),
        )
        location = reverse("booking-detail", kwargs={"booking_id": booking.pk})
        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_201_CREATED,
            headers={"Location": location},
        )


class BookingDetailView(generics.RetrieveAPIView[Booking]):
    """GET /v1/bookings/{booking_id}: only your own bookings are visible (ADR 0001)."""

    permission_classes = (IsAuthenticated,)
    serializer_class = BookingSerializer
    lookup_url_kwarg = "booking_id"

    def get_queryset(self):  # type: ignore[no-untyped-def]
        return Booking.objects.filter(member=self.request.user).select_related(
            "session"
        )


class CancelBookingView(APIView):
    """POST /v1/bookings/{booking_id}/cancel."""

    permission_classes = (IsAuthenticated,)

    def post(self, request: Request, booking_id: int) -> Response:
        booking = cancel_booking(
            booking_id=booking_id,
            member=request.user,  # type: ignore[arg-type]
            now=timezone.now(),
        )
        return Response(BookingSerializer(booking).data)
