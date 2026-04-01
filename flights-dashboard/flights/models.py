from dataclasses import dataclass, field


@dataclass
class FlightLeg:
    departure_id: str
    arrival_id: str
    date: str  # YYYY-MM-DD


@dataclass
class FlightResult:
    airline: str
    price: int
    duration_minutes: int
    stops: int
    departure_time: str
    arrival_time: str
    departure_airport: str
    arrival_airport: str
    layover_airports: list[str] = field(default_factory=list)
    booking_token: str | None = None
    departure_token: str | None = None


@dataclass
class ExploreResult:
    destination: str
    start_date: str
    end_date: str
    price: int
    airline: str
    stops: int
    cheapest: bool = False
