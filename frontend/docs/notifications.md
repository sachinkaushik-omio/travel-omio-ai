# Notifications Feature

## Overview

The Notifications feature provides users with real-time updates about price drops, special offers, booking changes, and other important travel-related information. The notification system uses a badge indicator and a popup panel to display multiple notifications.

## Current Implementation

### Frontend Components

**Location**: `frontend/components/chat/ChatWindow.tsx`

The notification system consists of:

1. **Notification Bell Button** (`fixed top-4 right-4`)
   - Bell icon with a badge showing unread count
   - Badge displays number in red accent color
   - Clicking toggles the notification popup

2. **Notification Popup Panel**
   - Fixed position overlay below the bell button
   - Auto-dismisses after 4.5 seconds
   - Manual dismiss via close button (X)
   - Displays multiple notification cards

### Current State Management

```typescript
const [showOfferToast, setShowOfferToast] = useState(false);
const offerToastTimeoutRef = useRef<number | null>(null);

const showNotificationsToast = () => {
  if (offerToastTimeoutRef.current) {
    window.clearTimeout(offerToastTimeoutRef.current);
    offerToastTimeoutRef.current = null;
  }
  setShowOfferToast(true);
  offerToastTimeoutRef.current = window.setTimeout(() => {
    setShowOfferToast(false);
    offerToastTimeoutRef.current = null;
  }, 4500);
};
```

### Current Notification Structure

Currently hardcoded with 2 sample notifications:
- **Notification 1**: General offers
  - Title: "Exciting offers on your way"
  - Description: "Special discounts available for your upcoming trips"
  
- **Notification 2**: Price drop alert
  - Title: "Price drop alert"
  - Description: "The price for train from berlin to london dropped by 10%"

---

## Use Cases

### 1. Price Drop Alerts
**Scenario**: User has searched for routes or has saved searches  
**Trigger**: Backend detects price decrease for relevant routes  
**Notification**:
```json
{
  "id": "notif_123",
  "type": "price_drop",
  "title": "Price drop alert",
  "message": "Berlin → Paris train tickets dropped by 15%",
  "route": {
    "origin": "Berlin",
    "destination": "Paris",
    "travel_mode": "train"
  },
  "discount_percentage": 15,
  "created_at": "2025-01-15T10:30:00Z",
  "priority": "high",
  "action_url": "/search?origin=Berlin&destination=Paris"
}
```

### 2. Booking Confirmation & Updates
**Scenario**: User completes a booking or booking status changes  
**Trigger**: Successful payment or booking modification  
**Notification**:
```json
{
  "id": "notif_124",
  "type": "booking_update",
  "title": "Booking confirmed",
  "message": "Your Berlin → Paris trip is confirmed. Reference: OMIO-8F3K2A",
  "booking_reference": "OMIO-8F3K2A",
  "created_at": "2025-01-15T11:00:00Z",
  "priority": "high",
  "action_url": "/bookings/OMIO-8F3K2A"
}
```

### 3. Departure Reminders
**Scenario**: User has upcoming trips  
**Trigger**: 24 hours before departure  
**Notification**:
```json
{
  "id": "notif_125",
  "type": "departure_reminder",
  "title": "Trip reminder",
  "message": "Your train to Paris departs tomorrow at 08:02",
  "booking_reference": "OMIO-8F3K2A",
  "departure_time": "2025-01-16T08:02:00Z",
  "created_at": "2025-01-15T08:00:00Z",
  "priority": "medium"
}
```

### 4. Platform & Gate Changes
**Scenario**: Last-minute changes to departure details  
**Trigger**: Carrier updates platform/gate information  
**Notification**:
```json
{
  "id": "notif_126",
  "type": "travel_alert",
  "title": "Platform change",
  "message": "Your train now departs from Platform 12 (changed from Platform 8)",
  "booking_reference": "OMIO-8F3K2A",
  "created_at": "2025-01-16T07:30:00Z",
  "priority": "urgent"
}
```

### 5. Promotional Offers
**Scenario**: Marketing campaigns or seasonal offers  
**Trigger**: User profile matches campaign criteria  
**Notification**:
```json
{
  "id": "notif_127",
  "type": "promotion",
  "title": "Summer sale: 20% off",
  "message": "Book your summer trips now with exclusive discounts",
  "promo_code": "SUMMER20",
  "valid_until": "2025-06-30T23:59:59Z",
  "created_at": "2025-01-15T09:00:00Z",
  "priority": "low"
}
```

### 6. Service Disruptions
**Scenario**: Weather, strikes, or other disruptions  
**Trigger**: External events affecting travel  
**Notification**:
```json
{
  "id": "notif_128",
  "type": "disruption",
  "title": "Service disruption",
  "message": "Delays expected on Berlin-Paris route due to weather. Check for updates.",
  "affected_routes": ["Berlin → Paris"],
  "created_at": "2025-01-15T14:00:00Z",
  "priority": "urgent"
}
```

---

## Backend Implementation Guide

### 1. Database Schema

#### Notifications Table
```sql
CREATE TABLE notifications (
    id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL,  -- price_drop, booking_update, departure_reminder, etc.
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    priority VARCHAR(20) DEFAULT 'medium',  -- urgent, high, medium, low
    is_read BOOLEAN DEFAULT FALSE,
    metadata JSONB,  -- Additional data (booking_ref, route info, promo codes, etc.)
    action_url VARCHAR(500),
    created_at TIMESTAMP DEFAULT NOW(),
    expires_at TIMESTAMP,
    INDEX idx_user_unread (user_id, is_read, created_at),
    INDEX idx_user_type (user_id, type),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
```

#### User Notification Preferences Table
```sql
CREATE TABLE user_notification_preferences (
    user_id VARCHAR(255) PRIMARY KEY,
    price_drop_alerts BOOLEAN DEFAULT TRUE,
    booking_updates BOOLEAN DEFAULT TRUE,
    departure_reminders BOOLEAN DEFAULT TRUE,
    promotional_offers BOOLEAN DEFAULT TRUE,
    service_disruptions BOOLEAN DEFAULT TRUE,
    email_notifications BOOLEAN DEFAULT TRUE,
    push_notifications BOOLEAN DEFAULT FALSE,
    updated_at TIMESTAMP DEFAULT NOW(),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
```

### 2. API Endpoints

#### Get User Notifications
```http
GET /api/v1/notifications
Authorization: Bearer {token}
Query Parameters:
  - unread_only: boolean (default: false)
  - limit: integer (default: 20)
  - offset: integer (default: 0)
  - type: string (optional filter by type)
```

**Response:**
```json
{
  "notifications": [
    {
      "id": "notif_123",
      "type": "price_drop",
      "title": "Price drop alert",
      "message": "Berlin → Paris train tickets dropped by 15%",
      "priority": "high",
      "is_read": false,
      "created_at": "2025-01-15T10:30:00Z",
      "action_url": "/search?origin=Berlin&destination=Paris",
      "metadata": {
        "discount_percentage": 15,
        "route": {
          "origin": "Berlin",
          "destination": "Paris"
        }
      }
    }
  ],
  "total_count": 15,
  "unread_count": 3
}
```

#### Mark Notification as Read
```http
POST /api/v1/notifications/{notification_id}/mark-read
Authorization: Bearer {token}
```

**Response:**
```json
{
  "success": true,
  "notification_id": "notif_123"
}
```

#### Mark All Notifications as Read
```http
POST /api/v1/notifications/mark-all-read
Authorization: Bearer {token}
```

#### Delete Notification
```http
DELETE /api/v1/notifications/{notification_id}
Authorization: Bearer {token}
```

#### Get Notification Count
```http
GET /api/v1/notifications/count
Authorization: Bearer {token}
Query Parameters:
  - unread_only: boolean (default: true)
```

**Response:**
```json
{
  "total": 15,
  "unread": 3
}
```

### 3. Backend Service Implementation (Python Example)

```python
# app/services/notification_service.py
from datetime import datetime, timedelta
from typing import List, Optional
from app.models import Notification, UserNotificationPreference
from app.database import db

class NotificationService:
    
    @staticmethod
    async def create_notification(
        user_id: str,
        notification_type: str,
        title: str,
        message: str,
        priority: str = "medium",
        metadata: Optional[dict] = None,
        action_url: Optional[str] = None,
        expires_in_days: Optional[int] = 30
    ) -> Notification:
        """Create a new notification for a user."""
        
        # Check user preferences
        prefs = await db.get_user_notification_preferences(user_id)
        if not prefs.is_enabled_for_type(notification_type):
            return None
        
        expires_at = None
        if expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        
        notification = Notification(
            user_id=user_id,
            type=notification_type,
            title=title,
            message=message,
            priority=priority,
            metadata=metadata or {},
            action_url=action_url,
            expires_at=expires_at
        )
        
        await db.save(notification)
        
        # Send real-time notification via WebSocket/SSE
        await NotificationService._send_realtime(user_id, notification)
        
        return notification
    
    @staticmethod
    async def get_user_notifications(
        user_id: str,
        unread_only: bool = False,
        limit: int = 20,
        offset: int = 0,
        notification_type: Optional[str] = None
    ) -> tuple[List[Notification], int]:
        """Get notifications for a user."""
        
        query = db.query(Notification).filter(
            Notification.user_id == user_id,
            (Notification.expires_at.is_(None) | (Notification.expires_at > datetime.utcnow()))
        )
        
        if unread_only:
            query = query.filter(Notification.is_read == False)
        
        if notification_type:
            query = query.filter(Notification.type == notification_type)
        
        total = await query.count()
        notifications = await query.order_by(
            Notification.created_at.desc()
        ).offset(offset).limit(limit).all()
        
        return notifications, total
    
    @staticmethod
    async def mark_as_read(notification_id: str, user_id: str) -> bool:
        """Mark a notification as read."""
        notification = await db.get_notification(notification_id, user_id)
        if not notification:
            return False
        
        notification.is_read = True
        await db.save(notification)
        return True
    
    @staticmethod
    async def mark_all_as_read(user_id: str) -> int:
        """Mark all notifications as read for a user."""
        count = await db.update(
            Notification,
            {"is_read": True},
            Notification.user_id == user_id,
            Notification.is_read == False
        )
        return count
    
    @staticmethod
    async def _send_realtime(user_id: str, notification: Notification):
        """Send real-time notification via WebSocket or SSE."""
        # Implementation depends on your real-time infrastructure
        from app.websocket import notify_user
        await notify_user(user_id, {
            "type": "notification",
            "data": notification.to_dict()
        })
```

### 4. Background Jobs for Automated Notifications

```python
# app/jobs/notification_jobs.py
from datetime import datetime, timedelta
from app.services.notification_service import NotificationService
from app.services.price_monitoring import PriceMonitoringService
from app.database import db

async def send_price_drop_alerts():
    """Check for price drops and send notifications."""
    
    # Get all users with saved searches
    users_with_searches = await db.get_users_with_saved_searches()
    
    for user in users_with_searches:
        # Check for price drops on their saved searches
        searches = await db.get_user_saved_searches(user.id)
        
        for search in searches:
            price_info = await PriceMonitoringService.check_price_drop(search)
            
            if price_info and price_info.dropped:
                await NotificationService.create_notification(
                    user_id=user.id,
                    notification_type="price_drop",
                    title="Price drop alert",
                    message=f"{search.origin} → {search.destination} {search.travel_mode} "
                            f"tickets dropped by {price_info.discount_percentage}%",
                    priority="high",
                    metadata={
                        "route": {
                            "origin": search.origin,
                            "destination": search.destination,
                            "travel_mode": search.travel_mode
                        },
                        "discount_percentage": price_info.discount_percentage,
                        "old_price": price_info.old_price,
                        "new_price": price_info.new_price
                    },
                    action_url=f"/search?origin={search.origin}&destination={search.destination}"
                )

async def send_departure_reminders():
    """Send reminders 24 hours before departure."""
    
    tomorrow = datetime.utcnow() + timedelta(days=1)
    start_window = tomorrow.replace(hour=0, minute=0, second=0)
    end_window = tomorrow.replace(hour=23, minute=59, second=59)
    
    # Get bookings departing tomorrow
    bookings = await db.get_bookings_in_timeframe(start_window, end_window)
    
    for booking in bookings:
        await NotificationService.create_notification(
            user_id=booking.user_id,
            notification_type="departure_reminder",
            title="Trip reminder",
            message=f"Your {booking.travel_mode} to {booking.destination} departs tomorrow at "
                    f"{booking.departure_time.strftime('%H:%M')}",
            priority="medium",
            metadata={
                "booking_reference": booking.booking_reference,
                "departure_time": booking.departure_time.isoformat()
            },
            expires_in_days=2
        )

# Schedule these jobs in your task scheduler (Celery, APScheduler, etc.)
```

### 5. Real-Time Notifications (WebSocket/SSE)

```python
# app/websocket.py
from fastapi import WebSocket
from typing import Dict, Set

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
    
    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
        self.active_connections[user_id].add(websocket)
    
    def disconnect(self, user_id: str, websocket: WebSocket):
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
    
    async def notify_user(self, user_id: str, message: dict):
        if user_id in self.active_connections:
            for connection in self.active_connections[user_id]:
                await connection.send_json(message)

manager = ConnectionManager()

@app.websocket("/ws/notifications/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await manager.connect(user_id, websocket)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except:
        manager.disconnect(user_id, websocket)
```

---

## Frontend Integration Guide

### 1. Connect to Backend API

```typescript
// lib/api.ts
export async function fetchNotifications(unreadOnly: boolean = false): Promise<Notification[]> {
  const response = await fetch(
    `/api/v1/notifications?unread_only=${unreadOnly}&limit=20`,
    {
      headers: {
        'Authorization': `Bearer ${getAuthToken()}`,
      },
    }
  );
  
  if (!response.ok) {
    throw new Error('Failed to fetch notifications');
  }
  
  const data = await response.json();
  return data.notifications;
}

export async function markNotificationAsRead(notificationId: string): Promise<void> {
  await fetch(`/api/v1/notifications/${notificationId}/mark-read`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${getAuthToken()}`,
    },
  });
}

export async function getNotificationCount(): Promise<{ total: number; unread: number }> {
  const response = await fetch('/api/v1/notifications/count', {
    headers: {
      'Authorization': `Bearer ${getAuthToken()}`,
    },
  });
  
  return response.json();
}
```

### 2. Add WebSocket Connection

```typescript
// lib/notifications-websocket.ts
export class NotificationsWebSocket {
  private ws: WebSocket | null = null;
  private reconnectTimeout: number | null = null;
  
  constructor(
    private userId: string,
    private onNotification: (notification: Notification) => void
  ) {}
  
  connect() {
    const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/notifications/${this.userId}`;
    this.ws = new WebSocket(wsUrl);
    
    this.ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'notification') {
        this.onNotification(data.data);
      }
    };
    
    this.ws.onclose = () => {
      // Reconnect after 5 seconds
      this.reconnectTimeout = window.setTimeout(() => this.connect(), 5000);
    };
  }
  
  disconnect() {
    if (this.reconnectTimeout) {
      window.clearTimeout(this.reconnectTimeout);
    }
    this.ws?.close();
  }
}
```

### 3. Update ChatWindow Component

```typescript
// In ChatWindow.tsx
const [notifications, setNotifications] = useState<Notification[]>([]);
const [unreadCount, setUnreadCount] = useState(0);
const wsRef = useRef<NotificationsWebSocket | null>(null);

useEffect(() => {
  // Fetch initial notifications
  fetchNotifications(true).then((data) => {
    setNotifications(data);
    setUnreadCount(data.length);
  });
  
  // Setup WebSocket for real-time updates
  const userId = getCurrentUserId(); // Your auth logic
  wsRef.current = new NotificationsWebSocket(userId, (notification) => {
    setNotifications((prev) => [notification, ...prev]);
    setUnreadCount((count) => count + 1);
  });
  
  wsRef.current.connect();
  
  return () => {
    wsRef.current?.disconnect();
  };
}, []);

const handleNotificationClick = async (notification: Notification) => {
  // Mark as read
  await markNotificationAsRead(notification.id);
  setUnreadCount((count) => Math.max(0, count - 1));
  
  // Navigate if action_url exists
  if (notification.action_url) {
    router.push(notification.action_url);
  }
};
```

---

## Best Practices

1. **Prioritization**: Use priority levels to determine notification urgency
2. **Expiration**: Set expiration dates to keep notification lists manageable
3. **Batching**: Group similar notifications (e.g., multiple price drops)
4. **Rate Limiting**: Avoid notification spam - limit frequency per user
5. **User Preferences**: Always respect user notification preferences
6. **Performance**: Index database queries properly for fast retrieval
7. **Real-time**: Use WebSocket/SSE for instant notification delivery
8. **Analytics**: Track notification engagement to improve relevance

## Future Enhancements

- Push notifications (web push API, mobile apps)
- Email digest of unread notifications
- In-app notification sound/vibration
- Notification categories and filtering
- Snooze notifications
- Notification actions (quick reply, dismiss all)
- Rich media in notifications (images, buttons)

