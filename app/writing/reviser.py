"""章节修订器（根据修改意见修订章节）"""
import logging
from typing import Optional
from app.llm.client import AliLLMClient
from app.storage.files import FileStorage

logger = logging.getLogger(__name__)


class ChapterReviser:
    """章节修订器"""
    
    def __init__(self):
        self.llm_client = AliLLMClient()
    
    def revise(
        self,
        chapter_num: int,
        revision_notes: str,
        preserve_style: bool = True,
    ) -> str:
        """
        根据修改意见修订章节
        
        Args:
            chapter_num: 章节编号
            revision_notes: 修改意见（用户提供）
            preserve_style: 是否保持原有风格
        
        Returns:
            修订后的章节正文
        """
        # 读取原章节
        original_content = FileStorage.read_chapter(chapter_num)
        if not original_content:
            raise FileNotFoundError(f"章节 {chapter_num} 不存在")
        
        system_prompt = """你是一个专业的小说编辑，擅长根据修改意见修订章节内容。

你的任务是：
1. 仔细阅读原文和修改意见
2. 根据修改意见对章节进行修订
3. 保持章节的整体风格和节奏
4. 确保修改后的内容流畅自然
5. 不要改变修改意见中没有提到的部分

输出修订后的完整章节正文，不要包含解释性文字。"""

        user_prompt = f"""请根据以下修改意见修订第 {chapter_num} 章：

【原文】
{original_content}

【修改意见】
{revision_notes}

【要求】
1. 严格按照修改意见进行修订
2. 保持原文的风格和节奏
3. 确保修改后的内容流畅自然
4. 不要改变修改意见中没有提到的部分
5. 输出完整的修订后章节正文

请开始修订："""

        try:
            revised_content = self.llm_client.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.7,
            )
            
            logger.info(f"章节修订成功 - 第 {chapter_num} 章")
            return revised_content
            
        except Exception as e:
            logger.error(f"章节修订失败 - 第 {chapter_num} 章: {e}")
            raise
    
    def close(self):
        """关闭客户端"""
        self.llm_client.close()

