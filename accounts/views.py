from django.utils import timezone
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.services import delete_account
from accounts.throttles import LoginUsernameThrottle
from common.auth import current_member


class MyAccountView(APIView):
    """DELETE /v1/me: delete the caller's account (deactivate and anonymize)."""

    def delete(self, request: Request) -> Response:
        delete_account(user=current_member(request), now=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(TokenObtainPairView):
    """POST /v1/auth/token: Simple JWT's login, limited to 5 attempts per minute per IP."""

    throttle_scope = "login"
    throttle_classes = [*api_settings.DEFAULT_THROTTLE_CLASSES, LoginUsernameThrottle]
