from datetime import timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

# Stored as UTC ISO 8601 text, so that text order equals time order.
UtcTime = Annotated[AwareDatetime, AfterValidator(lambda t: t.astimezone(timezone.utc))]


class Entry(BaseModel):
    # A misspelled field must fail loudly, not be dropped silently.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    taken_at: UtcTime


class Glucose(Entry):
    mg_dl: int = Field(ge=10, le=1000)


class Insulin(Entry):
    units: float = Field(gt=0, le=100)
    kind: Literal["bolus", "basal"]
    name: str | None = Field(default=None, max_length=100)


class Meal(Entry):
    description: str = Field(min_length=1, max_length=500)
    carbs_g: float = Field(ge=0, le=500)
