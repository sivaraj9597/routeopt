from app import geo


def loc(**kw):
    base = dict(name="X", lat=12.97, lng=77.59, demand=2)
    return {**base, **kw}


def test_validation_errors(client):
    assert client.post("/api/locations", json=loc(tw_start=600, tw_end=500)).status_code == 422
    assert client.post("/api/locations", json=loc(lat=120)).status_code == 422
    assert client.post("/api/locations", json={"name": "No place"}).status_code == 422
    assert client.post("/api/locations", json=loc(demand=-1)).status_code == 422


def test_crud_and_single_depot(client):
    a = client.post("/api/locations", json=loc(name="A", is_depot=True)).json()
    b = client.post("/api/locations", json=loc(name="B", is_depot=True)).json()
    depots = [l["id"] for l in client.get("/api/locations").json() if l["is_depot"]]
    assert depots == [b["id"]]
    assert client.put(f"/api/locations/{a['id']}", json=loc(name="A2")).json()["name"] == "A2"
    assert client.delete(f"/api/locations/{a['id']}").status_code == 204
    assert client.delete(f"/api/locations/{a['id']}").status_code == 404


def test_address_geocoding_and_failure(client, monkeypatch):
    monkeypatch.setattr(geo, "geocode", lambda q: {"lat": 12.9, "lng": 77.6, "display": q} if q == "ok" else None)
    assert client.post("/api/locations", json={"name": "G", "address": "ok"}).json()["lat"] == 12.9
    assert client.post("/api/locations", json={"name": "G", "address": "nowhere"}).status_code == 422


def test_optimize_requires_depot_and_stops(client):
    assert client.post("/api/optimize", json={}).status_code == 422
    client.post("/api/locations", json=loc(name="D", is_depot=True))
    assert client.post("/api/optimize", json={}).status_code == 422  # no stops


def test_optimize_save_and_history(client):
    assert client.post("/api/seed").json()["inserted"] == 13
    r = client.post("/api/optimize", json={"vehicles": 2, "capacity": 30, "name": "Morning", "time_limit_s": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["served"] + len(body["unassigned"]) == 12
    assert body["summary"]["savings_pct"] >= 0
    hist = client.get("/api/routes").json()
    assert hist[0]["name"] == "Morning"
    assert client.get(f"/api/routes/{body['id']}").json()["routes"]
    assert client.delete(f"/api/routes/{body['id']}").status_code == 204
    assert client.get(f"/api/routes/{body['id']}").status_code == 404


def test_optimize_bad_inputs(client):
    client.post("/api/seed")
    assert client.post("/api/optimize", json={"vehicles": 0}).status_code == 422
    assert client.post("/api/optimize", json={"location_ids": [9999]}).status_code == 422
