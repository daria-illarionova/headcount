from typing import Any

from django.db.models import F, QuerySet
from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from bookings.selectors import with_spots_taken
from clubs.models import Club
from clubs.permissions import ClubSessionsAccess
from common.auth import current_member
from common.pagination import HeadcountCursorPagination
from common.query import validated_query
from scheduling.models import Session
from scheduling.serializers import SessionCreateSerializer, SessionListQuery, SessionSerializer


class ClubSessionListCreateView(generics.ListCreateAPIView[Session]):
    """GET and POST /v1/clubs/{club_id}/sessions."""

    pagination_class = HeadcountCursorPagination

    permission_classes = (IsAuthenticated, ClubSessionsAccess)

    def get_club(self) -> Club:
        return get_object_or_404(Club, pk=self.kwargs["club_id"])

    def get_queryset(self) -> QuerySet[Session]:
        queryset = with_spots_taken(Session.objects.filter(club=self.get_club()))
        """
        queryset = Session.objects.filter(club=self.get_club()).annotate(
            spots_taken_total=Coalesce(
                Sum("bookings__spots_held", filter=Q(bookings__status__in=ACTIVE_STATUSES)), 0
            )
        )
        """
        query = validated_query(SessionListQuery, self.request)
        if "starts_after" in query:
            queryset = queryset.filter(starts_at__gte=query["starts_after"])
        if "starts_before" in query:
            queryset = queryset.filter(starts_at__lt=query["starts_before"])
        if "activity_type" in query:
            queryset = queryset.filter(activity_type=query["activity_type"])
        if query["has_spots"] is True:
            # spots_taken_total is added by bookings.selectors.with_spots_taken;
            # the django-stubs plugin can't follow annotations across function calls.
            queryset = queryset.filter(spots_taken_total__lt=F("capacity"))  # type: ignore[misc]
            # queryset = queryset.filter(spots_taken_total__lt=F("capacity"))
        elif query["has_spots"] is False:
            # spots_taken_total is added by bookings.selectors.with_spots_taken;
            # the django-stubs plugin can't follow annotations across function calls.
            queryset = queryset.filter(spots_taken_total__lt=F("capacity"))  # type: ignore[misc]
            # queryset = queryset.filter(spots_taken_total__gte=F("capacity"))
        return queryset

    def get_serializer_class(self) -> type[BaseSerializer[Session]]:
        if self.request.method == "POST":
            return SessionCreateSerializer
        return SessionSerializer

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        club = self.get_club()
        serializer = SessionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = serializer.save(club=club)
        location = reverse("session-detail", kwargs={"session_id": session.pk})
        return Response(
            SessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
            headers={"Location": location},
        )


# RetrieveAPIView -- Methods: GET
# Case: If SessionDetailView were modified to let organizers edit sessions (+ PATCH & DELETE)
#       RetrieveUpdateDestroyAPIView -- Methods: GET, PUT, PATCH, DELETE
#       class SessionDetailView(generics.RetrieveUpdateDestroyAPIView[Session]):
# New Gap: RetrieveUpdateDestroyAPIView queryset lets any member of the club find the session,
#          and it has no role check, so a plain member like sam could edit or delete it.
# Catch the Gap with a test:
#   test_member_cannot_change_or_delete_a_session in scheduling/tests/test_api.py would catch it.


class SessionDetailView(generics.RetrieveAPIView[Session]):
    """GET /v1/sessions/{session_id}."""

    serializer_class = SessionSerializer
    lookup_url_kwarg = "session_id"

    def get_queryset(self) -> QuerySet[Session]:
        # Tenant isolation: only sessions in clubs the caller belongs to (ADR 0009).
        return Session.objects.filter(club__memberships__user=current_member(self.request))
