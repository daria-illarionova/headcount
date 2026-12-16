from django.db.models import QuerySet
from django.urls import reverse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.adapters import get_notifier
from bookings.models import Booking
from bookings.serializers import BookingCreateSerializer, BookingSerializer
from bookings.services import cancel_booking, confirm_booking, create_booking
from common.auth import current_member


class SessionBookingCreateView(APIView):
    """POST /v1/sessions/{session_id}/bookings."""

    permission_classes = (IsAuthenticated,)
    throttle_scope = "bookings"

    def post(self, request: Request, session_id: int) -> Response:
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(
            session_id=session_id,
            member=current_member(request),
            partner_id=serializer.validated_data.get("partner_id"),
            now=timezone.now(),
            notifier=get_notifier(),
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

    def get_queryset(self) -> QuerySet[Booking]:
        return Booking.objects.select_related("session").filter(member=current_member(self.request))


class CancelBookingView(APIView):
    """POST /v1/bookings/{booking_id}/cancel."""

    permission_classes = (IsAuthenticated,)
    throttle_scope = "bookings"

    def post(self, request: Request, booking_id: int) -> Response:
        booking = cancel_booking(
            booking_id=booking_id,
            member=current_member(request),
            now=timezone.now(),
        )
        return Response(BookingSerializer(booking).data)


class ConfirmBookingView(APIView):
    """POST /v1/bookings/{booking_id}/confirm."""

    permission_classes = (IsAuthenticated,)
    throttle_scope = "bookings"

    def post(self, request: Request, booking_id: int) -> Response:
        booking = confirm_booking(
            booking_id=booking_id,
            partner=current_member(request),
            now=timezone.now(),
            notifier=get_notifier(),
        )
        return Response(BookingSerializer(booking).data)
