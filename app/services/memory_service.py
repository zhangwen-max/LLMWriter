"""记忆管理服务"""
import logging
import json
import os
from typing import List
from injector import inject
from app.domain.interfaces import ILLMClient, IVectorStore
from app.domain.models import MemoryItem, MemoryType, HookStatus, Chapter
from app.core.config import settings, MEMORIES_DIR

logger = logging.getLogger(__name__)


class MemoryService:
    """记忆管理服务"""
    
    @inject
    def __init__(self, llm_client: ILLMClient, vector_store: IVectorStore):
        self.llm = llm_client
        self.vector_store = vector_store
    
    def extract_memories(self, chapter: Chapter) -> List[MemoryItem]:
        """
        从章节正文提取记忆
        
        Args:
            chapter: 章节对象
        
        Returns:
            记忆项列表
        """
        system_prompt = """你是一个专业的文本分析助手，负责从小说章节中提取结构化记忆信息。

你的任务是提取以下四类信息：
1. events（关键事件）：章节中发生的重要事件，每条不超过 80 字
2. facts（设定/规则）：世界观设定、规则、物品、技能限制等
3. relationships（关系变化）：角色之间的关系变化（敌友、信任、把柄、债务等）
4. hooks（伏笔）：埋下的伏笔，包含状态（open/closed）

输出必须是严格的 JSON 格式。"""

        user_prompt = f"""请从以下章节正文中提取记忆信息：

章节编号：{chapter.chapter_num}
章节标题：{chapter.title}

章节正文：
{chapter.content}

请提取并输出 JSON 格式，包含以下字段：
- chapter: 章节编号（整数）
- events: 事件列表，每个事件是字符串，不超过 80 字
- facts: 设定/规则列表，每个事实是字符串
- relationships: 关系变化列表，每个关系是字符串，格式如 "角色A 与 角色B 的关系：xxx"
- hooks: 伏笔列表，每个伏笔是对象，包含：
  - text: 伏笔描述
  - status: "open" 或 "closed"

示例格式：
{{
  "chapter": {chapter.chapter_num},
  "events": ["事件1描述", "事件2描述"],
  "facts": ["设定1", "设定2"],
  "relationships": ["角色A 与 角色B：关系变化描述"],
  "hooks": [
    {{
      "text": "伏笔描述",
      "status": "open"
    }}
  ]
}}"""

        try:
            # 使用LLM提取记忆
            memory_data = self.llm.generate_json(
                prompt=user_prompt,
                schema=dict,  # 使用dict作为schema
                system_prompt=system_prompt,
                temperature=0.3
            )
            
            # 验证必需字段
            required_fields = ["chapter", "events", "facts", "relationships", "hooks"]
            for field in required_fields:
                if field not in memory_data:
                    memory_data[field] = [] if field != "chapter" else chapter.chapter_num
            
            # 确保chapter字段正确
            memory_data["chapter"] = chapter.chapter_num
            
            # 转换为MemoryItem列表
            memory_items = []
            
            # Events
            for event in memory_data.get("events", []):
                memory_items.append(
                    MemoryItem(
                        type=MemoryType.EVENT,
                        content=event,
                        chapter_id=chapter.chapter_num,
                        entities=chapter.intent.entities if chapter.intent else []
                    )
                )
            
            # Facts
            for fact in memory_data.get("facts", []):
                memory_items.append(
                    MemoryItem(
                        type=MemoryType.FACT,
                        content=fact,
                        chapter_id=chapter.chapter_num
                    )
                )
            
            # Relationships
            for rel in memory_data.get("relationships", []):
                memory_items.append(
                    MemoryItem(
                        type=MemoryType.RELATIONSHIP,
                        content=rel,
                        chapter_id=chapter.chapter_num,
                        entities=chapter.intent.entities if chapter.intent else []
                    )
                )
            
            # Hooks
            for hook in memory_data.get("hooks", []):
                hook_text = hook.get("text", "") if isinstance(hook, dict) else str(hook)
                hook_status = hook.get("status", "open") if isinstance(hook, dict) else "open"
                memory_items.append(
                    MemoryItem(
                        type=MemoryType.HOOK,
                        content=hook_text,
                        chapter_id=chapter.chapter_num,
                        status=HookStatus.OPEN if hook_status == "open" else HookStatus.CLOSED,
                        entities=chapter.intent.entities if chapter.intent else []
                    )
                )
            
            logger.info(f"提取记忆成功 - 章节 {chapter.chapter_num}: "
                       f"events={len(memory_data.get('events', []))}, "
                       f"facts={len(memory_data.get('facts', []))}, "
                       f"relationships={len(memory_data.get('relationships', []))}, "
                       f"hooks={len(memory_data.get('hooks', []))}")
            
            return memory_items
            
        except Exception as e:
            logger.error(f"记忆提取失败 - 章节 {chapter.chapter_num}: {e}")
            return []
    
    def save_memories(self, memories: List[MemoryItem]):
        """
        保存记忆（文件存储和向量存储）
        
        Args:
            memories: 记忆项列表
        """
        if not memories:
            return
        
        # 1. 文件存储（保存为JSON文件）
        self._save_to_file(memories)
        
        # 2. 向量存储（如果向量库可用）
        if self.vector_store.healthcheck():
            for memory in memories:
                try:
                    embedding = self.llm.get_embedding(memory.content)
                    self.vector_store.add_memory(memory, embedding)
                except Exception as e:
                    logger.error(f"向量存储失败 - 记忆项 {memory.id}: {e}")
        else:
            logger.warning("向量库不可用，跳过向量存储")
    
    def _save_to_file(self, memories: List[MemoryItem]):
        """保存记忆到文件"""
        if not memories:
            return
        
        chapter_id = memories[0].chapter_id
        file_path = MEMORIES_DIR / f"{chapter_id:04d}.json"
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # 转换为字典格式（兼容现有格式）
        memory_dict = {
            "chapter": chapter_id,
            "events": [m.content for m in memories if m.type == MemoryType.EVENT],
            "facts": [m.content for m in memories if m.type == MemoryType.FACT],
            "relationships": [m.content for m in memories if m.type == MemoryType.RELATIONSHIP],
            "hooks": [
                {
                    "text": m.content,
                    "status": m.status.value if m.status else "open"
                }
                for m in memories if m.type == MemoryType.HOOK
            ]
        }
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(memory_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"记忆已保存到文件: {file_path}")

