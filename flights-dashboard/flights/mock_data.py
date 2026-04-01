from .models import FlightResult, ExploreResult


def mock_flight_results(trip_type: str = "one_way") -> list[FlightResult]:
    outbound = [
        FlightResult(
            airline="JAL",
            price=85000,
            duration_minutes=780,
            stops=0,
            departure_time="10:30",
            arrival_time="14:50",
            departure_airport="HND",
            arrival_airport="LHR",
            layover_airports=[],
            booking_token="mock_booking_token_1",
            departure_token="mock_departure_token_1",
        ),
        FlightResult(
            airline="ANA",
            price=79800,
            duration_minutes=800,
            stops=0,
            departure_time="12:00",
            arrival_time="16:30",
            departure_airport="NRT",
            arrival_airport="LHR",
            layover_airports=[],
            booking_token="mock_booking_token_2",
            departure_token="mock_departure_token_2",
        ),
        FlightResult(
            airline="British Airways",
            price=72000,
            duration_minutes=870,
            stops=1,
            departure_time="09:15",
            arrival_time="16:45",
            departure_airport="NRT",
            arrival_airport="LHR",
            layover_airports=["DOH"],
            booking_token="mock_booking_token_3",
            departure_token="mock_departure_token_3",
        ),
        FlightResult(
            airline="Emirates",
            price=68500,
            duration_minutes=940,
            stops=1,
            departure_time="23:55",
            arrival_time="13:35+1",
            departure_airport="NRT",
            arrival_airport="LHR",
            layover_airports=["DXB"],
            booking_token="mock_booking_token_4",
            departure_token="mock_departure_token_4",
        ),
        FlightResult(
            airline="Finnair",
            price=61000,
            duration_minutes=910,
            stops=1,
            departure_time="11:20",
            arrival_time="18:50",
            departure_airport="NRT",
            arrival_airport="LHR",
            layover_airports=["HEL"],
            booking_token="mock_booking_token_5",
            departure_token="mock_departure_token_5",
        ),
    ]

    if trip_type == "round_trip":
        return_flights = [
            FlightResult(
                airline="JAL",
                price=88000,
                duration_minutes=750,
                stops=0,
                departure_time="13:00",
                arrival_time="09:30+1",
                departure_airport="LHR",
                arrival_airport="HND",
                layover_airports=[],
                booking_token="mock_rt_token_1",
                departure_token="mock_rt_dep_token_1",
            ),
            FlightResult(
                airline="ANA",
                price=82000,
                duration_minutes=760,
                stops=0,
                departure_time="11:30",
                arrival_time="08:00+1",
                departure_airport="LHR",
                arrival_airport="NRT",
                layover_airports=[],
                booking_token="mock_rt_token_2",
                departure_token="mock_rt_dep_token_2",
            ),
        ]
        return outbound + return_flights

    return outbound


def mock_multi_city_results() -> list[list[FlightResult]]:
    leg1 = [
        FlightResult(
            airline="JAL",
            price=55000,
            duration_minutes=390,
            stops=0,
            departure_time="09:00",
            arrival_time="15:30",
            departure_airport="TYO",
            arrival_airport="CDG",
            layover_airports=[],
            booking_token="mc_leg1_token_1",
            departure_token="mc_leg1_dep_1",
        ),
        FlightResult(
            airline="Air France",
            price=48000,
            duration_minutes=420,
            stops=1,
            departure_time="07:20",
            arrival_time="15:00",
            departure_airport="NRT",
            arrival_airport="CDG",
            layover_airports=["AMS"],
            booking_token="mc_leg1_token_2",
            departure_token="mc_leg1_dep_2",
        ),
    ]
    leg2 = [
        FlightResult(
            airline="Eurostar/Air France",
            price=18000,
            duration_minutes=130,
            stops=0,
            departure_time="10:00",
            arrival_time="12:10",
            departure_airport="CDG",
            arrival_airport="LHR",
            layover_airports=[],
            booking_token="mc_leg2_token_1",
            departure_token="mc_leg2_dep_1",
        ),
        FlightResult(
            airline="British Airways",
            price=22000,
            duration_minutes=85,
            stops=0,
            departure_time="14:30",
            arrival_time="15:55",
            departure_airport="CDG",
            arrival_airport="LHR",
            layover_airports=[],
            booking_token="mc_leg2_token_2",
            departure_token="mc_leg2_dep_2",
        ),
    ]
    leg3 = [
        FlightResult(
            airline="ANA",
            price=75000,
            duration_minutes=720,
            stops=0,
            departure_time="11:15",
            arrival_time="08:35+1",
            departure_airport="LHR",
            arrival_airport="NRT",
            layover_airports=[],
            booking_token="mc_leg3_token_1",
            departure_token=None,
        ),
        FlightResult(
            airline="JAL",
            price=80000,
            duration_minutes=740,
            stops=0,
            departure_time="14:00",
            arrival_time="11:10+1",
            departure_airport="LHR",
            arrival_airport="HND",
            layover_airports=[],
            booking_token="mc_leg3_token_2",
            departure_token=None,
        ),
    ]
    return [leg1, leg2, leg3]


def mock_explore_results() -> list[ExploreResult]:
    return [
        ExploreResult(destination="バンコク (BKK)", start_date="2026-05-03", end_date="2026-05-10", price=38000, airline="Thai Airways", stops=0, cheapest=True),
        ExploreResult(destination="ソウル (ICN)", start_date="2026-05-01", end_date="2026-05-08", price=22000, airline="ANA", stops=0, cheapest=True),
        ExploreResult(destination="シンガポール (SIN)", start_date="2026-05-10", end_date="2026-05-17", price=45000, airline="Singapore Airlines", stops=0, cheapest=False),
        ExploreResult(destination="ロンドン (LHR)", start_date="2026-06-01", end_date="2026-06-08", price=78000, airline="JAL", stops=0, cheapest=False),
        ExploreResult(destination="パリ (CDG)", start_date="2026-06-14", end_date="2026-06-21", price=72000, airline="Air France", stops=0, cheapest=True),
        ExploreResult(destination="ニューヨーク (JFK)", start_date="2026-05-24", end_date="2026-05-31", price=95000, airline="ANA", stops=0, cheapest=False),
        ExploreResult(destination="ホノルル (HNL)", start_date="2026-07-05", end_date="2026-07-12", price=55000, airline="JAL", stops=0, cheapest=True),
        ExploreResult(destination="台北 (TPE)", start_date="2026-05-01", end_date="2026-05-03", price=18000, airline="EVA Air", stops=0, cheapest=True),
        ExploreResult(destination="シドニー (SYD)", start_date="2026-06-20", end_date="2026-06-27", price=88000, airline="Qantas", stops=1, cheapest=False),
        ExploreResult(destination="バリ (DPS)", start_date="2026-05-17", end_date="2026-05-24", price=52000, airline="Garuda Indonesia", stops=1, cheapest=False),
    ]
