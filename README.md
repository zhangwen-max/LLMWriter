# LLMWriter · 长篇小说的记忆与检索

秦风回到旧宅，收到一封带有残缺家主印的密信。几章之后再写祭城大典，模型怎样知道这条线索还没解开？

LLMWriter 将章节拆成可以查找的记忆，再按当前写作任务组装上下文。使用 Python、Qwen 和 Qdrant。[第一章记忆](memories/0001.json) 和 [第二章记忆](memories/0002.json) 可以直接对照阅读。

```mermaid
flowchart LR
    A[章节计划] --> B[分路检索]
    B --> C[组装上下文]
    C --> D[生成章节]
    D --> E[抽取记忆]
    E --> F[(Qdrant)]
    F --> B
```

## 代码导览

1. [检索服务](app/services/rag_service.py) 将近期事件、世界规则、未解伏笔、人物关系和全局信息分开检索。每路有独立的召回数量限制，结果按记忆 ID 去重。
2. [章节服务](app/services/chapter_service.py) 组织写作流程。需要补充人物或地点时，可从检索服务的 `retrieve_entity_info` 查看实体查询。
3. [记忆服务](app/services/memory_service.py) 处理章节记忆。[向量存储适配器](app/infrastructure/vector_store/qdrant_store.py) 封装向量库操作。

分路检索给较早的伏笔保留了进入上下文的机会。如果抽取阶段漏掉了密信，后续检索也可能找不到它。排查时先看章节记忆，再看查询条件和返回结果。

## 本地开始

建议在独立工作副本中新建 Python 虚拟环境。将 `env.example` 复制为 `.env`，配置自己的模型凭据和 Qdrant 连接。不要提交密钥。

```sh
python -m pip install -r requirements.txt
python -m app --help
```

在空白创作目录的项目副本中运行 `python -m app init` 初始化。写作命令示例为 `python -m app write --chapter 1 --plan plans/ch_0001.json`。写作会调用外部模型并写入文件，可能产生费用，先备份已有章节。

[配置指南](1-前置需求配置指南.md) · [原始设计说明](DESIGN.md) · [命令行实现](app/cli/commands.py)

这是个人创作原型。仓库内的章节和记忆用于解释流程，尚未用大规模样本评估跨章节一致性。
