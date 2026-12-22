from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints, field_validator,
)

from app.core.catalogue import Allergen, City, Diet

Budget = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Latitude = Annotated[float, Field(strict=True, ge=-90, le=90)]
Longitude = Annotated[float, Field(strict=True, ge=-180, le=180)]
Tags = Annotated[list[Allergen], Field(max_length=32)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileInput(Input):
    @field_validator("allergens", mode="before", check_fields=False)
    @classmethod
    def normalize_allergens(cls, values):
        if isinstance(values, list) and all(isinstance(v, str) for v in values):
            return list(dict.fromkeys(v.strip().lower().replace(" ", "_").replace("-", "_")
                                      for v in values))
        return values

    @field_validator("city", mode="before", check_fields=False)
    @classmethod
    def normalize_city(cls, value):
        return value.strip().title() if isinstance(value, str) else value


class EvalProfile(ProfileInput):
    diet: Diet
    allergens: Tags
    city: City
    budget: Budget


class MemberProfile(EvalProfile):
    address: Address
    lat: Latitude
    lng: Longitude


class ProfilePatch(ProfileInput):
    address: Address | None = None
    city: City | None = None
    diet: Diet | None = None
    allergens: Tags | None = None
    lat: Latitude | None = None
    lng: Longitude | None = None
    budget: Budget | None = None

    @field_validator("*")
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError("A provided field cannot be null")
        return value


class Credentials(Input):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.casefold()


class Signup(Credentials):
    password: SecretStr = Field(min_length=8, max_length=256)
    profile: MemberProfile


class Identity(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    kind: Literal["member", "eval"]
    email: str | None


class ProfileView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    address: str | None
    city: City
    diet: Diet
    allergens: list[Allergen]
    budget: int
    lat: float
    lng: float
    approximate_location: bool
    version: int


class EvalToken(BaseModel):
    token: str


class AuthResponse(BaseModel):
    user: Identity
    access_token: str
    token_type: Literal["bearer"] = "bearer"
