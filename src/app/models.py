"""Shapes of the JSON responses."""

from pydantic import BaseModel, Field


class Outlet(BaseModel):
    id: int = Field(description="Use it with /v1/outlets/{id}")
    name: str
    distance_km: float = Field(description="Straight-line distance, not road distance")
    queue_minutes: int | None = Field(
        description="Queue in minutes. null when the source shows no value or an unknown format"
    )
    queue_text: str | None = Field(description="Queue exactly as the source shows it, or null")
    lat: float | None
    lng: float | None
    maps_url: str | None = Field(description="Google Maps link")


class SearchMeta(BaseModel):
    count: int
    lat: float
    lng: float
    radius_km: int = Field(description="Search radius, fixed by the source")


class OutletList(BaseModel):
    data: list[Outlet]
    meta: SearchMeta


class OutletDetail(BaseModel):
    id: int
    name: str
    address: str | None
    photos: list[str]
    lat: float | None
    lng: float | None
    maps_url: str | None = Field(description="Google Maps link")


class OutletResult(BaseModel):
    data: OutletDetail


class ErrorBody(BaseModel):
    code: str
    message: str


class Error(BaseModel):
    error: ErrorBody
