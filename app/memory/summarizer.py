"""摘要生成模块"""
import logging
from typing import List, Dict, Any
from app.llm.client import AliLLMClient
from app.storage.files import FileStorage

logger = logging.getLogger(__name__)


class ArcSummarizer:
    """阶段摘要生成器"""
    
    def __init__(self):
        self.llm_client = AliLLMClient()
    
    def summarize(
        self,
        from_chapter: int,
        to_chapter: int,
        arc_name: str,
    ) -> str:
        """
        生成阶段摘要
        
        Args:
            from_chapter: 起始章节
            to_chapter: 结束章节
            arc_name: 阶段名称
        
        Returns:
            摘要文本
        """
        # 读取章节和记忆
        chapters_content = []
        memories_data = []
        
        for chapter_num in range(from_chapter, to_chapter + 1):
            chapter_content = FileStorage.read_chapter(chapter_num)
            if chapter_content:
                chapters_content.append(f"=== 第 {chapter_num} 章 ===\n{chapter_content[:2000]}...")  # 截断以控制 token
            
            memory = FileStorage.read_memory(chapter_num)
            if memory:
                memories_data.append(memory)
        
        # 优先使用记忆数据构建摘要输入
        memory_summary = self._build_memory_summary(memories_data)
        
        system_prompt = """你是一个专业的小说编辑，负责为长篇小说的某个阶段生成摘要。

摘要应该包含：
1. 主要情节线：这个阶段发生了什么核心事件
2. 角色发展：主要角色的成长、变化、关系演变
3. 世界观扩展：新出现的设定、规则、地点
4. 伏笔与线索：埋下的伏笔和已回收的伏笔
5. 关键转折点：重要的剧情转折

摘要应该简洁但完整，便于后续章节创作时参考。"""

        # 构建章节片段文本（避免 f-string 中的问题）
        chapters_text = "\n".join(chapters_content[:5])
        
        user_prompt = f"""请为以下章节范围生成阶段摘要：

阶段名称：{arc_name}
章节范围：第 {from_chapter} 章 至 第 {to_chapter} 章

记忆数据摘要：
{memory_summary}

章节正文片段（参考）：
{chapters_text}

请生成一份结构化的阶段摘要，使用 Markdown 格式。"""

        try:
            summary = self.llm_client.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.5,
                max_tokens=2000,
            )
            
            logger.info(f"生成阶段摘要成功 - {arc_name} ({from_chapter}-{to_chapter})")
            return summary
            
        except Exception as e:
            logger.error(f"摘要生成失败 - {arc_name}: {e}")
            raise
    
    def _build_memory_summary(self, memories: List[Dict[str, Any]]) -> str:
        """从记忆数据构建摘要输入"""
        events = []
        facts = []
        relationships = []
        hooks = []
        
        for mem in memories:
            events.extend(mem.get("events", []))
            facts.extend(mem.get("facts", []))
            relationships.extend(mem.get("relationships", []))
            hooks.extend(mem.get("hooks", []))
        
        summary_parts = []
        if events:
            summary_parts.append(f"关键事件：\n" + "\n".join(f"- {e}" for e in events[:20]))
        if facts:
            summary_parts.append(f"设定/规则：\n" + "\n".join(f"- {f}" for f in facts[:20]))
        if relationships:
            summary_parts.append(f"关系变化：\n" + "\n".join(f"- {r}" for r in relationships[:15]))
        if hooks:
            summary_parts.append(f"伏笔：\n" + "\n".join(f"- {h.get('text', '')} ({h.get('status', 'unknown')})" for h in hooks[:15]))
        
        return "\n\n".join(summary_parts)
    
    def close(self):
        """关闭客户端"""
        self.llm_client.close()

