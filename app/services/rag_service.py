"""RAG检索服务（实现5路检索策略）"""
import logging
from typing import List, Dict, Any, Set
from injector import inject
from app.domain.interfaces import ILLMClient, IVectorStore
from app.domain.models import MemoryItem, MemoryType, HookStatus, IntentDraft
from app.core.config import settings

logger = logging.getLogger(__name__)


class RAGService:
    """RAG检索服务"""
    
    @inject
    def __init__(self, llm_client: ILLMClient, vector_store: IVectorStore):
        self.llm = llm_client
        self.vector_store = vector_store
    
    def retrieve_context(
        self,
        query: str,
        current_chapter_id: int,
        intent: IntentDraft = None
    ) -> Dict[str, List[MemoryItem]]:
        """
        多路检索策略
        
        Args:
            query: 查询文本
            current_chapter_id: 当前章节ID
            intent: 写作意图（可选，用于软加权）
        
        Returns:
            分类的记忆项字典：
            {
                "recent_events": List[MemoryItem],  # 近期承接
                "world_rules": List[MemoryItem],     # 世界规则
                "open_hooks": List[MemoryItem],      # 开放伏笔
                "relationships": List[MemoryItem],   # 角色关系
                "global_context": List[MemoryItem],  # 全局兜底
            }
        """
        # 如果生成第1章，没有历史章节，返回空结果
        if current_chapter_id <= 1:
            logger.info("生成第1章，跳过RAG检索（无历史章节）")
            return {
                "recent_events": [],
                "world_rules": [],
                "open_hooks": [],
                "relationships": [],
                "global_context": [],
            }
        
        # 生成查询向量
        query_vector = self.llm.get_embedding(query)
        
        # 通道1：近期承接（保持剧情连续性）
        # chapter范围(近10章) + type=event，TopK=12
        recent_events = self.vector_store.search(
            query_vector=query_vector,
            limit=settings.RAG_RECENT_EVENTS_TOP_K,
            filters={
                "chapter_id_lt": current_chapter_id,
                "chapter_id_gte": max(1, current_chapter_id - settings.RAG_RECENT_CONTEXT_CHAPTERS),
                "type": MemoryType.EVENT
            }
        )
        logger.info(f"RAG检索-近期承接: 返回 {len(recent_events)} 条记忆")
        
        # 通道2：世界规则（防止设定冲突）
        # type=world_rule，TopK=8
        world_rules = self.vector_store.search(
            query_vector=query_vector,
            limit=settings.RAG_WORLD_RULES_TOP_K,
            filters={
                "type": MemoryType.WORLD_RULE
            }
        )
        logger.info(f"RAG检索-世界规则: 返回 {len(world_rules)} 条记忆")
        
        # 通道3：开放伏笔（推进伏笔回收）
        # type=hook + status=open，TopK=12
        open_hooks = self.vector_store.search(
            query_vector=query_vector,
            limit=settings.RAG_OPEN_HOOKS_TOP_K,
            filters={
                "chapter_id_lt": current_chapter_id,
                "type": MemoryType.HOOK,
                "status": HookStatus.OPEN
            }
        )
        logger.info(f"RAG检索-开放伏笔: 返回 {len(open_hooks)} 条记忆")
        
        # 通道4：角色关系（维护人设一致性）
        # type=relationship + 实体软加权，TopK=15
        # 注意：软加权在当前实现中通过查询向量体现（如果intent包含实体信息）
        relationships = self.vector_store.search(
            query_vector=query_vector,
            limit=settings.RAG_RELATIONSHIPS_TOP_K,
            filters={
                "chapter_id_lt": current_chapter_id,
                "type": MemoryType.RELATIONSHIP
            }
        )
        logger.info(f"RAG检索-角色关系: 返回 {len(relationships)} 条记忆")
        
        # 通道5：全局兜底（防止关键信息漏检）
        # 仅chapter范围限制，TopK=30
        global_context = self.vector_store.search(
            query_vector=query_vector,
            limit=settings.RAG_GLOBAL_FALLBACK_TOP_K,
            filters={
                "chapter_id_lt": current_chapter_id
            }
        )
        logger.info(f"RAG检索-全局兜底: 返回 {len(global_context)} 条记忆")
        
        # 去重合并
        def dedup(items: List[MemoryItem]) -> List[MemoryItem]:
            """去重：根据ID去重"""
            seen = set()
            unique = []
            for item in items:
                item_id = item.id or f"{item.chapter_id}:{item.type}:{item.content[:50]}"
                if item_id not in seen:
                    seen.add(item_id)
                    unique.append(item)
            return unique
        
        return {
            "recent_events": dedup(recent_events),
            "world_rules": dedup(world_rules),
            "open_hooks": dedup(open_hooks),
            "relationships": dedup(relationships),
            "global_context": dedup(global_context)
        }
    
    def retrieve_entity_info(
        self,
        entities: List[str],
        current_chapter_id: int
    ) -> List[MemoryItem]:
        """
        二次检索：针对特定实体进行补充检索
        
        Args:
            entities: 实体列表（角色/物品/地点）
            current_chapter_id: 当前章节ID
        
        Returns:
            相关记忆项列表
        """
        if not entities:
            return []
        
        # 创建实体查询
        query = " ".join(entities)
        query_vector = self.llm.get_embedding(query)
        
        results = self.vector_store.search(
            query_vector=query_vector,
            limit=settings.RAG_SECONDARY_RETRIEVAL_TOP_K,
            filters={
                "chapter_id_lt": current_chapter_id
            }
        )
        
        logger.info(f"RAG二次检索-实体: {entities}, 返回 {len(results)} 条记忆")
        return results

