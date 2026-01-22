"""Qdrant向量存储实现（实现IVectorStore接口）"""
import logging
import uuid
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from app.domain.interfaces import IVectorStore
from app.domain.models import MemoryItem, MemoryType, HookStatus
from app.core.config import settings
from app.infrastructure.llm.embedding import AliEmbeddingClient

logger = logging.getLogger(__name__)


class QdrantStore(IVectorStore):
    """Qdrant向量存储实现"""
    
    def __init__(self):
        try:
            self.client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY,
            )
        except ImportError:
            raise ImportError("请安装 qdrant-client: pip install qdrant-client")
        
        self.collection_name = settings.QDRANT_COLLECTION
        self.embedding_client = None  # 延迟初始化
        
        # 确保collection存在
        self.ensure_collection()
    
    def _get_embedding_client(self):
        """获取embedding客户端（延迟初始化）"""
        if self.embedding_client is None:
            self.embedding_client = AliEmbeddingClient()
        return self.embedding_client
    
    def ensure_collection(self):
        """确保集合存在（创建索引等）"""
        from qdrant_client.models import Distance, VectorParams, PayloadSchemaType
        
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if self.collection_name not in collection_names:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=1536,  # 根据实际embedding维度调整
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"创建Qdrant collection: {self.collection_name}")
        
        # 确保索引存在
        try:
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="chapter_id",
                field_schema=PayloadSchemaType.INTEGER,
            )
            logger.debug("已创建/确认chapter_id字段索引")
        except Exception as e:
            if "already exists" not in str(e).lower() and "duplicate" not in str(e).lower():
                logger.debug(f"chapter_id索引创建检查: {e}")
        
        try:
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="type",
                field_schema=PayloadSchemaType.KEYWORD,
            )
            logger.debug("已创建/确认type字段索引")
        except Exception as e:
            if "already exists" not in str(e).lower() and "duplicate" not in str(e).lower():
                logger.debug(f"type索引创建检查: {e}")
        
        try:
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="status",
                field_schema=PayloadSchemaType.KEYWORD,
            )
            logger.debug("已创建/确认status字段索引")
        except Exception as e:
            if "already exists" not in str(e).lower() and "duplicate" not in str(e).lower():
                logger.debug(f"status索引创建检查: {e}")
    
    def add_memory(self, memory: MemoryItem, embedding: List[float]):
        """
        添加记忆项到向量库
        
        Args:
            memory: 记忆项
            embedding: 向量嵌入
        """
        point_id = str(uuid.uuid4()) if not memory.id else memory.id
        memory.id = point_id
        
        payload = {
            "type": memory.type.value if isinstance(memory.type, MemoryType) else memory.type,
            "chapter_id": memory.chapter_id,
            "content": memory.content,
            "entities": memory.entities,
            "importance": memory.importance,
        }
        
        if memory.status:
            payload["status"] = memory.status.value if hasattr(memory.status, 'value') else memory.status
        
        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                rest.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
            ]
        )
        logger.debug(f"已添加记忆项: {point_id}, type={memory.type}, chapter={memory.chapter_id}")
    
    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryItem]:
        """
        搜索记忆项
        
        Args:
            query_vector: 查询向量
            limit: 返回数量限制
            filters: 过滤条件字典
                - chapter_id_lt: 章节ID小于
                - chapter_id_gte: 章节ID大于等于
                - type: 记忆类型
                - status: 状态（仅Hook类型）
        
        Returns:
            记忆项列表
        """
        query_filter = None
        if filters:
            conditions = []
            
            if "chapter_id_lt" in filters:
                conditions.append(
                    rest.FieldCondition(
                        key="chapter_id",
                        range=rest.Range(lt=filters["chapter_id_lt"])
                    )
                )
            
            if "chapter_id_gte" in filters:
                conditions.append(
                    rest.FieldCondition(
                        key="chapter_id",
                        range=rest.Range(gte=filters["chapter_id_gte"])
                    )
                )
            
            if "type" in filters:
                type_value = filters["type"]
                if isinstance(type_value, MemoryType):
                    type_value = type_value.value
                conditions.append(
                    rest.FieldCondition(
                        key="type",
                        match=rest.MatchValue(value=type_value)
                    )
                )
            
            if "status" in filters:
                status_value = filters["status"]
                if hasattr(status_value, 'value'):
                    status_value = status_value.value
                conditions.append(
                    rest.FieldCondition(
                        key="status",
                        match=rest.MatchValue(value=status_value)
                    )
                )
            
            if conditions:
                query_filter = rest.Filter(must=conditions)
        
        # 使用 query_points API（新版本 Qdrant）
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=query_filter,
            limit=limit,
        )
        
        memories = []
        # query_points 返回的是 QueryResponse，需要访问 points
        for point in results.points:
            try:
                payload = point.payload
                memory = MemoryItem(
                    id=str(point.id),
                    type=MemoryType(payload.get("type", "event")),
                    content=payload.get("content", ""),
                    chapter_id=payload.get("chapter_id", 0),
                    entities=payload.get("entities", []),
                    importance=payload.get("importance", 3),
                    status=HookStatus(payload.get("status")) if payload.get("status") else None,
                )
                memories.append(memory)
            except Exception as e:
                logger.warning(f"解析记忆项失败 {point.id}: {e}")
        
        return memories
    
    def delete_memory(self, memory_id: str):
        """
        删除记忆项
        
        Args:
            memory_id: 记忆项ID
        """
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=rest.PointIdsList(points=[memory_id])
        )
        logger.debug(f"已删除记忆项: {memory_id}")
    
    def delete_chapter_memories(self, chapter_num: int):
        """
        删除指定章节的所有记忆
        
        Args:
            chapter_num: 章节编号
        """
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            # 构建过滤器：删除所有 chapter_id == chapter_num 的点
            filter_condition = rest.Filter(
                must=[
                    rest.FieldCondition(
                        key="chapter_id",
                        match=rest.MatchValue(value=chapter_num)
                    )
                ]
            )
            
            # 先查询要删除的点
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_condition,
                limit=10000,
            )
            
            if not scroll_result[0]:  # scroll_result 是 (points, next_page_offset) 元组
                logger.info(f"章节 {chapter_num} 在向量库中没有数据")
                return
            
            # 提取所有点的 ID
            point_ids = [point.id for point in scroll_result[0]]
            
            if point_ids:
                # 批量删除
                self.client.delete(
                    collection_name=self.collection_name,
                    points_selector=rest.PointIdsList(points=point_ids)
                )
                logger.info(f"已删除章节 {chapter_num} 的 {len(point_ids)} 条记忆")
        except Exception as e:
            logger.error(f"删除章节 {chapter_num} 的记忆失败: {e}")
            raise
    
    def healthcheck(self) -> bool:
        """
        健康检查
        
        Returns:
            是否可用
        """
        try:
            self.client.get_collections()
            return True
        except Exception as e:
            logger.warning(f"Qdrant健康检查失败: {e}")
            return False

