# Booked Tickets Feature

## Overview

The Booked Tickets feature provides users with quick access to their confirmed travel bookings. It displays a list of booked tickets in a right-side overlay drawer, allowing users to view details, ask questions about bookings, and manage their trips.

## Current Implementation

### Frontend Components

**Locations**: 
- `frontend/components/chat/ChatWindow.tsx` (integration)
- `frontend/components/BookedTicketsPanel.tsx` (drawer component)

### UI Structure

1. **Tickets Button** (Left Sidebar)
   - Icon with badge showing number of booked tickets
   - Toggles the booked tickets drawer open/closed
   - Badge appears immediately on page load

2. **Booked Tickets Drawer** (Right Overlay)
   - Fixed position overlay (`fixed top-0 right-0 z-50`)
   - Width: 384px (`w-96`)
   - Slides in from right with animation
   - Semi-transparent backdrop with blur effect

3. **Drawer Header**
   - Clickable to close drawer
   - Shows "Booked Tickets" with ticket count badge
   - Matches left sidebar styling

4. **Ticket Cards**
   - Route information (origin → destination)
   - Price in appropriate currency
   - Departure/arrival times and dates
   - Travel mode and carrier
   - Booking reference and status
   - Action buttons: "Ask", "Manage", "View"

### Current State Management

```typescript
const [showBookedTicketsPanel, setShowBookedTicketsPanel] = useState(false);
const [bookedTickets, setBookedTickets] = useState<BookedTicket[]>([]);
const [bookedTicketsLoading, setBookedTicketsLoading] = useState(false);
const [bookedTicketsError, setBookedTicketsError] = useState<string | null>(null);

// Fetch on mount for badge count
useEffect(() => {
  refreshBookedTickets();
}, []);

// Refresh when drawer opens
useEffect(() => {
  if (!showBookedTicketsPanel) return;
  refreshBookedTickets();
}, [showBookedTicketsPanel]);
```

### BookedTicket Type Definition

```typescript
interface BookedTicket {
  id: string;
  booking_reference: string;
  status: string; // confirmed, pending, cancelled
  origin: string;
  destination: string;
  departure_time: string; // ISO 8601
  arrival_time: string; // ISO 8601
  travel_mode: string; // train, bus, flight
  carrier?: string;
  price: number;
  currency: string;
  booking_link?: string;
}
```

---

## Use Cases

### 1. Quick Booking Reference Access
**Scenario**: User needs to find their booking reference for check-in  
**User Action**: Click Tickets button → View booking reference  
**Value**: Instant access without searching emails

### 2. Trip Planning & Overview
**Scenario**: User has multiple upcoming trips  
**User Action**: View all bookings in chronological order  
**Value**: Consolidated view of all travel plans

### 3. AI-Assisted Booking Management
**Scenario**: User wants to change seat, add luggage, or understand cancellation policy  
**User Action**: Click "Manage" → AI chat with booking context injected  
**Value**: Natural language interaction for complex booking changes

### 4. Booking Questions
**Scenario**: User unsure about platform number, baggage allowance, or meal options  
**User Action**: Click "Ask about this" → AI answers with booking-specific context  
**Value**: Quick answers without leaving the interface

### 5. Status Tracking
**Scenario**: User wants to know if booking is confirmed  
**User Action**: Check status badge on ticket card  
**Value**: Real-time status updates (confirmed, pending, cancelled)

### 6. Direct Carrier Access
**Scenario**: User needs to access carrier's website for detailed information  
**User Action**: Click "View" link  
**Value**: Quick navigation to official booking page

---

## Backend Implementation Guide

### 1. Database Schema

#### Bookings Table
```sql
CREATE TABLE bookings (
    id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    booking_reference VARCHAR(100) UNIQUE NOT NULL,
    status VARCHAR(50) NOT NULL, -- confirmed, pending, cancelled, completed
    
    -- Route information
    origin VARCHAR(255) NOT NULL,
    destination VARCHAR(255) NOT NULL,
    departure_time TIMESTAMP NOT NULL,
    arrival_time TIMESTAMP NOT NULL,
    
    -- Travel details
    travel_mode VARCHAR(50) NOT NULL, -- train, bus, flight, ferry
    carrier VARCHAR(255),
    carrier_id VARCHAR(255),
    carrier_logo_url VARCHAR(500),
    
    -- Pricing
    price DECIMAL(10, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    
    -- Additional details
    booking_link VARCHAR(500),
    provider_id VARCHAR(255),
    provider_booking_id VARCHAR(255),
    
    -- Passenger information
    passengers JSONB, -- Array of passenger details
    
    -- Metadata
    metadata JSONB, -- Additional data (seat numbers, baggage, meal preferences, etc.)
    
    -- Timestamps
    booked_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    -- Indexes
    INDEX idx_user_bookings (user_id, departure_time DESC),
    INDEX idx_booking_ref (booking_reference),
    INDEX idx_user_status (user_id, status),
    INDEX idx_departure_time (departure_time),
    
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
```

#### Booking Events Table (Audit Trail)
```sql
CREATE TABLE booking_events (
    id VARCHAR(255) PRIMARY KEY,
    booking_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(100) NOT NULL, -- created, modified, cancelled, completed
    event_data JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    
    INDEX idx_booking_events (booking_id, created_at DESC),
    FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE
);
```

### 2. API Endpoints

#### Get User's Booked Tickets
```http
GET /api/v1/bookings/user/{user_id}
Authorization: Bearer {token}
Query Parameters:
  - status: string (optional: confirmed, pending, cancelled)
  - upcoming_only: boolean (default: true)
  - limit: integer (default: 50)
  - offset: integer (default: 0)
```

**Response:**
```json
{
  "bookings": [
    {
      "id": "booking_001",
      "booking_reference": "OMIO-8F3K2A",
      "status": "confirmed",
      "origin": "Berlin Hbf",
      "destination": "Paris Gare de l'Est",
      "departure_time": "2025-01-09T08:02:00Z",
      "arrival_time": "2025-01-09T15:52:00Z",
      "travel_mode": "train",
      "carrier": "DB / SNCF",
      "carrier_logo_url": "https://cdn.omio.com/carriers/db-sncf.png",
      "price": 129.90,
      "currency": "EUR",
      "booking_link": "https://omio.com/bookings/OMIO-8F3K2A",
      "passengers": [
        {
          "name": "John Doe",
          "type": "adult",
          "seat": "12A"
        }
      ],
      "metadata": {
        "luggage_allowance": "2 bags",
        "meal_included": false,
        "wifi_available": true
      },
      "booked_at": "2025-01-01T14:30:00Z"
    },
    {
      "id": "booking_002",
      "booking_reference": "OMIO-4J9Q1Z",
      "status": "confirmed",
      "origin": "Amsterdam Sloterdijk",
      "destination": "Brussels Midi",
      "departure_time": "2025-01-21T10:30:00Z",
      "arrival_time": "2025-01-21T13:25:00Z",
      "travel_mode": "bus",
      "carrier": "FlixBus",
      "price": 19.99,
      "currency": "EUR",
      "booking_link": "https://omio.com/bookings/OMIO-4J9Q1Z",
      "booked_at": "2025-01-05T09:15:00Z"
    }
  ],
  "total_count": 2
}
```

#### Get Single Booking Details
```http
GET /api/v1/bookings/{booking_reference}
Authorization: Bearer {token}
```

**Response:** Single booking object with full details

#### Create/Confirm Booking
```http
POST /api/v1/bookings
Authorization: Bearer {token}
Content-Type: application/json

{
  "user_id": "user-123",
  "origin": "Berlin Hbf",
  "destination": "Paris Gare de l'Est",
  "departure_time": "2025-01-09T08:02:00Z",
  "arrival_time": "2025-01-09T15:52:00Z",
  "travel_mode": "train",
  "carrier": "DB / SNCF",
  "price": 129.90,
  "currency": "EUR",
  "passengers": [...],
  "provider_booking_id": "ext_12345",
  "payment_id": "payment_xyz"
}
```

**Response:**
```json
{
  "success": true,
  "booking": {
    "id": "booking_003",
    "booking_reference": "OMIO-9K2P3B",
    "status": "confirmed",
    ...
  }
}
```

#### Update Booking
```http
PATCH /api/v1/bookings/{booking_reference}
Authorization: Bearer {token}
Content-Type: application/json

{
  "status": "cancelled",
  "metadata": {
    "cancellation_reason": "user_requested",
    "refund_amount": 90.00
  }
}
```

#### Cancel Booking
```http
POST /api/v1/bookings/{booking_reference}/cancel
Authorization: Bearer {token}
Content-Type: application/json

{
  "reason": "user_requested",
  "refund_requested": true
}
```

### 3. Backend Service Implementation (Python Example)

```python
# app/services/booking_service.py
from datetime import datetime, timedelta
from typing import List, Optional
from app.models import Booking, BookingEvent
from app.database import db
from app.services.notification_service import NotificationService

class BookingService:
    
    @staticmethod
    async def create_booking(
        user_id: str,
        origin: str,
        destination: str,
        departure_time: datetime,
        arrival_time: datetime,
        travel_mode: str,
        carrier: Optional[str],
        price: float,
        currency: str,
        passengers: List[dict],
        provider_booking_id: str,
        metadata: Optional[dict] = None
    ) -> Booking:
        """Create a new booking."""
        
        # Generate unique booking reference
        booking_reference = BookingService._generate_booking_reference()
        
        booking = Booking(
            user_id=user_id,
            booking_reference=booking_reference,
            status="confirmed",
            origin=origin,
            destination=destination,
            departure_time=departure_time,
            arrival_time=arrival_time,
            travel_mode=travel_mode,
            carrier=carrier,
            price=price,
            currency=currency,
            passengers=passengers,
            provider_booking_id=provider_booking_id,
            metadata=metadata or {}
        )
        
        await db.save(booking)
        
        # Create audit event
        await BookingService._create_event(
            booking.id,
            "created",
            {"initial_status": "confirmed"}
        )
        
        # Send confirmation notification
        await NotificationService.create_notification(
            user_id=user_id,
            notification_type="booking_update",
            title="Booking confirmed",
            message=f"Your {travel_mode} from {origin} to {destination} is confirmed. "
                    f"Reference: {booking_reference}",
            priority="high",
            metadata={
                "booking_reference": booking_reference,
                "booking_id": booking.id
            },
            action_url=f"/bookings/{booking_reference}"
        )
        
        return booking
    
    @staticmethod
    async def get_user_bookings(
        user_id: str,
        status: Optional[str] = None,
        upcoming_only: bool = True,
        limit: int = 50,
        offset: int = 0
    ) -> tuple[List[Booking], int]:
        """Get bookings for a user."""
        
        query = db.query(Booking).filter(Booking.user_id == user_id)
        
        if status:
            query = query.filter(Booking.status == status)
        
        if upcoming_only:
            # Only show bookings that haven't departed yet or departed within last 24 hours
            cutoff = datetime.utcnow() - timedelta(hours=24)
            query = query.filter(Booking.departure_time >= cutoff)
        
        total = await query.count()
        
        bookings = await query.order_by(
            Booking.departure_time.asc()
        ).offset(offset).limit(limit).all()
        
        return bookings, total
    
    @staticmethod
    async def get_booking_by_reference(
        booking_reference: str,
        user_id: str
    ) -> Optional[Booking]:
        """Get a booking by reference number."""
        return await db.get_booking(
            booking_reference=booking_reference,
            user_id=user_id
        )
    
    @staticmethod
    async def cancel_booking(
        booking_reference: str,
        user_id: str,
        reason: str,
        refund_requested: bool = True
    ) -> dict:
        """Cancel a booking."""
        
        booking = await BookingService.get_booking_by_reference(
            booking_reference,
            user_id
        )
        
        if not booking:
            raise ValueError("Booking not found")
        
        if booking.status == "cancelled":
            raise ValueError("Booking already cancelled")
        
        # Check cancellation policy
        can_cancel, refund_amount = await BookingService._check_cancellation_policy(booking)
        
        if not can_cancel:
            raise ValueError("Booking cannot be cancelled (too close to departure)")
        
        # Update booking status
        booking.status = "cancelled"
        booking.metadata["cancellation_reason"] = reason
        booking.metadata["cancellation_time"] = datetime.utcnow().isoformat()
        booking.metadata["refund_amount"] = refund_amount if refund_requested else 0
        
        await db.save(booking)
        
        # Create audit event
        await BookingService._create_event(
            booking.id,
            "cancelled",
            {
                "reason": reason,
                "refund_amount": refund_amount,
                "refund_requested": refund_requested
            }
        )
        
        # Send notification
        await NotificationService.create_notification(
            user_id=user_id,
            notification_type="booking_update",
            title="Booking cancelled",
            message=f"Your booking {booking_reference} has been cancelled. "
                    f"Refund: {booking.currency} {refund_amount:.2f}",
            priority="high",
            metadata={
                "booking_reference": booking_reference,
                "refund_amount": refund_amount
            }
        )
        
        return {
            "success": True,
            "booking_reference": booking_reference,
            "refund_amount": refund_amount
        }
    
    @staticmethod
    def _generate_booking_reference() -> str:
        """Generate a unique booking reference."""
        import secrets
        import string
        
        # Generate format: OMIO-XXXXX (5 alphanumeric chars)
        chars = string.ascii_uppercase + string.digits
        random_part = ''.join(secrets.choice(chars) for _ in range(5))
        return f"OMIO-{random_part}"
    
    @staticmethod
    async def _create_event(
        booking_id: str,
        event_type: str,
        event_data: dict
    ):
        """Create a booking event for audit trail."""
        event = BookingEvent(
            booking_id=booking_id,
            event_type=event_type,
            event_data=event_data
        )
        await db.save(event)
    
    @staticmethod
    async def _check_cancellation_policy(booking: Booking) -> tuple[bool, float]:
        """Check if booking can be cancelled and calculate refund."""
        
        hours_until_departure = (booking.departure_time - datetime.utcnow()).total_seconds() / 3600
        
        # Example policy:
        # - More than 48 hours: 100% refund
        # - 24-48 hours: 50% refund
        # - Less than 24 hours: 0% refund (cannot cancel)
        
        if hours_until_departure < 24:
            return False, 0.0
        elif hours_until_departure < 48:
            return True, booking.price * 0.5
        else:
            return True, booking.price
```

### 4. Batch Update Service (Status Sync)

```python
# app/jobs/booking_sync_jobs.py
from datetime import datetime, timedelta
from app.services.booking_service import BookingService
from app.services.notification_service import NotificationService
from app.integrations.omio_api import OmioAPIClient
from app.database import db

async def sync_booking_statuses():
    """Sync booking statuses with providers."""
    
    # Get all active bookings (not completed or cancelled)
    active_bookings = await db.get_bookings_by_status(
        statuses=["confirmed", "pending"]
    )
    
    omio_client = OmioAPIClient()
    
    for booking in active_bookings:
        try:
            # Fetch latest status from provider
            provider_status = await omio_client.get_booking_status(
                booking.provider_booking_id
            )
            
            # Check for changes
            if provider_status.status != booking.status:
                old_status = booking.status
                booking.status = provider_status.status
                booking.updated_at = datetime.utcnow()
                
                await db.save(booking)
                
                # Log event
                await BookingService._create_event(
                    booking.id,
                    "status_changed",
                    {
                        "old_status": old_status,
                        "new_status": provider_status.status,
                        "sync_source": "provider"
                    }
                )
                
                # Notify user of status change
                await NotificationService.create_notification(
                    user_id=booking.user_id,
                    notification_type="booking_update",
                    title="Booking status updated",
                    message=f"Your booking {booking.booking_reference} status changed "
                            f"from {old_status} to {provider_status.status}",
                    priority="high",
                    metadata={"booking_reference": booking.booking_reference}
                )
        
        except Exception as e:
            print(f"Error syncing booking {booking.id}: {e}")
            continue

async def mark_completed_trips():
    """Mark bookings as completed after departure."""
    
    # Get bookings that departed more than 1 hour ago
    cutoff_time = datetime.utcnow() - timedelta(hours=1)
    
    bookings = await db.query(Booking).filter(
        Booking.status == "confirmed",
        Booking.departure_time < cutoff_time
    ).all()
    
    for booking in bookings:
        booking.status = "completed"
        booking.updated_at = datetime.utcnow()
        await db.save(booking)
        
        await BookingService._create_event(
            booking.id,
            "completed",
            {"completed_at": datetime.utcnow().isoformat()}
        )

# Schedule these jobs (every 30 minutes recommended)
```

### 5. Integration with AI Chat

```python
# app/graph/tools.py
from app.services.booking_service import BookingService

async def get_booking_context(booking_reference: str, user_id: str) -> str:
    """Retrieve booking details for AI context."""
    
    booking = await BookingService.get_booking_by_reference(
        booking_reference,
        user_id
    )
    
    if not booking:
        return "Booking not found"
    
    context = f"""
Booking Reference: {booking.booking_reference}
Status: {booking.status}
Route: {booking.origin} → {booking.destination}
Travel Mode: {booking.travel_mode} ({booking.carrier or 'Direct'})
Departure: {booking.departure_time.strftime('%Y-%m-%d %H:%M')}
Arrival: {booking.arrival_time.strftime('%Y-%m-%d %H:%M')}
Price: {booking.currency} {booking.price}
Passengers: {len(booking.passengers)}

Additional Details:
{booking.metadata}
"""
    
    return context

# Add to your LangGraph tools
tools = [
    get_booking_context,
    # ... other tools
]
```

---

## Frontend Integration Guide

### 1. API Client Functions

```typescript
// lib/api.ts
export interface BookedTicket {
  id: string;
  booking_reference: string;
  status: string;
  origin: string;
  destination: string;
  departure_time: string;
  arrival_time: string;
  travel_mode: string;
  carrier?: string;
  price: number;
  currency: string;
  booking_link?: string;
}

export async function fetchBookedTickets(userId: string): Promise<BookedTicket[]> {
  const response = await fetch(`/api/v1/bookings/user/${userId}?upcoming_only=true`, {
    headers: {
      'Authorization': `Bearer ${getAuthToken()}`,
    },
  });
  
  if (!response.ok) {
    throw new Error('Failed to fetch booked tickets');
  }
  
  const data = await response.json();
  return data.bookings;
}

export async function getBookingDetails(bookingReference: string): Promise<BookedTicket> {
  const response = await fetch(`/api/v1/bookings/${bookingReference}`, {
    headers: {
      'Authorization': `Bearer ${getAuthToken()}`,
    },
  });
  
  if (!response.ok) {
    throw new Error('Failed to fetch booking details');
  }
  
  return response.json();
}

export async function cancelBooking(
  bookingReference: string,
  reason: string
): Promise<{ success: boolean; refund_amount: number }> {
  const response = await fetch(`/api/v1/bookings/${bookingReference}/cancel`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${getAuthToken()}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ reason, refund_requested: true }),
  });
  
  if (!response.ok) {
    throw new Error('Failed to cancel booking');
  }
  
  return response.json();
}
```

### 2. Enhanced ChatWindow Integration

```typescript
// In ChatWindow.tsx - Enhanced ticket context injection
const injectTicketContext = (ticket: BookedTicket, intent: "ask" | "manage") => {
  const context = [
    "Booked ticket context:",
    `- Booking reference: ${ticket.booking_reference}`,
    `- Status: ${ticket.status}`,
    `- Route: ${ticket.origin} → ${ticket.destination}`,
    `- Mode: ${ticket.travel_mode}${ticket.carrier ? ` (${ticket.carrier})` : ""}`,
    `- Departure: ${ticket.departure_time}`,
    `- Arrival: ${ticket.arrival_time}`,
    `- Price: ${ticket.currency} ${ticket.price}`,
    "",
    intent === "manage"
      ? "Help me manage this booking (changes/cancellation/refund rules/check-in/seat selection)."
      : "I have a question about this booking:",
  ].join("\n");
  
  setInput(context);
  setShowBookedTicketsPanel(false);
  setTimeout(() => inputRef.current?.focus(), 0);
};
```

### 3. Real-time Updates with WebSocket

```typescript
// Add booking updates to WebSocket handler
wsRef.current = new NotificationsWebSocket(userId, (event) => {
  if (event.type === 'booking_update') {
    // Refresh booked tickets
    refreshBookedTickets();
    
    // Show notification
    showToast(`Booking ${event.data.booking_reference} updated: ${event.data.message}`);
  }
});
```

---

## Best Practices

1. **Data Freshness**: Refresh bookings on drawer open and periodically in background
2. **Caching**: Cache booking list for 5-10 minutes to reduce API calls
3. **Error Handling**: Graceful degradation when bookings fail to load
4. **Status Updates**: Poll for status changes on active bookings
5. **Offline Support**: Cache critical booking info for offline access
6. **Security**: Always validate user ownership of bookings on backend
7. **Performance**: Index database properly for fast queries
8. **Audit Trail**: Log all booking changes for customer support

## Future Enhancements

- **Filters**: Filter by status, date range, travel mode
- **Sorting**: Sort by departure date, price, status
- **Search**: Search bookings by reference, destination, carrier
- **Calendar View**: Visualize bookings on a calendar
- **Export**: Download booking confirmations as PDF
- **Sharing**: Share trip details with travel companions
- **Reminders**: Automated departure reminders
- **Check-in Integration**: Direct check-in from the app
- **Seat Selection**: Visual seat map integration
- **Travel Documents**: Store tickets, boarding passes, vouchers
- **Trip Timeline**: Detailed itinerary with all segments
- **Expense Tracking**: Track travel expenses per booking

