"""Domain层：数据模型定义"""
from typing import List, Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field


class MemoryType(str, Enum):
    """记忆类型枚举"""
    EVENT = "event"
    FACT = "fact"
    RELATIONSHIP = "relationship"
    HOOK = "hook"
    WORLD_RULE = "world_rule"


class HookStatus(str, Enum):
    """伏笔状态枚举"""
    OPEN = "open"
    CLOSED = "closed"


class MemoryItem(BaseModel):
    """记忆项数据模型"""
    id: Optional[str] = None
    type: MemoryType
    content: str
    chapter_id: int
    entities: List[str] = Field(default_factory=list)
    importance: int = Field(ge=1, le=5, default=3)
    status: Optional[HookStatus] = None  # 仅Hook类型使用
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IntentDraft(BaseModel):
    """写作意图草稿"""
    goal: str  # 本章目标
    conflict: str  # 核心冲突
    entities: List[str]  # 预计登场实体
    hook_suggestions: str  # 伏笔建议


class Hook(BaseModel):
    """伏笔模型"""
    content: str
    status: HookStatus


class ContextPack(BaseModel):
    """上下文包"""
    hard_rules: List[str]  # 必须遵守的规则
    canon_facts: List[str]  # 既定事实
    open_hooks: List[MemoryItem]  # 待回收伏笔（使用MemoryItem保持上下文）
    continuity: List[str]  # 剧情连贯性信息
    writing_intent: IntentDraft  # 写作意图


class BeatSheet(BaseModel):
    """分场景细纲"""
    beats: List[str]  # 分场景细纲
    new_entities: List[str] = Field(default_factory=list)  # 新出现的实体


class Chapter(BaseModel):
    """章节模型"""
    chapter_num: int
    title: str
    content: str
    summary: str
    beat_sheet: Optional[BeatSheet] = None
    intent: Optional[IntentDraft] = None


class WritingPlan(BaseModel):
    """写作计划模型"""
    title: str
    outline: str
    # 其他可选字段（从现有plan字典结构映射）
    words: Optional[int] = None
    pov: Optional[str] = None  # 视角
    style: Optional[str] = None  # 风格
    characters: List[str] = Field(default_factory=list)  # 涉及角色
    locations: List[str] = Field(default_factory=list)  # 涉及地点
    core_conflict: Optional[str] = None  # 核心冲突
    must_include: List[str] = Field(default_factory=list)  # 必须包含的元素
    must_avoid: List[str] = Field(default_factory=list)  # 必须避免的元素
    ending_hook: Optional[str] = None  # 结尾钩子

