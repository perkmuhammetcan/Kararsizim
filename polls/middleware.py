import uuid

from django.conf import settings

VOTER_COOKIE = "kararsizim_vid"
VOTER_COOKIE_MAX_AGE = 365 * 24 * 60 * 60


class VoterIdMiddleware:
    """Her ziyaretçiye çerezde saklanan kalıcı bir kimlik (UUID) verir: request.voter_id."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        is_new = False
        try:
            request.voter_id = uuid.UUID(request.COOKIES.get(VOTER_COOKIE, ""))
        except ValueError:
            request.voter_id = uuid.uuid4()
            is_new = True

        response = self.get_response(request)

        if is_new:
            response.set_cookie(
                VOTER_COOKIE,
                str(request.voter_id),
                max_age=VOTER_COOKIE_MAX_AGE,
                httponly=True,
                samesite="Lax",
                secure=not settings.DEBUG,
            )
        return response
