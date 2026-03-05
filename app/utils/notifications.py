import asyncio
import json
from typing import Dict, List, Set
from datetime import datetime
from app.config import settings

class NotificationManager:
    def __init__(self):
        self.connections: Dict[str, List[asyncio.Queue]] = {}
        self.notifications: Dict[str, List[dict]] = {}
    
    async def add_connection(self, user_id: str, queue: asyncio.Queue):
        """Add a new SSE connection for a user"""
        if user_id not in self.connections:
            self.connections[user_id] = []
        self.connections[user_id].append(queue)
    
    async def remove_connection(self, user_id: str, queue: asyncio.Queue):
        """Remove an SSE connection for a user"""
        if user_id in self.connections:
            try:
                self.connections[user_id].remove(queue)
                if not self.connections[user_id]:
                    del self.connections[user_id]
            except ValueError:
                pass
    
    async def send_notification(self, user_id: str, notification: dict):
        """Send a notification to a specific user"""
        # Store notification
        if user_id not in self.notifications:
            self.notifications[user_id] = []
        self.notifications[user_id].append(notification)
        
        # Send to active connections
        if user_id in self.connections:
            for queue in self.connections[user_id]:
                try:
                    await queue.put(notification)
                except Exception as e:
                    print(f"Error sending notification to {user_id}: {e}")
    
    async def send_broadcast(self, notification: dict, roles: List[str] = None):
        """Send notification to all users or specific roles"""
        for user_id in self.connections.keys():
            await self.send_notification(user_id, notification)
    
    def get_user_notifications(self, user_id: str, limit: int = 50) -> List[dict]:
        """Get stored notifications for a user"""
        if user_id in self.notifications:
            return self.notifications[user_id][-limit:]
        return []

# Global notification manager instance
notification_manager = NotificationManager()

def create_notification(
    title: str, 
    message: str, 
    notification_type: str = "info",
    data: dict = None
) -> dict:
    """Create a notification object"""
    return {
        "id": f"notif_{datetime.now().timestamp()}",
        "title": title,
        "message": message,
        "type": notification_type,
        "timestamp": datetime.now().isoformat(),
        "data": data or {}
    }

async def notify_visitor_checkin(visitor_name: str, host_name: str, purpose: str):
    """Notify about visitor check-in"""
    notification = create_notification(
        title="Visitor Check-in",
        message=f"{visitor_name} has checked in to see {host_name}",
        notification_type="visitor",
        data={
            "visitor_name": visitor_name,
            "host_name": host_name,
            "purpose": purpose
        }
    )
    
    # Send to security and reception
    await notification_manager.send_broadcast(
        notification, 
        roles=["security", "reception", "admin"]
    )

async def notify_leave_request(user_name: str, request_type: str):
    """Notify about new leave request"""
    notification = create_notification(
        title="New Leave Request",
        message=f"{user_name} has submitted a {request_type} request",
        notification_type="leave",
        data={
            "user_name": user_name,
            "request_type": request_type
        }
    )
    
    # Send to managers and HR
    await notification_manager.send_broadcast(
        notification, 
        roles=["manager", "hr", "admin"]
    )

async def notify_leave_approval(user_name: str, status: str):
    """Notify about leave request approval/rejection"""
    notification = create_notification(
        title=f"Leave Request {status.title()}",
        message=f"Your leave request has been {status}",
        notification_type="leave_approval",
        data={
            "status": status
        }
    )
    
    # Send to the specific user
    # Note: In a real implementation, you'd need to map user_name to user_id
    await notification_manager.send_broadcast(notification) 