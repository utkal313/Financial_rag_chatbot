from openai import AzureOpenAI
from typing import List
from config import config

class EmbeddingService:
    """Generates embeddings using Azure OpenAI"""
    
    def __init__(self):
        self.client = AzureOpenAI(
            api_key=config.azure_openai.api_key,
            api_version=config.azure_openai.api_version,
            azure_endpoint=config.azure_openai.endpoint
        )
        self.deployment_name = config.azure_openai.embedding_deployment
    
    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        try:
            response = self.client.embeddings.create(
                input=text,
                model=self.deployment_name
            )
            return response.data[0].embedding
        
        except Exception as e:
            raise Exception(f"Error generating embedding: {str(e)}")
    
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        embeddings = []
        for text in texts:
            embedding = self.generate_embedding(text)
            embeddings.append(embedding)
        return embeddings
    
    def is_initialized(self) -> bool:
        """Check if service is properly initialized"""
        return bool(self.client and self.deployment_name)

