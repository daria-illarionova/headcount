from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView


class LoginUsernameThrottle(SimpleRateThrottle):
    """Limits login attempts per username, whatever address they come from."""

    scope = "login_username"

    def get_cache_key(self, request: Request, view: APIView) -> str | None:
        username = request.data.get("username") if hasattr(request.data, "get") else None
        if not isinstance(username, str) or not username.strip():
            return None  # no username: the request fails validation anyway
        return self.cache_format % {"scope": self.scope, "ident": username.strip().lower()}
