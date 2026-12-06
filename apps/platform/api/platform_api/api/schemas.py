"""Request and response models. These shape the OpenAPI schema the frontend types are generated from."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ItemCreate(BaseModel):
    # Trim before the length check, so what is validated is what is stored.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime


class Health(BaseModel):
    status: str
    database: str


class ExpedienteSummary(BaseModel):
    """One expediente as e-SEIA lists it; ``seia_id`` is absent only for expedientes from other origins."""

    model_config = ConfigDict(from_attributes=True)

    seia_id: int | None
    name: str
    instrument: str | None
    listing_status: str | None
    filed_on: date | None
    url: str | None


class NearbyProjectOut(BaseModel):
    id: int
    name: str
    distance_m: float = Field(description="Metres from the point to the project's nearest surveyed expediente.")
    lon: float
    lat: float
    expediente: ExpedienteSummary = Field(description="The nearest expediente, the one the distance is to.")


class ExpedienteOut(ExpedienteSummary):
    titular_name: str | None
    qualified_on: date | None
    investment_usd: Decimal | None
    typology_letter: str | None
    typology_name: str | None
    region_label: str | None = Field(description="As e-SEIA states it, such as 'Interregional'.")
    location_quality: str = Field(description="surveyed, placeholder (a whole-degree stand-in) or missing.")
    lon: float | None = Field(description="Set only for a surveyed point.")
    lat: float | None = Field(description="Set only for a surveyed point.")


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: int
    name: str
    roman: str


class ComunaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cut: str
    name: str
    region_code: int


class ProjectOut(BaseModel):
    id: int
    name: str
    expedientes: list[ExpedienteOut] = Field(description="Newest filing first.")
    comunas: list[ComunaOut] = Field(description="The comunas its expedientes list, by CUT.")
    regions: list[RegionOut] = Field(description="The regions of those comunas, by code.")
