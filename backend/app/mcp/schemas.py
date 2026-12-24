"""Wire models and schema descriptions. Business validation stays in Commerce."""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, TypeAdapter

from app.guardrails.commerce import tighten
from app.schemas.accounts import Input
from app.schemas.commerce import Edit, Filters, Limits, RestaurantId, Search


class SearchInput(Search):
    limits: Limits = Field(default_factory=Limits)


class MenuInput(Filters):
    restaurant_id: RestaurantId
    limits: Limits = Field(default_factory=Limits)


def catalogue_filters(data: SearchInput | MenuInput) -> Search | Filters:
    # Accept both the proposed nested limits and the flat REST query spelling.
    flat = Limits(**{name: getattr(data, name) for name in Limits.model_fields})
    fields = data.model_dump(exclude={"limits", "restaurant_id"})
    fields.update(tighten(flat, data.limits).model_dump())
    return (Search if isinstance(data, SearchInput) else Filters).model_validate(fields)


class Clear(Input):
    action: Literal["clear"]


class Empty(Input):
    pass


class OrderInput(Input):
    order_id: UUID


class ErrorInfo(BaseModel):
    code: str
    message: str
    retryable: bool
    details: dict | None = None


class Failure(BaseModel):
    ok: Literal[False] = False
    error: ErrorInfo


DESCRIPTIONS = {
    "query": "Case-insensitive dish text. Search also matches restaurant names.",
    "dish_name": "Substring of a dish name. Use IDs to distinguish duplicates.",
    "dish_id": "Official dish ID, e.g. D0001. For replace, this is the new dish.",
    "restaurant_id": "Official restaurant ID from search, e.g. R001.",
    "restaurant_name": "Case-insensitive substring of a restaurant name.",
    "city": "Delivery city. Must match the profile if supplied.",
    "cuisine": "Exact cuisine name, ignoring case, e.g. South Indian.",
    "diet": "Additional dietary restriction. Cannot relax the profile.",
    "veg_only": "Require vegetarian dishes even when the profile is less restrictive.",
    "exclude_allergens": "Extra tags to avoid in addition to saved exclusions.",
    "min_spice": "Inclusive minimum spice level (0 to 5).",
    "max_spice": "Inclusive maximum spice level (0 to 5).",
    "min_price": "Minimum unit price in whole INR, inclusive.",
    "max_price": "Maximum unit price in whole INR, inclusive.",
    "max_total": "Inclusive INR budget. Discovery tests one unit, checkout the whole cart.",
    "max_eta_minutes": "Maximum estimated preparation plus travel time, in minutes.",
    "min_rating": "Minimum restaurant rating out of five.",
    "open_only": "Exclude closed restaurants by default.",
    "is_open": "Explicit availability filter overriding open_only. False selects closed listings.",
    "sort": "Rank all matches before paging by rating, price, ETA or straight-line distance (nearest first)."
            " Ties use restaurant ID.",
    "limit": "Maximum restaurants to return per page (1 to 20).",
    "offset": "Number of ranked restaurants to skip.",
    "action": "Default add. Set needs quantity, remove omits it, replace needs the old ID. Clear alone empties the cart.",
    "quantity": "Units (1 to 99). Add defaults to one, replace defaults to the previous quantity.",
    "replace_dish_id": "Existing dish ID to remove, required only for replace.",
    "limits": "Additional restrictions. Writes preserve the tightest limits until the cart is emptied.",
    "request_id": "Optional UUID for retrying the same edit once or more without applying it twice.",
    "confirmation_id": "Private, unexpired ID from the latest preview for this user.",
    "approval": "Send yes only after a new explicit approval from the user for this step.",
    "additional_confirmation_id": "Private challenge from the first approval above INR 2000. Ask again before sending.",
    "order_id": "UUID of an order placed by this user.",
}


def input_schema(model) -> dict:
    schema = TypeAdapter(model).json_schema()
    if model == Edit | Clear:
        # Retain both strict variants while exposing root fields to form-based clients.
        edit = schema["$defs"]["Edit"]["properties"]
        schema.update(type="object", properties={
            **edit, "action": {**edit["action"], "enum": [*edit["action"]["enum"], "clear"]},
        })
    for node in [schema, *schema.get("$defs", {}).values()]:
        for name, prop in node.get("properties", {}).items():
            prop["description"] = DESCRIPTIONS[name]
    return schema
