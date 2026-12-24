"""This file gets the requests from the page and sends the answers back.
The real work is done in places.py and service.py.
"""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import places
from .http import UpstreamError
from .serializers import TripSerializer
from .service import InvalidTrip, plan_trip


@api_view(["GET"])
def search_places(request):
    """Runs when the user types in the search box.
    It needs at least 2 letters, then it sends back the matching places.
    """
    text = request.query_params.get("q", "").strip()[:120]
    if len(text) < 2:
        return Response({"places": []})
    try:
        return Response({"places": places.search(text)})
    except UpstreamError:
        return _error("Place search is busy. Please try again.", 503)


@api_view(["POST"])
def plan(request):
    """Runs when the user asks for a route.
    It checks the details, plans the trip and sends back the result.
    If something goes wrong, it sends a clear message.
    """
    serializer = TripSerializer(data=request.data)
    if not serializer.is_valid():
        return _error(_first_message(serializer.errors), 400)
    try:
        return Response(plan_trip(serializer.to_trip()))
    except InvalidTrip as error:
        return _error(str(error), 400)
    except UpstreamError as error:
        return _error(str(error), 503)


def _error(message: str, status: int) -> Response:
    """Send an error message to the page."""
    return Response({"error": message}, status=status)


def _first_message(errors, field: str = "") -> str:
    """There can be many errors at once.
    We take the first one and write it in a simple way.
    """
    if isinstance(errors, dict):
        field, errors = next(iter(errors.items()))
        return _first_message(errors, "" if field == "non_field_errors" else field)
    if isinstance(errors, list):
        return _first_message(errors[0], field)
    return f"{field.replace('_', ' ').capitalize()}: {errors}" if field else str(errors)
