"""
models/schemas.py - Pydantic Schemas (Request/Response Models)

WHY PYDANTIC SCHEMAS EXIST:
When your frontend sends data to your backend, how do you know it's valid?
What if someone sends a negative token count? Or an empty message?

Pydantic schemas define the SHAPE of data:
- What fields are required vs optional
- What types each field should be
- Validation rules

FastAPI uses these to:
1. Automatically validate incoming requests (return 422 if invalid)
2. Automatically generate API documentation
3. Serialize response data to JSON

Think of schemas as "contracts" between your frontend and backend.

SCHEMA PATTERN IN COMPANIES:
- Base schema: common fields
- Create schema: fields needed when creating a resource
- Response schema: fields returned to the client (may hide some DB fields)
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field



# AUTH SCHEMAS


class UserCreate(BaseModel):
    """Schema for registering a new user."""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr  # Pydantic validates email format automatically!
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    """Schema for logging in."""
    username: str
    password: str


class Token(BaseModel):
    """Schema for the JWT token response after login."""
    access_token: str
    token_type: str = "bearer"  # Standard OAuth2 token type


class UserResponse(BaseModel):
    """Schema for returning user data (notice: no password field!)."""
    id: int
    username: str
    email: str
    created_at: datetime
    
    class Config:
        from_attributes = True  # Allows creating from SQLAlchemy models



# CHAT SESSION SCHEMAS


class SessionCreate(BaseModel):
    """Schema for creating a new chat session."""
    title: Optional[str] = "New Conversation"


class SessionResponse(BaseModel):
    """Schema for returning session data."""
    id: int
    session_id: str  # The UUID used in URLs
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: Optional[int] = 0
    
    class Config:
        from_attributes = True



# MESSAGE SCHEMAS


class MessageCreate(BaseModel):
    """
    Schema for sending a new message.
    
    WHY ONLY CONTENT AND SESSION_ID:
    The user only provides the message text.
    Our backend figures out:
    - role = "user" (it's always the user sending this)
    - created_at = current time
    - sources = from RAG retrieval
    """
    content: str = Field(..., min_length=1, max_length=10000)
    session_id: str  # UUID of the session


class MessageResponse(BaseModel):
    """Schema for returning a message."""
    id: int
    role: str  # "user" or "assistant"
    content: str
    sources: Optional[List[dict]] = None  # RAG source documents
    created_at: datetime
    
    class Config:
        from_attributes = True


class ChatHistoryResponse(BaseModel):
    """Schema for returning full chat history of a session."""
    session: SessionResponse
    messages: List[MessageResponse]



# DOCUMENT SCHEMAS


class DocumentResponse(BaseModel):
    """Schema for returning document upload status."""
    id: int
    filename: str
    file_size: Optional[int]
    chunk_count: Optional[int]
    processed: bool
    created_at: datetime
    
    class Config:
        from_attributes = True



# ANALYTICS SCHEMAS


class AnalyticsResponse(BaseModel):
    """Schema for returning analytics data."""
    total_messages: int
    total_sessions: int
    total_documents: int
    avg_response_time_ms: Optional[float]
    messages_today: int
    popular_topics: Optional[List[dict]] = []



# STREAMING RESPONSE SCHEMA
# WHY STREAMING:
# When the AI is generating a long response, users don't want to
# wait 30 seconds seeing nothing.
# Streaming sends tokens as they're generated, creating the 
# "typing" effect seen in ChatGPT.
# 
# We use Server-Sent Events (SSE) format:
# data: {"token": "The", "done": false}
# data: {"token": " patient", "done": false}  
# data: {"token": "", "done": true, "sources": [...]}

class StreamToken(BaseModel):
    """Schema for each streaming token chunk."""
    token: str = ""
    done: bool = False
    sources: Optional[List[dict]] = None
    error: Optional[str] = None
