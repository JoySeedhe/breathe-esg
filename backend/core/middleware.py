from django.http import JsonResponse

from .models import Client


class ClientMiddleware:
    """
    Resolve the active Client tenant for every inbound API request.

    Resolution order:
    1. Authorization: Token <key>  →  Token → User → UserProfile → Client
    2. X-Client-ID: <slug>         →  Client lookup by slug (fallback / testing)

    Auth, admin, static, and media paths are exempt from resolution.
    Returns HTTP 401 if no valid auth method is found on an API path.
    """

    EXEMPT_PATH_PREFIXES = ("/admin/", "/static/", "/media/", "/__debug__/", "/api/auth/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith("/api/"):
            request.client = None
            return self.get_response(request)

        for prefix in self.EXEMPT_PATH_PREFIXES:
            if request.path.startswith(prefix):
                request.client = None
                return self.get_response(request)

        if self._resolve_from_token(request):
            return self.get_response(request)

        return self._resolve_from_header(request)

    def _resolve_from_token(self, request):
        """
        Attempt to resolve the client from a Bearer token in the Authorization header.

        Sets request.user and request.client on success. Returns True if resolved,
        False otherwise. Does not raise — failed token resolution falls through to
        the header-based fallback.
        """
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Token "):
            return False

        token_key = auth_header[6:].strip()
        try:
            from rest_framework.authtoken.models import Token
            token = Token.objects.select_related("user__profile__client").get(key=token_key)
            request.user = token.user
            request.client = token.user.profile.client
            return True
        except Exception:
            return False

    def _resolve_from_header(self, request):
        """
        Resolve the client from the X-Client-ID header and call the next handler.

        Returns a 400 response if the slug is not found, or a 401 response if the
        header is absent entirely.
        """
        client_slug = request.headers.get("X-Client-ID", "").strip()

        if not client_slug:
            return JsonResponse(
                {"error": "Authentication required. POST /api/auth/login/ to get a token."},
                status=401,
            )

        try:
            request.client = Client.objects.get(slug=client_slug)
            return self.get_response(request)
        except Client.DoesNotExist:
            return JsonResponse(
                {"error": f"Client '{client_slug}' not found."},
                status=400,
            )
