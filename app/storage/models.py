from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    """存储状态：原始文件 + 元数据写入相关的状态。"""

    UPLOADED = "uploaded"
    UPLOAD_FAILED = "upload_failed"
    DELETED = "deleted"


class IndexStatus(str, Enum):
    """解析 / 分片 / 向量化流程相关的状态。"""

    NOT_INDEXED = "not_indexed"
    PARSING = "parsing"
    PARSED_FAILED = "parsed_failed"
    CHUNKING = "chunking"
    CHUNKED_FAILED = "chunked_failed"
    EMBEDDING = "embedding"
    EMBEDDED_FAILED = "embedded_failed"
    INDEXED = "indexed"


class DocumentRecord(BaseModel):
    """
    文档元数据记录模型，对应 MongoDB 中的 doc_metadata 文档。

    说明：
    - 推荐将 MongoDB 的 `_id` 字段直接设置为 `doc_id`（字符串 UUID），此处通过 alias `_id` 映射。
    - 仅包含“原始文件存储 + 元数据 + 摘要 + 向量化状态”相关字段，
      不直接包含 chunk 级别的结构（在后续步骤中定义）。
    """

    id: str = Field(alias="_id")
    doc_id: str

    original_filename: str
    safe_filename: str

    file_ext: Optional[str] = None
    mime_type: Optional[str] = None
    file_type: str

    size_bytes: int
    sha256: Optional[str] = None

    upload_time: datetime
    uploader: Optional[str] = None

    doc_type: Optional[str] = None
    tags: Optional[List[str]] = None

    # 文件系统相关
    file_path: str
    storage_root: Optional[str] = None

    # 存储状态与错误信息
    status: DocumentStatus
    error: Optional[Dict[str, Any]] = None

    # 摘要及其更新时间
    summary: Optional[str] = None
    summary_updated_at: Optional[datetime] = None

    # 向量化 / 索引相关字段（为后续步骤预留）
    index_status: IndexStatus = IndexStatus.NOT_INDEXED
    chunks_count: int = 0
    embedding_model: Optional[str] = None
    indexed_at: Optional[datetime] = None

    class Config:
        # 允许使用字段名或别名（_id）进行赋值/导出，便于与 MongoDB 文档互转
        allow_population_by_field_name = True
        populate_by_name = True
        extra = "ignore"

