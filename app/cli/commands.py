"""CLI命令处理（重构后，调用Service层）"""
import argparse
import logging
import sys
import json
from pathlib import Path
from app.core.config import settings, LOGS_DIR
from app.core.container import container
from app.services.chapter_service import ChapterService
from app.services.project_service import ProjectService
from app.services.memory_service import MemoryService
from app.domain.models import WritingPlan
from app.infrastructure.storage.files import FileStorage

# 确保日志目录存在
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / "app.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)

logger = logging.getLogger(__name__)


def init_project(args):
    """初始化项目"""
    logger.info("初始化项目...")
    
    project_service = container.get(ProjectService)
    project_service.initialize_project()
    
    logger.info("项目初始化完成！")


def write_chapter(args):
    """生成章节"""
    logger.info(f"开始生成第 {args.chapter} 章...")
    
    # 验证配置
    try:
        settings.validate()
    except ValueError as e:
        logger.error(f"配置错误: {e}")
        return
    
    # 读取写作计划
    plan_dict = None
    if args.plan:
        try:
            plan_dict = FileStorage.read_plan(args.plan)
        except FileNotFoundError:
            logger.error(f"写作计划不存在: {args.plan}")
            return
    
    # 转换为WritingPlan对象
    plan = None
    if plan_dict:
        plan = WritingPlan(
            title=plan_dict.get("title", ""),
            outline=plan_dict.get("outline", plan_dict.get("core_conflict", "")),
            words=args.words or plan_dict.get("words"),
            pov=plan_dict.get("pov"),
            style=plan_dict.get("style"),
            characters=plan_dict.get("characters", []),
            locations=plan_dict.get("locations", []),
            core_conflict=plan_dict.get("core_conflict"),
            must_include=plan_dict.get("must_include", []),
            must_avoid=plan_dict.get("must_avoid", []),
            ending_hook=plan_dict.get("ending_hook")
        )
    
    # 从容器获取ChapterService
    chapter_service = container.get(ChapterService)
    
    try:
        # 调用Service层生成章节
        chapter = chapter_service.generate_chapter(
            chapter_num=args.chapter,
            plan=plan
        )
        
        logger.info(f"第 {args.chapter} 章生成完成！")
        logger.info(f"标题: {chapter.title}")
        logger.info(f"内容长度: {len(chapter.content)} 字")
        
        # 可选：一致性校验
        if args.validate:
            logger.info("进行一致性校验...")
            # TODO: 实现一致性校验
            pass
        
    except Exception as e:
        logger.error(f"生成章节失败: {e}", exc_info=True)
        return


def delete_chapter(args):
    """删除章节及其相关数据"""
    logger.info(f"准备删除第 {args.chapter} 章...")
    
    # 确认
    if not args.force:
        confirm = input(f"确定要删除第 {args.chapter} 章吗？这将删除章节文件、记忆文件和向量库数据。输入 'yes' 确认: ")
        if confirm.lower() != 'yes':
            logger.info("已取消删除")
            return
    
    # 从容器获取ProjectService
    project_service = container.get(ProjectService)
    
    try:
        project_service.clean_chapter(
            chapter_num=args.chapter,
            delete_memory=args.delete_memory,
            delete_backup=args.delete_backup
        )
        logger.info(f"第 {args.chapter} 章已删除")
    except Exception as e:
        logger.error(f"删除章节失败: {e}", exc_info=True)
        return


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(description="网络小说写作系统")
    subparsers = parser.add_subparsers(dest="command", help="命令")
    
    # init命令
    init_parser = subparsers.add_parser("init", help="初始化项目")
    init_parser.set_defaults(func=init_project)
    
    # write命令
    write_parser = subparsers.add_parser("write", help="生成章节")
    write_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    write_parser.add_argument("--plan", type=str, help="写作计划文件路径（可选）")
    write_parser.add_argument("--words", type=int, help="目标字数（覆盖plan中的words）")
    write_parser.add_argument("--validate", action="store_true", help="生成后进行一致性校验")
    write_parser.set_defaults(func=write_chapter)
    
    # delete-chapter命令
    delete_parser = subparsers.add_parser("delete-chapter", help="删除章节及其相关数据")
    delete_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    delete_parser.add_argument("--force", action="store_true", help="跳过确认")
    delete_parser.add_argument("--delete-memory", action="store_true", default=True, help="删除记忆文件（默认）")
    delete_parser.add_argument("--no-delete-memory", dest="delete_memory", action="store_false", help="不删除记忆文件")
    delete_parser.add_argument("--delete-backup", action="store_true", help="同时删除备份文件")
    delete_parser.set_defaults(func=delete_chapter)
    
    # 解析参数
    args = parser.parse_args()
    
    # 检查是否提供了命令
    if not args.command:
        parser.print_help()
        return
    
    # 确保必要的目录存在
    settings.ensure_directories()
    
    # 执行对应的命令处理函数
    args.func(args)


if __name__ == "__main__":
    main()

