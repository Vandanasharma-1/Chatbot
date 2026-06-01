"""
utils/logger.py - Centralized Logging System

WHY LOGGING EXISTS IN COMPANIES:
When your app breaks at 3am, you can't be there to debug it live.
Logs are your "black box recorder" - they tell you what happened.

Without logs, debugging is: "Something broke... I have no idea why."
With logs, debugging is: "Error at 3:47am in chat.py line 89: ChromaDB connection timeout"

WHAT COMPANIES LOG:
- INFO: Normal operations ("User logged in", "Message sent")
- WARNING: Something unexpected but not breaking ("Slow query took 2 seconds")  
- ERROR: Something broke ("Database connection failed")
- DEBUG: Detailed info for development (too noisy for production)

WHERE LOGS GO:
1. Console (terminal) - for development
2. Files - for persistence and later analysis
3. External services (Datadog, Sentry, CloudWatch) - for production

We use Python's built-in logging module - no extra dependencies needed!
"""

import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler


def setup_logger(name: str, level: str = None) -> logging.Logger:
    """
    Create a logger with both file and console output.
    
    WHY SEPARATE LOGGERS PER MODULE:
    When you see "[chat_service] Processing query..." in logs,
    you immediately know which part of the app generated it.
    This makes debugging MUCH faster.
    
    Args:
        name: Logger name (usually the module name, like "chat_service")
        level: Log level override (defaults to LOG_LEVEL env var or INFO)
    
    Returns:
        Configured logger instance
    """
    # Create logs directory if it doesn't exist
    os.makedirs("./logs", exist_ok=True)
    
    # Get log level from environment variable (easy to change without code changes)
    # WHY ENV VARS: In production, you want DEBUG logs. In production, INFO only.
    log_level_str = level or os.getenv("LOG_LEVEL", "INFO")
    log_level = getattr(logging, log_level_str.upper(), logging.INFO)
    
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(log_level)
    
    # Prevent duplicate handlers if logger already exists
    if logger.handlers:
        return logger
    
    
    # LOG FORMAT
    # WHY THIS FORMAT:
    # 2024-01-15 14:23:01 | INFO     | chat_service | User asked about diabetes
    # Timestamp = when it happened
    # Level = how serious
    # Name = where it happened
    # Message = what happened
    
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    
    # CONSOLE HANDLER - Shows logs in terminal during development
    
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(log_level)
    logger.addHandler(console_handler)
    
    
    # FILE HANDLER - Saves logs to disk for later analysis
    # 
    # WHY ROTATING FILES:
    # If you log to one file forever, it becomes HUGE (gigabytes).
    # RotatingFileHandler automatically:
    # - Creates a new file when current file reaches maxBytes
    # - Keeps only the last backupCount files
    # This keeps disk usage under control.
    
    file_handler = RotatingFileHandler(
        filename=f"./logs/app.log",
        maxBytes=10 * 1024 * 1024,  # 10MB max per file
        backupCount=5,              # Keep 5 old files = max 50MB total
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(log_level)
    logger.addHandler(file_handler)
    
    # Error-specific log file for easy error monitoring
    # WHY SEPARATE ERROR FILE: Easier to check "did anything break today?"
    error_handler = RotatingFileHandler(
        filename=f"./logs/errors.log",
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=3,
        encoding="utf-8"
    )
    error_handler.setFormatter(formatter)
    error_handler.setLevel(logging.ERROR)  # Only errors go here
    logger.addHandler(error_handler)
    
    return logger


def log_rag_query(logger: logging.Logger, query: str, num_results: int, response_time: float):
    """
    Structured logging for RAG queries.
    
    WHY STRUCTURED LOGGING:
    Instead of: "Got 3 results in 1.2 seconds"
    You log: "event=rag_query query_length=45 results=3 time_ms=1200"
    
    Structured logs can be parsed by monitoring tools to create graphs,
    alerts, and dashboards. This is how companies catch performance issues.
    """
    logger.info(
        f"event=rag_query | "
        f"query_length={len(query)} | "
        f"results={num_results} | "
        f"time_ms={response_time:.0f}"
    )


def log_llm_call(logger: logging.Logger, model: str, prompt_tokens: int, response_time: float):
    """Log LLM API calls for cost and performance monitoring."""
    logger.info(
        f"event=llm_call | "
        f"model={model} | "
        f"prompt_tokens={prompt_tokens} | "
        f"time_ms={response_time:.0f}"
    )
