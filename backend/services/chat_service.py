"""
services/chat_service.py - Chat Business Logic

WHY THIS SERVICE EXISTS:
Handles everything about chat sessions and messages:
- Creating sessions
- Storing messages
- Retrieving chat history
- Orchestrating RAG + LLM

This is the CORE of the application.
All the pieces come together here:
Database + RAG + LLM = Chat Response
"""

import json
import uuid
from typing import AsyncGenerator, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.database.db import AnalyticsEvent, ChatSession, Document, Message
from backend.services.rag_service import rag_service
from backend.utils.logger import setup_logger

logger = setup_logger("chat_service")


class ChatService:
    """Manages chat sessions and message generation."""
    
    
    # SESSION MANAGEMENT
    # WHY SESSIONS:
    # A "session" is like a browser tab for conversations.
    # User A might have 10 different conversations running.
    # Sessions keep them separate and organized.
    # Session IDs (UUIDs) are used in URLs so users can share/bookmark
    # specific conversations: /chat/550e8400-e29b-41d4-a716
    
    
    def create_session(self, db: Session, user_id: int, title: str = "New Conversation") -> ChatSession:
        """Create a new chat session."""
        # UUID = Universally Unique Identifier
        # Looks like: "550e8400-e29b-41d4-a716-446655440000"
        # WHY UUID INSTEAD OF 1, 2, 3:
        # - You can generate them without database (useful in distributed systems)
        # - They don't expose how many records you have
        # - Safe to use in URLs (users can't guess other users' session IDs)
        session = ChatSession(
            session_id=str(uuid.uuid4()),
            user_id=user_id,
            title=title
        )
        
        db.add(session)
        db.commit()
        db.refresh(session)
        
        logger.info(f"Created session {session.session_id} for user {user_id}")
        return session
    
    def get_user_sessions(self, db: Session, user_id: int) -> List[ChatSession]:
        """Get all sessions for a user, most recent first."""
        return (
            db.query(ChatSession)
            .filter(ChatSession.user_id == user_id, ChatSession.is_active == True)
            .order_by(ChatSession.updated_at.desc())
            .all()
        )
    
    def get_session(self, db: Session, session_id: str, user_id: int) -> ChatSession:
        """Get a specific session, ensuring it belongs to the requesting user."""
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.session_id == session_id,
                ChatSession.user_id == user_id  # Security: users can only see their own sessions
            )
            .first()
        )
        
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        return session
    
    def delete_session(self, db: Session, session_id: str, user_id: int):
        """Soft delete a session (mark as inactive instead of actually deleting)."""
        session = self.get_session(db, session_id, user_id)
        
        # WHY SOFT DELETE:
        # Hard delete = gone forever. User complains they lost their history.
        # Soft delete = marked as deleted, hidden from UI, but recoverable.
        # Most companies use soft deletes for important data.
        session.is_active = False
        db.commit()
        
        logger.info(f"Deleted session {session_id}")
    
    
    # MESSAGE MANAGEMENT
    
    
    def get_session_messages(self, db: Session, session_id: str, user_id: int) -> List[Message]:
        """Get all messages for a session."""
        session = self.get_session(db, session_id, user_id)
        
        return (
            db.query(Message)
            .filter(Message.session_id == session.id)
            .order_by(Message.created_at.asc())
            .all()
        )
    
    def save_message(
        self, 
        db: Session, 
        session_db_id: int,
        role: str, 
        content: str,
        sources: Optional[List[dict]] = None
    ) -> Message:
        """
        Save a message to the database.
        
        WHY SAVE BOTH USER AND ASSISTANT MESSAGES:
        - User messages: needed to reconstruct conversation history
        - Assistant messages: needed for follow-up context + user reference
        - Together: forms the complete conversation thread
        """
        message = Message(
            session_id=session_db_id,
            role=role,
            content=content,
            sources=json.dumps(sources) if sources else None
        )
        
        db.add(message)
        db.commit()
        db.refresh(message)
        
        return message
    
    def update_session_title(self, db: Session, session: ChatSession, first_message: str):
        """
        Auto-generate a session title from the first message.
        
        WHY AUTO-TITLE:
        Users don't want to name every conversation.
        First message gives good context for a title.
        "What are symptoms of diabetes?" → "Diabetes Symptoms"
        (In production, you might use an LLM to generate a better title)
        """
        # Use first 50 characters of first message as title
        title = first_message[:50] + ("..." if len(first_message) > 50 else "")
        session.title = title
        db.commit()
    
    
    # MAIN CHAT FUNCTION - Where everything comes together
    
    
    async def process_message_stream(
        self,
        db: Session,
        session_id: str,
        user_id: int,
        user_message: str,
        collection_name: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """
        Process a user message and stream the response.
        
        THE FULL FLOW:
        1. Get the session from DB
        2. Get chat history for context
        3. Retrieve relevant chunks from ChromaDB (RAG)
        4. Stream response from Ollama (LLM)
        5. Save everything to DB
        6. Log analytics
        
        This is an async generator - it YIELDS values over time
        instead of returning everything at once. This enables streaming.
        
        WHAT IS ASYNC:
        While waiting for Ollama to generate tokens,
        our server can handle other requests.
        Without async: one slow AI response blocks everyone else.
        With async: thousands of users can be served concurrently.
        """
        import time
        start_time = time.time()
        
        # Get session and verify ownership
        session = self.get_session(db, session_id, user_id)
        
        # Get chat history for context
        history_messages = self.get_session_messages(db, session_id, user_id)
        chat_history = [
            {"role": msg.role, "content": msg.content}
            for msg in history_messages[-10:]  # Last 10 messages for context
        ]
        
        # Save the user's message first
        self.save_message(db, session.id, "user", user_message)
        
        # Auto-title the session from first message
        if len(history_messages) == 0:
            self.update_session_title(db, session, user_message)
        
        
        # RAG RETRIEVAL
        # Find relevant medical book chunks
        
        context_chunks = []
        if collection_name:
            logger.info(f"Retrieving context from collection: {collection_name}")
            context_chunks = rag_service.retrieve_context(user_message, collection_name)
            logger.info(f"Retrieved {len(context_chunks)} relevant chunks")
        else:
            # Try to find any available collection
            collections = rag_service.list_collections()
            if collections:
                context_chunks = rag_service.retrieve_context(user_message, collections[0])
        
        
        # STREAM LLM RESPONSE
        
        full_response = ""
        final_sources = []
        
        # Stream tokens from the LLM
        async for chunk_json in rag_service.generate_response_stream(
            query=user_message,
            context_chunks=context_chunks,
            chat_history=chat_history
        ):
            chunk = json.loads(chunk_json)
            full_response += chunk.get("token", "")
            
            if chunk.get("done") and chunk.get("sources"):
                final_sources = chunk["sources"]
            
            # Forward the chunk to the client (via the router's StreamingResponse)
            yield chunk_json
        
        
        # SAVE ASSISTANT RESPONSE TO DATABASE
        # WHY SAVE AFTER STREAMING:
        # We accumulate all tokens first, then save the complete message.
        # This way the DB has the full, clean response.
        
        if full_response:
            self.save_message(
                db, 
                session.id, 
                "assistant", 
                full_response,
                final_sources
            )
        
        # Log analytics event
        elapsed = (time.time() - start_time) * 1000
        analytics_event = AnalyticsEvent(
            user_id=user_id,
            event_type="message_sent",
            event_data=json.dumps({
                "session_id": session_id,
                "query_length": len(user_message),
                "chunks_retrieved": len(context_chunks),
                "response_length": len(full_response)
            }),
            response_time_ms=elapsed
        )
        db.add(analytics_event)
        db.commit()
        
        logger.info(f"Message processed in {elapsed:.0f}ms for session {session_id}")
    
    def get_active_collection(self, db: Session, user_id: int) -> Optional[str]:
        """Get the most recently processed document collection for a user."""
        doc = (
            db.query(Document)
            .filter(
                Document.user_id == user_id,
                Document.processed == True
            )
            .order_by(Document.created_at.desc())
            .first()
        )
        
        return doc.collection_name if doc else None


chat_service = ChatService()
