"""
views.py - Business Logic Layer
Contains all RAG pipeline operations and data processing logic
"""
from typing import List, Dict, Optional
from fastapi import HTTPException
from services.pdf_processor import PDFProcessor
from services.embeddings import EmbeddingService
from services.vector_stores import VectorStore
from services.query_engine import QueryEngine


class RAGService:
    """
    Business logic service for RAG pipeline operations.
    Handles PDF processing, document management, and query processing.
    """
    
    def __init__(self, pdf_processor: PDFProcessor, embedding_service: EmbeddingService, 
                 vector_store: VectorStore, query_engine: QueryEngine):
        """
        Initialize RAG service with required dependencies.
        
        Args:
            pdf_processor: Service for PDF text extraction and chunking
            embedding_service: Service for generating embeddings
            vector_store: Service for vector similarity search
            query_engine: Service for RAG query processing
        """
        self.pdf_processor = pdf_processor
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.query_engine = query_engine
    
    async def process_pdf_upload(
        self,
        file_content: bytes,
        filename: str,
        company_name: Optional[str] = None,
        quarter: Optional[str] = None,
        year: Optional[str] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> Dict:
        """
        Process uploaded PDF file through the RAG pipeline.
        
        Steps:
        0. Delete existing documents (if any) - for clean analysis
        1. Extract text from PDF
        2. Split into chunks
        3. Generate embeddings
        4. Store in vector database
        """

        try:
            # Step 0: Check if documents exist and delete them (for clean analysis)
            document_count = self.vector_store.count_documents()
            if document_count > 0:
                print(f"ℹ Found {document_count} existing document(s). Deleting before upload...")
                self.vector_store.clear_index()
                print("✓ Previous document(s) deleted successfully")
            
            # Step 1: Extract text from PDF with page tracking
            extraction_result = self.pdf_processor.extract_text(file_content)
            text = extraction_result["text"]
            page_mapping = extraction_result["page_mapping"]
            
            if not text or text.strip() == "":
                raise ValueError("No text extracted from PDF")
            
            # Step 2: Split into chunks with page information
            chunks = self.pdf_processor.chunk_text(
                text=text,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                page_mapping=page_mapping
            )
            
            if not chunks:
                raise ValueError("No chunks created from PDF text")
            
            # Prepare metadata
            metadata = {
                "filename": filename,
                "company_name": company_name or "Unknown",
                "quarter": quarter,
                "year": year
            }
            
            # Step 3 & 4: Generate embeddings and prepare for batch upload
            # Batch upload is 50-100x faster than one-by-one uploads
            documents_to_upload = []
            
            print(f"📊 Generating embeddings for {len(chunks)} chunks...")
            for i, chunk_data in enumerate(chunks):
                # Extract chunk text and page number
                chunk_text = chunk_data["text"]
                page_num = chunk_data["page_number"]
                
                # Generate embedding
                embedding = self.embedding_service.generate_embedding(chunk_text)
                
                # Prepare document for batch upload
                documents_to_upload.append({
                    "text": chunk_text,
                    "embedding": embedding,
                    "metadata": {
                        **metadata,
                        "chunk_index": i,
                        "page_number": page_num,
                        "total_chunks": len(chunks)
                    }
                })
                
                # Show progress every 10 chunks
                if (i + 1) % 10 == 0:
                    print(f"  ✓ Generated {i + 1}/{len(chunks)} embeddings...")
            
            # Upload all documents using ASYNC CHUNKED UPLOAD (OPTION 3)
            # - Splits into batches of 50 documents
            # - Uploads each batch with delay between them
            # - Prevents timeout errors for large PDFs
            # - Non-blocking asynchronous processing
            print(f"📤 Uploading {len(documents_to_upload)} chunks using async chunked upload...")
            print(f"   Batch size: 50 documents | Delay: 1.0s between batches")
            
            upload_result = await self.vector_store.batch_add_documents_async(
                documents_data=documents_to_upload,
                batch_size=50,  # Upload 50 documents per batch
                delay_between_batches=1.0  # 1 second delay between batches
            )
            
            print(f"✅ Async upload completed!")
            print(f"   Total: {upload_result['total_documents']} | Success: {upload_result['successful_documents']} | Failed: {upload_result['failed_documents']}")
            print(f"   Time: {upload_result['processing_time_seconds']:.1f}s | Batches: {upload_result['batches_processed']}")
            
            return {
                "message": "PDF processed successfully (previous documents deleted automatically)",
                "filename": filename,
                "chunks_created": len(chunks),
                "upload_stats": {
                    "total_documents": upload_result['total_documents'],
                    "successful_documents": upload_result['successful_documents'],
                    "failed_documents": upload_result['failed_documents'],
                    "batches_processed": upload_result['batches_processed'],
                    "processing_time_seconds": upload_result['processing_time_seconds']
                },
                "metadata": metadata
            }
        
        except ValueError as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid PDF content: {str(e)}"
            )
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error processing PDF: {str(e)}"
            )
    
    async def process_query(
        self,
        query: str,
        company_filter: Optional[str] = None,
        top_k: int = 5
    ) -> Dict:
        """
        Process user query through RAG pipeline.
        
        Steps:
        1. Embed the query
        2. Retrieve relevant documents
        3. Generate answer using LLM with context
        """
        try:
            # Generate answer using RAG pipeline
            result = self.query_engine.query(
                query=query,
                company_filter=company_filter,
                top_k=top_k
            )
            
            return {
                "answer": result.get("answer"),
                "sources": result.get("sources", []),
                "confidence": result.get("confidence")
            }
        
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error processing query: {str(e)}"
            )
    
    async def get_document_count(self) -> Dict:
        """
        Get the count of documents in vector store.
        
        Returns:
            Dict with document count and status
        """
        try:
            count = self.vector_store.count_documents()
            return {
                "total_documents": count,
                "status": "healthy" if count >= 0 else "error"
            }
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error retrieving document count: {str(e)}"
            )
    
    async def delete_all_documents(self) -> Dict:
        """
        Delete all documents from vector store.
        """
        try:
            self.vector_store.clear_index()
            return {
                "message": "All documents deleted successfully",
                "timestamp": "now"
            }
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error deleting documents: {str(e)}"
            )
    
    def get_service_health(self) -> Dict:
        """
        Get health status of all services.
        """
        return {
            "embedding_service": self.embedding_service.is_initialized(),
            "vector_store": self.vector_store.is_initialized()
        }
