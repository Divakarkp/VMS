from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from app.database import SessionLocal
from app.utils.auth_utils import require_role
from app.utils.notifications import notification_manager
import asyncio
import json
from starlette.responses import RedirectResponse

router = APIRouter()
templates = Jinja2Templates(directory="templates")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/notifications", response_class=HTMLResponse)
def notifications_page(request: Request):
    """Notifications page"""
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    return templates.TemplateResponse("notifications.html", {"request": request})

@router.get("/api/notifications/stream")
async def notification_stream(request: Request):
    """Server-Sent Events stream for real-time notifications"""
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    user_id = str(request.session.get("user_id"))
    queue = asyncio.Queue()
    
    # Add connection
    await notification_manager.add_connection(user_id, queue)
    
    async def event_generator():
        try:
            while True:
                # Wait for notification
                notification = await asyncio.wait_for(queue.get(), timeout=30.0)
                
                # Send SSE data
                yield f"data: {json.dumps(notification)}\n\n"
                
        except asyncio.TimeoutError:
            # Send keepalive
            yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"
        except Exception as e:
            print(f"Error in notification stream: {e}")
        finally:
            # Remove connection
            await notification_manager.remove_connection(user_id, queue)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control"
        }
    )

@router.get("/api/notifications")
def get_notifications(request: Request):
    """Get stored notifications for a user"""
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    user_id = str(request.session.get("user_id"))
    notifications = notification_manager.get_user_notifications(user_id)
    
    return {"notifications": notifications}

@router.post("/api/notifications/{notification_id}/mark-read")
def mark_notification_read(request: Request, notification_id: str):
    """Mark a notification as read"""
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    # In a real implementation, you'd mark the notification as read in the database
    return {"success": True} 