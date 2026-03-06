## RAG 文档上传与存储扩展计划

在现有 Agent Demo（RAG + 工具调用）基础上，扩展文档上传与存储能力，先以脚本形式实现，后续演进为 API 接口。

### 存储与检索策略（已确定）

- **混合存储**：**文件系统 + MongoDB**
  - **MongoDB**：存放文档的**元数据索引**（如 `doc_id`、文件名、类型、大小、上传时间等）以及**文本总结字段**（summary），便于列表、筛选与预览；**不**在 MongoDB 中存文件二进制。
  - **文件系统**：实际文档文件落盘到静态目录（如 `docs/raw/{date}/{uuid}_{filename}`），通过元数据中的路径引用。
- **后期扩展**：计划引入 **Elasticsearch** 辅助文档搜索（关键词、全文检索），与现有向量检索（RAG）配合使用。

---

## 步骤 1：梳理现有项目结构与 RAG 流程 ✅

- **目标**：明确当前项目中 RAG 的实现位置、依赖项和扩展点，避免新能力与旧逻辑冲突。
- **子任务**：
  - **识别入口文件与主要模块**：如 `main.py` 中现有的 RAG 流程（检索、召回、Agent 调用）以及向量模型加载逻辑。
  - **确认依赖环境**：当前使用的 LLM SDK（如 DashScope）、向量模型、向量检索方式、配置管理方式（env / config）。
  - **找出合适的扩展点**：决定上传/解析脚本的放置位置（如 `scripts/` 目录或根目录下独立脚本），并与现有 RAG 流程解耦。
- **验收标准**：
  - 有一份简要说明（可以是本文件内一小节注释），描述：
    - RAG 当前请求流转路径（从输入到检索到生成）。
    - 计划新增的“文档上传脚本/接口”将挂在哪一层（工具层 / 服务层 / API 层）。

### 步骤一梳理结果（验收说明）

#### 1. 入口文件与主要模块

| 文件/模块 | 职责 |
|-----------|------|
| **`main.py`** | 唯一入口。内嵌：向量模型加载、知识库定义、工具注册、RAG 检索函数、Agent 主循环。无独立 embedding/retrieval/knowledge 模块，全部在同一文件。 |
| **`download_modal.py`** | 从 ModelScope 下载 bge-small-zh-v1.5 到本地 `./models`，可选执行。 |

- **向量模型加载**：在 `main.py` 开头通过 `SentenceTransformer(_MODEL_DIR)` 加载，`_MODEL_DIR = "models/AI-ModelScope/bge-small-zh-v1___5"`。
- **知识库**：当前为内存中的常量列表 `KNOWLEDGE_DOCS`（4 条 FAQ），启动时一次性 `embedder.encode(KNOWLEDGE_DOCS)` 得到 `doc_vectors`，无持久化、无外部数据源。
- **RAG 检索**：`retrieve_from_knowledge(query, top_k=2, threshold=0.5)`：对 query 编码 → 与 `doc_vectors` 做余弦相似度 → 取 top-k 并过滤低于阈值 → 返回匹配的原文片段。
- **Agent 调用**：`run_agent(user_input)` 内先做 RAG 检索，再拼 system prompt，调用 `dashscope.Generation.call(model="qwen-max", messages=..., tools=...)`，若有 `tool_calls` 则执行工具后再次调用得到最终回复。

#### 2. 依赖环境

| 类别 | 当前实现 |
|------|----------|
| **LLM SDK** | **DashScope**（`dashscope`），`Generation.call`，模型为 `qwen-max`。 |
| **向量模型** | 本地 **sentence-transformers**，模型 **bge-small-zh-v1.5**（路径 `models/AI-ModelScope/bge-small-zh-v1___5`）。 |
| **向量检索** | 内存内 NumPy：`np.dot(doc_vectors, query_vec.T)` 余弦相似度，无向量数据库。 |
| **配置管理** | API Key：代码内 `dashscope.api_key = "sk-..."` 或环境变量 `DASHSCOPE_API_KEY`；项目根目录有 `.env.example`（为 OpenAI 风格），`main.py` 未使用 dotenv。无独立 config 文件。 |

**依赖包**（实际使用）：`dashscope`、`sentence-transformers`、`numpy`；`requirements.txt` 中仅列有 `openai`、`python-dotenv`，与 README 描述不一致，后续可统一。

#### 3. 扩展点与脚本放置

- **扩展点**：当前 RAG 数据源是写死的 `KNOWLEDGE_DOCS`。文档上传与存储**不直接改** `main.py` 的检索逻辑，而是：先通过「上传脚本 → 文件系统 + MongoDB 元数据」落盘并建索引，后续再通过解析/分片/向量化写入向量库，最终由 RAG 从向量库召回（届时再改或抽象 `retrieve_from_knowledge` 的数据来源）。上传与现有 RAG 流程**解耦**，仅负责“写入存储与元数据”。
- **脚本放置建议**：在项目根下新建 **`scripts/`** 目录，将上传脚本放在 **`scripts/upload_doc.py`**、`scripts/parse_and_chunk.py` 等。

#### 4. RAG 请求流转路径（当前）

```
用户输入 (user_input)
    ↓
run_agent(user_input)
    ↓
retrieve_from_knowledge(user_input)  ← 用 embedder 编码 query，与内存 doc_vectors 做余弦相似度，返回 top-k 条 KNOWLEDGE_DOCS 片段
    ↓
构造 messages：若 retrieved_docs 非空，则 system_prompt = "参考资料：\n" + context；否则仅 user message
    ↓
dashscope.Generation.call(model="qwen-max", messages=messages, tools=tools)
    ↓
若存在 tool_calls → 执行 TOOLS 中对应函数 → 追加 tool 结果到 messages → 再次 Generation.call 取最终回复
    ↓
返回最终 answer 文本
```

#### 5. 文档上传脚本/接口将挂载的层级

- **文档上传脚本（当前步骤）**：挂在 **服务层（Storage Service）**。脚本调用“混合存储服务”（文件系统 + MongoDB 元数据），不直接改 Agent 或 RAG 检索代码；RAG 仍从现有内存知识库读取，待后续接入向量库后再改为从向量库检索。
- **未来 API 化**：上传接口（如 `POST /api/docs/upload`）将挂在 **API 层**，内部仍调用同一套 Storage Service；列表/查询文档等也可在 API 层调用存储服务与（后续）ES。即：**脚本/API 为入口，Storage Service 为统一服务层。**

#### 6. 建议补充的文件结构（占位，后续逐步实现）

> 目的：把“RAG/工具调用 demo（`main.py`）”与“文档上传/存储/解析/向量化能力”解耦，避免步骤 2–5 引入代码后 `main.py` 继续膨胀。

```
agent/
├─ main.py                         # 现有入口：内存知识库 RAG + DashScope tools
├─ download_modal.py               # 可选：下载本地 bge 模型
├─ requirements.txt                # 依赖（后续会与实际使用对齐）
├─ .env.example                    # 示例环境变量（后续会扩展 Mongo/存储路径配置）
├─ scripts/
│  ├─ upload_doc.py                # 步骤 4/5：CLI 上传入口（调用 storage service）
│  ├─ parse_and_chunk.py           # 步骤 6：解析/分片（可选脚本入口）
│  └─ build_embeddings.py          # 步骤 7：向量化并写入向量库（预留）
├─ app/
│  ├─ __init__.py                  # 应用包根
│  ├─ config.py                    # 步骤 8：统一配置读取（env / 默认值）
│  ├─ logging_conf.py              # 步骤 8：日志配置（先占位）
│  ├─ rag/
│  │  ├─ __init__.py
│  │  ├─ embedding.py              # 向量模型加载/封装（从 main.py 抽离）
│  │  ├─ knowledge.py              # 知识库数据源接口（当前可先保留内存实现）
│  │  └─ retriever.py              # 检索接口（当前内存向量，后续换向量库）
│  ├─ tools/
│  │  ├─ __init__.py
│  │  └─ registry.py               # Tools 注册表（从 main.py 抽离）
│  ├─ storage/
│  │  ├─ __init__.py
│  │  ├─ models.py                 # 步骤 2：Mongo 文档元数据模型（doc record）
│  │  ├─ mongo.py                  # Mongo 连接/集合封装（先占位）
│  │  └─ document_storage.py       # 步骤 3：混合存储服务（文件系统 + Mongo 元数据）
│  └─ parsing/
│     ├─ __init__.py
│     ├─ parser.py                 # 步骤 6：文档解析接口（先占位）
│     └─ chunker.py                # 步骤 6：分片接口（先占位）
└─ docs/
   └─ raw/
      └─ README.md                 # 约定：原始文档落盘目录说明（运行时生成子目录）
```

---

## 步骤 2：确定混合存储的数据模型与字段

- **目标**：在“文件系统存文件 + MongoDB 存元数据索引与总结”的前提下，定义统一的文档记录模型与 MongoDB 集合结构。
- **设计文档**：见 `step2_hybrid_storage_design.md`（本步骤的可落地字段、索引、示例与路径约定）。
- **子任务**：
  - **文件系统侧**：
    - 约定目录结构：如 `docs/raw/{date}/{uuid}_{filename}`，避免重名与便于按日期管理。
    - 元数据中记录物理路径字段（如 `file_path` 或 `storage_ref`），用于按 `doc_id` 反查文件。
  - **MongoDB 侧（元数据索引 + 总结）**：
    - 必备字段：`_id`/`doc_id`、`original_filename`、`file_type`、`size`、`upload_time`、`file_path`（文件系统相对或绝对路径）、`status`（如 `uploaded` / `indexed`）、`uploader`（可选）。
    - **文本总结字段**：`summary`（字符串），用于列表预览与后续 ES 摘要检索；可为空，待解析/总结流程写入。
    - 可选：`doc_type`、`tags` 等业务标签，便于筛选与后续同步到 Elasticsearch。
  - **设计配置项**：
    - MongoDB 连接（URI、数据库名、集合名，如 `doc_metadata`）。
    - 文件系统根路径（如 `docs/raw` 或可配置的 `DOC_STORAGE_ROOT`）。
- **验收标准**：
  - 有一份清晰的数据模型定义（Python dataclass / Pydantic model / 文档说明均可），明确哪些字段在 MongoDB、哪些仅表示文件路径。
  - 能根据 `doc_id` 在 MongoDB 查到元数据及 `summary`，并根据 `file_path` 在文件系统中定位到实际文件。

---

## 步骤 3：实现混合存储服务层（Storage Service）

- **目标**：实现“文件落盘 + MongoDB 写元数据索引与总结字段”的统一存储服务，对外暴露单一接口。
- **子任务**：
  - **设计存储接口**（例如 `DocumentStorage` 类或一组函数）：
    - `save_document(file_bytes, filename, metadata, summary=None) -> doc_record`
      - 内部：先写文件到 `docs/raw/{date}/{uuid}_{filename}`，再在 MongoDB 插入一条元数据（含 `file_path`、`summary` 等）。
    - `get_document(doc_id) -> (file_bytes 或 path, doc_record)`：先查 MongoDB 取 `file_path`，再按路径读文件。
    - `get_metadata(doc_id) -> doc_record`：仅查 MongoDB 元数据（含 summary）。
    - `list_documents(filters) -> [doc_record]`（可选）：仅查 MongoDB，用于列表与筛选。
  - **实现细节**：
    - 文件系统：按约定目录写入文件，保证路径与 MongoDB 中 `file_path` 一致。
    - MongoDB：使用固定集合（如 `doc_metadata`），只存元数据与 `summary`，不存文件内容。
    - `summary` 可为空，后续由解析/总结流程更新同一条文档记录。
  - **错误处理与日志**：
    - 文件过大、类型不支持、磁盘写入失败、Mongo 写入失败等有清晰报错与日志；若文件已写入但 Mongo 失败，需考虑清理或重试策略。
- **验收标准**：
  - 调用 `save_document` 后，能在文件系统中找到对应文件，且在 MongoDB 中能查到该文档的元数据及 `summary` 字段（可为空）。
  - 调用 `get_document(doc_id)` 能正确返回文件内容或路径及元数据。

---

## 步骤 4：设计“上传文档脚本”的输入输出规范

- **目标**：明确脚本的命令行参数、输入形式及输出格式，为将来改造为 API 打基础。
- **子任务**：
  - **确定输入方式**：
    - 单文件上传：`python upload_doc.py --path path/to/file.pdf`
    - 批量上传（可选）：`python upload_doc.py --dir path/to/dir`
  - **定义常用参数**：
    - `--doc-type`（可选，如 `policy`、`manual`）
    - `--tags`（可选，多标签）
  - **统一输出格式**：
    - 标准输出 JSON，如：
      - `{"doc_id": "...", "status": "uploaded", "file_path": "...", "mongo_id": "..."}`。
- **验收标准**：
  - 脚本帮助信息（`-h`）清晰列出所有参数和用途。
  - 输入非法路径 / 不支持的文件类型时，脚本能打印明确错误，而不会异常崩溃。

---

## 步骤 5：实现“上传文档脚本”主体逻辑

- **目标**：提供一个可执行脚本，将指定文件通过混合存储服务写入文件系统并写入 MongoDB 元数据索引（含总结字段占位），并返回记录信息。
- **子任务**：
  - 从命令行参数解析文件路径、元信息（如 `doc_type`、`tags`）等。
  - 读取文件字节，调用 `DocumentStorage.save_document`（当前 `summary` 可传空，后续由解析/总结流程填充）。
  - 将返回的 `doc_record` 打印为 JSON 或友好文本。
  - 为后续向量化与 ES 预留字段：
    - `doc_record` 中包含 `index_status`（`not_indexed`）、`embedding_model`（占位）、`chunks_count`（默认 0）；MongoDB 中保留 `summary` 字段便于后续同步到 Elasticsearch。
- **验收标准**：
  - 在本地实际运行脚本，能成功上传至少 2–3 种文件（如 `.txt`、`.pdf`、`.md`），文件落在约定目录，MongoDB 中有对应元数据记录（含 `file_path`、`summary` 等）。
  - 多次运行脚本不会覆盖旧记录，而是产生新的 `doc_id`。

---

## 步骤 6：设计“解析与分片（chunking）”的接口（先定义接口，后实现）

- **目标**：先抽象出解析和分片接口，为后面写入向量数据库做准备，当前脚本只需调用并记录结果（可先返回空或简单实现）。
- **子任务**：
  - 定义解析接口：
    - `parse_document(doc_record) -> text_content 或 [page_texts]`
  - 定义分片接口：
    - `chunk_texts(texts, strategy) -> [chunks]`（每个 chunk 包含 `text` 和 `metadata`，如页码、段落号）。
  - 在上传脚本中预留调用位置（可先打日志，不一定现在就做向量化）。
- **验收标准**：
  - 有明确的函数签名 / 类接口定义，并有注释说明输入输出。
  - 即使解析函数暂时是“未实现”占位，也不会影响上传脚本执行（可配置是否跳过解析环节）。

---

## 步骤 7：为后续“写入向量数据库”预留一致的数据结构

- **目标**：在当前脚本阶段就确定好“向量化输入结构”，方便后续快速实现 embedding 和向量写入。
- **子任务**：
  - 定义向量化输入的数据模型：
    - 字段示例：`chunk_id`、`doc_id`、`text`、`metadata`（`source`, `page`, `section`, `tags`）、`embedding`（后填）、`status`。
  - 约定向量数据库使用的主键结构（如 `doc_id + chunk_index`）。
  - 在上传或解析后，将这些 chunk 结构序列化为中间结果（可暂存于 Mongo 集合 / JSON 文件）；解析得到的全文或摘要可回写 MongoDB 的 `summary` 字段，便于后续同步到 Elasticsearch。
- **验收标准**：
  - 有一个示例 chunk JSON，能展示未来向量写入的数据形态。
  - 当前脚本运行结束后，若开启解析/分片，可生成一份 chunk 列表文件或记录，供向量化脚本后续消费；且文档的 `summary` 可更新到 MongoDB。

---

## 步骤 8：集成简单的日志与配置管理

- **目标**：使脚本在不同环境（开发 / 测试 / 生产）中可配置、可观测，便于后续迁移到 API。
- **子任务**：
  - 使用配置文件或环境变量管理：
    - **MongoDB**：连接 URI、数据库名、元数据集合名（如 `doc_metadata`）。
    - **文件系统**：文档存储根路径（如 `DOC_STORAGE_ROOT` 或 `docs/raw`）。
  - 引入简单日志：
    - 级别：INFO / ERROR；记录上传开始、结束、失败原因、`doc_id`、文件路径等。
- **验收标准**：
  - 修改配置后，无需改代码即可更换 MongoDB 连接或文档存储根路径。
  - 失败场景有清晰日志，便于排查问题。

---

## 步骤 9：为未来 API 化设计接口契约（只写文档/接口草图）

- **目标**：基于脚本的行为，提前设计将来 HTTP API 所需的请求/响应格式，与当前脚本对齐。
- **子任务**：
  - 定义上传 API 草图：
    - `POST /api/docs/upload`，`Content-Type: multipart/form-data`，字段：`file`、`doc_type`、`tags` 等。
    - 响应体结构沿用脚本的返回 JSON：`doc_id`、`status`、`file_path`、`mongo_id` 等。
  - 定义查询 API 草图：
    - `GET /api/docs/{doc_id}` 获取文档元数据（含 `summary`）和状态（是否已向量化）；若需下载文件，可提供 `GET /api/docs/{doc_id}/file` 按 `file_path` 返回文件流。
  - 将这些接口定义写进 `README` 或单独的 `api_design.md`；预留后续 **Elasticsearch** 接入时的搜索 API（如 `GET /api/docs/search?q=...`）说明。
- **验收标准**：
  - 有一份简洁的 API 草图文档：包括至少 1 个上传和 1 个查询接口，含请求/响应示例。
  - 草图与上传脚本及混合存储模型一致（元数据 + 文件路径 + summary），后续实现 API 时基本不需要重新设计。

---

## 步骤 10：验证端到端“上传 → 文件系统 + MongoDB 元数据 →（可选解析/分片）”流程

- **目标**：确保混合存储链路在真实环境下可以连续跑通，满足后续接入向量数据库与 Elasticsearch 的要求。
- **子任务**：
  - 手动执行：
    - 运行上传脚本上传多种类型文件。
    - 在文件系统中确认文件已落在约定目录；在 MongoDB 中确认存在对应元数据记录（含 `file_path`、`summary` 等）。
    - 若已实现解析/分片，检查中间结果结构是否符合向量写入需求，以及 `summary` 是否可回写 MongoDB。
  - 在 `README` 或本文件中记录使用流程示例（命令与预期输出）。
- **验收标准**：
  - 至少完成一条真实文档的完整上传：文件在文件系统中可访问，MongoDB 中可查得元数据及总结字段（可为空）。
  - 项目文档中有一小节，说明“如何上传文档并查看文件与元数据存储结果”。

---

## 后续扩展：引入 Elasticsearch 辅助文档搜索

- **目标**（不在当前 10 步内，仅作规划）：在混合存储与向量检索基础上，增加 Elasticsearch，用于关键词/全文检索，与 RAG 向量检索配合。
- **可做事项**：
  - 将 MongoDB 中的元数据及 `summary`（或解析后的文本摘要）同步到 Elasticsearch 索引，便于按关键词、标签、时间等筛选与搜索文档。
  - 设计搜索 API（如 `GET /api/docs/search?q=...&doc_type=...`），先查 ES 得到候选文档列表，再按需做向量检索或直接返回。
  - 与现有 RAG 流程结合：用户问题可先走 ES 粗筛文档，再对候选做向量检索与生成。

