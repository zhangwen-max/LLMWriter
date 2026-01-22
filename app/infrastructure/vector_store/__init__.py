"""向量存储实现"""
from app.core.config import settings
from app.infrastructure.vector_store.qdrant_store import QdrantStore
from app.infrastructure.vector_store.local_fallback import LocalFallbackStore
from app.domain.interfaces import IVectorStore
import logging

logger = logging.getLogger(__name__)


def get_vector_store() -> IVectorStore:
    """
    获取向量存储实例（根据配置自动选择）
    
    Returns:
        IVectorStore实例
    """
    if settings.is_qdrant_available():
        try:
            logger.info(f"向量库初始化: 使用Qdrant, URL={settings.QDRANT_URL}, Collection={settings.QDRANT_COLLECTION}")
            store = QdrantStore()
            logger.info("向量库初始化成功: Qdrant")
            return store
        except Exception as e:
            logger.warning(f"向量库初始化失败: Qdrant初始化失败，使用本地fallback: {e}")
            logger.info("向量库初始化: 切换到本地fallback模式")
            return LocalFallbackStore()
    else:
        logger.info("向量库初始化: 使用本地fallback（Qdrant未配置）")
        return LocalFallbackStore()
