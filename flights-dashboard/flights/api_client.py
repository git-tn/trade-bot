from __future__ import annotations

from . import config
from .models import FlightLeg, FlightResult, ExploreResult
from . import mock_data


def _build_base_params(shared: dict) -> dict:
    return {
        "engine": "google_flights",
        "api_key": config.SERPAPI_KEY,
        "hl": "ja",
        "currency": "JPY",
        "travel_class": shared.get("travel_class", 1),
        "adults": shared.get("adults", 1),
        "children": shared.get("children", 0),
        "infants_in_seat": shared.get("infants_in_seat", 0),
        "stops": shared.get("stops", 0),
    }


def _parse_flight_results(raw: dict) -> list[FlightResult]:
    results = []
    for group in ("best_flights", "other_flights"):
        for item in raw.get(group, []):
            segments = item.get("flights", [])
            if not segments:
                continue

            first = segments[0]
            last = segments[-1]
            layovers = [lv.get("id", "") for lv in item.get("layovers", [])]
            airline = first.get("airline", "Unknown")

            results.append(FlightResult(
                airline=airline,
                price=item.get("price", 0),
                duration_minutes=item.get("total_duration", 0),
                stops=len(segments) - 1,
                departure_time=first.get("departure_airport", {}).get("time", ""),
                arrival_time=last.get("arrival_airport", {}).get("time", ""),
                departure_airport=first.get("departure_airport", {}).get("id", ""),
                arrival_airport=last.get("arrival_airport", {}).get("id", ""),
                layover_airports=layovers,
                booking_token=item.get("booking_token"),
                departure_token=item.get("departure_token"),
            ))
    return results


def _parse_explore_results(raw: dict) -> list[ExploreResult]:
    results = []
    for item in raw.get("results", []):
        flight = item.get("flights", {})
        results.append(ExploreResult(
            destination=item.get("city", "Unknown"),
            start_date=item.get("start_date", ""),
            end_date=item.get("end_date", ""),
            price=flight.get("price", 0),
            airline=flight.get("airlines", [{}])[0].get("name", "Unknown") if flight.get("airlines") else "Unknown",
            stops=flight.get("stops", 0),
            cheapest=item.get("cheapest_flight", False),
        ))
    return results


def search_one_way(
    departure_id: str,
    arrival_id: str,
    date: str,
    shared: dict,
) -> list[FlightResult]:
    if config.DEMO_MODE:
        return mock_data.mock_flight_results("one_way")

    import serpapi
    params = _build_base_params(shared)
    params.update({
        "type": 2,
        "departure_id": departure_id,
        "arrival_id": arrival_id,
        "outbound_date": date,
    })
    return _parse_flight_results(dict(serpapi.search(params)))


def search_round_trip(
    departure_id: str,
    arrival_id: str,
    outbound_date: str,
    return_date: str,
    shared: dict,
) -> list[FlightResult]:
    if config.DEMO_MODE:
        return mock_data.mock_flight_results("round_trip")

    import serpapi
    params = _build_base_params(shared)
    params.update({
        "type": 1,
        "departure_id": departure_id,
        "arrival_id": arrival_id,
        "outbound_date": outbound_date,
        "return_date": return_date,
    })
    raw = dict(serpapi.search(params))
    outbound = _parse_flight_results(raw)

    if outbound and outbound[0].departure_token:
        params2 = _build_base_params(shared)
        params2.update({
            "type": 1,
            "departure_id": departure_id,
            "arrival_id": arrival_id,
            "outbound_date": outbound_date,
            "return_date": return_date,
            "departure_token": outbound[0].departure_token,
        })
        return_flights = _parse_flight_results(dict(serpapi.search(params2)))
        return outbound + return_flights

    return outbound


def search_multi_city(
    legs: list[FlightLeg],
    shared: dict,
) -> list[list[FlightResult]]:
    if config.DEMO_MODE:
        results = mock_data.mock_multi_city_results()
        return results[: len(legs)]

    import serpapi
    all_leg_results: list[list[FlightResult]] = []
    current_token: str | None = None

    for i, leg in enumerate(legs):
        params = _build_base_params(shared)
        params.update({
            "type": 3,
            "departure_id": leg.departure_id,
            "arrival_id": leg.arrival_id,
            "outbound_date": leg.date,
            "deep_search": "true",
        })
        if current_token:
            params["departure_token"] = current_token

        raw = dict(serpapi.search(params))
        leg_results = _parse_flight_results(raw)
        all_leg_results.append(leg_results)

        if leg_results and i < len(legs) - 1:
            cheapest = min(leg_results, key=lambda r: r.price)
            current_token = cheapest.departure_token

    return all_leg_results


def search_explore(
    departure_id: str,
    month: int,
    duration: int,
    shared: dict,
) -> list[ExploreResult]:
    if config.DEMO_MODE:
        return mock_data.mock_explore_results()

    import serpapi
    params = {
        "engine": "google_travel_explore",
        "api_key": config.SERPAPI_KEY,
        "hl": "ja",
        "currency": "JPY",
        "departure_id": departure_id,
        "travel_class": shared.get("travel_class", 1),
        "adults": shared.get("adults", 1),
        "stops": shared.get("stops", 0),
        "month": month,
        "duration": duration,
    }
    return _parse_explore_results(dict(serpapi.search(params)))
