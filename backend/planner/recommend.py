from dataclasses import dataclass

from .risk import Level

# Average risk runs from 0 to 4. A smaller gap than this is not worth a longer drive.
SAME_AVERAGE = 0.1


@dataclass(frozen=True)
class RouteRisk:
    miles_by_level: dict[Level, float]
    travel_seconds: float

    @property
    def average(self) -> float:
        """Average level (0 Low to 4 No Travel), weighted by miles."""
        total = sum(self.miles_by_level.values())
        return sum(level * miles for level, miles in self.miles_by_level.items()) / total

    def miles(self, level: Level) -> int:
        return round(self.miles_by_level.get(level, 0))

    @property
    def blocked(self) -> bool:
        return self.miles_by_level.get(Level.NO_TRAVEL, 0) > 0

    def danger(self) -> tuple:
        """The first things to compare. Smaller is better."""
        return (
            self.blocked,
            self.miles(Level.NO_TRAVEL),
            self.miles(Level.SEVERE),
            self.miles(Level.HIGH),
        )


def rank(risks: list[RouteRisk]) -> list[int]:
    """Positions of the routes, best first."""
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
    """Say in plain words why the first route in the order is the best one."""
    best = risks[order[0]]
    if best.blocked:
        return (
            "Every route has weather that is not safe for this load. "
            "Wait, or choose another departure time."
        )
    if len(order) == 1:
        return "This is the only truck route found for this trip."

    second = risks[order[1]]
    if second.blocked:
        reason = "It is the only route without No Travel weather."
    elif best.miles(Level.SEVERE) != second.miles(Level.SEVERE):
        reason = _fewest("Severe", best.miles(Level.SEVERE), second.miles(Level.SEVERE))
    elif best.miles(Level.HIGH) != second.miles(Level.HIGH):
        reason = _fewest("High", best.miles(Level.HIGH), second.miles(Level.HIGH))
    elif second.average > best.average + SAME_AVERAGE:
        reason = (
            f"It has the lowest average risk: {best.average:.2f} out of 4, "
            f"and the next route has {second.average:.2f}."
        )
    else:
        reason = (
            "The weather risk is about the same on the best routes, and this one is the fastest."
        )

    extra = best.travel_seconds - min(r.travel_seconds for r in risks)
    if extra >= 60:
        reason += f" It takes {_duration(extra)} longer than the fastest route."
    return reason


def _fewest(level: str, best: int, second: int) -> str:
    amount = f"{best} {'mile' if best == 1 else 'miles'}" if best else "none"
    return f"It has the fewest {level} risk miles: {amount}, and the next route has {second}."


def _duration(seconds: float) -> str:
    hours, minutes = divmod(round(seconds / 60), 60)
    return " ".join(
        p for p in (f"{hours} h" if hours else "", f"{minutes} min" if minutes else "") if p
    )
