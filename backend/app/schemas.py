from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LocationIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    address: str = Field("", max_length=255)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    demand: int = Field(0, ge=0, le=100_000)
    tw_start: int = Field(0, ge=0, le=1439, description="Window opens (minutes after midnight)")
    tw_end: int = Field(1439, ge=1, le=2880, description="Window closes (minutes after midnight)")
    service_min: int = Field(5, ge=0, le=600)
    is_depot: bool = False

    @model_validator(mode="after")
    def _check(self):
        if self.tw_end <= self.tw_start:
            raise ValueError("tw_end must be later than tw_start")
        if (self.lat is None) != (self.lng is None):
            raise ValueError("provide both lat and lng, or neither")
        if self.lat is None and not self.address.strip():
            raise ValueError("provide coordinates or an address to geocode")
        return self


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    address: str
    lat: float
    lng: float
    demand: int
    tw_start: int
    tw_end: int
    service_min: int
    is_depot: bool


class OptimizeIn(BaseModel):
    name: str = Field("Route plan", min_length=1, max_length=120)
    location_ids: list[int] | None = None
    depot_id: int | None = None
    vehicles: int = Field(1, ge=1, le=20)
    capacity: int = Field(100, ge=1, le=1_000_000)
    objective: Literal["distance", "time"] = "distance"
    start_min: int = Field(480, ge=0, le=1439)
    speed_kmh: float = Field(30.0, ge=5, le=120)
    time_limit_s: int = Field(3, ge=1, le=30)
    save: bool = True
