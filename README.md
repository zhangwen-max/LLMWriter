# 网络小说写作系统

基于 LLM 的长篇小说连续创作系统，支持分层记忆管理和 RAG 检索，确保长期一致性。

## 📚 文档导航

- **👶 新手入门**：请先阅读 [`新手入门指南.md`](新手入门指南.md) - 详细的步骤说明，适合第一次使用
- **📖 运行说明**：查看 [`运行说明.md`](运行说明.md) - 完整的功能说明和常见问题
- **📊 项目总结**：查看 [`项目总结.md`](项目总结.md) - 技术实现和架构说明

## 功能特性

- 📝 **章节生成**：根据写作计划自动生成章节正文（3000-6000字）
- 🧠 **分层记忆**：世界观圣经、角色卡、阶段摘要、最近上下文
- 🔍 **记忆提取**：自动从章节提取事件、事实、关系、伏笔
- 🔎 **RAG 检索**：支持 Qdrant 向量检索 + 本地 fallback
- ✅ **一致性校验**：自动检测与世界观/角色卡的冲突

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填写 Ali API 配置：

```bash
cp .env.example .env
# 编辑 .env 文件，填入 ALI_API_KEY 等配置
```

### 3. 初始化项目

```bash
python -m app init
```

这将创建项目目录结构并生成示例文件。

### 4. 生成章节

```bash
# 生成第 1 章
python -m app write --chapter 1 --plan plans/ch_0001.json

# 指定字数
python -m app write --chapter 2 --words 5000 --plan plans/ch_0002.json
```

### 5. 生成阶段摘要

```bash
# 为第 1-30 章生成摘要
python -m app summarize --from 1 --to 30 --arc arc_01
```

### 6. 启用 Qdrant（可选）

在 `.env` 中配置 QDRANT_URL 和 QDRANT_API_KEY，然后重建索引：

```bash
python -m app reindex
```

## 项目结构

```
FastAPIProject/
├── app/
│   ├── __init__.py
│   ├── config.py              # 配置管理
│   ├── cli.py                 # CLI 入口
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── client.py          # LLM 调用封装
│   │   └── embedding.py       # Embedding 接口
│   ├── storage/
│   │   ├── __init__.py
│   │   └── files.py           # 文件读写
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── extractor.py       # 记忆提取
│   │   └── summarizer.py      # 摘要生成
│   ├── rag/
│   │   ├── __init__.py
│   │   ├── vector_store.py    # 向量库接口
│   │   └── retriever.py       # RAG 检索
│   ├── writing/
│   │   ├── __init__.py
│   │   └── generator.py       # 章节生成
│   └── validator/
│       ├── __init__.py
│       └── consistency.py     # 一致性校验
├── chapters/                  # 章节正文
├── memories/                  # 记忆 JSON
├── arcs/                      # 阶段摘要
├── characters/                # 角色卡
├── plans/                     # 写作计划
├── world.md                   # 世界观圣经
├── requirements.txt
├── .env.example
└── README.md
```

## 写作计划格式

在 `plans/` 目录下创建 JSON 文件，例如 `ch_0001.json`：

```json
{
  "chapter": 1,
  "title": "可选标题",
  "words": 4000,
  "pov": "第三人称",
  "style": "快节奏、网文化、强钩子",
  "characters": ["林烬", "赵衡"],
  "locations": ["青石镇"],
  "core_conflict": "主角被逼到绝境但不爆挂",
  "must_include": ["觉醒契机", "埋一个伏笔：残缺地图"],
  "must_avoid": ["复活", "时间回溯", "突然无敌"],
  "ending_hook": "结尾必须留悬念推动下一章"
}
```

## 注意事项

- Qdrant 配置缺失时会自动使用本地 fallback（最近记忆策略）
- 所有 LLM 调用都会记录日志到 `logs/` 目录
- 建议每 5-10 万字生成一次阶段摘要
- 首次使用前请确保 `world.md` 和角色卡已配置

