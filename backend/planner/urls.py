"""The API addresses.
One to search places and one to plan a trip.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("places", views.search_places),
    path("plan", views.plan),
]
