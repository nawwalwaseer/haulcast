"""Checks the trip details from the browser."""

from datetime import datetime

from rest_framework import serializers

from .geo import miles_between
from .service import INTERVALS, Trip


class PlaceField(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class TripSerializer(serializers.Serializer):
    origin = PlaceField()
    destination = PlaceField()
    load_lb = serializers.FloatField(min_value=0, max_value=80_000)
    interval_miles = serializers.ChoiceField(choices=INTERVALS, default=25)
    departure = serializers.CharField(required=False, allow_null=True, default=None)
    include_rest = serializers.BooleanField(default=True)

    def validate_departure(self, value):
        if not value:
            return None
        try:
            return datetime.fromisoformat(value)
        except ValueError as error:
            raise serializers.ValidationError(
                "Use a date and time like 2026-01-31T08:00."
            ) from error

    def validate(self, data):
        start, end = (tuple(data[k].values()) for k in ("origin", "destination"))
        if miles_between(start, end) < 1:
            raise serializers.ValidationError("Choose two places that are at least a mile apart.")
        return data

    def to_trip(self) -> Trip:
        data = dict(self.validated_data)
        for key in ("origin", "destination"):
            data[key] = (data[key]["lat"], data[key]["lon"])
        return Trip(**data)
