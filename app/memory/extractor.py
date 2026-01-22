"""记忆提取模块"""
import logging
from typing import Dict, Any, List
from app.llm.client import AliLLMClient
from app.storage.files import FileStorage

logger = logging.getLogger(__name__)


class MemoryExtractor:
    """记忆提取器"""
    
    def __init__(self):
        self.llm_client = AliLLMClient()
    
    def extract(self, chapter_num: int, chapter_content: str) -> Dict[str, Any]:
        """
        从章节正文提取记忆
        
        Returns:
            记忆 JSON 结构：
            {
                "chapter": int,
                "events": [...],
                "facts": [...],
                "relationships": [...],
                "hooks": [...]
            }
        """
        system_prompt = """你是一个专业的文本分析助手，负责从小说章节中提取结构化记忆信息。

你的任务是提取以下四类信息：
1. events（关键事件）：章节中发生的重要事件，每条不超过 80 字
2. facts（设定/规则）：世界观设定、规则、物品、技能限制等
3. relationships（关系变化）：角色之间的关系变化（敌友、信任、把柄、债务等）
4. hooks（伏笔）：埋下的伏笔，包含状态（open/closed）和预计回收窗口

输出必须是严格的 JSON 格式。"""

        user_prompt = f"""请从以下章节正文中提取记忆信息：

章节编号：{chapter_num}

章节正文：
{chapter_content}

请提取并输出 JSON 格式，包含以下字段：
- chapter: 章节编号（整数）
- events: 事件列表，每个事件是字符串，不超过 80 字
- facts: 设定/规则列表，每个事实是字符串
- relationships: 关系变化列表，每个关系是字符串，格式如 "角色A 与 角色B 的关系：xxx"
- hooks: 伏笔列表，每个伏笔是对象，包含：
  - text: 伏笔描述
  - status: "open" 或 "closed"
  - expected_payoff_window: 预计回收窗口（如 "5-10章" 或 "下一阶段"）

示例格式：
{{
  "chapter": {chapter_num},
  "events": ["事件1描述", "事件2描述"],
  "facts": ["设定1", "设定2"],
  "relationships": ["角色A 与 角色B：关系变化描述"],
  "hooks": [
    {{
      "text": "伏笔描述",
      "status": "open",
      "expected_payoff_window": "5-10章"
    }}
  ]
}}"""

        try:
            memory_data = self.llm_client.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.3,
            )
            
            # 验证必需字段
            required_fields = ["chapter", "events", "facts", "relationships", "hooks"]
            for field in required_fields:
                if field not in memory_data:
                    memory_data[field] = [] if field != "chapter" else chapter_num
            
            # 确保 chapter 字段正确
            memory_data["chapter"] = chapter_num
            
            logger.info(f"提取记忆成功 - 章节 {chapter_num}: events={len(memory_data.get('events', []))}, "
                       f"facts={len(memory_data.get('facts', []))}, "
                       f"relationships={len(memory_data.get('relationships', []))}, "
                       f"hooks={len(memory_data.get('hooks', []))}")
            
            return memory_data
            
        except Exception as e:
            logger.error(f"记忆提取失败 - 章节 {chapter_num}: {e}")
            # 返回空结构
            return {
                "chapter": chapter_num,
                "events": [],
                "facts": [],
                "relationships": [],
                "hooks": [],
            }
    
    def close(self):
        """关闭客户端"""
        self.llm_client.close()

