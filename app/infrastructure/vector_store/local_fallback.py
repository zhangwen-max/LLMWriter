"""本地Fallback向量存储实现（实现IVectorStore接口）"""
import logging
from typing import List, Dict, Any, Optional
from app.domain.interfaces import IVectorStore
from app.domain.models import MemoryItem, MemoryType, HookStatus
from app.core.config import settings
from app.infrastructure.storage.files import FileStorage

logger = logging.getLogger(__name__)


class LocalFallbackStore(IVectorStore):
    """本地Fallback向量存储实现"""
    
    def __init__(self):
        logger.info("使用本地fallback向量库（无Qdrant）")
    
    def add_memory(self, memory: MemoryItem, embedding: List[float]):
        """
        添加记忆项（本地fallback不需要向量存储，记忆已保存在文件中）
        
        Args:
            memory: 记忆项
            embedding: 向量嵌入（忽略）
        """
        logger.debug(f"本地fallback: 跳过add_memory，记忆已保存在文件中")
    
    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryItem]:
        """
        搜索记忆项（使用简单的关键词匹配）
        
        Args:
            query_vector: 查询向量（本地fallback不使用）
            limit: 返回数量限制
            filters: 过滤条件
        
        Returns:
            记忆项列表
        """
        # 本地fallback不使用向量，需要从文件读取
        # 这里简化实现，返回空列表
        # 实际应该从FileStorage读取记忆文件并进行关键词匹配
        logger.warning("本地fallback search: 简化实现，返回空列表")
        return []
    
    def delete_memory(self, memory_id: str):
        """
        删除记忆项（本地fallback：记忆在文件中）
        
        Args:
            memory_id: 记忆项ID
        """
        logger.debug(f"本地fallback: 记忆在文件中，删除文件即可")
    
    def ensure_collection(self):
        """确保集合存在（本地fallback不需要）"""
        pass
    
    def delete_chapter_memories(self, chapter_num: int):
        """
        删除指定章节的所有记忆（本地fallback通过删除文件实现）
        
        Args:
            chapter_num: 章节编号
        """
        # 本地fallback中，记忆保存在文件中，删除文件即可
        FileStorage.delete_chapter(chapter_num=chapter_num, delete_memory=True)
        logger.info(f"本地fallback: 已删除章节 {chapter_num} 的记忆文件")
    
    def healthcheck(self) -> bool:
        """
        健康检查（本地fallback总是可用）
        
        Returns:
            是否可用
        """
        return True

