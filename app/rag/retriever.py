"""RAG 检索器（根据 plan 检索并压缩事实清单）"""
import logging
from typing import Dict, Any, List
from app.config import config
from app.llm.client import AliLLMClient
from app.rag.vector_store import get_vector_store, MemoryItem

logger = logging.getLogger(__name__)


class RAGRetriever:
    """RAG 检索器"""
    
    def __init__(self):
        self.vector_store = get_vector_store()
        self.llm_client = AliLLMClient()
    
    def retrieve_and_compress(
        self,
        plan: Dict[str, Any],
        current_chapter: int,
    ) -> Dict[str, Any]:
        """
        根据写作计划检索相关记忆，并压缩成事实清单
        
        Returns:
            {
                "must_follow_facts": List[str],
                "open_hooks": List[str],
                "character_state_snapshot": Dict[str, str],
            }
        """
        # 如果生成第1章，没有历史章节，返回空结果
        if current_chapter <= 1:
            logger.info("生成第1章，跳过RAG检索（无历史章节）")
            return {
                "must_follow_facts": [],
                "open_hooks": [],
                "character_state_snapshot": {},
            }
        
        # 多路检索
        characters = plan.get("characters", [])
        locations = plan.get("locations", [])
        conflict = plan.get("core_conflict", "")
        
        logger.info(f"RAG检索开始: 当前章节={current_chapter}, 角色={characters}, 地点={locations}, 冲突='{conflict[:50]}...'")
        
        # 检索策略 1: 人物关系 + 冲突
        query1 = f"{' '.join(characters)} {conflict}"
        logger.info(f"RAG检索策略1: 人物关系+冲突, query='{query1[:100]}...'")
        memories1 = self.vector_store.search(
            query=query1,
            filters={
                "chapter_max": current_chapter - 1,  # 只检索当前章节之前的章节
                "characters": characters,
            },
            top_k=5,
        )
        logger.info(f"RAG检索策略1结果: 返回 {len(memories1)} 条记忆")
        
        # 检索策略 2: 地点/物品设定
        query2 = f"{' '.join(locations)}"
        logger.info(f"RAG检索策略2: 地点/物品设定, query='{query2[:100]}...'")
        memories2 = self.vector_store.search(
            query=query2,
            filters={"chapter_max": current_chapter - 1},  # 只检索当前章节之前的章节
            top_k=5,
        )
        logger.info(f"RAG检索策略2结果: 返回 {len(memories2)} 条记忆")
        
        # 检索策略 3: open hooks
        query3 = f"{' '.join(characters)}"
        logger.info(f"RAG检索策略3: 开放伏笔, query='{query3[:100]}...'")
        memories3 = self.vector_store.search(
            query=query3,
            filters={
                "chapter_max": current_chapter - 1,  # 只检索当前章节之前的章节
                "status": "open",
            },
            top_k=5,
        )
        logger.info(f"RAG检索策略3结果: 返回 {len(memories3)} 条记忆")
        
        # 合并去重
        all_memories = {}
        for mem in memories1 + memories2 + memories3:
            key = f"{mem.chapter}:{mem.type}:{mem.text[:50]}"
            if key not in all_memories:
                all_memories[key] = mem
        
        memory_list = list(all_memories.values())[:config.MAX_RETRIEVED_MEMORIES]
        logger.info(f"RAG检索合并结果: 去重后共 {len(memory_list)} 条记忆（策略1:{len(memories1)}, 策略2:{len(memories2)}, 策略3:{len(memories3)}）")
        
        # 压缩成事实清单
        return self._compress_memories(memory_list, plan)
    
    def _compress_memories(
        self,
        memories: List[MemoryItem],
        plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """使用 LLM 压缩记忆为事实清单"""
        if not memories:
            return {
                "must_follow_facts": [],
                "open_hooks": [],
                "character_state_snapshot": {},
            }
        
        # 构建记忆文本
        memory_texts = []
        for mem in memories:
            memory_texts.append(
                f"[{mem.type}] 第{mem.chapter}章: {mem.text}"
            )
        
        memory_input = "\n".join(memory_texts)
        characters = plan.get("characters", [])
        
        system_prompt = """你是一个专业的小说编辑助手，负责将检索到的记忆条目压缩成简洁的事实清单。

你的任务是：
1. 提取必须遵守的事实（must_follow_facts）：设定、规则、已发生事件
2. 提取开放的伏笔（open_hooks）：状态为 open 的伏笔
3. 提取涉及角色的状态快照（character_state_snapshot）：角色的当前状态、关系、能力等

输出必须是严格的 JSON 格式。"""

        user_prompt = f"""请将以下检索到的记忆条目压缩成事实清单：

涉及角色：{', '.join(characters) if characters else '无'}

记忆条目：
{memory_input}

请输出 JSON 格式：
{{
  "must_follow_facts": ["事实1", "事实2", ...],
  "open_hooks": ["伏笔1", "伏笔2", ...],
  "character_state_snapshot": {{
    "角色名": "状态描述",
    ...
  }}
}}

要求：
- must_follow_facts 总数不超过 {config.MAX_RETRIEVED_MEMORIES} 条
- 每条事实不超过 100 字
- 只包含与当前写作计划相关的内容
- character_state_snapshot 只包含涉及的角色"""

        try:
            result = self.llm_client.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.3,
            )
            
            # 验证和补充
            if "must_follow_facts" not in result:
                result["must_follow_facts"] = []
            if "open_hooks" not in result:
                result["open_hooks"] = []
            if "character_state_snapshot" not in result:
                result["character_state_snapshot"] = {}
            
            logger.info(f"检索并压缩记忆: 输入 {len(memories)} 条，输出 facts={len(result['must_follow_facts'])}, "
                       f"hooks={len(result['open_hooks'])}, characters={len(result['character_state_snapshot'])}")
            
            return result
            
        except Exception as e:
            logger.error(f"记忆压缩失败: {e}")
            # 返回简单版本
            facts = [mem.text for mem in memories if mem.type in ["fact", "event"]]
            hooks = [mem.text for mem in memories if mem.type == "hook" and mem.status == "open"]
            
            return {
                "must_follow_facts": facts[:config.MAX_RETRIEVED_MEMORIES],
                "open_hooks": hooks[:5],
                "character_state_snapshot": {},
            }
    
    def close(self):
        """关闭资源"""
        self.llm_client.close()

