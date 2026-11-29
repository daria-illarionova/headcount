from django.urls import path

from scheduling.views import ClubSessionListCreateView, SessionDetailView

urlpatterns = [
    path(
        "clubs/<int:club_id>/sessions",
        ClubSessionListCreateView.as_view(),
        name="club-session-list",
    ),
    path(
        "sessions/<int:session_id>", SessionDetailView.as_view(), name="session-detail"
    ),
]
