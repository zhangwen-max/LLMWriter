"""配置管理模块"""
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# 数据目录
CHAPTERS_DIR = PROJECT_ROOT / "chapters"
MEMORIES_DIR = PROJECT_ROOT / "memories"
ARCS_DIR = PROJECT_ROOT / "arcs"
CHARACTERS_DIR = PROJECT_ROOT / "characters"
PLANS_DIR = PROJECT_ROOT / "plans"
LOGS_DIR = PROJECT_ROOT / "logs"
BACKUPS_DIR = PROJECT_ROOT / "backups"
WORLD_FILE = PROJECT_ROOT / "world.md"


class Config:
    """系统配置"""
    
    # Ali API 配置（必须）
    ALI_API_KEY: str = os.getenv("ALI_API_KEY", "")
    ALI_BASE_URL: str = os.getenv("ALI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    ALI_CHAT_MODEL: str = os.getenv("ALI_CHAT_MODEL", "qwen-plus")
    ALI_EMBEDDING_MODEL: str = os.getenv("ALI_EMBEDDING_MODEL", "text-embedding-v2")
    
    # Qdrant 配置（可选）
    QDRANT_URL: Optional[str] = os.getenv("QDRANT_URL") or None
    QDRANT_API_KEY: Optional[str] = os.getenv("QDRANT_API_KEY") or None
    QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "novel_memory")
    
    # 系统配置
    MAX_RECENT_CHAPTERS: int = int(os.getenv("MAX_RECENT_CHAPTERS", "3"))
    MAX_RETRIEVED_MEMORIES: int = int(os.getenv("MAX_RETRIEVED_MEMORIES", "15"))
    MAX_FACT_LIST_WORDS: int = int(os.getenv("MAX_FACT_LIST_WORDS", "600"))
    SUMMARY_ARC_SIZE: int = int(os.getenv("SUMMARY_ARC_SIZE", "100000"))
    
    @classmethod
    def validate(cls) -> bool:
        """验证必须的配置项"""
        if not cls.ALI_API_KEY:
            raise ValueError("ALI_API_KEY 未配置，请在 .env 文件中设置")
        return True
    
    @classmethod
    def is_qdrant_available(cls) -> bool:
        """检查 Qdrant 是否可用"""
        return bool(cls.QDRANT_URL and cls.QDRANT_API_KEY)
    
    @classmethod
    def ensure_directories(cls):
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
config = Config()

