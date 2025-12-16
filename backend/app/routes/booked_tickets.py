from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field


booked_tickets_router = APIRouter(prefix="/tickets", tags=["tickets"])


class BookedTicket(BaseModel):
    id: str
    user_id: str
    booking_reference: str
    status: str = Field(description="e.g. confirmed / cancelled / pending")

    origin: str
    destination: str
    travel_mode: str
    carrier: Optional[str] = None

    departure_time: str
    arrival_time: str

    price: float
    currency: str = "EUR"
    booking_link: Optional[str] = None

    booked_at: str


class BookedTicketsResponse(BaseModel):
    tickets: List[BookedTicket]


@booked_tickets_router.get("/booked", response_model=BookedTicketsResponse)
async def get_booked_tickets(
    user_id: Optional[str] = Query(default=None, description="Filter tickets by user id")
) -> BookedTicketsResponse:
    """
    Return tickets booked by users.

    For now, this returns a couple of hypothetical (hardcoded) entries.
    """
    now = datetime.now(timezone.utc).isoformat()

    tickets = [
        BookedTicket(
            id="bt_001",
            user_id="user-123",
            booking_reference="OMIO-8F3K2A",
            status="confirmed",
            origin="Berlin Hbf",
            destination="Paris Gare de l'Est",
            travel_mode="train",
            carrier="DB / SNCF",
            departure_time="2026-01-09T08:02:00+01:00",
            arrival_time="2026-01-09T15:52:00+01:00",
            price=129.90,
            currency="EUR",
            booking_link="https://www.omio.com/",
            booked_at=now,
        ),
        BookedTicket(
            id="bt_002",
            user_id="user-123",
            booking_reference="OMIO-4J9Q1Z",
            status="confirmed",
            origin="Amsterdam Sloterdijk",
            destination="Brussels Midi",
            travel_mode="bus",
            carrier="FlixBus",
            departure_time="2026-01-21T10:30:00+01:00",
            arrival_time="2026-01-21T13:25:00+01:00",
            price=19.99,
            currency="EUR",
            booking_link="https://www.omio.com/",
            booked_at=now,
        ),
    ]

    if user_id:
        tickets = [t for t in tickets if t.user_id == user_id]

    return BookedTicketsResponse(tickets=tickets)








