"""
services/rag_service.py - RAG (Retrieval Augmented Generation) Service

WHY RAG EXISTS:
LLMs like Llama3 are trained on general internet data up to a certain date.
They don't know about YOUR specific medical textbook.

RAG solves this by:
1. INDEXING: Pre-process your PDF into searchable "chunks"
2. RETRIEVAL: When user asks a question, find relevant chunks
3. AUGMENTATION: Add those chunks to the prompt as context
4. GENERATION: LLM answers using both its training + your documents

WITHOUT RAG: "What is the treatment for X?" → General knowledge, possibly outdated
WITH RAG: "What is the treatment for X?" → Specific info from your medical book

THE PIPELINE:
PDF → Text → Chunks → Embeddings → ChromaDB
                                        ↓
User Question → Embedding → [Search ChromaDB] → Top chunks
                                        ↓
[Chunks + Question] → Ollama LLM → Answer (streamed)

WHAT ARE EMBEDDINGS:
Text converted to numbers (vectors) that capture meaning.
"heart attack" and "myocardial infarction" have similar vectors.
This is why semantic search works - you don't need exact word matches.

WHAT IS CHROMADB:
A vector database. It stores embeddings and lets you search them by similarity.
"Find the 5 chunks most similar to this question" = one line of code.
"""

import json
import os
import time
from typing import AsyncGenerator, List, Optional, Tuple

import chromadb
import requests
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from sentence_transformers import SentenceTransformer

from backend.utils.logger import log_llm_call, log_rag_query, setup_logger

logger = setup_logger("rag_service")


# CONFIGURATION
# All from environment variables so they're easy to change

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8001"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# Chunk configuration
# WHY CHUNKS:
# You can't fit an entire medical book into one LLM prompt (token limits).
# So you split it into small overlapping pieces.
# Overlap ensures context isn't lost at chunk boundaries.
CHUNK_SIZE = 1000        # Characters per chunk
CHUNK_OVERLAP = 200      # Overlap between chunks to preserve context
TOP_K_RESULTS = 5        # How many relevant chunks to retrieve


class RAGService:
    """
    Main RAG service class.
    
    WHY A CLASS:
    Groups related functionality together.
    Can maintain state (like loaded models).
    Can be instantiated once and reused (singleton pattern).
    """
    
    def __init__(self):
        """Initialize models and connections."""
        logger.info("Initializing RAG Service...")
        
        # Load embedding model ONCE at startup
        # WHY ONCE: Loading takes 2-5 seconds. You don't want that per request.
        logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
        self.embedding_model = SentenceTransformer(EMBEDDING_MODEL)
        logger.info("✅ Embedding model loaded")
        
        # Connect to ChromaDB
        # WHY CHROMADB: Simple, local vector database. No cloud needed.
        # For production: consider Pinecone, Weaviate, or Qdrant
        try:
            self.chroma_client = chromadb.HttpClient(
                host=CHROMA_HOST, 
                port=CHROMA_PORT
            )
            logger.info("✅ Connected to ChromaDB")
        except Exception as e:
            logger.warning(f"ChromaDB HTTP client failed, using local: {e}")
            # Fallback to local ChromaDB for development
            self.chroma_client = chromadb.PersistentClient(path="./data/chroma_db")
            logger.info("✅ Using local ChromaDB")
    
    
    # DOCUMENT PROCESSING
    # This runs ONCE when a PDF is uploaded
    
    
    def process_pdf(self, file_path: str, collection_name: str) -> int:
        """
        Load a PDF, split into chunks, embed them, and store in ChromaDB.
        
        Args:
            file_path: Path to the PDF file
            collection_name: ChromaDB collection to store chunks in
            
        Returns:
            Number of chunks created
        """
        logger.info(f"Processing PDF: {file_path}")
        
        # STEP 1: Load the PDF
        # PyPDFLoader extracts text page by page
        loader = PyPDFLoader(file_path)
        pages = loader.load()
        logger.info(f"Loaded {len(pages)} pages from PDF")
        
        # STEP 2: Split into chunks
        # WHY NOT WHOLE PAGES:
        # Pages can be very long. Also, a question might be answered
        # in the middle of a page - we want precision, not whole pages.
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            # This splitter tries to split on paragraphs first, then sentences,
            # then words - preserving meaning as much as possible
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        chunks = text_splitter.split_documents(pages)
        logger.info(f"Created {len(chunks)} chunks")
        
        # STEP 3: Get or create ChromaDB collection
        # A "collection" is like a table - one per document or category
        collection = self.chroma_client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity for semantic search
        )
        
        # STEP 4: Embed and store chunks in batches
        # WHY BATCHES: Embedding 1000 chunks at once uses lots of memory
        batch_size = 50
        total_stored = 0
        
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            
            # Extract text from each chunk
            texts = [chunk.page_content for chunk in batch]
            
            # Create embeddings (convert text → vectors)
            # This is the "understanding" step - converting text to numbers
            embeddings = self.embedding_model.encode(texts).tolist()
            
            # Create unique IDs for each chunk
            ids = [f"chunk_{i + j}" for j in range(len(batch))]
            
            # Store metadata (useful for showing sources to users)
            metadatas = [
                {
                    "page": chunk.metadata.get("page", 0),
                    "source": chunk.metadata.get("source", file_path),
                    "chunk_index": i + j
                }
                for j, chunk in enumerate(batch)
            ]
            
            # Add to ChromaDB
            collection.add(
                documents=texts,
                embeddings=embeddings,
                ids=ids,
                metadatas=metadatas
            )
            
            total_stored += len(batch)
            logger.info(f"Stored {total_stored}/{len(chunks)} chunks")
        
        logger.info(f"✅ PDF processing complete: {total_stored} chunks stored")
        return total_stored
    
    
    # RETRIEVAL
    # This runs on every user question
    
    
    def retrieve_context(
        self, 
        query: str, 
        collection_name: str,
        n_results: int = TOP_K_RESULTS
    ) -> List[dict]:
        """
        Find the most relevant document chunks for a query.
        
        This is the "R" in RAG - Retrieval.
        
        HOW SEMANTIC SEARCH WORKS:
        1. Convert the query to a vector (embedding)
        2. ChromaDB finds vectors closest to the query vector
        3. Returns the text chunks those vectors represent
        
        It's like a "similarity search" - finds chunks that MEAN the same thing,
        not just chunks that contain the exact words.
        
        Args:
            query: User's question
            collection_name: Which ChromaDB collection to search
            n_results: How many chunks to return
            
        Returns:
            List of relevant chunks with metadata
        """
        start_time = time.time()
        
        try:
            # Get the collection
            collection = self.chroma_client.get_collection(collection_name)
            
            # Embed the query (same model as when we stored chunks!)
            query_embedding = self.embedding_model.encode([query]).tolist()
            
            # Search for similar chunks
            results = collection.query(
                query_embeddings=query_embedding,
                n_results=n_results,
                include=["documents", "metadatas", "distances"]
            )
            
            # Format results
            chunks = []
            for i in range(len(results["documents"][0])):
                # Distance is 0-1, lower = more similar
                # Convert to score where higher = more relevant
                similarity_score = 1 - results["distances"][0][i]
                
                # Only include chunks above a relevance threshold
                if similarity_score > 0.3:  # 30% similarity minimum
                    chunks.append({
                        "text": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i],
                        "score": round(similarity_score, 3)
                    })
            
            elapsed = (time.time() - start_time) * 1000
            log_rag_query(logger, query, len(chunks), elapsed)
            
            return chunks
            
        except Exception as e:
            logger.error(f"RAG retrieval error: {e}")
            return []
    
    
    # GENERATION (with streaming!)
    
    
    async def generate_response_stream(
        self,
        query: str,
        context_chunks: List[dict],
        chat_history: List[dict]
    ) -> AsyncGenerator[str, None]:
        """
        Generate a streaming response using Ollama.
        
        WHY STREAMING:
        A medical explanation might be 500 words.
        Without streaming: user waits 15 seconds, then sees everything at once.
        With streaming: user sees text appearing word by word, like typing.
        Much better user experience!
        
        HOW STREAMING WORKS:
        1. We make an HTTP request to Ollama with stream=True
        2. Ollama sends chunks of text as they're generated
        3. We forward each chunk to the frontend via SSE
        4. Frontend appends each chunk to the displayed message
        
        Args:
            query: User's question
            context_chunks: Retrieved relevant chunks from RAG
            chat_history: Previous messages for context
            
        Yields:
            JSON strings for each streaming token
        """
        start_time = time.time()
        
        
        # BUILD THE PROMPT
        # This is the "A" in RAG - Augmentation
        # We combine the retrieved context with the user's question
        
        
        # Format context chunks
        if context_chunks:
            context_text = "\n\n---\n\n".join([
                f"[Source: Page {chunk['metadata'].get('page', '?')}]\n{chunk['text']}"
                for chunk in context_chunks
            ])
        else:
            context_text = "No specific context found in the medical book."
        
        # System prompt - tells the LLM its role and how to behave
        # WHY A GOOD SYSTEM PROMPT: It shapes the entire personality and 
        # behavior of the AI. Companies spend significant time on this.
        system_prompt = """You are a knowledgeable medical assistant with access to a medical textbook. 
Your role is to provide accurate, helpful medical information based on the provided context.

IMPORTANT GUIDELINES:
- Answer based primarily on the provided medical textbook context
- If the context doesn't contain enough information, say so clearly
- Always recommend consulting a healthcare professional for personal medical advice
- Be accurate, clear, and compassionate
- Cite page numbers when referencing specific information"""
        
        # Format chat history for context
        # WHY HISTORY: Without it, every message is a fresh conversation.
        # The LLM needs context to understand follow-up questions.
        history_text = ""
        if chat_history:
            history_text = "\n".join([
                f"{msg['role'].upper()}: {msg['content']}"
                for msg in chat_history[-6:]  # Last 3 exchanges (6 messages)
            ])
        
        # Final prompt combining everything
        full_prompt = f"""CONTEXT FROM MEDICAL BOOK:
{context_text}

CONVERSATION HISTORY:
{history_text}

USER QUESTION: {query}

Please provide a helpful, accurate response based on the medical context above:"""
        
        
        # CALL OLLAMA WITH STREAMING
        
        try:
            response = requests.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": full_prompt,
                    "system": system_prompt,
                    "stream": True,  # Enable streaming!
                    "options": {
                        "temperature": 0.7,    # Creativity (0=deterministic, 1=creative)
                        "top_p": 0.9,          # Nucleus sampling
                        "num_predict": 1024,   # Max tokens to generate
                    }
                },
                stream=True,  # Tell requests to stream the HTTP response
                timeout=120   # 2 minute timeout
            )
            
            response.raise_for_status()
            
            full_response = ""
            
            # Read the stream line by line
            # Each line is a JSON object with one token
            for line in response.iter_lines():
                if line:
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("response", "")
                        done = chunk.get("done", False)
                        
                        full_response += token
                        
                        # Yield each token as JSON for SSE
                        # The frontend will receive these one by one
                        yield json.dumps({"token": token, "done": done})
                        
                        if done:
                            # Send final message with sources
                            elapsed = (time.time() - start_time) * 1000
                            log_llm_call(logger, OLLAMA_MODEL, len(full_prompt.split()), elapsed)
                            
                            # Send sources at the end
                            sources = [
                                {
                                    "page": c["metadata"].get("page", "?"),
                                    "score": c["score"],
                                    "preview": c["text"][:200] + "..."
                                }
                                for c in context_chunks[:3]  # Top 3 sources
                            ]
                            yield json.dumps({"token": "", "done": True, "sources": sources})
                            break
                            
                    except json.JSONDecodeError:
                        continue
                        
        except requests.exceptions.ConnectionError:
            error_msg = "Cannot connect to Ollama. Make sure Ollama is running with: ollama serve"
            logger.error(error_msg)
            yield json.dumps({"token": "", "done": True, "error": error_msg})
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            yield json.dumps({"token": "", "done": True, "error": str(e)})
    
    def list_collections(self) -> List[str]:
        """Get all available ChromaDB collections (processed documents)."""
        try:
            collections = self.chroma_client.list_collections()
            return [col.name for col in collections]
        except Exception as e:
            logger.error(f"Error listing collections: {e}")
            return []


# Singleton instance - created once, reused across all requests
# WHY SINGLETON: The embedding model takes time to load.
# You don't want to reload it for every request.
rag_service = RAGService()
