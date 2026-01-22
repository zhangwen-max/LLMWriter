"""CLI 入口"""
import argparse
import logging
import sys
from pathlib import Path
from app.config import config, LOGS_DIR, WORLD_FILE, CHARACTERS_DIR, PLANS_DIR, BACKUPS_DIR
from app.storage.files import FileStorage
from app.writing.generator import ChapterGenerator
from app.writing.reviser import ChapterReviser
from app.memory.extractor import MemoryExtractor
from app.memory.summarizer import ArcSummarizer
from app.validator.consistency import ConsistencyValidator
from app.rag.vector_store import get_vector_store, MemoryItem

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
    
    # 确保目录存在
    config.ensure_directories()
    
    # 创建示例 world.md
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
    
    # 创建示例写作计划
    plan_template = {
        "chapter": 1,
        "title": "可选标题",
        "words": 4000,
        "pov": "第三人称",
        "style": "快节奏、网文化、强钩子",
        "characters": ["角色1", "角色2"],
        "locations": ["地点1"],
        "core_conflict": "核心冲突描述",
        "must_include": ["必须包含的元素"],
        "must_avoid": ["必须避免的元素"],
        "ending_hook": "结尾钩子",
    }
    plan_file = PLANS_DIR / "ch_0001.json"
    if not plan_file.exists():
        import json
        plan_file.write_text(
            json.dumps(plan_template, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        logger.info(f"创建示例文件: {plan_file}")
    
    logger.info("项目初始化完成！")
    logger.info(f"请编辑以下文件：")
    logger.info(f"  - {WORLD_FILE}")
    logger.info(f"  - {CHARACTERS_DIR}/（创建角色卡）")
    logger.info(f"  - {PLANS_DIR}/（创建写作计划）")


def write_chapter(args):
    """
    生成章节的核心函数
    
    这是 write 命令的处理函数，当用户执行：
    python -m app write --chapter 1 --plan plans/ch_0001.json
    时，main() 函数会调用这个函数
    
    Args:
        args: 解析后的命令行参数对象
            - args.chapter: 章节编号（整数）
            - args.plan: 写作计划文件路径（字符串）
            - args.words: 目标字数（整数，可选）
            - args.validate: 是否进行一致性校验（布尔值，可选）
    """
    # ========== 第 1 步：记录开始日志 ==========
    # 使用 logger.info() 记录日志，f-string 格式化字符串
    # 例如：如果 args.chapter = 1，则输出 "开始生成第 1 章..."
    logger.info(f"开始生成第 {args.chapter} 章...")
    
    # ========== 第 2 步：验证配置 ==========
    # 验证配置（检查 API Key 等是否配置正确）
    try:
        # 调用 config.validate() 检查配置是否完整
        # 如果配置有问题（比如缺少 API Key），会抛出 ValueError 异常
        config.validate()
    except ValueError as e:
        # 如果配置错误，记录错误日志并返回，不继续执行
        logger.error(f"配置错误: {e}")
        return
    
    # ========== 第 3 步：读取写作计划 ==========
    # 从文件读取写作计划（JSON 格式）
    try:
        # FileStorage.read_plan() 读取 plans/ 目录下的 JSON 文件
        # args.plan 是文件路径，例如 "plans/ch_0001.json"
        # 返回一个字典，包含章节的写作计划信息
        plan = FileStorage.read_plan(args.plan)
    except FileNotFoundError as e:
        # 如果文件不存在，记录错误日志并返回
        logger.error(f"写作计划不存在: {args.plan}")
        return
    
    # ========== 第 4 步：处理字数参数 ==========
    # 如果用户在命令行指定了 --words 参数，覆盖计划中的字数
    if args.words:
        # 将计划中的 words 字段更新为用户指定的值
        plan["words"] = args.words
    
    # ========== 第 5 步：确保章节号一致 ==========
    # 确保计划中的章节号与命令行参数一致
    plan["chapter"] = args.chapter
    
    # ========== 第 6 步：创建章节生成器 ==========
    # ChapterGenerator 是章节生成的核心类
    # 它会负责读取世界观、角色卡、RAG 检索、构建 Prompt、调用 LLM 等
    generator = ChapterGenerator()
    
    # ========== 第 7 步：生成章节（核心逻辑） ==========
    # 使用 try-except 包裹，以便捕获异常
    try:
        # 调用生成器的 generate() 方法生成章节内容
        # 参数说明：
        #   - chapter_num: 章节编号
        #   - plan: 写作计划（字典）
        #   - words: 目标字数（可选）
        # 返回：生成的章节正文（字符串）
        chapter_content = generator.generate(
            chapter_num=args.chapter,
            plan=plan,
            words=args.words,
        )
        
        # ========== 第 8 步：保存章节到文件 ==========
        # FileStorage.write_chapter() 将章节内容保存到 chapters/ 目录
        # 例如：chapters/0001.md
        # 返回保存的文件路径
        filepath = FileStorage.write_chapter(args.chapter, chapter_content)
        logger.info(f"章节已保存: {filepath}")
        
        # ========== 第 9 步：提取记忆 ==========
        # 从生成的章节中提取结构化记忆（事件、事实、关系、伏笔）
        logger.info("提取记忆...")
        # 创建记忆提取器
        extractor = MemoryExtractor()
        # 调用 extract() 方法提取记忆
        # 返回一个字典，包含 events、facts、relationships、hooks 等字段
        memory_data = extractor.extract(args.chapter, chapter_content)
        # 将记忆保存到 memories/ 目录，例如：memories/0001.json
        memory_path = FileStorage.write_memory(args.chapter, memory_data)
        logger.info(f"记忆已保存: {memory_path}")
        
        # ========== 第 10 步：插入向量库（如果 Qdrant 可用） ==========
        # 如果配置了 Qdrant 向量库，将记忆插入向量库以便后续 RAG 检索
        # get_vector_store() 获取向量库实例（可能是 Qdrant 或本地 fallback）
        vector_store = get_vector_store()
        # healthcheck() 检查向量库是否可用
        if vector_store.healthcheck():
            logger.info("插入向量库...")
            # 创建一个列表，用于存储要插入的记忆项
            memory_items = []
            
            # 遍历记忆数据中的事件（events）
            # memory_data.get("events", []) 表示获取 events 字段，如果不存在则返回空列表
            for event in memory_data.get("events", []):
                # 为每个事件创建一个 MemoryItem 对象
                memory_items.append(
                    MemoryItem(
                        type="event",  # 类型：事件
                        text=event,  # 事件文本
                        chapter=args.chapter,  # 所属章节
                        characters=plan.get("characters", []),  # 涉及角色
                        locations=plan.get("locations", []),  # 涉及地点
                    )
                )
            
            # 遍历记忆数据中的事实（facts）
            for fact in memory_data.get("facts", []):
                memory_items.append(
                    MemoryItem(
                        type="fact",  # 类型：事实/设定
                        text=fact,  # 事实文本
                        chapter=args.chapter,  # 所属章节
                    )
                )
            
            # 遍历记忆数据中的关系（relationships）
            for rel in memory_data.get("relationships", []):
                memory_items.append(
                    MemoryItem(
                        type="relationship",  # 类型：关系
                        text=rel,  # 关系文本
                        chapter=args.chapter,  # 所属章节
                        characters=plan.get("characters", []),  # 涉及角色
                    )
                )
            
            # 遍历记忆数据中的伏笔（hooks）
            for hook in memory_data.get("hooks", []):
                memory_items.append(
                    MemoryItem(
                        type="hook",  # 类型：伏笔
                        text=hook.get("text", ""),  # 伏笔文本（hook 是字典，用 get() 安全获取）
                        chapter=args.chapter,  # 所属章节
                        status=hook.get("status", "open"),  # 伏笔状态（open/closed）
                        characters=plan.get("characters", []),  # 涉及角色
                    )
                )
            
            # 如果有记忆项，批量插入向量库
            if memory_items:
                # upsert() 方法会插入或更新向量库中的记忆
                vector_store.upsert(memory_items)
                logger.info(f"已插入 {len(memory_items)} 条记忆到向量库")
        
        # ========== 第 11 步：可选的一致性校验 ==========
        # 如果用户在命令行使用了 --validate 参数，进行一致性校验
        if args.validate:
            logger.info("进行一致性校验...")
            # 创建一致性校验器
            validator = ConsistencyValidator()
            # 调用 validate() 方法校验章节内容
            # 返回一个字典，包含 warnings、errors、suggestions 等字段
            result = validator.validate(args.chapter, chapter_content)
            
            # 如果有警告，输出警告信息
            if result["warnings"]:
                logger.warning("一致性警告：")
                # 遍历所有警告并输出
                for w in result["warnings"]:
                    logger.warning(f"  - {w}")
            
            # 如果有错误，输出错误信息
            if result["errors"]:
                logger.error("一致性错误：")
                # 遍历所有错误并输出
                for e in result["errors"]:
                    logger.error(f"  - {e}")
            
            # 如果有建议，输出建议信息
            if result["suggestions"]:
                logger.info("建议：")
                # 遍历所有建议并输出
                for s in result["suggestions"]:
                    logger.info(f"  - {s}")
        
        # ========== 第 12 步：关闭资源 ==========
        # 关闭生成器（释放 LLM 客户端等资源）
        generator.close()
        # 关闭提取器（释放 LLM 客户端等资源）
        extractor.close()
        # 如果进行了校验，关闭校验器
        if args.validate:
            validator.close()
        
        # ========== 第 13 步：完成日志 ==========
        logger.info(f"第 {args.chapter} 章生成完成！")
        
    # ========== 异常处理 ==========
    except Exception as e:
        # 如果生成过程中出现任何异常，记录错误日志
        # exc_info=True 表示输出完整的异常堆栈信息
        logger.error(f"生成章节失败: {e}", exc_info=True)
        # 确保关闭生成器，释放资源
        generator.close()
        # 返回，不继续执行
        return


def summarize_arc(args):
    """生成阶段摘要"""
    logger.info(f"生成阶段摘要: {args.arc} (第 {args.from_chapter} - {args.to_chapter} 章)")
    
    try:
        config.validate()
    except ValueError as e:
        logger.error(f"配置错误: {e}")
        return
    
    summarizer = ArcSummarizer()
    try:
        summary = summarizer.summarize(
            from_chapter=args.from_chapter,
            to_chapter=args.to_chapter,
            arc_name=args.arc,
        )
        
        filepath = FileStorage.write_arc_summary(args.arc, summary)
        logger.info(f"阶段摘要已保存: {filepath}")
        
        summarizer.close()
        
    except Exception as e:
        logger.error(f"生成摘要失败: {e}", exc_info=True)
        summarizer.close()
        return


def revise_chapter(args):
    """根据修改意见修订章节"""
    logger.info(f"开始修订第 {args.chapter} 章...")
    
    try:
        config.validate()
    except ValueError as e:
        logger.error(f"配置错误: {e}")
        return
    
    # 读取修改意见
    if args.notes_file:
        # 从文件读取修改意见
        notes_path = Path(args.notes_file)
        if not notes_path.exists():
            logger.error(f"修改意见文件不存在: {args.notes_file}")
            return
        revision_notes = notes_path.read_text(encoding="utf-8")
    elif args.notes:
        # 从命令行参数读取
        revision_notes = args.notes
    else:
        logger.error("请提供修改意见（--notes 或 --notes-file）")
        return
    
    # 修订章节
    reviser = ChapterReviser()
    try:
        revised_content = reviser.revise(
            chapter_num=args.chapter,
            revision_notes=revision_notes,
            preserve_style=not args.no_preserve_style,
        )
        
        # 保存修订后的章节
        filepath = FileStorage.write_chapter(args.chapter, revised_content)
        logger.info(f"修订后的章节已保存: {filepath}")
        
        # 可选：自动更新记忆
        if args.update_memory:
            logger.info("自动更新记忆...")
            extractor = MemoryExtractor()
            memory_data = extractor.extract(args.chapter, revised_content)
            memory_path = FileStorage.write_memory(args.chapter, memory_data)
            logger.info(f"记忆已更新: {memory_path}")
            
            # 更新向量库
            vector_store = get_vector_store()
            if vector_store.healthcheck():
                logger.info("更新向量库...")
                
                # 读取计划（如果有）
                plan = {}
                try:
                    plan_file = PLANS_DIR / f"ch_{args.chapter:04d}.json"
                    if plan_file.exists():
                        import json
                        plan = json.loads(plan_file.read_text(encoding="utf-8"))
                except Exception:
                    pass
                
                memory_items = []
                for event in memory_data.get("events", []):
                    memory_items.append(
                        MemoryItem(
                            type="event",
                            text=event,
                            chapter=args.chapter,
                            characters=plan.get("characters", []),
                            locations=plan.get("locations", []),
                        )
                    )
                for fact in memory_data.get("facts", []):
                    memory_items.append(
                        MemoryItem(
                            type="fact",
                            text=fact,
                            chapter=args.chapter,
                        )
                    )
                for rel in memory_data.get("relationships", []):
                    memory_items.append(
                        MemoryItem(
                            type="relationship",
                            text=rel,
                            chapter=args.chapter,
                            characters=plan.get("characters", []),
                        )
                    )
                for hook in memory_data.get("hooks", []):
                    memory_items.append(
                        MemoryItem(
                            type="hook",
                            text=hook.get("text", ""),
                            chapter=args.chapter,
                            status=hook.get("status", "open"),
                            characters=plan.get("characters", []),
                        )
                    )
                
                if memory_items:
                    vector_store.upsert(memory_items)
                    logger.info(f"已更新向量库: {len(memory_items)} 条记忆")
            
            extractor.close()
        
        reviser.close()
        logger.info(f"第 {args.chapter} 章修订完成！")
        
    except Exception as e:
        logger.error(f"修订章节失败: {e}", exc_info=True)
        reviser.close()
        return


def update_memory(args):
    """重新提取并更新章节记忆（用于润色后）"""
    logger.info(f"重新提取第 {args.chapter} 章的记忆...")
    
    try:
        config.validate()
    except ValueError as e:
        logger.error(f"配置错误: {e}")
        return
    
    # 读取修改后的章节
    chapter_content = FileStorage.read_chapter(args.chapter)
    if not chapter_content:
        logger.error(f"章节 {args.chapter} 不存在，请先生成章节")
        return
    
    # 重新提取记忆
    logger.info("从修改后的章节提取记忆...")
    extractor = MemoryExtractor()
    try:
        memory_data = extractor.extract(args.chapter, chapter_content)
        memory_path = FileStorage.write_memory(args.chapter, memory_data)
        logger.info(f"记忆已更新: {memory_path}")
        
        # 更新向量库
        vector_store = get_vector_store()
        if vector_store.healthcheck():
            logger.info("更新向量库...")
            
            # 读取原始计划（如果有）以获取角色和地点信息
            plan = {}
            try:
                plan_file = PLANS_DIR / f"ch_{args.chapter:04d}.json"
                if plan_file.exists():
                    import json
                    plan = json.loads(plan_file.read_text(encoding="utf-8"))
            except Exception:
                pass
            
            memory_items = []
            for event in memory_data.get("events", []):
                memory_items.append(
                    MemoryItem(
                        type="event",
                        text=event,
                        chapter=args.chapter,
                        characters=plan.get("characters", []),
                        locations=plan.get("locations", []),
                    )
                )
            for fact in memory_data.get("facts", []):
                memory_items.append(
                    MemoryItem(
                        type="fact",
                        text=fact,
                        chapter=args.chapter,
                    )
                )
            for rel in memory_data.get("relationships", []):
                memory_items.append(
                    MemoryItem(
                        type="relationship",
                        text=rel,
                        chapter=args.chapter,
                        characters=plan.get("characters", []),
                    )
                )
            for hook in memory_data.get("hooks", []):
                memory_items.append(
                    MemoryItem(
                        type="hook",
                        text=hook.get("text", ""),
                        chapter=args.chapter,
                        status=hook.get("status", "open"),
                        characters=plan.get("characters", []),
                    )
                )
            
            if memory_items:
                vector_store.upsert(memory_items)
                logger.info(f"已更新向量库: {len(memory_items)} 条记忆")
            else:
                logger.warning("没有提取到记忆，向量库未更新")
        
        extractor.close()
        logger.info(f"第 {args.chapter} 章记忆更新完成！")
        
    except Exception as e:
        logger.error(f"更新记忆失败: {e}", exc_info=True)
        extractor.close()
        return


def restore_chapter(args):
    """恢复章节备份"""
    logger.info(f"恢复第 {args.chapter} 章的备份...")
    
    # 列出所有备份
    backups = FileStorage.list_chapter_backups(args.chapter)
    
    if not backups:
        logger.error(f"第 {args.chapter} 章没有找到备份")
        return
    
    # 如果指定了备份文件
    if args.backup_file:
        backup_path = Path(args.backup_file)
        if not backup_path.exists():
            logger.error(f"备份文件不存在: {args.backup_file}")
            return
        
        if FileStorage.restore_chapter_backup(args.chapter, backup_path):
            logger.info(f"第 {args.chapter} 章已恢复到备份: {backup_path.name}")
            
            # 可选：更新记忆
            if args.update_memory:
                logger.info("更新记忆...")
                extractor = MemoryExtractor()
                chapter_content = FileStorage.read_chapter(args.chapter)
                if chapter_content:
                    memory_data = extractor.extract(args.chapter, chapter_content)
                    FileStorage.write_memory(args.chapter, memory_data)
                    logger.info("记忆已更新")
                extractor.close()
        else:
            logger.error("恢复失败")
        return
    
    # 如果没有指定，使用最新的备份
    latest_backup = backups[0]
    logger.info(f"找到 {len(backups)} 个备份，使用最新的: {latest_backup.name}")
    
    if FileStorage.restore_chapter_backup(args.chapter, latest_backup):
        logger.info(f"第 {args.chapter} 章已恢复到: {latest_backup.name}")
        
        # 可选：更新记忆
        if args.update_memory:
            logger.info("更新记忆...")
            extractor = MemoryExtractor()
            chapter_content = FileStorage.read_chapter(args.chapter)
            if chapter_content:
                memory_data = extractor.extract(args.chapter, chapter_content)
                FileStorage.write_memory(args.chapter, memory_data)
                logger.info("记忆已更新")
            extractor.close()
    else:
        logger.error("恢复失败")


def list_backups(args):
    """列出章节的所有备份"""
    logger.info(f"列出第 {args.chapter} 章的备份...")
    
    backups = FileStorage.list_chapter_backups(args.chapter)
    
    if not backups:
        logger.info(f"第 {args.chapter} 章没有找到备份")
        return
    
    logger.info(f"找到 {len(backups)} 个备份：")
    for i, backup in enumerate(backups, 1):
        # 从文件名提取时间戳
        timestamp = backup.stem.split('_', 1)[1] if '_' in backup.stem else backup.stem
        logger.info(f"  {i}. {backup.name} ({timestamp})")


def delete_chapter(args):
    """删除章节及其相关数据"""
    logger.info(f"删除第 {args.chapter} 章...")
    
    # 确认
    if not args.force:
        confirm = input(f"确定要删除第 {args.chapter} 章吗？这将删除章节文件、记忆文件和向量库数据。输入 'yes' 确认: ")
        if confirm.lower() != 'yes':
            logger.info("已取消删除")
            return
    
    # 删除向量库数据
    vector_store = get_vector_store()
    if vector_store.healthcheck():
        logger.info("删除向量库中的记忆...")
        vector_store.delete_chapter(args.chapter)
    
    # 删除文件
    FileStorage.delete_chapter(
        chapter_num=args.chapter,
        delete_memory=args.delete_memory,
        delete_backup=args.delete_backup,
    )
    
    logger.info(f"第 {args.chapter} 章已删除")


def clear_vector_store(args):
    """清空向量库"""
    logger.warning("准备清空向量库中的所有数据...")
    
    # 确认
    if not args.force:
        confirm = input("确定要清空向量库吗？这将删除所有已存储的记忆向量。输入 'yes' 确认: ")
        if confirm.lower() != 'yes':
            logger.info("已取消清空")
            return
    
    vector_store = get_vector_store()
    if not vector_store.healthcheck():
        logger.error("向量库不可用")
        return
    
    if vector_store.clear_all():
        logger.info("向量库已清空")
    else:
        logger.error("清空向量库失败")


def reindex(args):
    """重建向量库索引"""
    logger.info("开始重建向量库索引...")
    
    try:
        config.validate()
    except ValueError as e:
        logger.error(f"配置错误: {e}")
        return
    
    vector_store = get_vector_store()
    if not vector_store.healthcheck():
        logger.error("向量库不可用")
        return
    
    # 读取所有记忆
    memories = FileStorage.read_all_memories()
    logger.info(f"找到 {len(memories)} 个章节的记忆")
    
    total_items = 0
    for memory in memories:
        chapter_num = memory.get("chapter", 0)
        if chapter_num == 0:
            continue
        
        memory_items = []
        for event in memory.get("events", []):
            memory_items.append(
                MemoryItem(
                    type="event",
                    text=event,
                    chapter=chapter_num,
                )
            )
        for fact in memory.get("facts", []):
            memory_items.append(
                MemoryItem(
                    type="fact",
                    text=fact,
                    chapter=chapter_num,
                )
            )
        for rel in memory.get("relationships", []):
            memory_items.append(
                MemoryItem(
                    type="relationship",
                    text=rel,
                    chapter=chapter_num,
                )
            )
        for hook in memory.get("hooks", []):
            memory_items.append(
                MemoryItem(
                    type="hook",
                    text=hook.get("text", ""),
                    chapter=chapter_num,
                    status=hook.get("status", "open"),
                )
            )
        
        if memory_items:
            vector_store.upsert(memory_items)
            total_items += len(memory_items)
            logger.info(f"已索引第 {chapter_num} 章: {len(memory_items)} 条记忆")
    
    logger.info(f"索引重建完成！共索引 {total_items} 条记忆")


def main():
    """
    主入口函数
    
    这是程序的真正入口点，负责：
    1. 注册所有命令行命令和参数
    2. 解析用户输入的命令行参数
    3. 调用对应的处理函数执行命令
    """
    # ========== 第 1 步：创建命令行参数解析器 ==========
    # ArgumentParser 是 Python 标准库 argparse 的类，用于解析命令行参数
    # description 参数是程序的描述信息，会在帮助信息中显示
    parser = argparse.ArgumentParser(description="网络小说写作系统")
    
    # ========== 第 2 步：创建子命令解析器 ==========
    # add_subparsers() 用于支持多个子命令（如 init、write、summarize 等）
    # dest="command" 表示解析后的命令名会存储在 args.command 中
    # 例如：python -m app write ... 解析后 args.command = "write"
    subparsers = parser.add_subparsers(dest="command", help="命令")
    
    # ========== 注册 "init" 命令 ==========
    # init 命令：初始化项目，创建必要的目录和示例文件
    init_parser = subparsers.add_parser("init", help="初始化项目")
    # set_defaults() 会在解析参数后，将 func=init_project 赋值给 args.func
    # 这样后面就可以通过 args.func(args) 来调用 init_project 函数
    init_parser.set_defaults(func=init_project)
    
    # ========== 注册 "write" 命令 ==========
    # write 命令：生成章节
    write_parser = subparsers.add_parser("write", help="生成章节")
    # --chapter 参数：章节编号，类型是整数，必需参数
    # required=True 表示这个参数是必需的，不提供会报错
    write_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    # --plan 参数：写作计划文件路径，类型是字符串，必需参数
    write_parser.add_argument("--plan", type=str, required=True, help="写作计划文件路径")
    # --words 参数：目标字数，类型是整数，可选参数（没有 required=True）
    write_parser.add_argument("--words", type=int, help="目标字数（覆盖 plan 中的 words）")
    # --validate 参数：开关型参数
    # action="store_true" 表示如果命令行中有这个参数，args.validate 就是 True，否则是 False
    # 这是一个开关型参数，不需要值，例如：--validate
    write_parser.add_argument("--validate", action="store_true", help="生成后进行一致性校验")
    # 设置 write 命令的处理函数为 write_chapter
    write_parser.set_defaults(func=write_chapter)
    
    # ========== 注册 "summarize" 命令 ==========
    # summarize 命令：生成阶段摘要
    summarize_parser = subparsers.add_parser("summarize", help="生成阶段摘要")
    # --from 参数：起始章节
    # dest="from_chapter" 表示解析后存储在 args.from_chapter 中（因为 from 是 Python 关键字）
    summarize_parser.add_argument("--from", dest="from_chapter", type=int, required=True, help="起始章节")
    # --to 参数：结束章节，存储在 args.to_chapter 中
    summarize_parser.add_argument("--to", dest="to_chapter", type=int, required=True, help="结束章节")
    # --arc 参数：阶段名称，字符串类型
    summarize_parser.add_argument("--arc", type=str, required=True, help="阶段名称")
    # 设置处理函数
    summarize_parser.set_defaults(func=summarize_arc)
    
    # ========== 注册 "revise" 命令 ==========
    # revise 命令：根据修改意见修订章节
    revise_parser = subparsers.add_parser("revise", help="根据修改意见修订章节")
    # --chapter 参数：章节编号
    revise_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    # 创建一个互斥参数组
    # 互斥组意味着 --notes 和 --notes-file 只能选一个，不能同时使用
    # required=True 表示必须选其中一个
    revise_group = revise_parser.add_mutually_exclusive_group(required=True)
    # 在互斥组中添加 --notes 参数：直接输入修改意见文本
    revise_group.add_argument("--notes", type=str, help="修改意见（直接输入文本）")
    # 在互斥组中添加 --notes-file 参数：从文件读取修改意见
    revise_group.add_argument("--notes-file", type=str, help="修改意见文件路径")
    # --no-preserve-style 参数：开关型参数，不保持原有风格
    revise_parser.add_argument("--no-preserve-style", action="store_true", help="不保持原有风格")
    # --update-memory 参数：开关型参数，修订后自动更新记忆
    revise_parser.add_argument("--update-memory", action="store_true", help="修订后自动更新记忆")
    # 设置处理函数
    revise_parser.set_defaults(func=revise_chapter)
    
    # ========== 注册 "update-memory" 命令 ==========
    # update-memory 命令：重新提取并更新章节记忆（用于润色后）
    update_memory_parser = subparsers.add_parser("update-memory", help="重新提取并更新章节记忆（用于润色后）")
    # --chapter 参数：章节编号
    update_memory_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    # 设置处理函数
    update_memory_parser.set_defaults(func=update_memory)
    
    # ========== 注册 "restore" 命令 ==========
    # restore 命令：恢复章节备份
    restore_parser = subparsers.add_parser("restore", help="恢复章节备份")
    # --chapter 参数：章节编号
    restore_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    # --backup-file 参数：备份文件路径，可选参数
    restore_parser.add_argument("--backup-file", type=str, help="备份文件路径（可选，默认使用最新的）")
    # --update-memory 参数：开关型参数，恢复后自动更新记忆
    restore_parser.add_argument("--update-memory", action="store_true", help="恢复后自动更新记忆")
    # 设置处理函数
    restore_parser.set_defaults(func=restore_chapter)
    
    # ========== 注册 "list-backups" 命令 ==========
    # list-backups 命令：列出章节的所有备份
    list_backups_parser = subparsers.add_parser("list-backups", help="列出章节的所有备份")
    # --chapter 参数：章节编号
    list_backups_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    # 设置处理函数
    list_backups_parser.set_defaults(func=list_backups)
    
    # ========== 注册 "delete-chapter" 命令 ==========
    # delete-chapter 命令：删除章节及其相关数据
    delete_chapter_parser = subparsers.add_parser("delete-chapter", help="删除章节及其相关数据")
    # --chapter 参数：章节编号
    delete_chapter_parser.add_argument("--chapter", type=int, required=True, help="章节编号")
    # --force 参数：开关型参数，跳过确认
    delete_chapter_parser.add_argument("--force", action="store_true", help="跳过确认")
    # --delete-memory 参数：开关型参数，删除记忆文件
    # default=True 表示如果不指定，默认就是 True
    delete_chapter_parser.add_argument("--delete-memory", action="store_true", default=True, help="删除记忆文件（默认）")
    # --no-delete-memory 参数：与上面的 --delete-memory 互斥
    # dest="delete_memory" 表示会覆盖上面的 delete_memory 属性
    # action="store_false" 表示如果使用这个参数，delete_memory 就是 False
    delete_chapter_parser.add_argument("--no-delete-memory", dest="delete_memory", action="store_false", help="不删除记忆文件")
    # --delete-backup 参数：开关型参数，同时删除备份文件
    delete_chapter_parser.add_argument("--delete-backup", action="store_true", help="同时删除备份文件")
    # 设置处理函数
    delete_chapter_parser.set_defaults(func=delete_chapter)
    
    # ========== 注册 "clear-vector-store" 命令 ==========
    # clear-vector-store 命令：清空向量库中的所有数据
    clear_vector_parser = subparsers.add_parser("clear-vector-store", help="清空向量库中的所有数据")
    # --force 参数：开关型参数，跳过确认
    clear_vector_parser.add_argument("--force", action="store_true", help="跳过确认")
    # 设置处理函数
    clear_vector_parser.set_defaults(func=clear_vector_store)
    
    # ========== 注册 "reindex" 命令 ==========
    # reindex 命令：重建向量库索引
    reindex_parser = subparsers.add_parser("reindex", help="重建向量库索引")
    # 设置处理函数
    reindex_parser.set_defaults(func=reindex)
    
    # ========== 第 3 步：解析命令行参数 ==========
    # parse_args() 会解析用户在命令行输入的所有参数
    # 返回一个对象 args，包含所有解析后的参数值
    # 例如：python -m app write --chapter 1 --plan plans/ch_0001.json
    # 解析后：args.command = "write", args.chapter = 1, args.plan = "plans/ch_0001.json"
    # 同时 args.func 会被设置为 write_chapter（因为 write_parser.set_defaults(func=write_chapter)）
    args = parser.parse_args()
    
    # ========== 第 4 步：检查是否提供了命令 ==========
    # 如果没有提供命令（用户只输入了 python -m app，没有输入子命令）
    if not args.command:
        # 打印帮助信息，告诉用户有哪些命令可用
        parser.print_help()
        # 直接返回，不执行后续代码
        return
    
    # ========== 第 5 步：确保必要的目录存在 ==========
    # 调用 config.ensure_directories() 确保项目所需的所有目录都存在
    # 例如：chapters/、memories/、characters/、plans/ 等目录
    config.ensure_directories()
    # 确保备份目录存在
    # mkdir(parents=True, exist_ok=True) 表示：
    # - parents=True：如果父目录不存在，会自动创建
    # - exist_ok=True：如果目录已存在，不会报错
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    # 确保日志目录下的 prompts 子目录存在
    # LOGS_DIR / "prompts" 是路径拼接，相当于 logs/prompts
    (LOGS_DIR / "prompts").mkdir(parents=True, exist_ok=True)
    
    # ========== 第 6 步：执行对应的命令处理函数 ==========
    # 调用对应的处理函数
    # args.func 是在注册命令时通过 set_defaults(func=函数名) 设置的
    # args 是解析后的参数对象
    # 例如：如果用户输入 write 命令，args.func 就是 write_chapter 函数
    # 所以这里相当于执行：write_chapter(args)
    args.func(args)


if __name__ == "__main__":
    main()

