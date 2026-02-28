import os
import json
import numpy as np
from datetime import datetime
from sentence_transformers import SentenceTransformer
import requests
import dashscope
from dashscope import Generation

# 设置你的 DashScope API Key
dashscope.api_key = "sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"

# ========================
# 1. 初始化向量模型（中文，使用本地 ./models 中的模型）
# ========================
_MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "AI-ModelScope", "bge-small-zh-v1___5")
print("正在加载向量模型（本地）...")
embedder = SentenceTransformer(_MODEL_DIR)
print("向量模型加载完成！")

# ========================
# 2. 模拟知识库（FAQ 格式）
# ========================
KNOWLEDGE_DOCS = [
    "员工出差每日餐补标准为150元，交通补贴80元。",
    "报销需在费用发生后30天内提交，逾期不予受理。",
    "年假可累计，最多保留5天至次年3月。",
    "加班需提前在系统申请，未经批准的加班不计入调休。",
]
# 为知识库生成向量（只做一次）
print("正在为知识库生成向量...")
doc_vectors = embedder.encode(KNOWLEDGE_DOCS, normalize_embeddings=True)
print(f"知识库已加载 {len(KNOWLEDGE_DOCS)} 条文档。")

# ========================
# 3. 定义工具函数（Tools）
# ========================

def get_current_time():
    """获取当前日期和时间"""
    return {"current_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

def get_weather(location: str):
    """
    模拟获取天气信息（实际项目中可调用真实天气API）
    这里为了简化，返回模拟数据
    """
    # 示例：你可以替换为真实的天气 API，如和风天气、OpenWeather 等
    mock_weather = {
        "北京": "晴，25°C",
        "上海": "多云，28°C",
        "广州": "雷阵雨，30°C",
        "深圳": "阴，29°C"
    }
    weather = mock_weather.get(location, f"未知地区 {location} 的天气")
    return {"location": location, "weather": weather}

# 工具注册表（Tool Registry）
TOOLS = {
    "get_current_time": {
        "function": get_current_time,
        "description": "获取当前的日期和时间",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    "get_weather": {
        "function": get_weather,
        "description": "根据城市名称获取天气信息",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "城市名称"}
            },
            "required": ["location"]
        }
    }
}

def build_tools():
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": info["description"],
                "parameters": info["parameters"]
            }
        }
        for name, info in TOOLS.items()
    ]

# ========================
# 4. 向量检索函数
# ========================
def retrieve_from_knowledge(query: str, top_k=2, threshold=0.5):
    """从知识库检索最相关的片段"""
    query_vec = embedder.encode([query], normalize_embeddings=True)
    # 计算余弦相似度
    similarities = np.dot(doc_vectors, query_vec.T).flatten()
    # 获取 top-k 索引
    top_indices = np.argsort(similarities)[::-1][:top_k]
    # 过滤低于阈值的结果
    relevant_docs = [
        KNOWLEDGE_DOCS[i] for i in top_indices if similarities[i] >= threshold
    ]
    return relevant_docs

# ========================
# 5. Agent 主逻辑
# ========================
def run_agent(user_input: str):
    # Step 1: 向量检索 RAG 内容
    retrieved_docs = retrieve_from_knowledge(user_input)
    
    # Step 2: 构造带 RAG 上下文的 prompt
    if retrieved_docs:
        context = "\n".join([f"- {doc}" for doc in retrieved_docs])
        system_prompt = (
            "你是一个智能助手，请根据以下参考资料回答问题。"
            "如果参考资料与问题无关，请忽略它们，并直接回答或调用工具。\n\n"
            f"参考资料：\n{context}\n\n"
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ]
    else:
        messages = [{"role": "user", "content": user_input}]
    
    # Step 3: 调用 Qwen（带 tools）
    tools = build_tools()
    response = Generation.call(
        model="qwen-max",
        messages=messages,
        tools=tools,
        result_format='message'
    )
    
    msg = response.output.choices[0].message
    
    # Step 4: 如果需要调用工具，执行并再次调用
    if msg.get("tool_calls"):
        messages.append(msg)
        for tool_call in msg["tool_calls"]:
            name = tool_call["function"]["name"]
            args = json.loads(tool_call["function"]["arguments"])
            if name in TOOLS:
                result = TOOLS[name]["function"](**args)
                messages.append({
                    "role": "tool",
                    "content": json.dumps(result, ensure_ascii=False),
                    "tool_call_id": tool_call["id"]
                })
        # 获取最终回答
        final_resp = Generation.call(model="qwen-max", messages=messages, result_format='message')
        return final_resp.output.choices[0].message["content"]
    else:
        return msg["content"]

# ========================
# 6. 测试
# ========================
if __name__ == "__main__":
    questions = [
        "我在北京出差，今天能拿多少餐补？",
        "广州今天天气如何？",
        "怎么申请年假？",
        "现在几点了？",
        "公司团建什么时候？"  # 知识库没有，应由大模型回答“不知道”
    ]
    
    for q in questions:
        print(f"\n👤 用户: {q}")
        answer = run_agent(q)
        print(f"🤖 Agent: {answer}")
        print("-" * 60)