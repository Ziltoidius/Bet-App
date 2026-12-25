"""Local-only simulator API. Never run the replay engine in the web process."""

import json
import subprocess
import sys
from functools import lru_cache
from typing import Literal

from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.http import JsonResponse
from django.middleware.csrf import get_token
from ninja import NinjaAPI
from ninja import Schema
from ninja.errors import HttpError
from ninja.throttling import AnonRateThrottle
from ninja.utils import check_csrf
from pydantic import Field
from pydantic import SecretStr

from .auth import COOKIE
from .auth import COOKIE_PATH
from .auth import auth
from .auth import issue
from .fixtures import ARCHIVE
from .fixtures import SCENARIOS
from .fixtures import catalog
from .fixtures import synthetic

api = NinjaAPI(
    title="Local match simulator",
    urls_namespace="simulator",
    auth=auth,
    docs_url=None,
    openapi_url=None,
)


class Login(Schema):
    username: str = Field(min_length=1, max_length=150)
    password: SecretStr = Field(min_length=1, max_length=1024)


class Edit(Schema):
    index: int = Field(ge=0, strict=True)
    side: Literal["home", "away"]
    kind: Literal["goal", "shot", "target", "corner", "yellow", "red", "foul"]


class Run(Schema):
    id: str = Field(min_length=1, max_length=32)
    favorite: Literal["home", "away", "unknown"] = "unknown"
    edits: list[Edit] = Field(default_factory=list, max_length=100)


@api.get("/session", auth=None)
def session(request):
    user = auth.authenticate(request, request.COOKIES.get(COOKIE))
    return JsonResponse(
        {
            "csrf": get_token(request),
            "username": user.username if user else None,
            "expires": getattr(request, "simulator_expires", None),
        },
        headers={"Cache-Control": "no-store"},
    )


@api.post("/login", auth=None, throttle=AnonRateThrottle("10/min"))
def login(request, data: Login):
    if check_csrf(request):
        raise HttpError(403, "Invalid CSRF token")
    user = authenticate(
        request, username=data.username, password=data.password.get_secret_value()
    )
    if not user or not user.is_active or not user.is_staff:
        raise HttpError(401, "Use an active local staff account.")
    return issue(user)


@api.post("/logout")
def logout(request):
    cache.delete(request.simulator_key)
    response = JsonResponse({"signed_out": True})
    response.delete_cookie(COOKIE, path=COOKIE_PATH, samesite="Strict")
    return response


@lru_cache(maxsize=1)
def load_archive(_modified):
    return catalog()


def archive():
    return load_archive(ARCHIVE.stat().st_mtime_ns if ARCHIVE.exists() else None)


@api.get("/catalog")
def list_matches(request):
    return {"synthetic": SCENARIOS, "history": {k: v[0] for k, v in archive().items()}}


@api.post("/run")
def run(request, data: Run):
    if data.id in SCENARIOS:
        match = synthetic(data.id)
    else:
        entry = archive().get(data.id)
        if not entry:
            raise HttpError(404, "Fixture not found")
        match = json.loads(entry[1])
    rows = match.pop("rows")
    if any(edit.index >= len(rows) for edit in data.edits):
        raise HttpError(422, "Edit outside fixture")
    payload = {
        "rows": rows,
        "edits": [edit.model_dump() for edit in data.edits],
        "favorite": data.favorite,
    }
    try:
        result = subprocess.run(  # noqa: S603 - fixed interpreter and module
            [sys.executable, "-m", "simulator.worker"],
            cwd=settings.BASE_DIR,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
            env={"PYTHONUTF8": "1"},
        )
        match["frames"] = json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError) as exc:
        raise HttpError(503, "The isolated replay could not complete.") from exc
    return match
