"""
CLI：上传文档入口（步骤 4/5）。

职责：
- 解析命令行参数（单文件/目录、doc_type、tags 等）
- 读取文件字节
- 调用 app.storage.document_storage.DocumentStorage 完成“文件落盘 + Mongo 元数据写入”
- 输出标准 JSON（doc_id / status / file_path 等）

说明：
- 当前仅占位，不实现具体上传逻辑。
"""

def main() -> int:
    raise NotImplementedError("upload_doc CLI is not implemented yet.")


if __name__ == "__main__":
    raise SystemExit(main())

