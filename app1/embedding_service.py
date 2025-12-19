# import json
# import numpy as np
# from sentence_transformers import SentenceTransformer
# from typing import List
# import os


# class EmbeddingService:
#     def __init__(self):
#         # Using a lightweight model that runs locally
#         self.model = SentenceTransformer('all-MiniLM-L6-v2')
    
#     def create_embedding(self, text: str) -> List[float]:
#         """Create embedding for a single text"""
#         embedding = self.model.encode(text, convert_to_numpy=True)
#         return embedding.tolist()
    
#     def create_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
#         """Create embeddings for multiple texts"""
#         embeddings = self.model.encode(texts, convert_to_numpy=True)
#         return embeddings.tolist()
    
#     def cosine_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
#         """Calculate cosine similarity between two embeddings"""
#         vec1 = np.array(embedding1)
#         vec2 = np.array(embedding2)
        
#         dot_product = np.dot(vec1, vec2)
#         norm1 = np.linalg.norm(vec1)
#         norm2 = np.linalg.norm(vec2)
        
#         if norm1 == 0 or norm2 == 0:
#             return 0.0
        
#         return float(dot_product / (norm1 * norm2))
    
#     @staticmethod
#     def serialize_embedding(embedding: List[float]) -> str:
#         """Convert embedding to JSON string for storage"""
#         return json.dumps(embedding)
    
#     @staticmethod
#     def deserialize_embedding(embedding_str: str) -> List[float]:
#         """Convert JSON string back to embedding"""
#         return json.loads(embedding_str)


# # Global instance
# embedding_service = EmbeddingService()

# embedding_service.py
"""
Embedding service using Azure OpenAI (hardcoded config) with automatic
fallback to local SentenceTransformer.

Azure Configuration (HARDCODED):
- Endpoint  : https://agentic-qa-resource.cognitiveservices.azure.com/
- Deployment: text-embedding-3-large
- API Key   : <REPLACE_YOUR_KEY_HERE>
- Version   : 2024-02-01
"""

import json
import numpy as np
from typing import List

# Azure OpenAI (Correct SDK)
from openai import AzureOpenAI

# Local fallback model (lazy loaded)
SentenceTransformer = None


class EmbeddingService:
    def __init__(self):
        # ------------------------------------------------------------
        # HARD-CODED AZURE CONFIG (Requested)
        # ------------------------------------------------------------
        self.azure_endpoint = "https://agentic-qa-resource.cognitiveservices.azure.com/"
        self.azure_api_key = ""
        self.azure_deployment = "text-embedding-3-large"
        self.azure_api_version = "2024-02-01"

        # Default vector size for text-embedding-3-large
        self._zero_dim = 3072

        # Try Azure setup
        self._use_azure = True
        self._local_model = None

        try:
            self._client = AzureOpenAI(
                azure_endpoint=self.azure_endpoint,
                api_key=self.azure_api_key,
                api_version=self.azure_api_version
            )
            print("[EmbeddingService] Azure embedding client initialized.")
        except Exception as e:
            print(f"[EmbeddingService] Failed to init Azure: {e}")
            print("[EmbeddingService] Falling back to local model.")
            self._use_azure = False

    # ----------------------------------------------------------------------
    # Helper: load local model lazily
    # ----------------------------------------------------------------------
    def _ensure_local_model(self):
        global SentenceTransformer
        if self._local_model is not None:
            return

        if SentenceTransformer is None:
            try:
                from sentence_transformers import SentenceTransformer as ST
                SentenceTransformer = ST
            except Exception as e:
                raise RuntimeError(
                    "Local SentenceTransformer not available. Install package or fix Azure."
                )

        print("[EmbeddingService] Loading local model: all-MiniLM-L6-v2")
        self._local_model = SentenceTransformer("all-MiniLM-L6-v2")
        # detect dim
        vec = self._local_model.encode("hello", convert_to_numpy=True)
        self._zero_dim = vec.size

    # ----------------------------------------------------------------------
    # Helper: normalize embeddings
    # ----------------------------------------------------------------------
    def _normalize(self, vector: List[float]) -> List[float]:
        arr = np.array(vector, dtype=float)
        norm = np.linalg.norm(arr)
        if norm == 0:
            return arr.tolist()
        return (arr / norm).tolist()

    # ----------------------------------------------------------------------
    # PUBLIC API: Create single embedding
    # ----------------------------------------------------------------------
    def create_embedding(self, text: str) -> List[float]:
        if not text or not text.strip():
            return [0.0] * self._zero_dim

        # ---- Azure path ----
        if self._use_azure:
            try:
                response = self._client.embeddings.create(
                    model=self.azure_deployment,
                    input=text
                )
                emb = response.data[0].embedding
                return self._normalize(emb)
            except Exception as e:
                print(f"[EmbeddingService] Azure error: {e}")
                print("[EmbeddingService] Switching to local fallback.")
                self._use_azure = False

        # ---- Local path ----
        try:
            self._ensure_local_model()
            emb = self._local_model.encode(text, convert_to_numpy=True).tolist()
            return self._normalize(emb)
        except Exception as e:
            print(f"[EmbeddingService] Local fallback failed: {e}")
            return [0.0] * self._zero_dim

    # ----------------------------------------------------------------------
    # Batch embeddings
    # ----------------------------------------------------------------------
    def create_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        results = []
        for t in texts:
            results.append(self.create_embedding(t))
        return results

    # ----------------------------------------------------------------------
    # Cosine similarity
    # ----------------------------------------------------------------------
    def cosine_similarity(self, e1: List[float], e2: List[float]) -> float:
        try:
            a = np.array(e1, dtype=float)
            b = np.array(e2, dtype=float)
            if a.size == 0 or b.size == 0:
                return 0.0
            return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
        except:
            return 0.0

    # ----------------------------------------------------------------------
    # Serialization helpers
    # ----------------------------------------------------------------------
    @staticmethod
    def serialize_embedding(embedding: List[float]) -> str:
        return json.dumps(embedding)

    @staticmethod
    def deserialize_embedding(embedding_str: str) -> List[float]:
        try:
            return json.loads(embedding_str)
        except:
            return []


# Global service
embedding_service = EmbeddingService()

