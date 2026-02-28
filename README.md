# Agent 完整 Demo（RAG + 工具调用）

基于 **阿里云 DashScope（通义千问）** 的 Agent 示例：用户输入 → 先用本地向量模型做 RAG 检索知识库 → 再调用大模型并支持 Function Calling（如查天气、查时间）→ 根据工具结果生成最终回复。

## 结构

- **`main.py`**：入口。内嵌工具定义（`get_weather`、`get_current_time`）、本地向量模型加载、RAG 检索与 Agent 主逻辑。
- **`download_modal.py`**：从 ModelScope 下载 bge-small-zh-v1.5 到本地（可选，若已有模型可不用）。
- **`models/`**：存放本地向量模型（如 `AI-ModelScope/bge-small-zh-v1___5`），**不联网即可跑 RAG**。

## 配置

1. 安装依赖：
   ```bash
   pip install dashscope sentence-transformers numpy
   ```

2. 配置 DashScope API Key：
   - 在 `main.py` 中设置 `dashscope.api_key = "你的密钥"`，或通过环境变量 `DASHSCOPE_API_KEY` 配置。

3. 本地向量模型（必选其一）：
   - **已下载**：将 bge-small-zh-v1.5 放到 `./models/AI-ModelScope/bge-small-zh-v1___5`，`main.py` 会优先从该路径加载，无需联网。
   - **未下载**：运行 `python download_modal.py` 从 ModelScope 下载到 `./models`，或从 [Hugging Face BAAI/bge-small-zh-v1.5](https://huggingface.co/BAAI/bge-small-zh-v1.5) 下载后放到上述目录。

## 运行

```bash
cd d:\Code\demo\agent

# 运行测试用例（知识库问答 + 工具调用）
python main.py
```

## 示例输入与行为

| 输入示例                     | 行为说明                           |
|------------------------------|------------------------------------|
| 我在北京出差，今天能拿多少餐补？ | RAG 检索知识库后由大模型回答        |
| 怎么申请年假？               | RAG 命中「年假」相关条文并回答      |
| 广州今天天气如何？           | 调用 `get_weather` 后生成回复      |
| 现在几点了？                 | 调用 `get_current_time` 后回复     |
| 公司团建什么时候？           | 知识库无相关内容，大模型回答不知道  |

## 依赖

- **dashscope**：调用通义千问 API（Function Calling）
- **sentence-transformers**：加载本地 bge 向量模型并编码
- **numpy**：向量检索时的相似度计算
