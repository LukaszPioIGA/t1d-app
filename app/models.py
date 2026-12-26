from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

# Allowance for a client clock running ahead of the server.
CLOCK_SKEW = timedelta(minutes=5)


def normalize_utc(t: datetime) -> datetime:
    try:
        return t.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError("time out of range")


def to_utc(t: datetime) -> datetime:
    t = normalize_utc(t)
    if t > datetime.now(timezone.utc) + CLOCK_SKEW:
        raise ValueError("time is in the future")
    return t


# Stored as UTC ISO 8601 text, so that text order equals time order.
UtcTime = Annotated[AwareDatetime, AfterValidator(to_utc)]
# Filter bounds may lie in the future, so only the conversion applies.
UtcBound = Annotated[AwareDatetime, AfterValidator(normalize_utc)]


class Entry(BaseModel):
    # A misspelled field must fail loudly, not be dropped silently.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    taken_at: UtcTime


class Glucose(Entry):
    # strict: "120" or true must not silently become a number.
    mg_dl: int = Field(ge=10, le=1000, strict=True)


class Insulin(Entry):
    units: float = Field(gt=0, le=100, strict=True)
    kind: Literal["bolus", "basal"]
    # min_length applies after whitespace is stripped, so "   " is rejected too.
    name: str | None = Field(default=None, min_length=1, max_length=100)


class Meal(Entry):
    description: str = Field(min_length=1, max_length=500)
    carbs_g: float = Field(ge=0, le=500, strict=True)
