from app.solver import solve

DEPOT = dict(id=0, name="Depot", address="", lat=12.97, lng=77.59)


def stop(i, lat, lng, demand=1, tw=(0, 1439), svc=5):
    return dict(id=i, name=f"S{i}", address="", lat=lat, lng=lng, demand=demand,
                tw_start=tw[0], tw_end=tw[1], service_min=svc)


def test_optimized_not_worse_than_input_order():
    pts = [(13.05, 77.50), (12.90, 77.70), (13.00, 77.52), (12.92, 77.68), (13.04, 77.55), (12.95, 77.66)]
    stops = [stop(i + 1, *p) for i, p in enumerate(pts)]
    r = solve(DEPOT, stops, 1, 100, time_limit_s=1)
    assert r["summary"]["served"] == 6 and not r["unassigned"]
    assert r["summary"]["distance_m"] <= r["summary"]["baseline"]["distance_m"]


def test_capacity_is_respected():
    stops = [stop(i, 12.9 + i * 0.02, 77.5 + i * 0.02, demand=5) for i in range(1, 5)]
    r = solve(DEPOT, stops, 2, 10, time_limit_s=1)
    assert r["summary"]["served"] == 4
    assert all(route["load"] <= 10 for route in r["routes"])
    assert len(r["routes"]) == 2


def test_overweight_stop_is_unassigned():
    r = solve(DEPOT, [stop(1, 12.98, 77.60, demand=50), stop(2, 12.99, 77.61, demand=2)], 1, 10, time_limit_s=1)
    assert [u["id"] for u in r["unassigned"]] == [1]


def test_time_windows_are_respected_and_infeasible_dropped():
    stops = [stop(1, 13.00, 77.62, tw=(600, 660)),          # opens at 10:00
             stop(2, 13.15, 77.75, tw=(480, 481))]          # impossible: ~20 km away, closes 1 min after start
    r = solve(DEPOT, stops, 1, 100, start_min=480, time_limit_s=1)
    served = {s["id"]: s for rt in r["routes"] for s in rt["stops"]}
    assert 1 in served and 600 <= served[1]["arrival_min"] <= 660
    assert [u["id"] for u in r["unassigned"]] == [2]
