# LLMWriter · 长篇小说的记忆与检索

秦风回到旧宅，收到一封带有残缺家主印的密信。几章之后再写祭城大典，模型怎样知道这条线索还没解开？

LLMWriter 将章节拆成可以查找的记忆，再按当前写作任务组装上下文。使用 Python、Qwen 和 Qdrant。[第一章记忆](memories/0001.json) 和 [第二章记忆](memories/0002.json) 可以直接对照阅读。

## 离线查人物关系和伏笔

[下载项目 ZIP](https://github.com/zhangwen-max/LLMWriter/archive/refs/heads/main.zip)，解压后双击 [memory-review.html](memory-review.html)。选择 `memories` 下的多个 JSON 文件，即可在浏览器里筛选和导出。无需安装 Python 或提供模型密钥，内容不会上传。

| 写作任务 | 输入与筛选 | 两章记录中的实际结果 |
| --- | --- | --- |
| 对照兄弟关系的变化 | 输入 `秦风 秦云`，选「关系」 | 第 1 章表面重逢、彼此猜忌，第 2 章矛盾公开化 |
| 整理与密信有关的线索 | 输入 `密信`，选「标记为 open 的伏笔」 | 找到 3 条记录，包括第 1 章的双生印和第 2 章的子夜警告 |

导出文件保留章节号、文件名和记录索引。工具按关键词和原始状态筛选。后续章节是否已经解释某条伏笔，仍需对照原文确认。

**使用自己的材料**　每章一个 JSON 文件，`chapter` 是正整数，`events`、`facts`、`relationships` 是文本数组，`hooks` 是带 `text` 和 `status` 的对象数组。可参考 [第一章文件](memories/0001.json)。文件格式错误时页面会显示文件名和原因，其余有效章节仍能查询。

## AI 写作流程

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

## 配置 AI 写作环境

建议在独立工作副本中新建 Python 虚拟环境。将 `env.example` 复制为 `.env`，配置自己的模型凭据和 Qdrant 连接。不要提交密钥。

```sh
python -m pip install -r requirements.txt
python -m app --help
```

在空白创作目录的项目副本中运行 `python -m app init` 初始化。写作命令示例为 `python -m app write --chapter 1 --plan plans/ch_0001.json`。写作会调用外部模型并写入文件，可能产生费用，先备份已有章节。

[配置指南](1-前置需求配置指南.md) · [原始设计说明](DESIGN.md) · [命令行实现](app/cli/commands.py)

当前验证覆盖仓库内的章节数据，尚未用大规模样本评估模型生成的一致性。
