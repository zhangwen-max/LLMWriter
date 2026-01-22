"""向量库接口（Qdrant + LocalFallback）"""
import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from app.config import config
from app.storage.files import FileStorage

logger = logging.getLogger(__name__)


def _log_vector_store_operation(
    operation: str,
    store_type: str,
    input_data: Dict[str, Any],
    output_data: Dict[str, Any],
    success: bool,
    error: Optional[str] = None,
):
    """
    记录向量库操作到专门的日志文件
    
    Args:
        operation: 操作类型（upsert/search/delete_chapter/clear_all/healthcheck）
        store_type: 向量库类型（Qdrant/LocalFallback）
        input_data: 输入数据
        output_data: 输出数据
        success: 是否成功
        error: 错误信息（如果失败）
    """
    # 创建 vector_store 日志目录
    log_dir = Path("logs/vector_store")
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成日志文件名（按日期）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 精确到毫秒
    log_file = log_dir / f"vector_store_{timestamp}.txt"
    
    # 写入完整操作日志
    with open(log_file, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write(f"向量库操作日志 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 80 + "\n\n")
        
        f.write("【操作信息】\n")
        f.write(f"操作类型: {operation}\n")
        f.write(f"向量库类型: {store_type}\n")
        f.write(f"操作状态: {'成功' if success else '失败'}\n")
        if error:
            f.write(f"错误信息: {error}\n")
        f.write("\n" + "-" * 80 + "\n\n")
        
        f.write("【输入数据】\n")
        f.write("-" * 80 + "\n")
        for key, value in input_data.items():
            if isinstance(value, list) and len(value) > 10:
                # 如果列表太长，只显示前10条
                f.write(f"{key}:\n")
                for item in value[:10]:
                    f.write(f"  - {item}\n")
                f.write(f"  ... 还有 {len(value) - 10} 条\n")
            elif isinstance(value, dict):
                f.write(f"{key}:\n")
                for k, v in value.items():
                    f.write(f"  {k}: {v}\n")
            else:
                f.write(f"{key}: {value}\n")
        f.write("\n" + "-" * 80 + "\n\n")
        
        f.write("【输出数据】\n")
        f.write("-" * 80 + "\n")
        for key, value in output_data.items():
            if isinstance(value, list) and len(value) > 10:
                # 如果列表太长，只显示前10条
                f.write(f"{key}:\n")
                for item in value[:10]:
                    f.write(f"  - {item}\n")
                f.write(f"  ... 还有 {len(value) - 10} 条\n")
            elif isinstance(value, dict):
                f.write(f"{key}:\n")
                for k, v in value.items():
                    f.write(f"  {k}: {v}\n")
            else:
                f.write(f"{key}: {value}\n")
        f.write("\n" + "=" * 80 + "\n")
    
    logger.info(f"向量库操作日志已记录到: {log_file}")


@dataclass
class MemoryItem:
    """记忆项数据结构"""
    type: str  # "event" | "fact" | "relationship" | "hook"
    text: str
    chapter: int
    characters: List[str] = None
    locations: List[str] = None
    status: Optional[str] = None  # 仅 hook 使用
    importance: int = 3  # 1-5
    
    def __post_init__(self):
        if self.characters is None:
            self.characters = []
        if self.locations is None:
            self.locations = []


class VectorStore(ABC):
    """向量库抽象接口"""
    
    @abstractmethod
    def upsert(self, items: List[MemoryItem]) -> bool:
        """插入或更新记忆项"""
        pass
    
    @abstractmethod
    def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[MemoryItem]:
        """搜索记忆项"""
        pass
    
    @abstractmethod
    def delete_chapter(self, chapter_num: int) -> bool:
        """删除指定章节的所有记忆"""
        pass
    
    @abstractmethod
    def clear_all(self) -> bool:
        """清空向量库中的所有数据"""
        pass
    
    @abstractmethod
    def healthcheck(self) -> bool:
        """健康检查"""
        pass


class QdrantVectorStore(VectorStore):
    """Qdrant 向量库实现"""
    
    def __init__(self):
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, VectorParams, PointStruct
        except ImportError:
            raise ImportError("请安装 qdrant-client: pip install qdrant-client")
        
        self.client = QdrantClient(
            url=config.QDRANT_URL,
            api_key=config.QDRANT_API_KEY,
        )
        self.collection_name = config.QDRANT_COLLECTION
        self.embedding_client = None  # 延迟初始化
        
        # 确保 collection 存在
        self._ensure_collection()
    
    def _ensure_collection(self):
        """确保 collection 存在"""
        from qdrant_client.models import Distance, VectorParams, PayloadSchemaType
        
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if self.collection_name not in collection_names:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=1536,  # 根据实际 embedding 维度调整
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"创建 Qdrant collection: {self.collection_name}")
        
        # 确保索引存在（无论 collection 是新创建还是已存在）
        # 创建 chapter 索引（整数类型，用于范围查询）
        try:
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="chapter",
                field_schema=PayloadSchemaType.INTEGER,
            )
            logger.info("已创建/确认 chapter 字段索引")
        except Exception as e:
            if "already exists" not in str(e).lower() and "duplicate" not in str(e).lower():
                logger.debug(f"chapter 索引创建检查: {e}")
        
        # 创建 characters 索引（关键字类型，用于匹配查询）
        try:
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="characters",
                field_schema=PayloadSchemaType.KEYWORD,
            )
            logger.info("已创建/确认 characters 字段索引")
        except Exception as e:
            if "already exists" not in str(e).lower() and "duplicate" not in str(e).lower():
                logger.debug(f"characters 索引创建检查: {e}")
        
        # 创建 status 索引（关键字类型，用于匹配查询）
        try:
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="status",
                field_schema=PayloadSchemaType.KEYWORD,
            )
            logger.info("已创建/确认 status 字段索引")
        except Exception as e:
            if "already exists" not in str(e).lower() and "duplicate" not in str(e).lower():
                logger.debug(f"status 索引创建检查: {e}")
    
    def _get_embedding_client(self):
        """获取 embedding 客户端（延迟初始化）"""
        if self.embedding_client is None:
            from app.llm.embedding import AliEmbeddingClient
            self.embedding_client = AliEmbeddingClient()
        return self.embedding_client
    
    def upsert(self, items: List[MemoryItem]) -> bool:
        """插入或更新记忆项"""
        from qdrant_client.models import PointStruct
        
        if not items:
            logger.info("向量库 upsert: 输入为空，跳过")
            return True
        
        # 记录输入信息
        items_summary = []
        for item in items[:5]:  # 只记录前5条作为示例
            items_summary.append(f"[{item.type}] 第{item.chapter}章: {item.text[:50]}...")
        if len(items) > 5:
            items_summary.append(f"... 还有 {len(items) - 5} 条")
        
        logger.info(f"向量库 upsert 输入: 共 {len(items)} 条记忆")
        logger.info(f"向量库 upsert 输入详情: {chr(10).join(items_summary)}")
        
        embedding_client = self._get_embedding_client()
        
        # 批量生成向量
        texts = [item.text for item in items]
        vectors = embedding_client.embed(texts)
        
        # 构建 points
        points = []
        for i, item in enumerate(items):
            point_id = f"{item.chapter}:{item.type}:{i}"
            payload = {
                "type": item.type,
                "chapter": item.chapter,
                "text": item.text,
                "characters": item.characters,
                "locations": item.locations,
                "importance": item.importance,
            }
            if item.status:
                payload["status"] = item.status
            
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vectors[i],
                    payload=payload,
                )
            )
        
        try:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
            )
            # 统计各类型数量
            type_counts = {}
            for item in items:
                type_counts[item.type] = type_counts.get(item.type, 0) + 1
            
            # 准备输出数据
            output_data = {
                "插入数量": len(items),
                "类型分布": type_counts,
                "章节范围": f"{min(i.chapter for i in items)}-{max(i.chapter for i in items)}",
                "collection": self.collection_name,
            }
            
            # 记录到专门日志文件
            _log_vector_store_operation(
                operation="upsert",
                store_type="Qdrant",
                input_data={
                    "items_count": len(items),
                    "items_summary": items_summary,
                    "collection": self.collection_name,
                },
                output_data=output_data,
                success=True,
            )
            
            logger.info(f"向量库 upsert 成功: 插入 {len(items)} 条记忆到 Qdrant collection '{self.collection_name}'")
            logger.info(f"向量库 upsert 输出: 类型分布 {type_counts}, 章节范围 {min(i.chapter for i in items)}-{max(i.chapter for i in items)}")
            return True
        except Exception as e:
            # 记录失败到专门日志文件
            _log_vector_store_operation(
                operation="upsert",
                store_type="Qdrant",
                input_data={
                    "items_count": len(items),
                    "items_summary": items_summary,
                    "collection": self.collection_name,
                },
                output_data={},
                success=False,
                error=str(e),
            )
            logger.error(f"向量库 upsert 失败: {e}")
            logger.error(f"向量库 upsert 失败详情: collection='{self.collection_name}', items_count={len(items)}")
            return False
    
    def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[MemoryItem]:
        """搜索记忆项"""
        from qdrant_client.models import Filter, FieldCondition, MatchValue, MatchAny
        
        # 记录输入信息
        logger.info(f"向量库 search 输入: query='{query[:100]}...', top_k={top_k}")
        if filters:
            filter_str = ", ".join([f"{k}={v}" for k, v in filters.items()])
            logger.info(f"向量库 search 输入: filters={{{filter_str}}}")
        else:
            logger.info("向量库 search 输入: filters=None")
        
        embedding_client = self._get_embedding_client()
        query_vector = embedding_client.embed_single(query)
        
        # 构建 filter
        qdrant_filter = None
        if filters:
            conditions = []
            if "chapter_max" in filters:
                conditions.append(
                    FieldCondition(
                        key="chapter",
                        range={"lte": filters["chapter_max"]},
                    )
                )
            if "characters" in filters and filters["characters"]:
                conditions.append(
                    FieldCondition(
                        key="characters",
                        match=MatchAny(any=filters["characters"]),
                    )
                )
            if "status" in filters:
                conditions.append(
                    FieldCondition(
                        key="status",
                        match=MatchValue(value=filters["status"]),
                    )
                )
            
            if conditions:
                qdrant_filter = Filter(must=conditions)
        
        try:
            # 使用 query_points API（新版本 Qdrant）
            results = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,  # 直接传入向量
                query_filter=qdrant_filter,
                limit=top_k,
            )
            
            items = []
            # query_points 返回的是 QueryResponse，需要访问 points
            for point in results.points:
                payload = point.payload
                items.append(
                    MemoryItem(
                        type=payload.get("type", "event"),
                        text=payload.get("text", ""),
                        chapter=payload.get("chapter", 0),
                        characters=payload.get("characters", []),
                        locations=payload.get("locations", []),
                        status=payload.get("status"),
                        importance=payload.get("importance", 3),
                    )
                )
            
            # 准备输出数据
            items_summary = []
            if items:
                for item in items[:10]:  # 记录前10条
                    items_summary.append(f"[{item.type}] 第{item.chapter}章: {item.text[:100]}")
                if len(items) > 10:
                    items_summary.append(f"... 还有 {len(items) - 10} 条")
            
            output_data = {
                "返回数量": len(items),
                "结果详情": items_summary if items else ["无匹配结果"],
            }
            
            # 记录到专门日志文件
            _log_vector_store_operation(
                operation="search",
                store_type="Qdrant",
                input_data={
                    "query": query,
                    "filters": filters or {},
                    "top_k": top_k,
                    "collection": self.collection_name,
                },
                output_data=output_data,
                success=True,
            )
            
            # 记录输出信息
            if items:
                items_summary_short = []
                for item in items[:3]:  # 只记录前3条作为示例
                    items_summary_short.append(f"[{item.type}] 第{item.chapter}章: {item.text[:50]}...")
                if len(items) > 3:
                    items_summary_short.append(f"... 还有 {len(items) - 3} 条")
                
                logger.info(f"向量库 search 成功: 返回 {len(items)} 条记忆")
                logger.info(f"向量库 search 输出详情: {chr(10).join(items_summary_short)}")
            else:
                logger.info("向量库 search 成功: 返回 0 条记忆（无匹配结果）")
            
            return items
            
        except Exception as e:
            # 记录失败到专门日志文件
            _log_vector_store_operation(
                operation="search",
                store_type="Qdrant",
                input_data={
                    "query": query,
                    "filters": filters or {},
                    "top_k": top_k,
                    "collection": self.collection_name,
                },
                output_data={},
                success=False,
                error=str(e),
            )
            logger.error(f"向量库 search 失败: {e}")
            logger.error(f"向量库 search 失败详情: collection='{self.collection_name}', query='{query[:50]}...', filters={filters}")
            return []
    
    def delete_chapter(self, chapter_num: int) -> bool:
        """删除指定章节的所有记忆"""
        logger.info(f"向量库 delete_chapter 输入: chapter_num={chapter_num}")
        
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            # 构建过滤器：删除所有 chapter == chapter_num 的点
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="chapter",
                        match=MatchValue(value=chapter_num)
                    )
                ]
            )
            
            # 先查询要删除的点
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_condition,
                limit=10000,  # 足够大的数量
            )
            
            if not scroll_result[0]:  # scroll_result 是 (points, next_page_offset) 元组
                logger.info(f"向量库 delete_chapter 成功: 章节 {chapter_num} 在向量库中没有数据")
                return True
            
            # 提取所有点的 ID
            point_ids = [point.id for point in scroll_result[0]]
            
            if point_ids:
                # 批量删除
                self.client.delete(
                    collection_name=self.collection_name,
                    points_selector=point_ids,
                )
                
                # 记录到专门日志文件
                _log_vector_store_operation(
                    operation="delete_chapter",
                    store_type="Qdrant",
                    input_data={
                        "chapter_num": chapter_num,
                        "collection": self.collection_name,
                    },
                    output_data={
                        "删除数量": len(point_ids),
                        "point_ids": point_ids[:20] if len(point_ids) > 20 else point_ids,  # 只记录前20个ID
                    },
                    success=True,
                )
                
                logger.info(f"向量库 delete_chapter 成功: 已从向量库删除章节 {chapter_num} 的 {len(point_ids)} 条记忆")
                logger.info(f"向量库 delete_chapter 输出: 删除的点ID数量={len(point_ids)}, collection='{self.collection_name}'")
            else:
                # 记录到专门日志文件（没有数据可删除）
                _log_vector_store_operation(
                    operation="delete_chapter",
                    store_type="Qdrant",
                    input_data={
                        "chapter_num": chapter_num,
                        "collection": self.collection_name,
                    },
                    output_data={
                        "删除数量": 0,
                        "说明": "章节在向量库中没有数据",
                    },
                    success=True,
                )
            
            return True
        except Exception as e:
            # 记录失败到专门日志文件
            _log_vector_store_operation(
                operation="delete_chapter",
                store_type="Qdrant",
                input_data={
                    "chapter_num": chapter_num,
                    "collection": self.collection_name,
                },
                output_data={},
                success=False,
                error=str(e),
            )
            logger.error(f"向量库 delete_chapter 失败: {e}")
            logger.error(f"向量库 delete_chapter 失败详情: chapter_num={chapter_num}, collection='{self.collection_name}'")
            return False
    
    def clear_all(self) -> bool:
        """清空向量库中的所有数据"""
        logger.info(f"向量库 clear_all 输入: collection='{self.collection_name}'")
        
        try:
            # 删除整个 collection
            self.client.delete_collection(collection_name=self.collection_name)
            logger.info(f"向量库 clear_all 执行: 已删除 Qdrant collection '{self.collection_name}'")
            
            # 重新创建 collection
            self._ensure_collection()
            
            # 记录到专门日志文件
            _log_vector_store_operation(
                operation="clear_all",
                store_type="Qdrant",
                input_data={
                    "collection": self.collection_name,
                },
                output_data={
                    "操作": "已删除并重新创建 collection",
                    "collection": self.collection_name,
                },
                success=True,
            )
            
            logger.info(f"向量库 clear_all 成功: 已重新创建 Qdrant collection '{self.collection_name}'")
            logger.info(f"向量库 clear_all 输出: collection已清空并重建")
            return True
        except Exception as e:
            # 记录失败到专门日志文件
            _log_vector_store_operation(
                operation="clear_all",
                store_type="Qdrant",
                input_data={
                    "collection": self.collection_name,
                },
                output_data={},
                success=False,
                error=str(e),
            )
            logger.error(f"向量库 clear_all 失败: {e}")
            logger.error(f"向量库 clear_all 失败详情: collection='{self.collection_name}'")
            return False
    
    def healthcheck(self) -> bool:
        """健康检查"""
        try:
            collections = self.client.get_collections()
            
            # 记录到专门日志文件
            _log_vector_store_operation(
                operation="healthcheck",
                store_type="Qdrant",
                input_data={
                    "collection": self.collection_name,
                },
                output_data={
                    "状态": "连接正常",
                    "collections": [c.name for c in collections.collections],
                },
                success=True,
            )
            
            logger.info(f"向量库 healthcheck 成功: Qdrant连接正常, collection='{self.collection_name}'")
            return True
        except Exception as e:
            # 记录失败到专门日志文件
            _log_vector_store_operation(
                operation="healthcheck",
                store_type="Qdrant",
                input_data={
                    "collection": self.collection_name,
                },
                output_data={
                    "状态": "连接失败",
                },
                success=False,
                error=str(e),
            )
            logger.warning(f"向量库 healthcheck 失败: {e}")
            return False


class LocalVectorStoreFallback(VectorStore):
    """本地 fallback 实现（基于最近记忆和关键词匹配）"""
    
    def __init__(self):
        logger.info("使用本地 fallback 向量库（无 Qdrant）")
    
    def upsert(self, items: List[MemoryItem]) -> bool:
        """本地 fallback 不需要 upsert（记忆已保存在文件中）"""
        logger.debug(f"本地 fallback: 跳过 upsert {len(items)} 条记忆")
        return True
    
    def delete_chapter(self, chapter_num: int) -> bool:
        """本地 fallback：记忆在文件中，删除文件即可"""
        logger.info(f"本地 fallback: 章节 {chapter_num} 的记忆在文件中，删除文件即可")
        return True
    
    def clear_all(self) -> bool:
        """本地 fallback：记忆在文件中，清空文件即可"""
        logger.info("本地 fallback: 记忆在文件中，清空文件即可")
        return True
    
    def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[MemoryItem]:
        """
        本地搜索策略：
        1. 读取最近 N 章的记忆（默认最近 10 章）
        2. 简单的关键词匹配
        3. 如果指定了 characters，优先返回包含这些角色的记忆
        """
        # 记录输入信息
        logger.info(f"向量库(本地fallback) search 输入: query='{query[:100]}...', top_k={top_k}")
        if filters:
            filter_str = ", ".join([f"{k}={v}" for k, v in filters.items()])
            logger.info(f"向量库(本地fallback) search 输入: filters={{{filter_str}}}")
        else:
            logger.info("向量库(本地fallback) search 输入: filters=None")
        
        # 获取最近章节范围
        latest_chapter = FileStorage.get_latest_chapter_num()
        if latest_chapter == 0:
            logger.info("向量库(本地fallback) search 输出: 无章节数据，返回空结果")
            return []
        
        # 读取最近章节的记忆
        recent_range = min(10, latest_chapter)
        start_chapter = max(1, latest_chapter - recent_range + 1)
        
        # 应用 chapter_max filter
        if filters and "chapter_max" in filters:
            start_chapter = max(start_chapter, 1)
            end_chapter = min(latest_chapter, filters["chapter_max"])
        else:
            end_chapter = latest_chapter
        
        logger.info(f"向量库(本地fallback) search 执行: 读取章节范围 {start_chapter}-{end_chapter}")
        
        # 收集记忆项
        all_items = []
        for chapter_num in range(start_chapter, end_chapter + 1):
            memory = FileStorage.read_memory(chapter_num)
            if not memory:
                continue
            
            # 转换记忆数据为 MemoryItem
            for event in memory.get("events", []):
                all_items.append(
                    MemoryItem(
                        type="event",
                        text=event,
                        chapter=chapter_num,
                    )
                )
            for fact in memory.get("facts", []):
                all_items.append(
                    MemoryItem(
                        type="fact",
                        text=fact,
                        chapter=chapter_num,
                    )
                )
            for rel in memory.get("relationships", []):
                all_items.append(
                    MemoryItem(
                        type="relationship",
                        text=rel,
                        chapter=chapter_num,
                    )
                )
            for hook in memory.get("hooks", []):
                all_items.append(
                    MemoryItem(
                        type="hook",
                        text=hook.get("text", ""),
                        chapter=chapter_num,
                        status=hook.get("status", "open"),
                    )
                )
        
        logger.info(f"向量库(本地fallback) search 执行: 从 {len(all_items)} 条记忆中进行关键词匹配")
        
        # 简单关键词匹配
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        scored_items = []
        for item in all_items:
            score = 0
            text_lower = item.text.lower()
            
            # 关键词匹配
            for word in query_words:
                if word in text_lower:
                    score += 1
            
            # 角色过滤加分
            if filters and "characters" in filters:
                for char in filters["characters"]:
                    if char in item.text:
                        score += 2
            
            # status 过滤
            if filters and "status" in filters:
                if item.status != filters["status"]:
                    continue
            
            if score > 0:
                scored_items.append((score, item))
        
        # 按分数排序，返回 top_k
        scored_items.sort(key=lambda x: x[0], reverse=True)
        result = [item for _, item in scored_items[:top_k]]
        
        # 准备输出数据
        items_summary = []
        if result:
            for item in result[:10]:  # 记录前10条
                items_summary.append(f"[{item.type}] 第{item.chapter}章: {item.text[:100]}")
            if len(result) > 10:
                items_summary.append(f"... 还有 {len(result) - 10} 条")
        
        # 记录到专门日志文件
        _log_vector_store_operation(
            operation="search",
            store_type="LocalFallback",
            input_data={
                "query": query,
                "filters": filters or {},
                "top_k": top_k,
                "搜索范围": f"{start_chapter}-{end_chapter}",
                "总记忆数": len(all_items),
            },
            output_data={
                "返回数量": len(result),
                "结果详情": items_summary if result else ["无匹配结果"],
            },
            success=True,
        )
        
        # 记录输出信息
        if result:
            items_summary_short = []
            for item in result[:3]:  # 只记录前3条作为示例
                items_summary_short.append(f"[{item.type}] 第{item.chapter}章: {item.text[:50]}...")
            if len(result) > 3:
                items_summary_short.append(f"... 还有 {len(result) - 3} 条")
            
            logger.info(f"向量库(本地fallback) search 成功: 返回 {len(result)} 条记忆")
            logger.info(f"向量库(本地fallback) search 输出详情: {chr(10).join(items_summary_short)}")
        else:
            logger.info("向量库(本地fallback) search 成功: 返回 0 条记忆（无匹配结果）")
        
        return result
    
    def healthcheck(self) -> bool:
        """本地 fallback 总是可用"""
        return True


def get_vector_store() -> VectorStore:
    """获取向量库实例（根据配置自动选择）"""
    if config.is_qdrant_available():
        try:
            logger.info(f"向量库初始化: 使用 Qdrant, URL={config.QDRANT_URL}, Collection={config.QDRANT_COLLECTION}")
            store = QdrantVectorStore()
            logger.info("向量库初始化成功: Qdrant")
            return store
        except Exception as e:
            logger.warning(f"向量库初始化失败: Qdrant初始化失败，使用本地 fallback: {e}")
            logger.info("向量库初始化: 切换到本地 fallback 模式")
            return LocalVectorStoreFallback()
    else:
        logger.info("向量库初始化: 使用本地 fallback（Qdrant未配置）")
        return LocalVectorStoreFallback()

