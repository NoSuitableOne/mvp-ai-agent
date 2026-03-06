"""
CLI：向量化与写入向量库入口（步骤 7，预留）。

职责（后续实现）：
- 消费 parse/chunk 产物（chunks 列表）
- 调用 embedding 模型生成向量
- 写入向量数据库（当前项目未接入，后续选型后实现）
- 更新 Mongo 文档元数据：index_status / chunks_count / embedding_model 等

说明：
- 当前仅占位，不实现具体向量化/写库逻辑。
"""

def main() -> int:
    raise NotImplementedError("build_embeddings CLI is not implemented yet.")


if __name__ == "__main__":
    raise SystemExit(main())

