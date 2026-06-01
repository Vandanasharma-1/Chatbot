# docker/backend.Dockerfile
#
# WHY DOCKERFILE:
# A Dockerfile is a recipe for building a container.
# It ensures your app runs the same way on every machine:
# - Developer's laptop
# - Staging server
# - Production server
#
# Without Docker: "It works on my machine" 🤷
# With Docker: Guaranteed same environment everywhere
#
# MULTI-STAGE BUILD EXPLANATION:
# Stage 1 (builder): Install dependencies (separate layer for caching)
# Stage 2 (final): Copy only what's needed (smaller final image)
# This is a common optimization in production Dockerfiles.

# Use official Python slim image (smaller than full Python image)
FROM python:3.11-slim

# Set working directory inside the container
WORKDIR /app

# WHY COPY REQUIREMENTS FIRST:
# Docker caches each layer. If requirements.txt doesn't change,
# Docker skips the pip install step (which is slow).
# This makes rebuilds much faster during development.
COPY requirements.txt .

# Install Python dependencies
# --no-cache-dir: Don't cache pip downloads (smaller image)
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Create directories needed by the app
RUN mkdir -p ./data/uploads ./logs

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Expose the port the app runs on
# (This is documentation - doesn't actually publish the port)
EXPOSE 8000

# Health check - Docker uses this to know if the container is healthy
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8000/health')" || exit 1

# Command to run the application
# --host 0.0.0.0: Accept connections from outside the container
# --reload: Auto-restart when code changes (development only, remove in production)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
