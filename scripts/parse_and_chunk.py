"""
CLI：解析与分片入口（步骤 6，可选）。

职责：
- 读取已上传文档的 doc_id（或路径/目录）
- 调用 app.parsing.parser.parse_document 解析文本
- 调用 app.parsing.chunker.chunk_texts 进行分片
- 将 chunk 结果写入中间产物（JSON 文件或 Mongo 集合，后续决定）

说明：
- 当前仅占位，不实现具体解析/分片逻辑。
"""

def main() -> int:
    raise NotImplementedError("parse_and_chunk CLI is not implemented yet.")


if __name__ == "__main__":
    raise SystemExit(main())

