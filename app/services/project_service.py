"""项目基础服务"""
import os
import logging
from injector import inject
from app.core.config import (
    settings,
    CHAPTERS_DIR,
    MEMORIES_DIR,
    PLANS_DIR,
    CHARACTERS_DIR,
    ARCS_DIR,
    BACKUPS_DIR,
    WORLD_FILE
)
from app.domain.interfaces import IVectorStore
from app.infrastructure.storage.files import FileStorage

logger = logging.getLogger(__name__)


class ProjectService:
    """项目基础服务"""
    
    @inject
    def __init__(self, vector_store: IVectorStore):
        self.vector_store = vector_store
    
    def initialize_project(self):
        """初始化项目：创建目录结构"""
        dirs = [
            CHAPTERS_DIR,
            MEMORIES_DIR,
            PLANS_DIR,
            CHARACTERS_DIR,
            ARCS_DIR,
            BACKUPS_DIR,
        ]
        
        for dir_path in dirs:
            dir_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"创建目录: {dir_path}")
        
        # 创建示例world.md
        if not WORLD_FILE.exists():
            world_template = """# 世界观圣经

## 基础设定

（在此填写世界观基础设定）

## 升级体系

（在此填写升级体系）

## 地理势力

（在此填写地理和势力）

## 禁忌

（在此填写禁忌设定）
"""
            WORLD_FILE.write_text(world_template, encoding="utf-8")
            logger.info(f"创建示例文件: {WORLD_FILE}")
        
        # 创建示例角色卡模板
        char_template = {
            "name": "角色名",
            "personality": "性格描述",
            "motivation": "动机",
            "abilities": "能力",
            "relationships": "关系",
            "bottom_line": "底线/不可违背项",
        }
        template_file = CHARACTERS_DIR / "template.json"
        if not template_file.exists():
            import json
            template_file.write_text(
                json.dumps(char_template, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            logger.info(f"创建示例文件: {template_file}")
        
        logger.info("项目初始化完成！")
    
    def clean_chapter(self, chapter_num: int, delete_memory: bool = True, delete_backup: bool = False):
        """
        清理章节及其关联数据
        
        Args:
            chapter_num: 章节编号
            delete_memory: 是否删除记忆文件（默认True）
            delete_backup: 是否删除备份文件（默认False）
        """
        logger.info(f"开始清理章节 {chapter_num}...")
        
        # 1. 删除向量库中的记忆
        try:
            self.vector_store.delete_chapter_memories(chapter_num)
            logger.info(f"已删除章节 {chapter_num} 在向量库中的记忆")
        except Exception as e:
            logger.warning(f"删除向量库记忆失败: {e}")
        
        # 2. 删除文件（章节文件、记忆文件、备份文件）
        FileStorage.delete_chapter(
            chapter_num=chapter_num,
            delete_memory=delete_memory,
            delete_backup=delete_backup
        )
        
        logger.info(f"章节 {chapter_num} 清理完成")

