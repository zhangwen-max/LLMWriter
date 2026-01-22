"""一致性校验模块"""
import logging
from typing import Dict, Any, List
from app.storage.files import FileStorage
from app.llm.client import AliLLMClient

logger = logging.getLogger(__name__)


class ConsistencyValidator:
    """一致性校验器"""
    
    def __init__(self):
        self.llm_client = AliLLMClient()
    
    def validate(
        self,
        chapter_num: int,
        chapter_content: str,
    ) -> Dict[str, Any]:
        """
        校验章节一致性
        
        Returns:
            {
                "warnings": List[str],
                "errors": List[str],
                "suggestions": List[str],
            }
        """
        # 读取参考数据
        world_content = FileStorage.read_world()
        memory = FileStorage.read_memory(chapter_num)
        
        if not memory:
            return {"warnings": [], "errors": [], "suggestions": []}
        
        # 提取本章涉及的角色
        characters = []
        for rel in memory.get("relationships", []):
            # 简单提取角色名（可根据实际情况优化）
            pass
        
        # 使用 LLM 进行一致性检查
        system_prompt = """你是一个专业的小说编辑，负责检查章节内容的一致性。

你需要检查：
1. 与世界观圣经的冲突
2. 与角色卡不可违背项的冲突
3. 与已有事实（fact）的冲突
4. 角色性格的明显漂移

输出 JSON 格式，包含 warnings（警告）、errors（错误）、suggestions（建议）。"""

        user_prompt = f"""请检查以下章节的一致性：

章节编号：{chapter_num}

章节正文：
{chapter_content[:3000]}...

世界观圣经：
{world_content[:1000]}...

本章提取的记忆：
- 事件：{memory.get('events', [])[:5]}
- 事实：{memory.get('facts', [])[:5]}
- 关系：{memory.get('relationships', [])[:5]}

请输出 JSON：
{{
  "warnings": ["警告1", "警告2"],
  "errors": ["错误1"],
  "suggestions": ["建议1"]
}}"""

        try:
            result = self.llm_client.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.2,
            )
            
            warnings = result.get("warnings", [])
            errors = result.get("errors", [])
            suggestions = result.get("suggestions", [])
            
            logger.info(f"一致性校验完成 - 第 {chapter_num} 章: "
                       f"warnings={len(warnings)}, errors={len(errors)}, suggestions={len(suggestions)}")
            
            return {
                "warnings": warnings,
                "errors": errors,
                "suggestions": suggestions,
            }
            
        except Exception as e:
            logger.error(f"一致性校验失败 - 第 {chapter_num} 章: {e}")
            return {"warnings": [], "errors": [], "suggestions": []}
    
    def close(self):
        """关闭资源"""
        self.llm_client.close()

