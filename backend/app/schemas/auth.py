from typing import Literal
from pydantic import BaseModel, EmailStr, Field

UserRole = Literal["donor", "ngo", "volunteer", "admin"]
VerificationStatus = Literal["pending", "approved", "rejected", "suspended"]


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    phone: str = Field(..., min_length=7, max_length=24)
    role: Literal["donor", "ngo", "volunteer"]
    organization_name: str | None = Field(default=None, max_length=160)
    donor_type: str | None = Field(default="restaurant")
    city: str = Field(default="Chennai", max_length=80)
    address: str = Field(default="", max_length=300)
    latitude: float = Field(default=13.0827, ge=-90, le=90)
    longitude: float = Field(default=80.2707, ge=-180, le=180)
    preferred_language: Literal["en", "ta"] = "en"
    # NGO specific optional registration fields
    registration_number: str | None = None
    beneficiary_count: int | None = Field(default=50, ge=1, le=50000)
    food_requirements: list[str] | None = None
    # Volunteer specific optional fields
    vehicle_type: str | None = Field(default="two_wheeler")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, min_length=7, max_length=24)
    city: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=300)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    preferred_language: Literal["en", "ta"] | None = None
    organization_name: str | None = None
    donor_type: str | None = None
    fssai_license: str | None = None
    beneficiary_count: int | None = Field(default=None, ge=1, le=50000)
    food_requirements: list[str] | None = None
    dietary_preferences: list[str] | None = None
    cold_storage_available: bool | None = None
    vehicle_type: str | None = None
    is_available: bool | None = None
