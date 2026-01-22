"""章节生成器"""
import logging
from typing import Dict, Any, Optional, List, Tuple
from app.llm.client import AliLLMClient
from app.storage.files import FileStorage
from app.rag.retriever import RAGRetriever
from app.config import config

logger = logging.getLogger(__name__)


class ChapterGenerator:
    """章节生成器"""
    
    def __init__(self):
        self.llm_client = AliLLMClient()
        self.retriever = RAGRetriever()
    
    def generate(
        self,
        chapter_num: int,
        plan: Dict[str, Any],
        words: Optional[int] = None,
    ) -> str:
        """
        生成章节正文
        
        Args:
            chapter_num: 章节编号
            plan: 写作计划
            words: 目标字数（覆盖 plan 中的 words）
        
        Returns:
            章节正文
        """
        target_words = words or plan.get("words", 4000)
        
        # 1. 读取世界观圣经
        world_content = FileStorage.read_world()
        
        # 2. 读取涉及角色卡
        characters = plan.get("characters", [])
        character_cards = FileStorage.read_characters(characters)
        
        # 3. 读取阶段摘要（最近 1-2 份）
        arc_summaries = FileStorage.read_arc_summaries()
        recent_arcs = arc_summaries[-2:] if len(arc_summaries) >= 2 else arc_summaries
        
        # 4. RAG 检索并压缩事实清单
        rag_result = self.retriever.retrieve_and_compress(plan, chapter_num)
        
        # 5. 读取最近章节的记忆数据（摘要）（排除当前章节）
        recent_memories = FileStorage.read_recent_memories(config.MAX_RECENT_CHAPTERS, exclude_chapter=chapter_num)
        recent_summary = self._summarize_recent_chapters_from_memories(recent_memories)
        
        # 6. 读取上一章的后3000字（不是最新章节，而是上一章）
        last_chapter_content = self._get_last_chapter_tail(chapter_num, 3000)
        
        # 7. 构建 Prompt
        system_prompt, user_prompt = self._build_prompts(
            world_content=world_content,
            character_cards=character_cards,
            arc_summaries=recent_arcs,
            rag_result=rag_result,
            recent_summary=recent_summary,
            last_chapter_tail=last_chapter_content,
            plan=plan,
            target_words=target_words,
        )
        
        # 7. 记录构建的 Prompt（用于调试）
        logger.info(f"准备生成第 {chapter_num} 章，目标字数: {target_words}")
        logger.debug(f"System Prompt 长度: {len(system_prompt)} 字符")
        logger.debug(f"User Prompt 长度: {len(user_prompt)} 字符")
        
        # 7. 生成章节
        try:
            chapter_content = self.llm_client.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.6,
                max_tokens=int(target_words * 2),  # 粗略估算 token 数
            )
            
            logger.info(f"章节生成成功 - 第 {chapter_num} 章，字数约 {len(chapter_content)}")
            
            # 记录生成的章节内容摘要（前500字符）
            logger.debug(f"生成内容预览: {chapter_content[:500]}...")
            
            return chapter_content
            
        except Exception as e:
            logger.error(f"章节生成失败 - 第 {chapter_num} 章: {e}")
            raise
    
    def _build_prompts(
        self,
        world_content: str,
        character_cards: Dict[str, Dict[str, Any]],
        arc_summaries: List[Tuple[str, str]],
        rag_result: Dict[str, Any],
        recent_summary: str,
        last_chapter_tail: str,
        plan: Dict[str, Any],
        target_words: int,
    ) -> tuple[str, str]:
        """构建 Prompt"""
        
        system_prompt = """你是职业网络小说作者，擅长创作长篇连载小说,你的文风类似于网络小说作家天蚕土豆。

核心原则：
1. 必须严格遵守世界观圣经、角色卡、事实清单
2. 禁止吃书：不得否认已发生事件，不得改变已确定设定
3. 保持角色性格一致性，不得出现性格漂移
4. 必须输出两部分：
   第一行输出章节名（标题），格式为：【章节名】
   第二行开始输出正文内容
   禁止输出“创作说明/大纲/分析/注释”
5. 保持热血爽文风格，但必须“张弛有度”：
   - 节奏：紧凑但不赶，每章必须包含【铺垫段 → 冲突段 → 爆发段 → 回收段】四部分
   - 爽点：每章 1 个“主爽点”即可，不允许每段都在打脸/突破
   - 缓冲：每章至少 2 段缓冲段（人物反应、心理活动、环境氛围、信息铺垫）
   - 描写：战斗/对峙要写清楚过程（动作、细节、代价、旁观者反应），不要一句话秒过
   - 对话：允许角色互相试探、嘲讽、压迫、反击，让冲突“演出来”，不要只叙述
   - 章末：必须留悬念，但不要突然硬转折，要自然引出下一章危机或机缘"""

        # 构建用户 Prompt
        prompt_parts = []
        
        # 世界观圣经
        if world_content:
            prompt_parts.append(f"【世界观圣经】\n{world_content[:2000]}...")  # 截断控制 token
        
        # 角色卡
        if character_cards:
            char_texts = []
            for name, card in character_cards.items():
                char_text = f"角色：{name}\n"
                if isinstance(card, dict):
                    # 完整输出角色卡的所有字段
                    char_text += f"姓名：{card.get('name', name)}\n"
                    if card.get('personality'):
                        char_text += f"性格：{card.get('personality')}\n"
                    if card.get('motivation'):
                        char_text += f"动机：{card.get('motivation')}\n"
                    if card.get('abilities'):
                        char_text += f"能力：{card.get('abilities')}\n"
                    if card.get('relationships'):
                        char_text += f"关系：{card.get('relationships')}\n"
                    if card.get('background'):
                        char_text += f"背景：{card.get('background')}\n"
                    if card.get('bottom_line'):
                        char_text += f"底线：{card.get('bottom_line')}\n"
                    # 输出所有其他字段（避免遗漏）
                    for key, value in card.items():
                        if key not in ['name', 'personality', 'motivation', 'abilities', 'relationships', 'background', 'bottom_line']:
                            if value:  # 只输出非空字段
                                char_text += f"{key}：{value}\n"
                else:
                    char_text += str(card)
                char_texts.append(char_text)
            prompt_parts.append("【涉及角色卡】\n" + "\n".join(char_texts))
        else:
            # 如果没有找到角色卡，记录警告
            logger.warning("未找到任何角色卡，角色设定可能不准确")
        
        # 阶段摘要
        if arc_summaries:
            arc_texts = []
            for arc_name, summary in arc_summaries:
                arc_texts.append(f"阶段：{arc_name}\n{summary[:1000]}...")
            prompt_parts.append("【阶段摘要】\n" + "\n".join(arc_texts))
        
        # 事实清单
        facts = rag_result.get("must_follow_facts", [])
        hooks = rag_result.get("open_hooks", [])
        char_snapshot = rag_result.get("character_state_snapshot", {})
        
        if facts or hooks or char_snapshot:
            fact_text = "【必须遵守的事实清单】\n"
            if facts:
                fact_text += "事实：\n" + "\n".join(f"- {f}" for f in facts[:10])
            if hooks:
                fact_text += "\n\n开放伏笔：\n" + "\n".join(f"- {h}" for h in hooks[:5])
            if char_snapshot:
                fact_text += "\n\n角色状态快照：\n"
                for char, state in char_snapshot.items():
                    fact_text += f"- {char}: {state}\n"
            prompt_parts.append(fact_text)
        
        # 最近章节摘要
        if recent_summary:
            prompt_parts.append(f"【最近章节摘要】\n{recent_summary}")
        
        # 上一章结尾（后3000字）
        if last_chapter_tail:
            prompt_parts.append(f"【上一章结尾】\n{last_chapter_tail}")
        
        # 写作计划
        plan_text = f"""【本章写作计划】

目标字数：{target_words} 字
视角：{plan.get('pov', '第三人称')}
风格：{plan.get('style', '')}
涉及角色：{', '.join(plan.get('characters', []))}
地点：{', '.join(plan.get('locations', []))}
核心冲突：{plan.get('core_conflict', '')}
必须包含：{', '.join(plan.get('must_include', []))}
必须避免：{', '.join(plan.get('must_avoid', []))}
结尾钩子：{plan.get('ending_hook', '')}"""
        prompt_parts.append(plan_text)
        
        # 输出要求
        output_requirements = f"""
【输出要求】
1. 字数范围：{int(target_words * 0.8)} - {int(target_words * 1.2)} 字
2. 风格：{plan.get('style', '网文化、快节奏')}
3. 视角：{plan.get('pov', '第三人称')}
4. 段落格式：适当分段，对话清晰
5. 结尾必须：{plan.get('ending_hook', '留悬念推动下一章')}

请开始创作本章正文："""
        prompt_parts.append(output_requirements)
        
        user_prompt = "\n\n".join(prompt_parts)
        
        return system_prompt, user_prompt
    
    def _summarize_recent_chapters_from_memories(self, memories: List[Dict[str, Any]]) -> str:
        """
        从记忆数据生成最近章节摘要
        
        Args:
            memories: 记忆数据列表，每个元素是一个记忆字典
        
        Returns:
            格式化的摘要文本
        """
        if not memories:
            return ""
        
        summaries = []
        for memory in memories:
            chapter_num = memory.get("chapter", 0)
            if not chapter_num:
                continue
            
            # 从记忆数据构建摘要
            memory_summary_parts = []
            
            # 关键事件（最重要）
            events = memory.get("events", [])
            if events:
                memory_summary_parts.append(f"关键事件：{'; '.join(events[:3])}")  # 最多3个事件
            
            # 重要事实
            facts = memory.get("facts", [])
            if facts:
                memory_summary_parts.append(f"重要设定：{'; '.join(facts[:2])}")  # 最多2个事实
            
            # 角色关系变化
            relationships = memory.get("relationships", [])
            if relationships:
                memory_summary_parts.append(f"关系变化：{'; '.join(relationships[:2])}")  # 最多2个关系
            
            # 伏笔
            hooks = memory.get("hooks", [])
            if hooks:
                hook_texts = [h.get("text", "") if isinstance(h, dict) else str(h) for h in hooks[:2]]
                memory_summary_parts.append(f"伏笔：{'; '.join(hook_texts)}")  # 最多2个伏笔
            
            if memory_summary_parts:
                summary = f"第 {chapter_num} 章：【{memory.get('title', '')}】\n" + " | ".join(memory_summary_parts)
                summaries.append(summary)
        
        return "\n\n".join(summaries)
    
    def _get_last_chapter_tail(self, chapter_num: int, tail_length: int = 3000) -> str:
        """
        获取上一章的后N字
        
        Args:
            chapter_num: 当前要生成的章节号
            tail_length: 要截取的字数，默认3000字
        
        Returns:
            上一章的后N字内容，如果上一章不存在或内容不足则返回空字符串
        """
        # 上一章号
        prev_chapter = chapter_num - 1
        
        # 如果生成第1章，没有上一章，返回空字符串
        if prev_chapter < 1:
            return ""
        
        # 读取上一章的完整内容
        prev_chapter_content = FileStorage.read_chapter(prev_chapter)
        if not prev_chapter_content:
            return ""
        
        # 截取后N字
        content_length = len(prev_chapter_content)
        if content_length <= tail_length:
            # 如果章节内容不足N字，返回全部内容
            return prev_chapter_content
        else:
            # 返回后N字
            return prev_chapter_content[-tail_length:]
    
    def close(self):
        """关闭资源"""
        self.llm_client.close()
        self.retriever.close()

