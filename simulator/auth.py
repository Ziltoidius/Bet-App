"""Short-lived JWTs scoped to one local simulator process."""

import secrets
from time import time

from django.core.cache import cache
from django.http import JsonResponse
from jose import JWTError
from jose import jwt
from ninja.security import APIKeyCookie

from bet_app.apps.users.models import User

AUDIENCE = "local-simulator"
COOKIE = "simulator_access"
COOKIE_PATH = "/api/simulator/"
LIFETIME = 3600
KEY = secrets.token_bytes(32)


def issue(user):
    jti = secrets.token_hex(16)
    expires = int(time()) + LIFETIME
    claims = {"sub": str(user.pk), "aud": AUDIENCE, "exp": expires, "jti": jti}
    token = jwt.encode(claims, KEY, algorithm="HS256")
    cache.set(f"simulator:{jti}", user.get_session_auth_hash(), LIFETIME)
    response = JsonResponse({"username": user.username, "expires": expires})
    response.set_cookie(
        COOKIE,
        token,
        path=COOKIE_PATH,
        httponly=True,
        samesite="Strict",
        max_age=LIFETIME,
    )
    return response


class SimulatorJWT(APIKeyCookie):
    param_name = COOKIE

    def authenticate(self, request, token):
        if not token:
            return None
        try:
            claims = jwt.decode(
                token,
                KEY,
                algorithms=["HS256"],
                audience=AUDIENCE,
                options={
                    "require_exp": True,
                    "require_sub": True,
                    "require_aud": True,
                    "require_jti": True,
                },
            )
            user = User.objects.get(
                pk=int(claims["sub"]), is_active=True, is_staff=True
            )
        except (JWTError, ValueError, TypeError, OverflowError, User.DoesNotExist):
            return None
        key = f"simulator:{claims['jti']}"
        if cache.get(key) != user.get_session_auth_hash():
            return None
        request.simulator_key = key
        request.simulator_expires = claims["exp"]
        return user


auth = SimulatorJWT()
