"""Transport-independent validated inputs and safe catalogue/receipt projections."""
from datetime import UTC
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.catalogue import Allergen, City, Diet, VegType
from app.schemas.accounts import Input, ProfileInput, Tags

RestaurantId = Annotated[str, Field(pattern=r"^R[0-9]{3}$")]
DishId = Annotated[str, Field(pattern=r"^D[0-9]{4}$")]
Quantity = Annotated[int, Field(strict=True, ge=1, le=99)]
Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Secret = Annotated[str, Field(min_length=1, max_length=128)]
Status = Literal["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]
# PostgreSQL renders timestamptz using its session offset. Use one wire representation
# for new values and reloaded proofs, receipts and simulator events alike.
Instant = Annotated[AwareDatetime, AfterValidator(lambda t: t.astimezone(UTC))]


class Limits(Input):
    min_spice: int | None = Field(None, ge=0, le=5, strict=True, exclude_if=lambda v: v is None)
    max_spice: int | None = Field(None, ge=0, le=5, strict=True, exclude_if=lambda v: v is None)
    diet: Diet | None = None
    exclude_allergens: Tags = Field(default_factory=list)
    max_total: int | None = Field(None, ge=0, strict=True)
    max_eta_minutes: int | None = Field(None, ge=0, strict=True)


class Filters(ProfileInput):
    query: Term | None = None
    dish_name: Term | None = None
    dish_id: DishId | None = None
    diet: Diet | None = None
    veg_only: bool = False
    exclude_allergens: Tags = Field(default_factory=list)
    min_spice: int = Field(0, ge=0, le=5)
    max_spice: int = Field(5, ge=0, le=5)
    min_price: int = Field(0, ge=0)
    max_price: int | None = Field(None, ge=0)
    max_total: int | None = Field(None, ge=0)
    max_eta_minutes: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def valid_ranges(self) -> Self:
        if self.min_spice > self.max_spice or (
            self.max_price is not None and self.min_price > self.max_price
        ):
            raise ValueError("Minimum cannot exceed maximum")
        return self


class Search(Filters):
    city: City | None = None
    cuisine: Term | None = None
    restaurant_name: Term | None = None
    min_rating: float = Field(0, ge=0, le=5)
    open_only: bool = True
    is_open: bool | None = None
    sort: Literal["rating", "price", "eta", "distance"] = "rating"
    limit: int = Field(10, ge=1, le=20)
    offset: int = Field(0, ge=0)


class Edit(Input):
    dish_id: DishId
    action: Literal["add", "set", "remove", "replace"] = "add"
    quantity: Quantity | None = None
    replace_dish_id: DishId | None = None
    limits: Limits = Field(default_factory=Limits)
    request_id: UUID | None = None

    @model_validator(mode="after")
    def check_action(self) -> Self:
        if self.action == "set" and self.quantity is None:
            raise ValueError("Set requires quantity")
        if self.action == "remove" and self.quantity is not None:
            raise ValueError("Remove does not use quantity")
        if (self.action == "replace") != bool(self.replace_dish_id) or self.replace_dish_id == self.dish_id:
            raise ValueError("Only replace requires a different previous dish")
        return self


class PreviewInput(Input):
    limits: Limits = Field(default_factory=Limits)


class Placement(Input):
    confirmation_id: Secret = Field(repr=False)
    approval: Literal["yes"]
    additional_confirmation_id: Secret | None = Field(None, repr=False)


class Result(BaseModel):
    ok: Literal[True] = True


class RestaurantView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: RestaurantId
    name: str
    city: City
    cuisine: str
    rating: float
    price_band: int
    open_hours: str
    is_open: bool
    lat: float
    lng: float


class Estimate(BaseModel):
    distance_km: float
    travel_minutes: int
    prep_minutes: int
    eta_minutes: int
    estimated: Literal[True] = True


class DishView(Estimate):
    id: DishId
    restaurant_id: RestaurantId
    name: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int
    allergens: list[Allergen]
    price: int
    rating: float


class Match(BaseModel):
    restaurant: RestaurantView
    min_price: int
    eta_minutes: int
    matching_dishes: int
    example_dish: DishView


class SearchResult(Result):
    restaurants: list[Match]
    total_matches: int
    approximate_location: bool


class Menu(Result):
    restaurant: RestaurantView
    dishes: list[DishView]
    approximate_location: bool
    distance_km: float
    eta_minutes: int | None


class Line(BaseModel):
    dish_id: DishId
    name: str
    quantity: Quantity
    unit_price: int
    subtotal: int
    veg_type: VegType
    jain_friendly: bool
    allergens: list[Allergen]


class CartView(BaseModel):
    version: int
    restaurant_id: RestaurantId | None
    items: list[Line]
    subtotal: int
    total: int
    eta_minutes: int | None
    estimate: Estimate | None
    limits: Limits
    city: City
    approximate_location: bool
    blocked_by: str | None = None


class CartResult(Result):
    cart: CartView


class Preview(CartResult):
    restaurant: RestaurantView
    destination_summary: str
    guardrails_passed: Literal[True] = True
    confirmation_id: Secret = Field(repr=False)
    expires_at: Instant
    requires_additional_confirmation: bool


class Challenge(Result):
    state: Literal["additional_confirmation_required"] = "additional_confirmation_required"
    total: int
    additional_confirmation_id: Secret = Field(repr=False)
    expires_at: Instant
    message: str = "Show the total and ask for a separate second approval."


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    status: Status
    occurred_at: Instant


class OrderView(BaseModel):
    order_id: UUID
    restaurant_id: RestaurantId
    items: list[Line]
    total: int
    status: Status
    placed_at: Instant
    updated_at: Instant
    eta_minutes: int
    can_cancel: bool
    events: list[Event]


class OrderResult(Result):
    order: OrderView


class Placed(OrderResult):
    state: Literal["placed"] = "placed"
    order_id: UUID


class History(Result):
    orders: list[OrderView]
