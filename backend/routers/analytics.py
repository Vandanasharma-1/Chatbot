"""
routers/analytics.py - Analytics and Monitoring Endpoints

WHY ANALYTICS IN REAL APPS:
Without data, you're flying blind:
- How many people use the app daily?
- Which questions are asked most?
- Is the system getting slower?
- When did the last error happen?

This simple analytics system shows you the basics.
Production apps use tools like:
- Grafana + Prometheus (infrastructure metrics)
- Mixpanel/Amplitude (user behavior)
- Sentry (error tracking)
- Datadog (all of the above, expensive)

For a small startup, what we build here is perfectly fine.
"""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database.db import AnalyticsEvent, ChatSession, Document, Message, User, get_db
from backend.routers.auth import get_current_user
from backend.utils.logger import setup_logger

logger = setup_logger("analytics_router")
router = APIRouter()


@router.get("/overview")
def get_analytics_overview(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get overview analytics for the current user.
    
    WHAT WE MEASURE:
    - Total messages sent
    - Total sessions created
    - Documents uploaded
    - Average response time
    - Activity today
    
    WHY RESPONSE TIME:
    Performance is critical for AI apps. If responses take >30 seconds,
    users give up. Tracking response time alerts you to problems early.
    """
    # Count total messages by this user
    total_messages = (
        db.query(func.count(Message.id))
        .join(ChatSession, Message.session_id == ChatSession.id)
        .filter(ChatSession.user_id == current_user.id)
        .scalar() or 0
    )
    
    # Count total sessions
    total_sessions = (
        db.query(func.count(ChatSession.id))
        .filter(
            ChatSession.user_id == current_user.id,
            ChatSession.is_active == True
        )
        .scalar() or 0
    )
    
    # Count documents
    total_documents = (
        db.query(func.count(Document.id))
        .filter(Document.user_id == current_user.id)
        .scalar() or 0
    )
    
    # Average response time from analytics events
    avg_response = (
        db.query(func.avg(AnalyticsEvent.response_time_ms))
        .filter(
            AnalyticsEvent.user_id == current_user.id,
            AnalyticsEvent.response_time_ms.isnot(None)
        )
        .scalar()
    )
    
    # Messages today
    today = datetime.utcnow().date()
    messages_today = (
        db.query(func.count(AnalyticsEvent.id))
        .filter(
            AnalyticsEvent.user_id == current_user.id,
            AnalyticsEvent.event_type == "message_sent",
            func.date(AnalyticsEvent.created_at) == today
        )
        .scalar() or 0
    )
    
    return {
        "total_messages": total_messages,
        "total_sessions": total_sessions,
        "total_documents": total_documents,
        "avg_response_time_ms": round(avg_response, 2) if avg_response else None,
        "messages_today": messages_today
    }


@router.get("/recent-activity")
def get_recent_activity(
    days: int = 7,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get daily activity for the past N days.
    
    Used to render an activity chart in the dashboard.
    Shows: messages per day over time.
    
    This is the kind of data that product teams look at weekly
    to understand user engagement trends.
    """
    since = datetime.utcnow() - timedelta(days=days)
    
    # Group analytics events by day
    events = (
        db.query(
            func.date(AnalyticsEvent.created_at).label("date"),
            func.count(AnalyticsEvent.id).label("count")
        )
        .filter(
            AnalyticsEvent.user_id == current_user.id,
            AnalyticsEvent.event_type == "message_sent",
            AnalyticsEvent.created_at >= since
        )
        .group_by(func.date(AnalyticsEvent.created_at))
        .all()
    )
    
    # Convert to dict for easy chart rendering
    return {
        "days": days,
        "activity": [
            {"date": str(event.date), "messages": event.count}
            for event in events
        ]
    }


@router.get("/logs")
def get_recent_logs(
    lines: int = 100,
    current_user=Depends(get_current_user)
):
    """
    Return the last N lines of the application log.
    
    WHY EXPOSE LOGS VIA API:
    During development and debugging, it's convenient to view logs
    in the dashboard without SSH'ing into the server.
    
    In production: restrict this to admin users only.
    Real companies use log aggregation (CloudWatch, ELK Stack, Datadog).
    """
    try:
        with open("./logs/app.log", "r") as f:
            all_lines = f.readlines()
            recent_lines = all_lines[-lines:]  # Get last N lines
            
        return {
            "lines": [line.strip() for line in recent_lines],
            "total_lines": len(all_lines)
        }
    except FileNotFoundError:
        return {"lines": [], "total_lines": 0}
