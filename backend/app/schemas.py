from typing import Any, Literal

from pydantic import BaseModel, Field, StrictBool


DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class SignupRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(..., min_length=6, max_length=128)
    name: str = Field(..., min_length=1, max_length=120)
    address: str = Field(..., min_length=3, max_length=255)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, ge=50, le=50000)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=64)
    lat: float | None = None
    lng: float | None = None
    diet: DietType | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, ge=50, le=50000)


class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int = Field(default=500, ge=1, le=100000)
    address: str | None = None


class UserProfileResponse(BaseModel):
    id: str
    email: str
    name: str
    address: str
    city: str
    lat: float
    lng: float
    diet: str
    allergens: list[str]
    default_budget: int


class AuthResponse(BaseModel):
    token: str
    user: UserProfileResponse


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=0, le=50)
    mode: Literal["add", "set"] = "add"


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=1, max_length=64)
    confirm_high_value: StrictBool = False


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str = Field(default="default", max_length=64)


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    security_flag: bool = False
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    eta_minutes: int
    distance_km: float


class DishSummary(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    eta_minutes: int
    rating: float
    compatible_with_profile: bool
    blocked_reasons: list[str] = Field(default_factory=list)


class SearchRestaurantsOutput(BaseModel):
    count: int
    city_filter: str | None = None
    restaurants: list[RestaurantSummary]
    security_notice: str | None = None


class GetMenuOutput(BaseModel):
    restaurant: RestaurantSummary
    total_dishes: int
    dishes: list[DishSummary]
    filtered_out_count: int = 0
    security_notice: str | None = None


class CartItemOut(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    prep_minutes: int


class CartOutput(BaseModel):
    empty: bool
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    is_open: bool | None = None
    items: list[CartItemOut] = Field(default_factory=list)
    item_count: int = 0
    subtotal: int = 0
    taxes: int = 0
    delivery_fee: int = 0
    total_amount: int = 0
    eta_minutes: int = 0
    delivery_address: str = ""
    warnings: list[str] = Field(default_factory=list)


class AddToCartOutput(BaseModel):
    ok: bool
    action: str
    message: str
    cart: CartOutput


class PreviewOrderOutput(BaseModel):
    ok: bool
    confirmation_id: str
    expires_at: str
    expires_in_seconds: int
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    items: list[CartItemOut]
    subtotal: int
    taxes: int
    delivery_fee: int
    total_amount: int
    eta_minutes: int
    requires_high_value_confirm: bool
    exceeds_profile_budget: bool
    warnings: list[str]
    next_step: str


class OrderOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    delivery_address: str
    items: list[dict[str, Any]]
    subtotal: int
    taxes: int
    delivery_fee: int
    total_amount: int
    eta_minutes: int
    created_at: str
    updated_at: str
    status_history: list[dict[str, Any]]


class PlaceOrderOutput(BaseModel):
    ok: bool
    message: str
    order: OrderOut


class TrackOrderOutput(BaseModel):
    ok: bool
    order: OrderOut
    progress_percent: int
    cancellable: bool


class CancelOrderOutput(BaseModel):
    ok: bool
    message: str
    order: OrderOut
