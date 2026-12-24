"""Picks the best route and says why.
Safety comes first, then travel time.
"""

from dataclasses import dataclass

from .risk import Level

# Average risk runs from 0 to 4. A smaller gap than this is not worth a longer drive.
SAME_AVERAGE = 0.1


@dataclass(frozen=True)
class RouteRisk:
    """The miles at each risk level and the travel time for one route."""

    miles_by_level: dict[Level, float]
    travel_seconds: float

    @property
    def average(self) -> float:
        """Average risk of the route, from 0 (Low) to 4 (No Travel)."""
        total = sum(self.miles_by_level.values())
        return sum(level * miles for level, miles in self.miles_by_level.items()) / total

    def miles(self, level: Level) -> int:
        """How many miles of the route have this risk level."""
        return round(self.miles_by_level.get(level, 0))

    @property
    def blocked(self) -> bool:
        """True if any part of the route is No Travel."""
        return self.miles_by_level.get(Level.NO_TRAVEL, 0) > 0

    def danger(self) -> tuple:
        """What we compare first: No Travel, Severe, then High miles. Smaller is better."""
        return (
            self.blocked,
            self.miles(Level.NO_TRAVEL),
            self.miles(Level.SEVERE),
            self.miles(Level.HIGH),
        )


def rank(risks: list[RouteRisk]) -> list[int]:
    """Put the routes in order, best first. If two are about equally safe, the faster one wins."""
    left, order = list(range(len(risks))), []
    while left:
        least = min(risks[i].danger() for i in left)
        tied = [i for i in left if risks[i].danger() == least]
        lowest = min(risks[i].average for i in tied)
        similar = [i for i in tied if risks[i].average <= lowest + SAME_AVERAGE]
        best = min(similar, key=lambda i: risks[i].travel_seconds)
        order.append(best)
        left.remove(best)
    return order


def explain(risks: list[RouteRisk], order: list[int]) -> str:
    """Say in plain words why the first route is the best one."""
    best = risks[order[0]]
    if best.blocked:
        return (
            "Every route has weather that is not safe for this load. "
            "Wait, or choose another departure time."
        )
    if len(order) == 1:
        return "This is the only truck route found for this trip."

    fastest = min(risks, key=lambda r: r.travel_seconds)
    if best.travel_seconds > fastest.travel_seconds:
        extra = _duration(best.travel_seconds - fastest.travel_seconds)
        return f"{_drawback(fastest, best)} The recommended route takes {extra} longer."

    second = risks[order[1]]
    if second.danger() == best.danger() and second.average <= best.average + SAME_AVERAGE:
        return "It is the fastest route, and no other route has clearly safer weather."
    return "It is the fastest route and has the lowest weather risk."


def _drawback(fastest: RouteRisk, best: RouteRisk) -> str:
    """Say what is wrong with the fastest route when it is not the one we pick."""
    if fastest.blocked:
        return "The fastest route has No Travel weather, which is not safe for this load."
    for level in (Level.SEVERE, Level.HIGH):
        if fastest.miles(level) != best.miles(level):
            here = best.miles(level) or "none"
            return (
                f"The fastest route has {_miles(fastest.miles(level))} "
                f"of {level.label} risk, and this one has {here}."
            )
    return (
        f"The fastest route has a higher average risk: {fastest.average:.2f} out of 4, "
        f"against {best.average:.2f}."
    )


def _miles(count: int) -> str:
    """Write miles as text, like "1 mile" or "5 miles"."""
    return f"{count} mile" if count == 1 else f"{count} miles"


def _duration(seconds: float) -> str:
    """Write seconds as text, like "2 h 15 min"."""
    hours, minutes = divmod(max(1, round(seconds / 60)), 60)
    return " ".join(
        p for p in (f"{hours} h" if hours else "", f"{minutes} min" if minutes else "") if p
    )
