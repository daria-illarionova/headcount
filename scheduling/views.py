from typing import Any

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from clubs.models import Club
from scheduling.models import Session
from scheduling.serializers import SessionCreateSerializer, SessionSerializer


class ClubSessionListCreateView(generics.ListCreateAPIView[Session]):
    """GET and POST /v1/clubs/{club_id}/sessions."""

    def get_club(self) -> Club:
        return get_object_or_404(Club, pk=self.kwargs["club_id"])

    def get_queryset(self) -> QuerySet[Session]:
        return Session.objects.filter(club=self.get_club())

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
