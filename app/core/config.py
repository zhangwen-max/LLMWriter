"""配置管理模块"""
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from pydantic_settings import BaseSettings

# 加载 .env 文件
load_dotenv()

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent.parent

# 数据目录
CHAPTERS_DIR = PROJECT_ROOT / "chapters"
MEMORIES_DIR = PROJECT_ROOT / "memories"
ARCS_DIR = PROJECT_ROOT / "arcs"
CHARACTERS_DIR = PROJECT_ROOT / "characters"
PLANS_DIR = PROJECT_ROOT / "plans"
LOGS_DIR = PROJECT_ROOT / "logs"
BACKUPS_DIR = PROJECT_ROOT / "backups"
WORLD_FILE = PROJECT_ROOT / "world.md"


class Settings(BaseSettings):
    """系统配置"""
    
    # Ali API 配置（必须）
    # 支持 DASHSCOPE_API_KEY 和 ALI_API_KEY 两种命名（优先使用 DASHSCOPE_API_KEY）
    ALI_API_KEY: str = os.getenv("DASHSCOPE_API_KEY") or os.getenv("ALI_API_KEY", "")
    ALI_BASE_URL: str = os.getenv("ALI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    # 支持 LLM_MODEL 和 ALI_CHAT_MODEL 两种命名（优先使用 LLM_MODEL）
    ALI_CHAT_MODEL: str = os.getenv("LLM_MODEL") or os.getenv("ALI_CHAT_MODEL", "qwen-plus")
    # 支持 EMBEDDING_MODEL 和 ALI_EMBEDDING_MODEL 两种命名（优先使用 EMBEDDING_MODEL）
    ALI_EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL") or os.getenv("ALI_EMBEDDING_MODEL", "text-embedding-v2")
    
    # Qdrant 配置（可选）
    QDRANT_URL: Optional[str] = os.getenv("QDRANT_URL") or None
    QDRANT_API_KEY: Optional[str] = os.getenv("QDRANT_API_KEY") or None
    QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "novel_memory")
    
    # 系统配置
    MAX_RECENT_CHAPTERS: int = int(os.getenv("MAX_RECENT_CHAPTERS", "3"))
    MAX_RETRIEVED_MEMORIES: int = int(os.getenv("MAX_RETRIEVED_MEMORIES", "15"))
    MAX_FACT_LIST_WORDS: int = int(os.getenv("MAX_FACT_LIST_WORDS", "600"))
    SUMMARY_ARC_SIZE: int = int(os.getenv("SUMMARY_ARC_SIZE", "100000"))
    
    # RAG检索配置（新增）
    RAG_RECENT_CONTEXT_CHAPTERS: int = int(os.getenv("RAG_RECENT_CONTEXT_CHAPTERS", "10"))  # 近期承接通道：近10章
    RAG_RECENT_EVENTS_TOP_K: int = int(os.getenv("RAG_RECENT_EVENTS_TOP_K", "12"))  # 近期承接通道TopK
    RAG_WORLD_RULES_TOP_K: int = int(os.getenv("RAG_WORLD_RULES_TOP_K", "8"))  # 世界规则通道TopK
    RAG_OPEN_HOOKS_TOP_K: int = int(os.getenv("RAG_OPEN_HOOKS_TOP_K", "12"))  # 开放伏笔通道TopK
    RAG_RELATIONSHIPS_TOP_K: int = int(os.getenv("RAG_RELATIONSHIPS_TOP_K", "15"))  # 角色关系通道TopK
    RAG_GLOBAL_FALLBACK_TOP_K: int = int(os.getenv("RAG_GLOBAL_FALLBACK_TOP_K", "30"))  # 全局兜底通道TopK
    RAG_SECONDARY_RETRIEVAL_TOP_K: int = int(os.getenv("RAG_SECONDARY_RETRIEVAL_TOP_K", "20"))  # 二次检索TopK
    
    class Config:
        env_file = ".env"
        extra = "ignore"
    
    def validate(self) -> bool:
        """验证必须的配置项"""
        if not self.ALI_API_KEY:
            raise ValueError("ALI_API_KEY 未配置，请在 .env 文件中设置")
        return True
    
    def is_qdrant_available(self) -> bool:
        """检查 Qdrant 是否可用"""
        return bool(self.QDRANT_URL and self.QDRANT_API_KEY)
    
    def ensure_directories(self):
        """确保所有必要的目录存在"""
        dirs = [
            CHAPTERS_DIR,
            MEMORIES_DIR,
            ARCS_DIR,
            CHARACTERS_DIR,
            PLANS_DIR,
            LOGS_DIR,
            BACKUPS_DIR,
        ]
        for dir_path in dirs:
            dir_path.mkdir(parents=True, exist_ok=True)


# 全局配置实例
settings = Settings()

# 向后兼容：保留旧的config对象
config = Settings()

