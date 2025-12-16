from __future__ import annotations

from datetime import date
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator


class SearchRequest(BaseModel):
    origin_id: str
    destination_id: str
    departure_date: date
    return_date: Optional[date] = None

    # Optional human-readable names for summary generation
    origin: Optional[str] = None
    destination: Optional[str] = None

    # Discovery Results query parameters (+ defaults)
    locale: str = "en"
    currency: str = "EUR"
    travel_modes: str = "bus,train,flight"
    outbound_time: Optional[str] = None  # HH:MM
    inbound_time: Optional[str] = None  # HH:MM

    adults: int = 1
    children: int = 0
    infants: int = 0

    outbound_id: Optional[str] = None
    ab_test_parameters: Optional[str] = None
    allow_combined_schedules: Optional[bool] = None

    # Optional lat/lon inputs supported by the Discovery API.
    from_lat: Optional[float] = None
    from_lon: Optional[float] = None
    to_lat: Optional[float] = None
    to_lon: Optional[float] = None

    # Existing slot (not used by the Discovery request today, but keep for future use)
    travel_class: Optional[str] = None

    @computed_field
    @property
    def passengers_total(self) -> int:
        return int(self.adults) + int(self.children) + int(self.infants)

    @field_validator("adults")
    @classmethod
    def _validate_adults(cls, v: int) -> int:
        if v < 1:
            raise ValueError("adults must be >= 1")
        return v

    @field_validator("children", "infants")
    @classmethod
    def _validate_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("children/infants must be >= 0")
        return v

    @field_validator("outbound_time", "inbound_time")
    @classmethod
    def _validate_time_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        # HH:MM 24h format (Discovery contract)
        import re

        if not re.fullmatch(r"\d{2}:\d{2}", v):
            raise ValueError("time must be in HH:MM format")
        return v

    @model_validator(mode="after")
    def _normalize_and_validate(self) -> "SearchRequest":
        fields_set = getattr(self, "model_fields_set", set())

        # Ensure total is always at least 1.
        if self.passengers_total < 1:
            raise ValueError("total passengers must be >= 1")

        # Default allow_combined_schedules for round trips.
        if self.return_date and self.allow_combined_schedules is None:
            self.allow_combined_schedules = True

        return self


class PositionLookupRequest(BaseModel):
    origin: Optional[str] = None
    destination: Optional[str] = None

    def requested_fields(self) -> List[str]:
        fields: List[str] = []
        if self.origin:
            fields.append("origin")
        if self.destination:
            fields.append("destination")
        return fields


class DateInterpretation(str, Enum):
    """How to interpret ambiguous relative date phrases."""

    ROLLING_7_DAYS = "rolling_7_days"  # Next 7 days from tomorrow
    CALENDAR_WEEK_MON = "calendar_week_mon"  # Next Mon-Sun week
    CALENDAR_WEEK_SUN = "calendar_week_sun"  # Next Sun-Sat week


class ResolutionType(str, Enum):
    """Type of date resolution result."""

    SINGLE_DATE = "single_date"
    DATE_RANGE = "date_range"
    UNRESOLVED = "unresolved"


class DateResolverRequest(BaseModel):
    """Request to resolve a relative date phrase into concrete date(s)."""

    text: str = Field(..., description="Date phrase or sentence containing a date reference")
    anchor_datetime_utc: Optional[str] = Field(
        None,
        description="ISO datetime string to use as 'now' (defaults to server UTC time if omitted)",
    )
    timezone: str = Field(default="UTC", description="IANA timezone string (e.g., 'America/Los_Angeles')")
    interpretation: DateInterpretation = Field(
        default=DateInterpretation.ROLLING_7_DAYS,
        description="How to interpret 'next week' and similar phrases",
    )


class DateResolverResponse(BaseModel):
    """Response from date resolver tool."""

    start_date: Optional[date] = Field(None, description="Start date in ISO format (YYYY-MM-DD)")
    end_date: Optional[date] = Field(None, description="End date in ISO format (YYYY-MM-DD), null for single dates")
    resolution_type: ResolutionType
    interpretation_used: DateInterpretation
    timezone_used: str
    needs_clarification: bool = Field(
        default=False,
        description="True if the phrase is ambiguous and user should pick a specific date",
    )
    clarification_question: Optional[str] = Field(
        None,
        description="Suggested question to ask the user if needs_clarification=True",
    )
    matched_pattern: Optional[str] = Field(None, description="Debug info: which pattern matched")

