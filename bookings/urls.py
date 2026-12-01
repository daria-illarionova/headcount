from django.urls import path

from bookings.views import (
    BookingDetailView,
    CancelBookingView,
    ConfirmBookingView,
    SessionBookingCreateView,
)

urlpatterns = [
    path(
        "sessions/<int:session_id>/bookings",
        SessionBookingCreateView.as_view(),
        name="session-booking-create",
    ),
    path("bookings/<int:booking_id>", BookingDetailView.as_view(), name="booking-detail"),
    path(
        "bookings/<int:booking_id>/cancel",
        CancelBookingView.as_view(),
        name="booking-cancel",
    ),
    path(
        "bookings/<int:booking_id>/confirm",
        ConfirmBookingView.as_view(),
        name="booking-confirm",
    ),
]
