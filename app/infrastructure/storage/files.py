"""文件读写模块"""
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)
from app.core.config import (
    settings,
    config,
    WORLD_FILE,
    CHAPTERS_DIR,
    MEMORIES_DIR,
    ARCS_DIR,
    CHARACTERS_DIR,
    PLANS_DIR,
    BACKUPS_DIR,
)


def _read_text_with_fallback(filepath: Path, default_encoding: str = "utf-8") -> str:
    """读取文本文件，自动尝试多种编码"""
    encodings = [default_encoding, "utf-8-sig", "gbk", "gb2312", "gb18030"]
    
    for encoding in encodings:
        try:
            return filepath.read_text(encoding=encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    
    # 如果所有编码都失败，尝试忽略错误
    try:
        return filepath.read_text(encoding=default_encoding, errors="replace")
    except Exception:
        raise ValueError(f"无法读取文件 {filepath}，编码问题")


class FileStorage:
    """文件存储管理器"""
    
    @staticmethod
    def read_world() -> str:
        """读取世界观圣经"""
        if not WORLD_FILE.exists():
            return ""
        return _read_text_with_fallback(WORLD_FILE)
    
    @staticmethod
    def write_chapter(chapter_num: int, content: str, backup: bool = True) -> Path:
        """保存章节正文"""
        filename = f"{chapter_num:04d}.md"
        filepath = CHAPTERS_DIR / filename
        
        # 备份旧版本（如果存在）
        if backup and filepath.exists():
            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_dir = BACKUPS_DIR / "chapters"
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup_file = backup_dir / f"{chapter_num:04d}_{timestamp}.md"
            backup_file.write_text(filepath.read_text(encoding="utf-8"), encoding="utf-8")
        
        filepath.write_text(content, encoding="utf-8")
        return filepath
    
    @staticmethod
    def read_chapter(chapter_num: int) -> Optional[str]:
        """读取章节正文"""
        filename = f"{chapter_num:04d}.md"
        filepath = CHAPTERS_DIR / filename
        if not filepath.exists():
            return None
        return _read_text_with_fallback(filepath)
    
    @staticmethod
    def read_recent_chapters(count: int) -> List[tuple[int, str]]:
        """
        读取最近 N 章
        
        从最新的章节号开始往前找，返回最近 count 章的内容
        例如：如果有第 1、2、3、4、5 章，count=3，则返回第 3、4、5 章
        """
        chapters = []
        
        # 先找到最新的章节号（从后往前找，找到第一个存在的章节）
        max_chapter = 1
        for chapter_num in range(1000, 0, -1):  # 从 1000 往前找
            content = FileStorage.read_chapter(chapter_num)
            if content:
                max_chapter = chapter_num
                break
        
        # 从最新章往前找 count 章
        chapter_num = max_chapter
        while len(chapters) < count and chapter_num >= 1:
            content = FileStorage.read_chapter(chapter_num)
            if content:
                chapters.append((chapter_num, content))
            chapter_num -= 1
        
        # 按章节号排序（从小到大）
        chapters.sort(key=lambda x: x[0])
        return chapters
    
    @staticmethod
    def write_memory(chapter_num: int, memory_data: Dict[str, Any]) -> Path:
        """保存记忆 JSON"""
        filename = f"{chapter_num:04d}.json"
        filepath = MEMORIES_DIR / filename
        filepath.write_text(
            json.dumps(memory_data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        return filepath
    
    @staticmethod
    def read_memory(chapter_num: int) -> Optional[Dict[str, Any]]:
        """读取记忆 JSON"""
        filename = f"{chapter_num:04d}.json"
        filepath = MEMORIES_DIR / filename
        if not filepath.exists():
            return None
        return json.loads(_read_text_with_fallback(filepath))
    
    @staticmethod
    def read_recent_memories(count: int, exclude_chapter: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        读取最近 N 章的记忆数据（排除指定章节）
        
        从最新的章节号开始往前找，返回最近 count 章的记忆数据
        例如：如果有第 1、2、3、4、5 章的记忆，count=3，exclude_chapter=5，则返回第 2、3、4 章的记忆数据
        
        Args:
            count: 要读取的章节数
            exclude_chapter: 要排除的章节号（例如：当前正在生成的章节）
        
        Returns:
            记忆数据列表，按章节号从小到大排序
        """
        memories = []
        
        # 先找到最新的章节号（从后往前找，找到第一个存在的记忆文件）
        max_chapter = 1
        for chapter_num in range(1000, 0, -1):  # 从 1000 往前找
            memory = FileStorage.read_memory(chapter_num)
            if memory:
                max_chapter = chapter_num
                break
        
        # 从最新章往前找 count 章的记忆数据
        chapter_num = max_chapter
        while len(memories) < count and chapter_num >= 1:
            # 排除指定章节（例如：当前正在生成的章节）
            if exclude_chapter and chapter_num == exclude_chapter:
                chapter_num -= 1
                continue
            
            memory = FileStorage.read_memory(chapter_num)
            if memory:
                memories.append(memory)
            chapter_num -= 1
        
        # 按章节号排序（从小到大）
        memories.sort(key=lambda x: x.get("chapter", 0))
        return memories
    
    @staticmethod
    def read_all_memories() -> List[Dict[str, Any]]:
        """读取所有记忆 JSON"""
        memories = []
        for filepath in sorted(MEMORIES_DIR.glob("*.json")):
            try:
                data = json.loads(_read_text_with_fallback(filepath))
                memories.append(data)
            except Exception:
                continue
        return memories
    
    @staticmethod
    def read_character(name: str) -> Optional[Dict[str, Any]]:
        """读取角色卡（支持中文名和拼音文件名）"""
        # 先尝试直接使用角色名
        filepath = CHARACTERS_DIR / f"{name}.json"
        if filepath.exists():
            return json.loads(_read_text_with_fallback(filepath))
        
        # 如果找不到，尝试查找所有 JSON 文件，匹配角色名
        # 读取文件内容，检查是否有 "name" 字段匹配
        for char_file in CHARACTERS_DIR.glob("*.json"):
            if char_file.name == "template.json":
                continue
            try:
                char_data = json.loads(_read_text_with_fallback(char_file))
                # 检查角色卡中的 name 字段是否匹配
                if char_data.get("name") == name:
                    return char_data
            except Exception:
                continue
        
        # 如果还是找不到，尝试拼音匹配（简单映射）
        # 这里可以扩展更完善的拼音匹配逻辑
        logger.debug(f"未找到角色卡: {name}")
        return None
    
    @staticmethod
    def read_characters(names: List[str]) -> Dict[str, Dict[str, Any]]:
        """批量读取角色卡"""
        characters = {}
        for name in names:
            char = FileStorage.read_character(name)
            if char:
                # 使用角色卡中的 name 字段作为 key（如果存在），否则使用传入的 name
                char_name = char.get("name", name)
                characters[char_name] = char
            else:
                logger.warning(f"角色卡未找到: {name}，将不会包含在 Prompt 中")
        return characters
    
    @staticmethod
    def write_arc_summary(arc_name: str, summary: str) -> Path:
        """保存阶段摘要"""
        filename = f"{arc_name}_summary.md"
        filepath = ARCS_DIR / filename
        filepath.write_text(summary, encoding="utf-8")
        return filepath
    
    @staticmethod
    def read_arc_summaries() -> List[tuple[str, str]]:
        """读取所有阶段摘要（按文件名排序）"""
        summaries = []
        for filepath in sorted(ARCS_DIR.glob("*_summary.md")):
            arc_name = filepath.stem.replace("_summary", "")
            content = _read_text_with_fallback(filepath)
            summaries.append((arc_name, content))
        return summaries
    
    @staticmethod
    def read_plan(plan_path: str) -> Dict[str, Any]:
        """读取写作计划"""
        if Path(plan_path).is_absolute():
            filepath = Path(plan_path)
        else:
            # 如果路径以 plans/ 开头，去掉这个前缀
            if plan_path.startswith("plans/"):
                plan_path = plan_path[6:]  # 去掉 "plans/" 前缀
            filepath = PLANS_DIR / plan_path
        
        if not filepath.exists():
            raise FileNotFoundError(f"写作计划不存在: {plan_path}")
        
        return json.loads(_read_text_with_fallback(filepath))
    
    @staticmethod
    def list_chapter_backups(chapter_num: int) -> List[Path]:
        """列出章节的所有备份"""
        backup_dir = BACKUPS_DIR / "chapters"
        if not backup_dir.exists():
            return []
        
        pattern = f"{chapter_num:04d}_*.md"
        backups = sorted(backup_dir.glob(pattern), reverse=True)
        return backups
    
    @staticmethod
    def restore_chapter_backup(chapter_num: int, backup_file: Path) -> bool:
        """恢复章节备份"""
        try:
            filename = f"{chapter_num:04d}.md"
            filepath = CHAPTERS_DIR / filename
            
            # 读取备份内容
            backup_content = _read_text_with_fallback(backup_file)
            
            # 恢复前再次备份当前版本
            if filepath.exists():
                import datetime
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_dir = BACKUPS_DIR / "chapters"
                backup_dir.mkdir(parents=True, exist_ok=True)
                current_backup = backup_dir / f"{chapter_num:04d}_before_restore_{timestamp}.md"
                current_backup.write_text(filepath.read_text(encoding="utf-8"), encoding="utf-8")
            
            # 恢复备份
            filepath.write_text(backup_content, encoding="utf-8")
            return True
        except Exception as e:
            logger.error(f"恢复备份失败: {e}")
            return False
    
    @staticmethod
    def delete_chapter(chapter_num: int, delete_memory: bool = True, delete_backup: bool = False) -> bool:
        """删除章节及其相关文件"""
        try:
            deleted_files = []
            
            # 删除章节文件
            chapter_file = CHAPTERS_DIR / f"{chapter_num:04d}.md"
            if chapter_file.exists():
                chapter_file.unlink()
                deleted_files.append(f"章节文件: {chapter_file.name}")
            
            # 删除记忆文件
            if delete_memory:
                memory_file = MEMORIES_DIR / f"{chapter_num:04d}.json"
                if memory_file.exists():
                    memory_file.unlink()
                    deleted_files.append(f"记忆文件: {memory_file.name}")
            
            # 删除备份（可选）
            if delete_backup:
                backup_dir = BACKUPS_DIR / "chapters"
                if backup_dir.exists():
                    backups = list(backup_dir.glob(f"{chapter_num:04d}_*.md"))
                    for backup in backups:
                        backup.unlink()
                        deleted_files.append(f"备份文件: {backup.name}")
            
            if deleted_files:
                logger.info(f"已删除章节 {chapter_num} 的相关文件: {', '.join(deleted_files)}")
            else:
                logger.info(f"章节 {chapter_num} 没有找到相关文件")
            
            return True
        except Exception as e:
            logger.error(f"删除章节 {chapter_num} 失败: {e}")
            return False
    
    @staticmethod
    def get_latest_chapter_num() -> int:
        """获取最新章节号"""
        max_num = 0
        for filepath in CHAPTERS_DIR.glob("*.md"):
            try:
                num = int(filepath.stem)
                max_num = max(max_num, num)
            except ValueError:
                continue
        return max_num

