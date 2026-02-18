"""
main.py - Financial RAG System API Router
FastAPI application entry point with API route definitions
"""
import sys
from config import config

# Validate configuration on startup
print("\n" + "="*60)
print(f"Starting {config.api.title} v{config.api.version}")
print("="*60)

if not config.validate_all():
    print("\n❌ Configuration validation failed!")
    sys.exit(1)

# Show configuration summary
config.print_summary()

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import uvicorn

from services.pdf_processor import PDFProcessor
from services.embeddings import EmbeddingService
from services.vector_stores import VectorStore
from services.query_engine import QueryEngine
from views import RAGService

# ============================================================================
# Initialize FastAPI App
# ============================================================================

app = FastAPI(
    title=config.api.title,
    version=config.api.version,
    description="Financial RAG System API for document processing and query answering"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Initialize Services
# ============================================================================

pdf_processor = PDFProcessor()
embedding_service = EmbeddingService()
vector_store = VectorStore()
query_engine = QueryEngine(embedding_service, vector_store)

# Initialize RAG business logic service
rag_service = RAGService(
    pdf_processor=pdf_processor,
    embedding_service=embedding_service,
    vector_store=vector_store,
    query_engine=query_engine
)

# ============================================================================
# Request/Response Models
# ============================================================================

class QueryRequest(BaseModel):
    """Schema for query requests"""
    query: str
    company_filter: Optional[str] = None
    top_k: Optional[int] = config.rag.default_top_k


class QueryResponse(BaseModel):
    """Schema for query responses"""
    answer: str
    sources: List[dict]
    confidence: Optional[float] = None


# ============================================================================
# API Routes
# ============================================================================

@app.get("/")
async def root():
    """
    Root endpoint - API information
    """
    return {
        "message": f"{config.api.title} API",
        "version": config.api.version,
        "endpoints": {
            "upload": "POST /upload",
            "query": "POST /query",
            "health": "GET /health",
            "documents": "GET /documents",
            "documents_delete": "DELETE /documents"
        }
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint - validates service availability
    """
    services_health = rag_service.get_service_health()
    all_healthy = all(services_health.values())
    
    return {
        "status": "healthy" if all_healthy else "degraded",
        "services": services_health
    }


@app.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    company_name: str = None,
    quarter: str = None,
    year: str = None
):
    """
    Upload and process PDF document

    """
    # Validate file type
    if not file.filename.endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )
    
    # Read PDF content
    pdf_content = await file.read()
    
    # Process PDF through RAG pipeline
    result = await rag_service.process_pdf_upload(
        file_content=pdf_content,
        filename=file.filename,
        company_name=company_name,
        quarter=quarter,
        year=year
    )
    
    return result


@app.post("/query", response_model=QueryResponse)
async def query_documents(request: QueryRequest):
    """
    Query documents using RAG pipeline

    """
    result = await rag_service.process_query(
        query=request.query,
        company_filter=request.company_filter,
        top_k=request.top_k
    )
    
    return QueryResponse(
        answer=result["answer"],
        sources=result["sources"],
        confidence=result["confidence"]
    )


@app.get("/documents")
async def get_document_count():
    """
    Get total count of documents in vector store
    """
    return await rag_service.get_document_count()


@app.delete("/documents")
async def delete_all_documents():
    """
    Delete all documents from vector store
    """
    return await rag_service.delete_all_documents()


# ============================================================================
# Server Entry Point
# ============================================================================

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )

