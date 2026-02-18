


import os
from pathlib import Path
from typing import List, Dict, Optional
from openai import AzureOpenAI

from services import vector_stores
from config import config


class QueryEngine:
    """Handles RAG query processing with Azure OpenAI"""
    
    # Configuration loaded from config.py
    DEFAULT_TEMPERATURE = config.rag.temperature
    DEFAULT_MAX_TOKENS = config.rag.max_tokens
    DEFAULT_TOP_K = config.rag.default_top_k
    
    # Class-level attributes (loaded from prompts.txt)
    SYSTEM_PROMPT = None
    USER_PROMPT_TEMPLATE = None
    
    @classmethod
    def _load_prompts(cls):
        """Load prompts from prompts.txt file"""
        if cls.SYSTEM_PROMPT is not None:
            return  # Already loaded
        
        # Find prompts.txt in the parent directory
        prompts_file = Path(__file__).parent.parent / "prompts.txt"
        
        if not prompts_file.exists():
            raise FileNotFoundError(f"Prompts file not found: {prompts_file}")
        
        with open(prompts_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Parse SYSTEM_PROMPT
        start = content.find('[SYSTEM_PROMPT]') + len('[SYSTEM_PROMPT]')
        end = content.find('[END_SYSTEM_PROMPT]')
        cls.SYSTEM_PROMPT = content[start:end].strip()
        
        # Parse USER_PROMPT_TEMPLATE
        start = content.find('[USER_PROMPT_TEMPLATE]') + len('[USER_PROMPT_TEMPLATE]')
        end = content.find('[END_USER_PROMPT_TEMPLATE]')
        cls.USER_PROMPT_TEMPLATE = content[start:end].strip()
    
    def __init__(self, embedding_service, vector_store: vector_stores.VectorStore):
        """
        Initialize the query engine with required services.
        
        Args:
            embedding_service: Service for generating embeddings
            vector_store: Vector store for document retrieval
        """
        # Load prompts from file on first initialization
        QueryEngine._load_prompts()
        
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self._initialize_azure_client()
    
    def _initialize_azure_client(self) -> None:
        """Initialize Azure OpenAI client with environment variables"""
        self.client = AzureOpenAI(
            # api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_key=config.azure_openai.api_key,
            # api_version="2025-01-01-preview",
            api_version=config.azure_openai.api_version,
            # azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
            azure_endpoint=config.azure_openai.endpoint
        )
        # self.chat_deployment = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
        self.chat_deployment = config.azure_openai.chat_deployment  
    
    def query(
        self,
        query: str,
        company_filter: Optional[str] = None,
        top_k: int = DEFAULT_TOP_K
    ) -> Dict:
        """
        Complete RAG query pipeline:
        1. Embed the query
        2. Retrieve relevant documents
        3. Generate answer using LLM with context
        4. Parse classification tag from LLM response
        5. Only include sources for ANSWER type responses
        
        Args:
            query: User's question
            company_filter: Optional company name to filter results
            top_k: Number of documents to retrieve

        """
        try:
            # Step 1: Generate query embedding
            query_embedding = self._embed_query(query)
            
            # Step 2: Retrieve relevant documents
            retrieved_docs = self._retrieve_documents(
                query_embedding, 
                company_filter, 
                top_k
            )
            
            # Step 3: Build context from retrieved documents
            context = self._build_context(retrieved_docs)
            
            # Step 4: Generate answer using LLM
            full_response = self._generate_answer(query, context)
            
            # Step 5: Parse classification tag and extract answer
            classification, answer = self._parse_classification_and_answer(full_response)
            
            # Step 6: Format response (exclude sources for GREETING and IRRELEVANT)
            if classification in ["GREETING", "IRRELEVANT"]:
                return self._format_response(answer, [])  # Empty sources list
            else:  # ANSWER type
                return self._format_response(answer, retrieved_docs)  # Include sources
        
        except Exception as e:
            raise Exception(f"Error processing query: {str(e)}")
    
    def _embed_query(self, query: str) -> List[float]:
        """
        Generate embedding for the query.
        """
        # print(self.embedding_service.generate_embedding(query))
        return self.embedding_service.generate_embedding(query)
    
    def _retrieve_documents(
        self,
        query_embedding: List[float],
        company_filter: Optional[str],
        top_k: int
    ) -> List[Dict]:
        """
        Retrieve relevant documents from vector store.
        """
        filter_query = None
        if company_filter:
            filter_query = f"company_name eq '{company_filter}'"




        
        return self.vector_store.search(
            query_embedding=query_embedding,
            top_k=10,
           # filter_query=filter_query
        )
    
    def _build_context(self, documents: List[Dict]) -> str:
        """
        Build context string from retrieved documents.
        
        """
        if not documents:
            return "No relevant documents found."
        
        context_parts = []
        for i, doc in enumerate(documents, 1):
            quarter = doc.get('quarter', 'N/A')
            year = doc.get('year', 'N/A')
            context_parts.append(
                f"Document {i} (Company: {doc['company_name']}, "
                f"Q{quarter} {year}):\n"
                f"{doc['content']}\n"
            )
        return "\n".join(context_parts)
    
    def _generate_answer(self, query: str, context: str) -> str:
        """
        Generate answer using Azure OpenAI with retrieved context.        
        """
        try:
            user_prompt = self._create_user_prompt(query, context)
            
            response = self.client.chat.completions.create(
                model=self.chat_deployment,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.DEFAULT_TEMPERATURE,
                max_tokens=self.DEFAULT_MAX_TOKENS
            )

            return response.choices[0].message.content
        
        except Exception as e:
            raise Exception(f"Error generating answer: {str(e)}")
    
    def _parse_classification_and_answer(self, full_response: str) -> tuple:
        """
        Parse the LLM response to extract classification tag and actual answer text.
        
        The LLM formats responses as:
        [CLASSIFICATION: TYPE]
        [RESPONSE]
        ...answer text...
        [END_RESPONSE]
        
        Args:
            full_response: The complete LLM response with classification tags
            
        Returns:
            Tuple of (classification_type, answer_text)
            classification_type: "GREETING", "IRRELEVANT", or "ANSWER"
            answer_text: The actual response text without tags
        """
        try:
            # Extract classification type
            classification = "ANSWER"  # Default to ANSWER
            
            if "[CLASSIFICATION:" in full_response:
                start = full_response.find("[CLASSIFICATION:") + len("[CLASSIFICATION:")
                end = full_response.find("]", start)
                if start > 0 and end > start:
                    classification = full_response[start:end].strip()
            
            # Extract response text between [RESPONSE] and [END_RESPONSE]
            answer = full_response
            if "[RESPONSE]" in full_response and "[END_RESPONSE]" in full_response:
                start = full_response.find("[RESPONSE]") + len("[RESPONSE]")
                end = full_response.find("[END_RESPONSE]")
                if start > 0 and end > start:
                    answer = full_response[start:end].strip()
            
            # Clean up the answer text
            answer = answer.replace('\\n', '\n').strip()
            
            return classification, answer
        
        except Exception as e:
            # If parsing fails, return default values
            return "ANSWER", full_response
    
    def _create_user_prompt(self, query: str, context: str) -> str:
        """
        Create user prompt with context and query using template from prompts.txt.
        
        Args:
            query: User's question
            context: Retrieved document context
            
        Returns:
            Formatted user prompt
        """
        return self.USER_PROMPT_TEMPLATE.format(query=query, context=context)
    
    def _format_response(self, answer: str, retrieved_docs: List[Dict]) -> Dict:
        """
        Format the final response with answer and sources.
        
        Args:
            answer: Generated answer
            retrieved_docs: Retrieved documents
            
        Returns:
            Formatted response dictionary
        """
        # Convert escape sequences to actual newlines for readability
        # This handles cases where LLM returns literal \n instead of actual line breaks
        formatted_answer = answer.replace('\\n', '\n').strip()
        
        sources = [
            {
                "company": doc["company_name"],
                "filename": doc["filename"],
                "page": doc.get("page_number", 1),
                "quarter": doc.get("quarter", "N/A"),
                "year": doc.get("year", "N/A"),
                "score": doc["score"]
            }
            for doc in retrieved_docs
        ]
        
        confidence = retrieved_docs[0]["score"] if retrieved_docs else 0.0
        
        return {
            "answer": formatted_answer,
            "sources": sources,
            "confidence": confidence
        }
    


























#     def _retrieve_documents(
#     self,
#     query_embedding: List[float],
#     company_filter: Optional[str],
#     top_k: int
# ) -> List[Dict]:
#     """Retrieve relevant documents from vector store"""
#     filter_query = None
#     if company_filter:
#         filter_query = f"company_name eq '{company_filter}'"
    
#     # Pass the original query text for hybrid search
#     return self.vector_store.search(
#         query_text=self.current_query,  # Store this in self during query()
#         query_embedding=query_embedding,
#         top_k=top_k * 2,  # Retrieve more, then filter
#         filter_query=filter_query,
#         use_hybrid=True
#     )[:top_k]  # Return top K after hybrid search

# def query(
#     self,
#     query: str,
#     company_filter: Optional[str] = None,
#     top_k: int = DEFAULT_TOP_K
# ) -> Dict:
#     """Complete RAG query pipeline"""
#     try:
#         # Store query for hybrid search
#         self.current_query = query
        
#         # Increase top_k for better coverage
#         top_k = max(top_k, 10)
        
#         # ... rest of your code