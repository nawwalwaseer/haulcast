"""This file has the two addresses the page can call.
"places" finds a place and "plan" plans a trip.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("places", views.search_places),
    path("plan", views.plan),
]
