"""
main.py - The Entry Point of Our FastAPI Application

WHY THIS FILE EXISTS:
In real companies, main.py is the "front door" of your backend.
It's where you:
1. Create the FastAPI app instance
2. Register all your routes (API endpoints)
3. Set up CORS (so your frontend can talk to your backend)
4. Start any services needed at startup (like loading the AI model)

Think of it like opening a restaurant:
- Creating the app = getting the building
- Adding routers = setting up different sections (bar, dining room, kitchen)
- CORS = deciding which customers (origins/domains) can enter
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.database.db import init_db
from backend.routers import auth, chat, documents, analytics
from backend.utils.logger import setup_logger

# Set up our application logger
# WHY: Every production app logs what's happening so you can debug issues later
logger = setup_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    WHY LIFESPAN EXISTS: 
    When your server starts up, you often need to do setup work:
    - Connect to the database
    - Load ML models into memory
    - Initialize caches
    
    lifespan() handles startup AND shutdown cleanly.
    This is the modern FastAPI way (replaces old @app.on_event).
    """
    # STARTUP
    logger.info("Medical RAG Chatbot starting up...")
    
    # Initialize SQLite database (create tables if they don't exist)
    init_db()
    logger.info("Database initialized")
    
    logger.info("Server ready to accept requests")
    
    yield  # <-- App runs here (between startup and shutdown)
    
    # SHUTDOWN
    logger.info("Server shutting down...")


# Create the FastAPI application
# WHY FastAPI: It's fast, has automatic API docs, and handles async natively
app = FastAPI(
    title="Medical RAG Chatbot API",
    description="A medical knowledge chatbot powered by RAG (Retrieval Augmented Generation)",
    version="1.0.0",
    lifespan=lifespan
)



# CORS MIDDLEWARE
# WHY CORS EXISTS:
# Browsers have a security feature: they block websites from 
# making requests to different domains by default.
# Your frontend (localhost:3000) needs to talk to your backend (localhost:8000).
# CORS tells the browser "hey, it's okay for this frontend to talk to us."
# In production, you'd replace "*" with your actual frontend URL.

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://frontend:3000"],  # Frontend URLs
    allow_credentials=True,  # Allow cookies/auth headers
    allow_methods=["*"],     # Allow all HTTP methods (GET, POST, etc.)
    allow_headers=["*"],     # Allow all headers
)



# REQUEST LOGGING MIDDLEWARE
# WHY: In companies, you want to know:
# - Which endpoints are being hit
# - How long requests take
# - If something is slow (performance monitoring)
# This middleware runs on EVERY request automatically.

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every request with timing info."""
    start_time = time.time()
    
    # Process the request
    response = await call_next(request)
    
    # Calculate how long it took
    process_time = (time.time() - start_time) * 1000  # Convert to milliseconds
    
    logger.info(
        f"{request.method} {request.url.path} "
        f"- Status: {response.status_code} "
        f"- Time: {process_time:.2f}ms"
    )
    
    # Add timing to response headers (useful for debugging)
    response.headers["X-Process-Time"] = f"{process_time:.2f}ms"
    
    return response



# ROUTERS - ORGANIZING YOUR API
# WHY ROUTERS:
# Instead of putting ALL endpoints in main.py (messy!),
# companies split them into logical groups called routers.
# Think of it like organizing files in folders.
# 
# /api/auth/*     -> authentication (login, register, tokens)
# /api/chat/*     -> chat messages and sessions  
# /api/documents/*-> PDF upload and management
# /api/analytics/*-> usage statistics and monitoring

app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])



# HEALTH CHECK ENDPOINT
# WHY: Every production API has a /health endpoint.
# It's used by:
# - Docker to check if the container is running
# - Load balancers to route traffic
# - Monitoring systems to alert when the service is down

@app.get("/health", tags=["System"])
async def health_check():
    """Simple health check - if this returns 200, the server is alive."""
    return {
        "status": "healthy",
        "service": "Medical RAG Chatbot API",
        "version": "1.0.0"
    }


@app.get("/", tags=["System"])
async def root():
    """Root endpoint - shows API info."""
    return {
        "message": "Medical RAG Chatbot API",
        "docs": "/docs",        # FastAPI auto-generates docs here
        "health": "/health"
    }


