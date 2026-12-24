"""API addresses."""

from django.urls import path

from . import views

urlpatterns = [
    path("places", views.search_places),
    path("plan", views.plan),
]
