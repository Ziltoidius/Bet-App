"""Additional routes loaded only by config.settings.local."""

from django.urls import path

from config.urls import urlpatterns as shared_urls

from .api import api

urlpatterns = [path("api/simulator/", api.urls), *shared_urls]
