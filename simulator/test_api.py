import secrets
from http import HTTPStatus

import pytest
from django.core.cache import cache
from django.test import Client
from django.urls import Resolver404
from django.urls import resolve
from jose import jwt

from bet_app.apps.matches.models import GoalPolicyRevision
from bet_app.apps.matches.models import GoalSample
from bet_app.apps.users.tests.factories import UserFactory

from .auth import COOKIE
from .auth import KEY

ORIGIN = "http://127.0.0.1:5173"
BASE = "/api/simulator/"
pytestmark = pytest.mark.django_db


@pytest.fixture
def browser(settings):
    cache.clear()
    settings.ROOT_URLCONF = "simulator.urls"
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]
    settings.CORS_ALLOW_CREDENTIALS = True
    settings.CORS_URLS_REGEX = r"^/api/simulator/"
    settings.CSRF_TRUSTED_ORIGINS = [ORIGIN]
    client = Client(enforce_csrf_checks=True, headers={"origin": ORIGIN})
    client.defaults["HTTP_X_CSRFTOKEN"] = client.get(BASE + "session").json()["csrf"]
    return client


def post(browser, route, body=None):
    return browser.post(BASE + route, body or {}, content_type="application/json")


def sign_in(browser, *, staff=True):
    password = secrets.token_urlsafe()
    user = UserFactory(is_staff=staff, password=password)
    return user, post(
        browser, "login", {"username": user.username, "password": password}
    )


def test_no_shared_route():
    with pytest.raises(Resolver404):
        resolve(BASE + "catalog", urlconf="config.urls")


def test_origins(browser):
    headers = {
        "HTTP_ACCESS_CONTROL_REQUEST_METHOD": "POST",
        "HTTP_ACCESS_CONTROL_REQUEST_HEADERS": "content-type,x-csrftoken",
    }
    response = browser.options(BASE + "run", **headers)
    assert response["Access-Control-Allow-Origin"] == ORIGIN
    assert response["Access-Control-Allow-Credentials"] == "true"
    for url, origin in [(BASE + "run", "http://example.org"), ("/api/users/", ORIGIN)]:
        response = browser.options(url, HTTP_ORIGIN=origin, **headers)
        assert "Access-Control-Allow-Origin" not in response


def test_denials(browser):
    assert browser.get(BASE + "catalog").status_code == HTTPStatus.UNAUTHORIZED
    assert post(browser, "run", {"id": "quiet"}).status_code == HTTPStatus.UNAUTHORIZED
    _, reply = sign_in(browser, staff=False)
    assert reply.status_code == HTTPStatus.UNAUTHORIZED
    del browser.defaults["HTTP_X_CSRFTOKEN"]
    _, reply = sign_in(browser)
    assert reply.status_code == HTTPStatus.FORBIDDEN


def test_simulator(browser):
    user, reply = sign_in(browser)
    assert reply.status_code == HTTPStatus.OK
    assert reply.cookies[COOKIE]["httponly"]
    assert browser.get(BASE + "session").json()["username"] == user.username
    assert "pressure" in browser.get(BASE + "catalog").json()["synthetic"]
    change = {"index": 64, "kind": "goal", "side": "home"}
    outcome = post(browser, "run", {"id": "pressure", "edits": [change]})
    assert outcome.status_code == HTTPStatus.OK
    assert outcome.json()["frames"][64]["action"] == "invalidated"
    assert not GoalSample.objects.exists()
    assert not GoalPolicyRevision.objects.exists()
    assert (
        post(
            browser, "run", {"id": "quiet", "edits": [dict(change, index=-1)]}
        ).status_code
        == HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert post(browser, "run", {"id": "missing"}).status_code == HTTPStatus.NOT_FOUND
    token = browser.cookies[COOKIE].value
    assert post(browser, "logout").status_code == HTTPStatus.OK
    browser.cookies[COOKIE] = token
    assert browser.get(BASE + "catalog").status_code == HTTPStatus.UNAUTHORIZED


def test_expired_inactive_and_csrf(browser):
    user, _ = sign_in(browser)
    token = browser.cookies[COOKIE].value
    claims = jwt.get_unverified_claims(token)
    browser.cookies[COOKIE] = jwt.encode(dict(claims, exp=1), KEY, algorithm="HS256")
    assert browser.get(BASE + "catalog").status_code == HTTPStatus.UNAUTHORIZED
    browser.cookies[COOKIE] = token
    del browser.defaults["HTTP_X_CSRFTOKEN"]
    assert post(browser, "run", {"id": "quiet"}).status_code == HTTPStatus.FORBIDDEN
    user.is_active = False
    user.save()
    assert browser.get(BASE + "catalog").status_code == HTTPStatus.UNAUTHORIZED
