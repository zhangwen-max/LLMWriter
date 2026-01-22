"""章节生成服务（实现7阶段流水线）"""
import logging
import json
import os
from typing import Optional, Dict, List
from injector import inject
from app.domain.interfaces import ILLMClient
from app.domain.models import (
    Chapter, WritingPlan, IntentDraft, ContextPack, BeatSheet, MemoryItem
)
from app.services.rag_service import RAGService
from app.services.memory_service import MemoryService
from app.core.config import settings, CHAPTERS_DIR
from app.infrastructure.storage.files import FileStorage

logger = logging.getLogger(__name__)


class ChapterService:
    """章节生成服务"""
    
    @inject
    def __init__(
        self,
        llm_client: ILLMClient,
        rag_service: RAGService,
        memory_service: MemoryService
    ):
        self.llm = llm_client
        self.rag = rag_service
        self.memory_service = memory_service
    
    def generate_chapter(
        self,
        chapter_num: int,
        plan: Optional[WritingPlan] = None
    ) -> Chapter:
        """
        生成章节（7阶段流水线）
        
        Args:
            chapter_num: 章节编号
            plan: 写作计划（可选）
        
        Returns:
            生成的章节对象
        """
        logger.info(f"开始生成第 {chapter_num} 章")
        
        # 阶段1：意图构建（Intent Draft）
        intent = self._generate_intent(chapter_num, plan)
        logger.info(f"意图生成完成: {intent.goal}")
        
        # 阶段2：初次RAG检索
        query = f"{intent.goal} {intent.conflict} {' '.join(intent.entities)}"
        retrieved_context = self.rag.retrieve_context(query, chapter_num, intent)
        
        # 阶段3：上下文编排（Context Pack）
        context_pack = self._assemble_context_pack(intent, retrieved_context)
        
        # 阶段4：大纲生成（Beat Sheet）
        beat_sheet = self._generate_beat_sheet(chapter_num, context_pack)
        logger.info(f"Beat Sheet生成完成: {len(beat_sheet.beats)} 个场景")
        
        # 阶段5：实体抽取与二次检索
        new_entities = beat_sheet.new_entities
        if new_entities:
            logger.info(f"发现新实体: {new_entities}，执行二次检索")
            secondary_context = self.rag.retrieve_entity_info(new_entities, chapter_num)
            # 补充到Context Pack
            context_pack.canon_facts.extend([m.content for m in secondary_context])
        
        # 阶段6：正文生成
        draft_content = self._generate_draft(chapter_num, context_pack, beat_sheet, plan)
        logger.info(f"正文生成完成: {len(draft_content)} 字")
        
        # 提取标题（从正文第一行）
        title = self._extract_title(draft_content, chapter_num)
        
        # 创建Chapter对象
        chapter = Chapter(
            chapter_num=chapter_num,
            title=title,
            content=draft_content,
            summary=intent.goal,
            beat_sheet=beat_sheet,
            intent=intent
        )
        
        # 阶段7：记忆写回
        memories = self.memory_service.extract_memories(chapter)
        self.memory_service.save_memories(memories)
        logger.info(f"记忆提取并保存完成: {len(memories)} 条记忆")
        
        # 保存章节文件
        self._save_chapter_file(chapter)
        
        return chapter
    
    def _generate_intent(
        self,
        chapter_num: int,
        plan: Optional[WritingPlan] = None
    ) -> IntentDraft:
        """
        生成写作意图
        
        Args:
            chapter_num: 章节编号
            plan: 写作计划（可选）
        
        Returns:
            写作意图草稿
        """
        # Fallback机制：如果plan为空，根据剧情惯性推导意图
        if not plan:
            logger.info(f"Plan为空，根据剧情惯性推导意图（第{chapter_num}章）")
            # 读取上一章结尾
            last_chapter_tail = self._get_last_chapter_tail(chapter_num, 3000)
            # 读取最近章节摘要
            recent_summaries = self._get_recent_summaries(chapter_num)
            
            prompt = f"""根据以下内容推导第{chapter_num}章的写作意图：

上一章结尾：
{last_chapter_tail[:1000] if last_chapter_tail else "（无上一章）"}

最近章节摘要：
{recent_summaries[:1000] if recent_summaries else "（无历史章节）"}

请输出JSON格式，包含：
- goal: 本章目标
- conflict: 核心冲突
- entities: 预计登场实体列表
- hook_suggestions: 伏笔建议"""
        else:
            # 使用plan生成意图
            prompt = f"""根据以下写作计划生成第{chapter_num}章的写作意图：

计划标题：{plan.title}
计划大纲：{plan.outline}
核心冲突：{plan.core_conflict or '未指定'}
涉及角色：{', '.join(plan.characters) if plan.characters else '未指定'}
涉及地点：{', '.join(plan.locations) if plan.locations else '未指定'}

请输出JSON格式，包含：
- goal: 本章目标
- conflict: 核心冲突
- entities: 预计登场实体列表（从计划中提取）
- hook_suggestions: 伏笔建议（参考计划的ending_hook）"""
        
        system_prompt = """你是一个专业的小说编辑，负责根据写作计划或剧情惯性推导章节的写作意图。"""
        
        return self.llm.generate_json(
            prompt=prompt,
            schema=IntentDraft,
            system_prompt=system_prompt,
            temperature=0.6
        )
    
    def _assemble_context_pack(
        self,
        intent: IntentDraft,
        retrieved: Dict[str, List[MemoryItem]]
    ) -> ContextPack:
        """
        组装上下文包
        
        Args:
            intent: 写作意图
            retrieved: 检索到的记忆项字典
        
        Returns:
            上下文包
        """
        return ContextPack(
            hard_rules=[m.content for m in retrieved.get("world_rules", [])],
            canon_facts=[m.content for m in retrieved.get("global_context", [])],
            open_hooks=retrieved.get("open_hooks", []),
            continuity=[m.content for m in retrieved.get("recent_events", [])],
            writing_intent=intent
        )
    
    def _generate_beat_sheet(
        self,
        chapter_num: int,
        context: ContextPack
    ) -> BeatSheet:
        """
        生成分场景细纲（Beat Sheet）
        
        Args:
            chapter_num: 章节编号
            context: 上下文包
        
        Returns:
            Beat Sheet
        """
        prompt = f"""创建第{chapter_num}章的详细大纲（Beat Sheet）。

意图：
- 目标：{context.writing_intent.goal}
- 冲突：{context.writing_intent.conflict}
- 预计登场实体：{', '.join(context.writing_intent.entities)}

上下文：
- 必须遵守的规则：{chr(10).join(f'- {r}' for r in context.hard_rules[:5])}
- 剧情连续性：{chr(10).join(f'- {c}' for c in context.continuity[:5])}
- 开放伏笔：{chr(10).join(f'- {h.content}' for h in context.open_hooks[:3])}

请输出JSON格式，包含：
- beats: 场景列表（每个场景是一个字符串描述）
- new_entities: 新出现的实体列表（在beats中首次出现的角色/物品/地点）"""
        
        system_prompt = """你是一个专业的小说编辑，负责创建章节的详细场景大纲。"""
        
        return self.llm.generate_json(
            prompt=prompt,
            schema=BeatSheet,
            system_prompt=system_prompt,
            temperature=0.7
        )
    
    def _generate_draft(
        self,
        chapter_num: int,
        context: ContextPack,
        beat_sheet: BeatSheet,
        plan: Optional[WritingPlan] = None
    ) -> str:
        """
        生成正文
        
        Args:
            chapter_num: 章节编号
            context: 上下文包
            beat_sheet: Beat Sheet
            plan: 写作计划（可选）
        
        Returns:
            章节正文
        """
        system_prompt = """你是职业网络小说作者，擅长创作长篇连载小说，你的文风类似于网络小说作家天蚕土豆。

核心原则：
1. 必须严格遵守世界观圣经、角色卡、事实清单
2. 禁止吃书：不得否认已发生事件，不得改变已确定设定
3. 保持角色性格一致性，不得出现性格漂移
4. 必须输出两部分：
   第一行输出章节名（标题），格式为：【章节名】
   第二行开始输出正文内容
   禁止输出"创作说明/大纲/分析/注释"
5. 保持热血爽文风格，但必须"张弛有度"：
   - 节奏：紧凑但不赶，每章必须包含【铺垫段 → 冲突段 → 爆发段 → 回收段】四部分
   - 爽点：每章 1 个"主爽点"即可，不允许每段都在打脸/突破
   - 缓冲：每章至少 2 段缓冲段（人物反应、心理活动、环境氛围、信息铺垫）
   - 描写：战斗/对峙要写清楚过程（动作、细节、代价、旁观者反应），不要一句话秒过
   - 对话：允许角色互相试探、嘲讽、压迫、反击，让冲突"演出来"，不要只叙述
   - 章末：必须留悬念，但不要突然硬转折，要自然引出下一章危机或机缘"""

        target_words = plan.words if plan and plan.words else 4000
        
        prompt = f"""创作第{chapter_num}章的正文内容。

Beat Sheet（场景大纲）：
{chr(10).join(f'{i+1}. {beat}' for i, beat in enumerate(beat_sheet.beats))}

上下文信息：
- 必须遵守的规则：
{chr(10).join(f'  - {r}' for r in context.hard_rules[:10])}

- 既定事实：
{chr(10).join(f'  - {f}' for f in context.canon_facts[:10])}

- 剧情连续性：
{chr(10).join(f'  - {c}' for c in context.continuity[:5])}

- 开放伏笔（需要回收）：
{chr(10).join(f'  - {h.content}' for h in context.open_hooks[:5])}

写作要求：
- 目标字数：{target_words} 字（范围：{int(target_words * 0.8)} - {int(target_words * 1.2)} 字）
- 视角：{plan.pov if plan and plan.pov else '第三人称'}
- 风格：{plan.style if plan and plan.style else '网文化、快节奏'}
- 结尾必须：{plan.ending_hook if plan and plan.ending_hook else '留悬念推动下一章'}

请开始创作本章正文："""
        
        return self.llm.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.6,
            max_tokens=int(target_words * 2)  # 粗略估算token数
        )
    
    def _extract_title(self, content: str, chapter_num: int) -> str:
        """从正文提取标题"""
        # 尝试从第一行提取标题（格式：【章节名】）
        lines = content.strip().split('\n')
        if lines and lines[0].startswith('【') and lines[0].endswith('】'):
            title = lines[0].strip('【】')
            return title
        # 否则使用默认标题
        return f"第{chapter_num}章"
    
    def _get_last_chapter_tail(self, chapter_num: int, tail_length: int = 3000) -> str:
        """获取上一章的后N字"""
        prev_chapter = chapter_num - 1
        if prev_chapter < 1:
            return ""
        
        prev_content = FileStorage.read_chapter(prev_chapter)
        if not prev_content:
            return ""
        
        if len(prev_content) <= tail_length:
            return prev_content
        else:
            return prev_content[-tail_length:]
    
    def _get_recent_summaries(self, chapter_num: int) -> str:
        """获取最近章节摘要"""
        # 读取最近章节的记忆数据
        recent_memories = FileStorage.read_recent_memories(
            settings.MAX_RECENT_CHAPTERS,
            exclude_chapter=chapter_num
        )
        
        summaries = []
        for memory in recent_memories:
            chapter_num_mem = memory.get("chapter", 0)
            if not chapter_num_mem:
                continue
            
            memory_summary_parts = []
            
            events = memory.get("events", [])
            if events:
                memory_summary_parts.append(f"关键事件：{'; '.join(events[:3])}")
            
            facts = memory.get("facts", [])
            if facts:
                memory_summary_parts.append(f"重要设定：{'; '.join(facts[:2])}")
            
            relationships = memory.get("relationships", [])
            if relationships:
                memory_summary_parts.append(f"关系变化：{'; '.join(relationships[:2])}")
            
            hooks = memory.get("hooks", [])
            if hooks:
                hook_texts = [h.get("text", "") if isinstance(h, dict) else str(h) for h in hooks[:2]]
                memory_summary_parts.append(f"伏笔：{'; '.join(hook_texts)}")
            
            if memory_summary_parts:
                summary = f"第 {chapter_num_mem} 章：【{memory.get('title', '')}】\n" + " | ".join(memory_summary_parts)
                summaries.append(summary)
        
        return "\n\n".join(summaries)
    
    def _save_chapter_file(self, chapter: Chapter):
        """保存章节文件"""
        file_path = CHAPTERS_DIR / f"{chapter.chapter_num:04d}.md"
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        content = f"# {chapter.title}\n\n{chapter.content}"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        
        logger.info(f"章节已保存: {file_path}")

