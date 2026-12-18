from typing import Literal
from pydantic import BaseModel, Field

FoodCategory = Literal[
    "cooked_meals",
    "bakery_pastries",
    "fresh_produce",
    "dairy_beverages",
    "packaged_dry_goods",
    "snacks_sweets",
]

FoodType = Literal["veg", "non_veg", "vegan"]
StorageRequirement = Literal[
    "ambient",
    "refrigerated_4c",
    "frozen_minus18c",
    "hot_hold_60c",
]


class DonationCreateRequest(BaseModel):
    food_name: str = Field(..., min_length=2, max_length=160)
    food_category: FoodCategory
    food_type: FoodType = "veg"
    quantity: float = Field(..., gt=0, le=50000)
    quantity_unit: Literal["kg", "meals", "packets", "liters", "boxes"] = "meals"
    prepared_at: str = Field(..., description="ISO-8601 timestamp when food was prepared")
    collection_deadline: str = Field(..., description="ISO-8601 timestamp before which food must be collected")
    storage_requirement: StorageRequirement = "hot_hold_60c"
    storage_temperature_c: float | None = Field(default=None, ge=-30, le=100)
    allergens: list[str] = Field(default_factory=list)
    is_properly_labeled: bool = True
    hygiene_confirmed: bool = True
    safety_notes: str = Field(default="", max_length=400)
    pickup_address: str = Field(..., min_length=5, max_length=300)
    area_zone: str = Field(default="Central Chennai", max_length=120)
    city: str = Field(default="Chennai", max_length=80)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    additional_instructions: str = Field(default="", max_length=500)
    image_url: str | None = None
    ai_classification: dict | None = None


class DonationUpdateRequest(BaseModel):
    food_name: str | None = Field(default=None, min_length=2, max_length=160)
    food_category: FoodCategory | None = None
    food_type: FoodType | None = None
    quantity: float | None = Field(default=None, gt=0, le=50000)
    quantity_unit: Literal["kg", "meals", "packets", "liters", "boxes"] | None = None
    collection_deadline: str | None = None
    storage_requirement: StorageRequirement | None = None
    storage_temperature_c: float | None = None
    allergens: list[str] | None = None
    pickup_address: str | None = None
    area_zone: str | None = None
    additional_instructions: str | None = None


class DonationRequestCreate(BaseModel):
    requested_quantity: float = Field(..., gt=0, le=50000)
    notes: str = Field(default="", max_length=400)
    self_pickup: bool = False


class DonationRequestDecision(BaseModel):
    action: Literal["accept", "reject"]
    volunteer_id: str | None = None
    notes: str = Field(default="", max_length=300)
