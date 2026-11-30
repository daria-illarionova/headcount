from typing import Any

from django.db.models import F, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from bookings.models import ACTIVE_STATUSES
from clubs.models import Club
from common.pagination import HeadcountCursorPagination
from common.query import validated_query
from scheduling.models import Session
from scheduling.serializers import SessionCreateSerializer, SessionListQuery, SessionSerializer


class ClubSessionListCreateView(generics.ListCreateAPIView[Session]):
    """GET and POST /v1/clubs/{club_id}/sessions."""

    pagination_class = HeadcountCursorPagination

    def get_club(self) -> Club:
        return get_object_or_404(Club, pk=self.kwargs["club_id"])

    def get_queryset(self) -> QuerySet[Session]:
        queryset = Session.objects.filter(club=self.get_club()).annotate(
            spots_taken_total=Coalesce(
                Sum("bookings__spots_held", filter=Q(bookings__status__in=ACTIVE_STATUSES)), 0
            )
        )
        query = validated_query(SessionListQuery, self.request)
        if "starts_after" in query:
            queryset = queryset.filter(starts_at__gte=query["starts_after"])
        if "starts_before" in query:
            queryset = queryset.filter(starts_at__lt=query["starts_before"])
        if "activity_type" in query:
            queryset = queryset.filter(activity_type=query["activity_type"])
        if query["has_spots"] is True:
            queryset = queryset.filter(spots_taken_total__lt=F("capacity"))
        elif query["has_spots"] is False:
            queryset = queryset.filter(spots_taken_total__gte=F("capacity"))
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


class SessionDetailView(generics.RetrieveAPIView[Session]):
    """GET /v1/sessions/{session_id}."""

    queryset = Session.objects.all()
    serializer_class = SessionSerializer
    lookup_url_kwarg = "session_id"
