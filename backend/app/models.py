from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Location(Base):
    __tablename__ = "locations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(255), default="")
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    demand: Mapped[int] = mapped_column(Integer, default=0)
    tw_start: Mapped[int] = mapped_column(Integer, default=0)      # minutes after midnight
    tw_end: Mapped[int] = mapped_column(Integer, default=1439)
    service_min: Mapped[int] = mapped_column(Integer, default=5)
    is_depot: Mapped[bool] = mapped_column(Boolean, default=False)


class SavedRoute(Base):
    __tablename__ = "saved_routes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    params: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)
