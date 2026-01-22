"""Embedding客户端实现"""
import logging
from typing import List
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)


class AliEmbeddingClient:
    """Ali Embedding客户端"""
    
    def __init__(self):
        self.api_key = settings.ALI_API_KEY
        self.base_url = settings.ALI_BASE_URL
        self.model = settings.ALI_EMBEDDING_MODEL
        self.client = httpx.Client(timeout=60.0)
    
    def embed(self, texts: List[str]) -> List[List[float]]:
        """
        生成文本向量
        
        Args:
            texts: 文本列表
        
        Returns:
            向量列表
        """
        url = f"{self.base_url}/embeddings"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        # Ali API可能支持批量，这里逐个处理（可根据实际API调整）
        vectors = []
        for text in texts:
            payload = {
                "model": self.model,
                "input": text,
            }
            
            try:
                response = self.client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                result = response.json()
                
                # 提取向量（根据实际API响应格式调整）
                embedding = result["data"][0]["embedding"]
                vectors.append(embedding)
                
            except Exception as e:
                logger.error(f"Embedding failed for text: {text[:50]}... Error: {e}")
                raise
        
        return vectors
    
    def embed_single(self, text: str) -> List[float]:
        """生成单个文本向量"""
        return self.embed([text])[0]
    
    def close(self):
        """关闭客户端"""
        self.client.close()

