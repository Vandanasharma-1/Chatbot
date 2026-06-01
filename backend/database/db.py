"""
database/db.py - Database Setup and Connection Management

WHY THIS FILE EXISTS:
Real apps need to store data permanently. Unlike variables (which disappear 
when the server restarts), a database keeps your data forever.

We use SQLite for simplicity:
- SQLite = A single file database, perfect for small apps
- PostgreSQL = Used in production by big companies (just change the connection string)
- SQLAlchemy = A Python library that lets you write Python instead of raw SQL

WHAT WE STORE:
1. Users (who's using the app)
2. Sessions (each conversation thread)
3. Messages (the actual chat messages)
4. Document uploads (PDFs that were uploaded)
5. Analytics events (what users are doing)

WHY NOT JUST USE FILES:
Files are slow to search, hard to query, and can get corrupted.
Databases are optimized for exactly this kind of work.
"""

import os
from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, 
    Integer, String, Text, create_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker

# ============================================================
# DATABASE CONNECTION
# WHY CONNECTION STRINGS:
# The connection string tells SQLAlchemy WHERE the database is.
# SQLite: sqlite:///./data/chatbot.db (local file)
# PostgreSQL: postgresql://user:pass@localhost/dbname (network server)
# You can switch databases just by changing this one line!
# ============================================================
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/chatbot.db")

# Create the database engine (the actual connection)
engine = create_engine(
    DATABASE_URL,
    # SQLite-specific setting: allows multiple threads to use the same connection
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

# SessionLocal is a "factory" that creates database sessions
# WHY SESSIONS: A session is like a shopping cart - you make changes,
# then "commit" them all at once, or "rollback" if something goes wrong
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for all our database models
Base = declarative_base()


# ============================================================
# DATABASE MODELS (Tables)
# Each class = one table in the database
# Each class attribute = one column in that table
# ============================================================

class User(Base):
    """
    Users table - stores who can use the app.
    
    WHY AUTH IN REAL APPS:
    Without auth, anyone could read anyone else's chat history.
    In companies, every API call is tied to a specific user.
    """
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)  # NEVER store plain passwords!
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships: one user has many sessions
    sessions = relationship("ChatSession", back_populates="user", cascade="all, delete-orphan")


class ChatSession(Base):
    """
    Sessions table - each row is one conversation thread.
    
    WHY SESSION IDs:
    Think of sessions like browser tabs.
    You might have 5 different conversations open at once.
    Session IDs let us keep them separate and find them later.
    
    Real companies use UUIDs (like: "550e8400-e29b-41d4-a716-446655440000")
    because they're unique globally and don't expose the count of records.
    """
    __tablename__ = "chat_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), unique=True, index=True, nullable=False)  # UUID
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), default="New Conversation")  # Auto-generated from first message
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="sessions")
    messages = relationship("Message", back_populates="session", cascade="all, delete-orphan")


class Message(Base):
    """
    Messages table - stores every single chat message.
    
    WHY STORE MESSAGES:
    1. Users expect to see their conversation history
    2. You need context to have coherent conversations
    3. Analytics: what are users asking about?
    4. Debugging: what happened in a specific conversation?
    
    ROLE FIELD:
    "user" = message from the human
    "assistant" = message from the AI
    This mirrors the OpenAI/Anthropic message format used everywhere.
    """
    __tablename__ = "messages"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String(20), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)
    
    # RAG metadata: which document chunks were used to generate this response?
    # WHY STORE THIS: For debugging ("why did the AI say that?") and analytics
    sources = Column(Text, nullable=True)  # JSON string of source chunks
    
    # Token count for monitoring costs (important in production!)
    token_count = Column(Integer, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    session = relationship("ChatSession", back_populates="messages")


class Document(Base):
    """
    Documents table - tracks uploaded PDFs.
    
    WHY TRACK DOCUMENTS:
    1. Show users what documents they've uploaded
    2. Know which document is in ChromaDB
    3. Allow re-processing if needed
    4. Storage management (delete old docs)
    """
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=True)  # In bytes
    chunk_count = Column(Integer, nullable=True)  # How many chunks were created
    collection_name = Column(String(100), nullable=True)  # ChromaDB collection name
    processed = Column(Boolean, default=False)  # Has it been embedded yet?
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsEvent(Base):
    """
    Analytics table - tracks what users do.
    
    WHY ANALYTICS:
    In companies, product teams need to know:
    - How many users are active?
    - Which features are used most?
    - Where are users dropping off?
    - How fast is the system responding?
    
    This is simple logging. Real companies use tools like 
    Mixpanel, Amplitude, or custom dashboards.
    """
    __tablename__ = "analytics_events"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    event_type = Column(String(50), nullable=False)  # "message_sent", "document_uploaded", etc.
    event_data = Column(Text, nullable=True)  # JSON with extra details
    response_time_ms = Column(Float, nullable=True)  # How long did it take?
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """
    Create all tables in the database.
    
    WHY: When the app starts for the first time, the tables don't exist yet.
    This function creates them. If they already exist, it does nothing.
    In production, companies use "migrations" (Alembic) to manage 
    database schema changes over time without losing data.
    """
    # Create the data directory if it doesn't exist
    os.makedirs("./data", exist_ok=True)
    
    # Create all tables defined above
    Base.metadata.create_all(bind=engine)


def get_db():
    """
    Dependency injection for database sessions.
    
    WHY DEPENDENCY INJECTION:
    Instead of creating a new DB connection in every function,
    FastAPI can automatically provide one using this pattern.
    
    The try/finally ensures the connection is ALWAYS closed,
    even if an error occurs. This prevents connection leaks.
    
    Usage in a router:
        @router.get("/something")
        def get_something(db: Session = Depends(get_db)):
            # db is automatically provided!
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
