import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from . import geo, solver
from .db import Base, SessionLocal, engine, get_db
from .models import Location, SavedRoute
from .schemas import LocationIn, LocationOut, OptimizeIn
from .seed import seed

MAX_STOPS = 100


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    if os.getenv("SEED_ON_START", "1") == "1":
        with SessionLocal() as db:
            if db.query(Location).count() == 0:
                seed(db)
    yield


app = FastAPI(title="RouteOpt API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(geo.GeocodeError)
async def _geo_err(_, exc):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(solver.Infeasible)
async def _infeasible(_, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


api = APIRouter(prefix="/api")


def _resolve(body: LocationIn) -> dict:
    data = body.model_dump()
    if data["lat"] is None:
        hit = geo.geocode(data["address"])
        if not hit:
            raise HTTPException(422, f"Could not find coordinates for address '{data['address']}'")
        data["lat"], data["lng"] = hit["lat"], hit["lng"]
    return data


def _single_depot(db: Session, keep_id: int):
    db.query(Location).filter(Location.id != keep_id, Location.is_depot.is_(True)).update({"is_depot": False})


@api.get("/health")
def health():
    return {"status": "ok"}


@api.get("/geocode")
def geocode(q: str = Query(min_length=3, max_length=255)):
    hit = geo.geocode(q)
    if not hit:
        raise HTTPException(404, "Address not found")
    return hit


@api.get("/locations", response_model=list[LocationOut])
def list_locations(db: Session = Depends(get_db)):
    return db.query(Location).order_by(Location.is_depot.desc(), Location.id).all()


@api.post("/locations", response_model=LocationOut, status_code=201)
def create_location(body: LocationIn, db: Session = Depends(get_db)):
    loc = Location(**_resolve(body))
    db.add(loc)
    db.flush()
    if loc.is_depot:
        _single_depot(db, loc.id)
    db.commit()
    db.refresh(loc)
    return loc


@api.put("/locations/{loc_id}", response_model=LocationOut)
def update_location(loc_id: int, body: LocationIn, db: Session = Depends(get_db)):
    loc = db.get(Location, loc_id)
    if not loc:
        raise HTTPException(404, "Location not found")
    for k, v in _resolve(body).items():
        setattr(loc, k, v)
    if loc.is_depot:
        _single_depot(db, loc.id)
    db.commit()
    db.refresh(loc)
    return loc


@api.delete("/locations/{loc_id}", status_code=204)
def delete_location(loc_id: int, db: Session = Depends(get_db)):
    loc = db.get(Location, loc_id)
    if not loc:
        raise HTTPException(404, "Location not found")
    db.delete(loc)
    db.commit()


@api.post("/seed")
def load_sample(db: Session = Depends(get_db)):
    return {"inserted": seed(db)}


def _dict(l: Location) -> dict:
    return {c: getattr(l, c) for c in ("id", "name", "address", "lat", "lng", "demand", "tw_start", "tw_end", "service_min")}


@api.post("/optimize")
def optimize(body: OptimizeIn, db: Session = Depends(get_db)):
    depot = db.get(Location, body.depot_id) if body.depot_id else db.query(Location).filter_by(is_depot=True).first()
    if not depot:
        raise HTTPException(422, "No depot found. Mark a location as the depot or pass depot_id.")
    pool = [l for l in db.query(Location).order_by(Location.id).all() if l.id != depot.id and not l.is_depot]
    if body.location_ids is not None:
        missing = set(body.location_ids) - {l.id for l in pool}
        if missing:
            raise HTTPException(422, f"Unknown or depot location ids: {sorted(missing)}")
        pool = [l for l in pool if l.id in set(body.location_ids)]
    if not pool:
        raise HTTPException(422, "Add at least one delivery stop.")
    if len(pool) > MAX_STOPS:
        raise HTTPException(422, f"Too many stops ({len(pool)}); the limit is {MAX_STOPS}.")

    result = solver.solve(_dict(depot), [_dict(l) for l in pool], body.vehicles, body.capacity,
                          body.objective, body.start_min, body.speed_kmh, body.time_limit_s)
    result["name"] = body.name
    if body.save:
        row = SavedRoute(name=body.name, params=body.model_dump(exclude={"save"}), result=result)
        db.add(row)
        db.commit()
        result["id"] = row.id
    return result


@api.get("/routes")
def list_routes(db: Session = Depends(get_db)):
    rows = db.query(SavedRoute).order_by(SavedRoute.id.desc()).limit(100).all()
    return [{"id": r.id, "name": r.name, "created_at": r.created_at.isoformat(), "params": r.params,
             "summary": r.result["summary"]} for r in rows]


@api.get("/routes/{route_id}")
def get_route(route_id: int, db: Session = Depends(get_db)):
    r = db.get(SavedRoute, route_id)
    if not r:
        raise HTTPException(404, "Route not found")
    return {**r.result, "id": r.id, "name": r.name, "created_at": r.created_at.isoformat()}


@api.delete("/routes/{route_id}", status_code=204)
def delete_route(route_id: int, db: Session = Depends(get_db)):
    r = db.get(SavedRoute, route_id)
    if not r:
        raise HTTPException(404, "Route not found")
    db.delete(r)
    db.commit()


app.include_router(api)
