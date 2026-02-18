"""
config.py - Centralized configuration management for Financial RAG System
Loads all environment variables and provides configuration to all services
"""

import os
from typing import Optional
from dotenv import load_dotenv
from dataclasses import dataclass

# Load environment variables from .env file
load_dotenv()


@dataclass
class AzureOpenAIConfig:
    """Azure OpenAI configuration"""
    api_key: str
    endpoint: str
    api_version: str
    embedding_deployment: str
    chat_deployment: str
    
    @classmethod
    def from_env(cls) -> 'AzureOpenAIConfig':
        """Load configuration from environment variables"""
        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview")
        embedding_deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-ada-002")
        chat_deployment = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o-mini")
        
        if not all([api_key, endpoint]):
            raise ValueError("Missing required Azure OpenAI configuration: AZURE_OPENAI_API_KEY, AZURE_OPENAI_ENDPOINT")
        
        return cls(
            api_key=api_key,
            endpoint=endpoint,
            api_version=api_version,
            embedding_deployment=embedding_deployment,
            chat_deployment=chat_deployment
        )


@dataclass
class AzureSearchConfig:
    """Azure AI Search configuration"""
    endpoint: str
    key: str
    index_name: str
    
    @classmethod
    def from_env(cls) -> 'AzureSearchConfig':
        """Load configuration from environment variables"""
        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        key = os.getenv("AZURE_SEARCH_KEY")
        index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "financial_doc3")
        
        if not all([endpoint, key]):
            raise ValueError("Missing required Azure Search configuration: AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_KEY")
        
        return cls(
            endpoint=endpoint,
            key=key,
            index_name=index_name
        )


@dataclass
class RAGConfig:
    """RAG (Retrieval-Augmented Generation) configuration"""
    default_top_k: int = 5
    embedding_dimensions: int = 1536
    temperature: float = 1.0
    max_tokens: int = 1000
    chunk_size: int = 1000
    chunk_overlap: int = 200


@dataclass
class APIConfig:
    """FastAPI configuration"""
    title: str = "Financial RAG System"
    version: str = "1.0.0"
    host: str = "0.0.0.0"
    port: int = 5500
    reload: bool = True
    cors_origins: list = None
    
    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["*"]


class Config:
    """Main configuration manager - loads all configs"""
    
    def __init__(self):
        # Load all configurations
        self.azure_openai = AzureOpenAIConfig.from_env()
        self.azure_search = AzureSearchConfig.from_env()
        self.rag = RAGConfig()
        self.api = APIConfig()
        
        # Disable SSL warnings
        self._setup_ssl()
    
    @staticmethod
    def _setup_ssl():
        """Disable SSL warnings and fix SSL certificate issues"""
        import warnings
        import urllib3
        
        # Remove invalid SSL_CERT_FILE if present
        if 'SSL_CERT_FILE' in os.environ:
            cert_file = os.environ['SSL_CERT_FILE']
            if not os.path.exists(cert_file):
                print(f"⚠ Removing invalid SSL_CERT_FILE: {cert_file}")
                del os.environ['SSL_CERT_FILE']
        
        # Disable SSL warnings
        warnings.filterwarnings('ignore')
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        
        # Disable SDK tracing
        os.environ['AZURE_SDK_TRACING_DISABLED'] = 'true'
    
    def validate_all(self) -> bool:
        """Validate all configurations are properly set"""
        try:
            # Check Azure OpenAI
            if not all([self.azure_openai.api_key, self.azure_openai.endpoint]):
                print("❌ Invalid Azure OpenAI configuration")
                return False
            
            # Check Azure Search
            if not all([self.azure_search.endpoint, self.azure_search.key]):
                print("❌ Invalid Azure Search configuration")
                return False
            
            print("✓ All configurations validated successfully")
            return True
        
        except Exception as e:
            print(f"❌ Configuration validation failed: {str(e)}")
            return False
    
    def print_summary(self):
        """Print configuration summary (without secrets)"""
        print("\n" + "="*60)
        print("CONFIGURATION SUMMARY")
        print("="*60)
        print(f"\n📌 API Configuration:")
        print(f"   Title: {self.api.title}")
        print(f"   Version: {self.api.version}")
        print(f"   Host: {self.api.host}:{self.api.port}")
        
        print(f"\n🔐 Azure OpenAI:")
        print(f"   Endpoint: {self.azure_openai.endpoint}")
        print(f"   API Version: {self.azure_openai.api_version}")
        print(f"   Embedding Model: {self.azure_openai.embedding_deployment}")
        print(f"   Chat Model: {self.azure_openai.chat_deployment}")
        
        print(f"\n🔍 Azure Search:")
        print(f"   Endpoint: {self.azure_search.endpoint}")
        print(f"   Index Name: {self.azure_search.index_name}")
        
        print(f"\n⚙️  RAG Configuration:")
        print(f"   Default Top-K: {self.rag.default_top_k}")
        print(f"   Embedding Dimensions: {self.rag.embedding_dimensions}")
        print(f"   Temperature: {self.rag.temperature}")
        print(f"   Max Tokens: {self.rag.max_tokens}")
        print(f"   Chunk Size: {self.rag.chunk_size}")
        print(f"   Chunk Overlap: {self.rag.chunk_overlap}")
        print("\n" + "="*60 + "\n")


# Create global config instance
try:
    config = Config()
except ValueError as e:
    print(f"❌ Configuration Error: {str(e)}")
    print("\nPlease ensure .env file contains:")
    print("  - AZURE_OPENAI_API_KEY")
    print("  - AZURE_OPENAI_ENDPOINT")
    print("  - AZURE_SEARCH_ENDPOINT")
    print("  - AZURE_SEARCH_KEY")
    exit(1)


# Export for use in other modules
__all__ = ['config', 'Config', 'AzureOpenAIConfig', 'AzureSearchConfig', 'RAGConfig', 'APIConfig']
