from typing import Literal
from pydantic import BaseModel, Field


class NGORequirementsUpdate(BaseModel):
    organization_name: str | None = Field(default=None, max_length=160)
    registration_number: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=300)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    service_radius_km: float | None = Field(default=None, ge=1, le=100)
    beneficiary_count: int | None = Field(default=None, ge=1, le=50000)
    daily_demand_meals: float | None = Field(default=None, ge=1, le=50000)
    food_requirements: list[str] | None = None
    dietary_preferences: list[str] | None = None
    cold_storage_available: bool | None = None
    transport_available: bool | None = None
    operating_hours: str | None = Field(default=None, max_length=100)


class VolunteerTaskStatusUpdate(BaseModel):
    status: Literal["assigned", "picked_up", "delivered", "completed"]
    notes: str = Field(default="", max_length=400)
    temperature_at_pickup_c: float | None = None
    beneficiaries_served: int | None = Field(default=None, ge=0, le=50000)


class AdminVerificationDecision(BaseModel):
    status: Literal["approved", "rejected", "suspended"]
    notes: str = Field(default="", max_length=400)


class ReportCreateRequest(BaseModel):
    target_type: Literal["donation", "user", "ngo", "volunteer"]
    target_id: str
    reason: str = Field(..., min_length=5, max_length=500)


class ReportResolveRequest(BaseModel):
    status: Literal["investigating", "resolved", "dismissed"]
    resolution_notes: str = Field(..., min_length=2, max_length=500)
    suspend_target: bool = False
