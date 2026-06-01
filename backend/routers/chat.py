"""
routers/chat.py - Chat API Endpoints

KEY CONCEPT: STREAMING RESPONSES
Normal API: Request → [wait 15 seconds] → Full Response
Streaming: Request → Token1 → Token2 → Token3 → ... → Done

HOW FRONTEND/BACKEND STREAMING WORKS:
1. Frontend makes a fetch() request with special settings
2. Backend opens a connection and keeps it alive
3. Backend sends small chunks (tokens) as they're generated
4. Frontend reads each chunk and updates the UI in real time
5. When done, the connection closes

This is called "Server-Sent Events" (SSE) or streaming HTTP response.
The format is simple text lines: "data: {json}\n\n"

WHY SSE AND NOT WEBSOCKETS:
WebSockets = two-way real-time communication (chat apps, games)
SSE = one-way streaming from server to client (AI responses, live feeds)

For AI chatbots, SSE is simpler and sufficient.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.models.schemas import (
    MessageCreate,
    SessionCreate,
    SessionResponse
)
from backend.routers.auth import get_current_user
from backend.services.chat_service import chat_service
from backend.utils.logger import setup_logger

logger = setup_logger("chat_router")
router = APIRouter()
security = HTTPBearer()



# SESSION ENDPOINTS


@router.post("/sessions", response_model=SessionResponse, status_code=201)
def create_session(
    session_data: SessionCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new chat session.
    
    Called when user clicks "New Chat" in the UI.
    Returns the session with its UUID for future requests.
    """
    session = chat_service.create_session(db, current_user.id, session_data.title)
    return {
        "id": session.id,
        "session_id": session.session_id,
        "title": session.title,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "message_count": 0
    }


@router.get("/sessions")
def list_sessions(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all sessions for the current user.
    
    Called when the sidebar loads to show conversation history.
    Returns most recent sessions first.
    """
    sessions = chat_service.get_user_sessions(db, current_user.id)
    
    result = []
    for session in sessions:
        # Count messages in each session
        from database.db import Message
        msg_count = db.query(Message).filter(Message.session_id == session.id).count()
        result.append({
            "id": session.id,
            "session_id": session.session_id,
            "title": session.title,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "message_count": msg_count
        })
    
    return result


@router.get("/sessions/{session_id}/messages")
def get_messages(
    session_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all messages in a session.
    
    Called when user clicks on a conversation in the sidebar.
    This restores the full chat history.
    
    WHY STORE HISTORY IN DB AND NOT FRONTEND:
    - User might close the browser and come back later
    - User might switch devices
    - You need history for the AI context window
    """
    messages = chat_service.get_session_messages(db, session_id, current_user.id)
    
    import json
    result = []
    for msg in messages:
        result.append({
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "sources": json.loads(msg.sources) if msg.sources else None,
            "created_at": msg.created_at
        })
    
    return result


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete (soft) a chat session."""
    chat_service.delete_session(db, session_id, current_user.id)
    # 204 No Content - standard response for successful DELETE



# MESSAGE STREAMING ENDPOINT
# This is the most important endpoint in the entire app


@router.post("/sessions/{session_id}/stream")
async def stream_message(
    session_id: str,
    message_data: MessageCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Send a message and receive a streaming AI response.
    
    HOW STREAMING WORKS IN FASTAPI:
    1. We return a StreamingResponse instead of a regular response
    2. StreamingResponse accepts an async generator
    3. The generator yields chunks as they're produced
    4. FastAPI sends each chunk immediately to the client
    
    FRONTEND SIDE (what Next.js does):
    const response = await fetch('/api/chat/sessions/abc/stream', {
        method: 'POST',
        body: JSON.stringify({ content: "What is diabetes?" })
    })
    
    const reader = response.body.getReader()
    while (true) {
        const { done, value } = await reader.read()
        if (done) break
        // Update the UI with the new token!
        updateMessage(decodeChunk(value))
    }
    
    WHY WE USE SSE FORMAT:
    data: {"token": "Diabetes", "done": false}
    data: {"token": " is", "done": false}
    data: {"token": " a", "done": false}
    data: {"token": "", "done": true, "sources": [...]}
    
    Each line starts with "data: " - this is the SSE standard format.
    """
    
    # Get the user's active document collection for RAG
    collection_name = chat_service.get_active_collection(db, current_user.id)
    
    async def event_generator():
        """
        Inner async generator that produces SSE events.
        
        WHY INNER FUNCTION:
        StreamingResponse needs a callable that returns an async generator.
        This pattern lets us pass parameters (db, user, etc.) to the generator.
        """
        try:
            async for chunk in chat_service.process_message_stream(
                db=db,
                session_id=session_id,
                user_id=current_user.id,
                user_message=message_data.content,
                collection_name=collection_name
            ):
                # SSE format: "data: {json}\n\n"
                # The double newline is important - it signals end of one event
                yield f"data: {chunk}\n\n"
                
        except Exception as e:
            logger.error(f"Streaming error: {e}")
            import json
            yield f"data: {json.dumps({'token': '', 'done': True, 'error': str(e)})}\n\n"
    
    # Return StreamingResponse with SSE content type
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",  # SSE content type
        headers={
            "Cache-Control": "no-cache",        # Don't cache streaming responses
            "X-Accel-Buffering": "no",          # Disable nginx buffering (for Docker)
            "Connection": "keep-alive"           # Keep connection open
        }
    )
