## 步骤 2 设计文档：混合存储数据模型与字段（文件系统 + MongoDB）

### 1. 目标与范围

- **目标**：定义一套统一的“文档记录（Document Record）”数据模型，使系统能够：
  - 通过 `doc_id` 在 MongoDB 查到元数据与 `summary`
  - 通过元数据里的 `file_path` 定位到文件系统中的原始文件
- **范围**：
  - 文件系统落盘路径规范（raw 文件）
  - MongoDB 元数据集合结构（字段/类型/约束/索引）
  - 文档生命周期状态（status/index_status）
- **非目标**：
  - 不包含解析/分片/chunk 的持久化模型（步骤 6/7 再定）
  - 不包含 Elasticsearch 索引映射（后续扩展）

---

### 2. 存储分层与权责

- **文件系统（Source of truth for binary）**：
  - 保存原始文件二进制
  - 仅提供“按路径读写”的能力
- **MongoDB（Source of truth for metadata）**：
  - 保存文档元数据索引（列表/筛选/预览）
  - 保存 `summary`（摘要，便于预览与后续同步 ES）
  - **不**保存文件二进制

---

### 3. 文件系统落盘规范

#### 3.1 存储根目录

- **配置项**：`DOC_STORAGE_ROOT`
- **默认值（建议）**：`docs/raw`

#### 3.2 路径结构

落盘路径建议按日期分桶，避免单目录文件过多：

- **相对路径**：`{yyyy-mm-dd}/{doc_id}_{safe_filename}`
- **最终路径**：`{DOC_STORAGE_ROOT}/{yyyy-mm-dd}/{doc_id}_{safe_filename}`

示例：

- `docs/raw/2026-03-06/018f7f0b-1a4d-7c2e-bf9a-1c1a7a5f8b2d_policy.pdf`

#### 3.3 文件名安全化（safe_filename）

为避免路径穿越与非法字符：

- 去除目录分隔符（`/`、`\\`）
- 仅保留白名单字符（字母数字、中文、`._-`、空格），其余替换为 `_`
- 截断到合理长度（如 200）

---

### 4. MongoDB 设计

#### 4.1 数据库与集合

- **数据库名（配置）**：`MONGO_DB`（如 `agent_demo`）
- **集合名（配置）**：`MONGO_DOC_COLLECTION`（建议默认 `doc_metadata`）

#### 4.2 主键策略

为便于跨系统引用与 API 暴露，采用独立的 `doc_id`（UUID 字符串）：

- **`doc_id`**：外部可见、稳定主键（建议 UUIDv4 / UUIDv7 字符串）
- **MongoDB `_id`**：
  - **方案 A（推荐）**：`_id = doc_id`（类型为 string），可直接用 `_id` 查询，避免双字段
  - **方案 B**：保留 `_id` 为 ObjectId，并加 `doc_id` 唯一索引

本项目建议先用 **方案 A**，实现最简单。

---

### 5. 文档记录模型（doc_metadata）

#### 5.1 字段一览（最小可用 + 预留扩展）

下表为建议字段集合，按“必填/可选”标注。

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `_id` | string | 是 | 采用方案 A：等同 `doc_id` |
| `doc_id` | string | 是 | 冗余保存，便于代码显式（可与 `_id` 同值） |
| `original_filename` | string | 是 | 用户上传时的原始文件名（未安全化） |
| `safe_filename` | string | 是 | 落盘使用的安全文件名（不含路径） |
| `file_ext` | string | 否 | 扩展名（如 `.pdf`） |
| `mime_type` | string | 否 | MIME（如 `application/pdf`），可由库探测 |
| `file_type` | string | 是 | 简化类型（如 `pdf`/`txt`/`md`/`docx`） |
| `size_bytes` | int | 是 | 文件大小（字节） |
| `sha256` | string | 否 | 内容哈希（用于去重/审计，可后算） |
| `upload_time` | datetime | 是 | 上传时间（UTC 或本地需统一约定） |
| `uploader` | string | 否 | 上传者标识（账号/工号/系统名） |
| `doc_type` | string | 否 | 业务类型（如 `policy`/`manual`） |
| `tags` | array[string] | 否 | 标签集合，便于筛选与后续同步 ES |
| `file_path` | string | 是 | 文件系统路径（建议保存相对路径：`{yyyy-mm-dd}/{doc_id}_{safe_filename}`） |
| `storage_root` | string | 否 | 可选：保存当时使用的 `DOC_STORAGE_ROOT`（用于迁移） |
| `status` | string | 是 | 文档存储状态（见 5.2） |
| `error` | object | 否 | 最近一次失败信息（code/message/stack 等） |
| `summary` | string | 否 | 摘要文本（可空，后续回写） |
| `summary_updated_at` | datetime | 否 | 摘要更新时间 |
| `index_status` | string | 否 | 向量化/索引状态（见 5.3，默认 `not_indexed`） |
| `chunks_count` | int | 否 | 分片数（默认 0） |
| `embedding_model` | string | 否 | 用于向量化的模型名（如 `bge-small-zh-v1.5`） |
| `indexed_at` | datetime | 否 | 向量写入完成时间（如有） |

> 注：字段名刻意使用 `snake_case`，便于 Python 侧映射。

#### 5.2 `status`（存储状态）枚举建议

`status` 用于表示“原始文件存储 + 元数据写入”的状态（步骤 3 主要使用）：

- `uploaded`：文件已落盘，Mongo 元数据已写入
- `upload_failed`：上传失败（可能文件已写入但 Mongo 失败，需在 `error` 中记录并在存储层做补偿策略）
- `deleted`：逻辑删除（可选，后续需要再引入）

#### 5.3 `index_status`（解析/向量化状态）枚举建议

为步骤 6/7/后续检索预留：

- `not_indexed`：默认
- `parsing` / `parsed_failed`
- `chunking` / `chunked_failed`
- `embedding` / `embedded_failed`
- `indexed`：向量写入完成

---

### 6. MongoDB 索引建议

最小索引集合（先保证可用与可筛选）：

- **唯一索引**：`_id`（天然唯一）
- **普通索引**：
  - `upload_time`（按时间排序/分页）
  - `status`（筛选）
  - `doc_type`（筛选）
  - `tags`（多值字段索引，用于标签筛选）
  - `index_status`（筛选向量化完成/未完成）

---

### 7. 示例 Mongo 文档（doc_metadata）

```json
{
  "_id": "018f7f0b-1a4d-7c2e-bf9a-1c1a7a5f8b2d",
  "doc_id": "018f7f0b-1a4d-7c2e-bf9a-1c1a7a5f8b2d",
  "original_filename": "差旅报销制度（2026版）.pdf",
  "safe_filename": "差旅报销制度_2026版_.pdf",
  "file_ext": ".pdf",
  "mime_type": "application/pdf",
  "file_type": "pdf",
  "size_bytes": 482193,
  "sha256": "a3f1...（可选，后算）",
  "upload_time": "2026-03-06T10:12:30Z",
  "uploader": "mayu",
  "doc_type": "policy",
  "tags": ["finance", "travel"],
  "file_path": "2026-03-06/018f7f0b-1a4d-7c2e-bf9a-1c1a7a5f8b2d_差旅报销制度_2026版_.pdf",
  "status": "uploaded",
  "summary": null,
  "index_status": "not_indexed",
  "chunks_count": 0,
  "embedding_model": null
}
```

---

### 8. 查询与使用约定（Storage Service 将依赖）

- **按 `doc_id` 取元数据**：
  - `find_one({"_id": doc_id})`
- **由元数据反查文件路径**：
  - 读 `file_path`（相对路径）并拼接 `DOC_STORAGE_ROOT`
- **列表/筛选**（示例）：
  - 按 `status`、`doc_type`、`tags`、`upload_time` 分页排序

---

### 9. 配置项清单（步骤 8 会落地）

| 配置项 | 示例 | 用途 |
|------|------|------|
| `DOC_STORAGE_ROOT` | `docs/raw` | 原始文件存储根目录 |
| `MONGO_URI` | `mongodb://localhost:27017` | Mongo 连接串 |
| `MONGO_DB` | `agent_demo` | 数据库名 |
| `MONGO_DOC_COLLECTION` | `doc_metadata` | 元数据集合名 |

---

### 10. 与后续步骤的衔接

- **步骤 3（Storage Service）** 将以本设计文档的字段为准：
  - `save_document` 写文件 → 插入一条 `doc_metadata`
  - `get_document` 读 `doc_metadata` → 拼接路径读取文件
- **步骤 6/7** 将在 `doc_metadata` 上回写：
  - `summary`、`summary_updated_at`
  - `index_status`、`chunks_count`、`embedding_model`、`indexed_at`

