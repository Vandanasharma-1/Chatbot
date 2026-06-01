"""
routers/documents.py - PDF Upload and Management Endpoints

WHY THIS ROUTER EXISTS:
Users need to upload their medical PDFs.
This router handles the entire document lifecycle:
1. Upload → Save file to disk
2. Process → Extract text, create chunks, embed, store in ChromaDB
3. List → Show user their uploaded documents

FILE UPLOAD IN FASTAPI:
FastAPI handles file uploads via multipart form data.
The frontend sends the file as FormData, not JSON.

WHY BACKGROUND PROCESSING:
Embedding a 500-page PDF takes 2-5 minutes.
If we do it during the HTTP request, the user gets a timeout.
Instead, we start processing and immediately respond "processing started".
The user can check progress via another endpoint.

For simplicity, we do it synchronously here.
Production apps use background task queues (Celery, Redis Queue, etc.)
"""

import os
import shutil
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.database.db import Document, get_db
from backend.models.schemas import DocumentResponse
from backend.routers.auth import get_current_user
from backend.services.rag_service import rag_service
from backend.utils.logger import setup_logger

logger = setup_logger("documents_router")
router = APIRouter()

# Where uploaded files are stored
UPLOAD_DIR = "./data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Max file size: 50MB
MAX_FILE_SIZE = 50 * 1024 * 1024


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),  # File(...) means required
    background_tasks: BackgroundTasks = None,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload a PDF and process it for RAG.
    
    MULTIPART FORM DATA:
    This endpoint accepts file uploads, not JSON.
    Frontend sends: FormData with a "file" field.
    
    PROCESSING STEPS:
    1. Validate: Is it a PDF? Is it too large?
    2. Save: Store the file on disk
    3. Database: Record the upload
    4. Process: Extract text, chunk, embed, store in ChromaDB
    
    For production: move step 4 to a background job queue.
    """
    # Validate file type
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported"
        )
    
    # Read file content to check size
    content = await file.read()
    file_size = len(content)
    
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)}MB"
        )
    
    # Generate unique filename to avoid conflicts
    # WHY UNIQUE NAMES: Two users might upload "medical_book.pdf"
    # Without unique names, one would overwrite the other!
    import uuid
    unique_filename = f"{current_user.id}_{uuid.uuid4().hex}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    # Save file to disk
    with open(file_path, "wb") as f:
        f.write(content)
    
    logger.info(f"File saved: {file_path} ({file_size} bytes)")
    
    # Collection name for ChromaDB
    # Each document gets its own collection
    collection_name = f"user_{current_user.id}_{uuid.uuid4().hex[:8]}"
    
    # Create database record
    doc = Document(
        user_id=current_user.id,
        filename=file.filename,
        file_path=file_path,
        file_size=file_size,
        collection_name=collection_name,
        processed=False
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    
    # Process the document (embed and store in ChromaDB)
    # In production, this would be a background task
    try:
        logger.info(f"Starting PDF processing: {file.filename}")
        chunk_count = rag_service.process_pdf(file_path, collection_name)
        
        # Update the document record
        doc.chunk_count = chunk_count
        doc.processed = True
        db.commit()
        db.refresh(doc)
        
        logger.info(f"✅ Document processed: {chunk_count} chunks created")
        
    except Exception as e:
        logger.error(f"Document processing error: {e}")
        # Don't fail the request - document is uploaded but not processed
        # User can retry processing or see the error
    
    return doc


@router.get("/", response_model=List[DocumentResponse])
def list_documents(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all documents uploaded by the current user."""
    docs = (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .all()
    )
    return docs


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a document and its ChromaDB collection."""
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Delete from ChromaDB
    if doc.collection_name:
        try:
            rag_service.chroma_client.delete_collection(doc.collection_name)
        except Exception as e:
            logger.warning(f"Could not delete ChromaDB collection: {e}")
    
    # Delete file from disk
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)
    
    # Delete from database
    db.delete(doc)
    db.commit()
    
    logger.info(f"Deleted document {document_id} for user {current_user.id}")
