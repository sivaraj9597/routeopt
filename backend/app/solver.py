"""Capacitated VRP with time windows (CVRPTW) on Google OR-Tools.

Units: distance in metres, time in minutes after midnight. Stops that cannot be served
(capacity or time-window infeasible) are dropped with a penalty and reported as `unassigned`
instead of failing the whole plan.
"""
try:  # OR-Tools is the preferred production solver; keep an offline fallback for tests/dev.
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
except ImportError:  # pragma: no cover - exercised in offline environments
    pywrapcp = routing_enums_pb2 = None

from .geo import build_matrices

HORIZON = 48 * 60
PENALTY = 10_000_000
STOP_KEYS = ("id", "name", "address", "lat", "lng", "demand", "tw_start", "tw_end", "service_min")


class Infeasible(Exception):
    pass


def solve(depot, stops, vehicles, capacity, objective="distance", start_min=480,
          speed_kmh=30.0, time_limit_s=3):
    nodes = [dict(depot, demand=0, service_min=0, tw_start=0, tw_end=HORIZON, address=depot.get("address", ""))] + stops
    if pywrapcp is None:
        return _solve_fallback(nodes, vehicles, capacity, objective, start_min, speed_kmh)
    n = len(nodes)
    dist, tmin = build_matrices([(x["lat"], x["lng"]) for x in nodes], speed_kmh)

    manager = pywrapcp.RoutingIndexManager(n, vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    def arc_cost(i, j):
        a, b = manager.IndexToNode(i), manager.IndexToNode(j)
        return dist[a][b] if objective == "distance" else tmin[a][b] * 1000

    routing.SetArcCostEvaluatorOfAllVehicles(routing.RegisterTransitCallback(arc_cost))

    def time_cb(i, j):
        a, b = manager.IndexToNode(i), manager.IndexToNode(j)
        return tmin[a][b] + nodes[a]["service_min"]

    routing.AddDimension(routing.RegisterTransitCallback(time_cb), HORIZON, HORIZON, False, "Time")
    td = routing.GetDimensionOrDie("Time")
    for node in range(1, n):
        td.CumulVar(manager.NodeToIndex(node)).SetRange(nodes[node]["tw_start"], nodes[node]["tw_end"])
    for v in range(vehicles):
        td.CumulVar(routing.Start(v)).SetRange(start_min, start_min)
        routing.AddVariableMinimizedByFinalizer(td.CumulVar(routing.End(v)))

    demand_cb = routing.RegisterUnaryTransitCallback(lambda i: nodes[manager.IndexToNode(i)]["demand"])
    routing.AddDimensionWithVehicleCapacity(demand_cb, 0, [capacity] * vehicles, True, "Load")
    for node in range(1, n):
        routing.AddDisjunction([manager.NodeToIndex(node)], PENALTY)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromSeconds(int(time_limit_s))
    sol = routing.SolveWithParameters(params)
    if sol is None:
        raise Infeasible("No feasible plan found")

    routes, served = [], []
    for v in range(vehicles):
        idx = sol.Value(routing.NextVar(routing.Start(v)))
        prev, depart = 0, start_min
        out, dm, tm, load = [], 0, 0, 0
        while not routing.IsEnd(idx):
            node = manager.IndexToNode(idx)
            arr = sol.Min(td.CumulVar(idx))
            wait = max(0, arr - (depart + tmin[prev][node]))
            out.append({**{k: nodes[node][k] for k in STOP_KEYS}, "arrival_min": arr,
                        "wait_min": wait, "leg_m": dist[prev][node]})
            dm += dist[prev][node]; tm += tmin[prev][node]; load += nodes[node]["demand"]
            served.append(node)
            prev, depart = node, arr + nodes[node]["service_min"]
            idx = sol.Value(routing.NextVar(idx))
        if not out:
            continue
        dm += dist[prev][0]; tm += tmin[prev][0]
        end = depart + tmin[prev][0]
        routes.append({"vehicle": v + 1, "stops": out, "distance_m": dm, "drive_min": tm,
                       "end_min": end, "duration_min": end - start_min, "load": load})

    # Baseline: same served stops visited in the order the user entered them, one vehicle.
    order = sorted(served)
    seq = [0] + order + [0]
    b_dist = sum(dist[a][b] for a, b in zip(seq, seq[1:]))
    b_drive = sum(tmin[a][b] for a, b in zip(seq, seq[1:]))
    tot_d = sum(r["distance_m"] for r in routes)
    tot_t = sum(r["drive_min"] for r in routes)
    saving = round(100 * (b_dist - tot_d) / b_dist, 1) if b_dist else 0.0
    return {
        "depot": {k: nodes[0][k] for k in ("id", "name", "address", "lat", "lng")},
        "objective": objective,
        "start_min": start_min,
        "routes": routes,
        "unassigned": [{k: nodes[i][k] for k in STOP_KEYS} for i in range(1, n) if i not in served],
        "summary": {
            "distance_m": tot_d, "drive_min": tot_t,
            "finish_min": max((r["end_min"] for r in routes), default=start_min),
            "vehicles_used": len(routes), "served": len(served), "total_stops": n - 1,
            "baseline": {"distance_m": b_dist, "drive_min": b_drive},
            "savings_pct": max(saving, 0.0),
        },
    }


def _solve_fallback(nodes, vehicles, capacity, objective, start_min, speed_kmh):
    """Dependency-free insertion heuristic used only when OR-Tools is unavailable.

    It respects vehicle capacity and time windows, then applies feasible 2-opt
    improvements. Install OR-Tools for the full CVRPTW search in production.
    """
    n = len(nodes)
    dist, tmin = build_matrices([(x["lat"], x["lng"]) for x in nodes], speed_kmh)
    routes = [[] for _ in range(vehicles)]
    loads = [0] * vehicles

    def schedule(route):
        now, prev, total_dist, drive = start_min, 0, 0, 0
        timeline = []
        for node in route:
            travel = tmin[prev][node]
            arrival = now + travel
            service_start = max(arrival, nodes[node]["tw_start"])
            if service_start > nodes[node]["tw_end"]:
                return None
            wait = max(0, service_start - arrival)
            timeline.append((service_start, wait, dist[prev][node]))
            total_dist += dist[prev][node]
            drive += travel
            now = service_start + nodes[node]["service_min"]
            prev = node
        total_dist += dist[prev][0]
        drive += tmin[prev][0]
        return {"timeline": timeline, "distance": total_dist, "drive": drive,
                "end": now + tmin[prev][0]}

    def edge_cost(a, b):
        return dist[a][b] if objective == "distance" else tmin[a][b] * 1000

    # Constrained stops first prevents narrow windows being crowded out.
    candidates = sorted(range(1, n), key=lambda i: (nodes[i]["tw_end"], nodes[i]["tw_start"], -nodes[i]["demand"]))
    unassigned = set(candidates)
    for node in candidates:
        demand = nodes[node]["demand"]
        if demand > capacity:
            continue
        best = None
        for v, route in enumerate(routes):
            if loads[v] + demand > capacity:
                continue
            for pos in range(len(route) + 1):
                proposal = route[:pos] + [node] + route[pos:]
                result = schedule(proposal)
                if result is None:
                    continue
                prev = route[pos - 1] if pos else 0
                nxt = route[pos] if pos < len(route) else 0
                delta = edge_cost(prev, node) + edge_cost(node, nxt) - edge_cost(prev, nxt)
                candidate = (delta, result["end"], v, pos)
                if best is None or candidate < best:
                    best = candidate
        if best is not None:
            _, _, v, pos = best
            routes[v].insert(pos, node)
            loads[v] += demand
            unassigned.discard(node)

    # Improve each route with feasible 2-opt reversals.
    for v, route in enumerate(routes):
        improved = True
        while improved and len(route) >= 3:
            improved = False
            current = schedule(route)
            for i in range(len(route) - 1):
                for j in range(i + 1, len(route)):
                    proposal = route[:i] + list(reversed(route[i:j + 1])) + route[j + 1:]
                    result = schedule(proposal)
                    if result and result["distance"] < current["distance"]:
                        routes[v] = route = proposal
                        current = result
                        improved = True
                        break
                if improved:
                    break

    out_routes, served = [], set()
    for v, route in enumerate(routes):
        if not route:
            continue
        timing = schedule(route)
        out_stops = []
        for node, (arrival, wait, leg_m) in zip(route, timing["timeline"]):
            out_stops.append({**{k: nodes[node].get(k) for k in STOP_KEYS},
                              "arrival_min": arrival, "wait_min": wait, "leg_m": leg_m})
            served.add(node)
        out_routes.append({"vehicle": v + 1, "stops": out_stops,
                           "distance_m": timing["distance"], "drive_min": timing["drive"],
                           "end_min": timing["end"], "duration_min": timing["end"] - start_min,
                           "load": loads[v]})

    ordered = sorted(served)
    baseline_seq = [0] + ordered + [0]
    baseline_dist = sum(dist[a][b] for a, b in zip(baseline_seq, baseline_seq[1:]))
    baseline_drive = sum(tmin[a][b] for a, b in zip(baseline_seq, baseline_seq[1:]))
    total_dist = sum(r["distance_m"] for r in out_routes)
    total_drive = sum(r["drive_min"] for r in out_routes)
    savings = round(100 * (baseline_dist - total_dist) / baseline_dist, 1) if baseline_dist else 0.0
    return {
        "depot": {k: nodes[0].get(k) for k in ("id", "name", "address", "lat", "lng")},
        "objective": objective, "start_min": start_min, "routes": out_routes,
        "unassigned": [{k: nodes[i].get(k) for k in STOP_KEYS} for i in range(1, n) if i not in served],
        "summary": {"distance_m": total_dist, "drive_min": total_drive,
                    "finish_min": max((r["end_min"] for r in out_routes), default=start_min),
                    "vehicles_used": len(out_routes), "served": len(served), "total_stops": n - 1,
                    "baseline": {"distance_m": baseline_dist, "drive_min": baseline_drive},
                    "savings_pct": max(savings, 0.0)},
    }
