
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile
)
from azure.core.credentials import AzureKeyCredential
from typing import List, Dict
import uuid
import warnings
import urllib3
import asyncio
from config import config

# Disable SSL warnings
warnings.filterwarnings('ignore')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class VectorStore:
    """Manages Azure AI Search vector store"""
    
    def __init__(self):
        self.endpoint = config.azure_search.endpoint
        self.key = config.azure_search.key
        self.index_name = config.azure_search.index_name
        
        self.credential = AzureKeyCredential(self.key)
        
        # Create clients with connection_verify=False and increased timeout
        self.index_client = SearchIndexClient(
            endpoint=self.endpoint,
            credential=self.credential,
            connection_verify=False
        )
        self.search_client = SearchClient(
            endpoint=self.endpoint,
            index_name=self.index_name,
            credential=self.credential,
            connection_verify=False,
            timeout=600  # Increase timeout to 10 minutes for large PDFs
        )
        
        self._create_index_if_not_exists()
    
    def _create_index_if_not_exists(self):
        """Create search index with vector configuration"""
        try:
            # Check if index exists
            try:
                self.index_client.get_index(self.index_name)
                print(f"✓ Index '{self.index_name}' already exists")
                return  # Index already exists
            except Exception as check_error:
                print(f"Index doesn't exist, creating new one...")
            
            # Define index schema
            fields = [
                SimpleField(name="id", type=SearchFieldDataType.String, key=True),
                SearchableField(name="content", type=SearchFieldDataType.String),
                SearchField(
                    name="embedding",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                    searchable=True,
                    vector_search_dimensions=config.rag.embedding_dimensions,
                    vector_search_profile_name="my-vector-profile"
                ),
                SearchableField(name="company_name", type=SearchFieldDataType.String, filterable=True),
                SearchableField(name="filename", type=SearchFieldDataType.String),
                SearchableField(name="quarter", type=SearchFieldDataType.String, filterable=True),
                SearchableField(name="year", type=SearchFieldDataType.String, filterable=True),
                SimpleField(name="chunk_index", type=SearchFieldDataType.Int32),
                SimpleField(name="page_number", type=SearchFieldDataType.Int32),
            ]
            
            # Vector search configuration
            vector_search = VectorSearch(
                algorithms=[
                    HnswAlgorithmConfiguration(name="my-hnsw-config")
                ],
                profiles=[
                    VectorSearchProfile(
                        name="my-vector-profile",
                        algorithm_configuration_name="my-hnsw-config"
                    )
                ]
            )
            
            # Create index
            index = SearchIndex(
                name=self.index_name,
                fields=fields,
                vector_search=vector_search
            )
            
            self.index_client.create_index(index)
            print(f"✓ Index '{self.index_name}' created successfully")
        
        except Exception as e:
            error_msg = str(e)
            print(f"⚠ Warning creating index: {error_msg}")
            if "SSL" in error_msg or "CERTIFICATE" in error_msg:
                print("\n❌ SSL Certificate Error Detected!")
                print("=" * 60)
                print("Please create the index MANUALLY in Azure Portal:")
                print(f"1. Go to: {self.endpoint}")
                print(f"2. Create index named: {self.index_name}")
                print("3. Or use the Azure Portal UI to create it")
                print("=" * 60)
                print("\nThe application will continue, but uploads will fail")
                print("until the index is created.\n")
    
    def add_document(
        self,
        text: str,
        embedding: List[float],
        metadata: Dict
    ) -> str:
        """Add document to vector store"""
        try:
            doc_id = str(uuid.uuid4())
            document = {
                "id": doc_id,
                "content": text,
                "embedding": embedding,
                "company_name": metadata.get("company_name", "Unknown"),
                "filename": metadata.get("filename", ""),
                "quarter": metadata.get("quarter", ""),
                "year": metadata.get("year", ""),
                "chunk_index": metadata.get("chunk_index", 0),
                "page_number": metadata.get("page_number", 1)
            }
            
            self.search_client.upload_documents(documents=[document])
            return doc_id
        
        except Exception as e:
            raise Exception(f"Error adding document: {str(e)}")
    
    def batch_add_documents(
        self,
        documents_data: List[Dict]
    ) -> List[str]:
        """
        Add multiple documents in batch (faster for large PDFs).
        
        Args:
            documents_data: List of dicts with 'text', 'embedding', 'metadata'
            
        Returns:
            List of document IDs
        """
        try:
            documents = []
            doc_ids = []
            
            # Prepare all documents
            for doc_data in documents_data:
                doc_id = str(uuid.uuid4())
                metadata = doc_data.get("metadata", {})
                
                document = {
                    "id": doc_id,
                    "content": doc_data["text"],
                    "embedding": doc_data["embedding"],
                    "company_name": metadata.get("company_name", "Unknown"),
                    "filename": metadata.get("filename", ""),
                    "quarter": metadata.get("quarter", ""),
                    "year": metadata.get("year", ""),
                    "chunk_index": metadata.get("chunk_index", 0),
                    "page_number": metadata.get("page_number", 1)
                }
                
                documents.append(document)
                doc_ids.append(doc_id)
            
            # Upload all at once (50-100x faster than one-by-one)
            if documents:
                self.search_client.upload_documents(documents=documents)
            
            return doc_ids
        
        except Exception as e:
            raise Exception(f"Error adding documents in batch: {str(e)}")
    
    async def batch_add_documents_async(
        self,
        documents_data: List[Dict],
        batch_size: int = 50,
        delay_between_batches: float = 1.0
    ) -> Dict:
       
        import time
        start_time = time.time()
        
        try:
            total_docs = len(documents_data)
            num_batches = (total_docs + batch_size - 1) // batch_size
            successful_count = 0
            failed_count = 0
            batch_info = []
            
            print(f"\n📦 Starting async chunked upload: {total_docs} documents in {num_batches} batches of {batch_size}")
            
            for batch_num in range(num_batches):
                # Extract batch
                start_idx = batch_num * batch_size
                end_idx = min(start_idx + batch_size, total_docs)
                batch_docs = documents_data[start_idx:end_idx]
                
                # Prepare documents
                documents = []
                doc_ids = []
                
                for doc_data in batch_docs:
                    doc_id = str(uuid.uuid4())
                    metadata = doc_data.get("metadata", {})
                    
                    document = {
                        "id": doc_id,
                        "content": doc_data["text"],
                        "embedding": doc_data["embedding"],
                        "company_name": metadata.get("company_name", "Unknown"),
                        "filename": metadata.get("filename", ""),
                        "quarter": metadata.get("quarter", ""),
                        "year": metadata.get("year", ""),
                        "chunk_index": metadata.get("chunk_index", 0),
                        "page_number": metadata.get("page_number", 1)
                    }
                    
                    documents.append(document)
                    doc_ids.append(doc_id)
                
                # Upload batch asynchronously
                try:
                    # Run in thread pool to prevent blocking
                    loop = asyncio.get_event_loop()
                    await loop.run_in_executor(
                        None,
                        lambda: self.search_client.upload_documents(documents=documents)
                    )
                    
                    successful_count += len(documents)
                    batch_status = "✅ SUCCESS"
                    
                except Exception as batch_error:
                    failed_count += len(documents)
                    batch_status = f"❌ FAILED: {str(batch_error)[:50]}"
                
                elapsed = time.time() - start_time
                print(f"  Batch {batch_num + 1}/{num_batches}: {batch_status} ({len(documents)} docs, {elapsed:.1f}s)")
                
                batch_info.append({
                    "batch_num": batch_num + 1,
                    "docs_count": len(documents),
                    "status": batch_status,
                    "elapsed_seconds": elapsed
                })
                
                # Add delay between batches (prevents Azure Search throttling)
                if batch_num < num_batches - 1:
                    await asyncio.sleep(delay_between_batches)
            
            total_time = time.time() - start_time
            
            result = {
                "total_documents": total_docs,
                "batches_processed": num_batches,
                "successful_documents": successful_count,
                "failed_documents": failed_count,
                "batch_info": batch_info,
                "processing_time_seconds": total_time,
                "status": "completed" if failed_count == 0 else "partially_failed"
            }
            
            print(f"\n✅ Async upload complete!")
            print(f"   Total: {total_docs} docs | Success: {successful_count} | Failed: {failed_count}")
            print(f"   Time: {total_time:.1f}s | Batches: {num_batches}\n")
            
            return result
            
        except Exception as e:
            raise Exception(f"Error in async batch upload: {str(e)}")
    
    def search(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filter_query: str = None
    ) -> List[Dict]:
        """Search for similar documents"""
        try:
            # Build `select` dynamically from the index schema so we don't request
            # fields that may not exist (which causes the Azure $select error).
            try:
                index = self.index_client.get_index(self.index_name)
                available_fields = [f.name for f in index.fields]
            except Exception:
                # If we cannot fetch the index schema, fall back to a conservative list
                available_fields = []

            desired_select = [
                "id",
                "content",
                "company_name",
                "filename",
                "quarter",
                "year",
                "chunk_index",
                "page_number"
            ]

            select_fields = [f for f in desired_select if f in available_fields] if available_fields else desired_select

            results = self.search_client.search(
                search_text=None,
                vector_queries=[{
                    "kind": "vector",
                    "vector": query_embedding,
                    "fields": "embedding",
                    "k": top_k
                }],
                filter=filter_query,
                select=select_fields
            )
            
            return [
                {
                    "id": result["id"],
                    "content": result["content"],
                    "company_name": result.get("company_name"),
                    "filename": result.get("filename"),
                    "quarter": result.get("quarter"),
                    "year": result.get("year"),
                    "page_number": result.get("page_number", 1),
                    "score": result.get("@search.score", 0)
                }
                for result in results
            ]
        
        except Exception as e:
            raise Exception(f"Error searching documents: {str(e)}")
    

    


    def clear_index(self):
        """Delete all documents from index"""
        try:
            # Get all document IDs
            results = self.search_client.search(search_text="*", select=["id"])
            doc_ids = [{"id": result["id"]} for result in results]
            
            if doc_ids:
                self.search_client.delete_documents(documents=doc_ids)
        
        except Exception as e:
            raise Exception(f"Error clearing index: {str(e)}")
    
    def count_documents(self) -> int:
        """
        Get total count of documents in the index.
        
        Returns:
            Number of documents in the vector store
        """
        try:
            results = self.search_client.search(search_text="*", select=["id"])
            return len(list(results))
        except Exception as e:
            print(f"Warning: Could not count documents: {str(e)}")
            return 0
    
    def is_initialized(self) -> bool:
        """Check if vector store is properly initialized"""
        return bool(self.endpoint and self.key and self.index_name)


## **Best Solution: Create Index in Azure Portal (Recommended)**

# Since SSL is causing issues, **manually create the index**:

### **Step 1: Go to Azure Portal**
# 1. Visit https://portal.azure.com
# 2. Navigate to your **Azure AI Search** service
# 3. Click **"Indexes"** in the left menu
# 4. Click **"+ Add index"**

# ### **Step 2: Create Index with this configuration:**

# **Index Name:** `financial-docs`

# **Fields:**
# ```
# - id (Edm.String, Key: Yes, Retrievable: Yes)
# - content (Edm.String, Searchable: Yes, Retrievable: Yes)
# - embedding (Collection(Edm.Single), Searchable: Yes, Dimensions: 1536, Profile: my-vector-profile)
# - company_name (Edm.String, Searchable: Yes, Filterable: Yes, Retrievable: Yes)
# - filename (Edm.String, Searchable: Yes, Retrievable: Yes)
# - quarter (Edm.String, Searchable: Yes, Filterable: Yes, Retrievable: Yes)
# - year (Edm.String, Searchable: Yes, Filterable: Yes, Retrievable: Yes)
# - chunk_index (Edm.Int32, Retrievable: Yes)
