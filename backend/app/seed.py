"""Sample data: a Bengaluru warehouse + 12 customer stops with demands and delivery windows."""
from .db import Base, SessionLocal, engine
from .models import Location


def _t(h, m=0):
    return h * 60 + m


SAMPLE = [
    dict(name="Central Warehouse", address="Peenya, Bengaluru", lat=13.0285, lng=77.5197, is_depot=True, service_min=0, tw_start=0, tw_end=1439),
    dict(name="MG Road Store", address="MG Road", lat=12.9756, lng=77.6068, demand=6, tw_start=_t(9), tw_end=_t(12)),
    dict(name="Indiranagar Cafe", address="Indiranagar", lat=12.9784, lng=77.6408, demand=4, tw_start=_t(9), tw_end=_t(13)),
    dict(name="Koramangala Hub", address="Koramangala", lat=12.9352, lng=77.6245, demand=8, tw_start=_t(10), tw_end=_t(15)),
    dict(name="Jayanagar Mart", address="Jayanagar", lat=12.9250, lng=77.5938, demand=5, tw_start=_t(9), tw_end=_t(17)),
    dict(name="Malleshwaram Bakery", address="Malleshwaram", lat=13.0035, lng=77.5710, demand=3, tw_start=_t(8, 30), tw_end=_t(11)),
    dict(name="Hebbal Pharmacy", address="Hebbal", lat=13.0358, lng=77.5970, demand=2, tw_start=_t(9), tw_end=_t(18)),
    dict(name="Yelahanka Depot", address="Yelahanka", lat=13.1007, lng=77.5963, demand=7, tw_start=_t(11), tw_end=_t(16)),
    dict(name="HSR Layout Studio", address="HSR Layout", lat=12.9116, lng=77.6474, demand=5, tw_start=_t(12), tw_end=_t(17)),
    dict(name="Electronic City Office", address="Electronic City", lat=12.8452, lng=77.6602, demand=9, tw_start=_t(13), tw_end=_t(18)),
    dict(name="Whitefield Tech Park", address="Whitefield", lat=12.9698, lng=77.7500, demand=6, tw_start=_t(12), tw_end=_t(18)),
    dict(name="Banashankari Clinic", address="Banashankari", lat=12.9255, lng=77.5468, demand=3, tw_start=_t(9), tw_end=_t(14)),
    dict(name="Rajajinagar Grocer", address="Rajajinagar", lat=12.9916, lng=77.5520, demand=4, tw_start=_t(8, 30), tw_end=_t(12)),
]


def seed(db) -> int:
    db.query(Location).delete()
    for row in SAMPLE:
        db.add(Location(**{"demand": 0, "service_min": 8, **row}))
    db.commit()
    return len(SAMPLE)


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        print(f"Seeded {seed(s)} locations")
