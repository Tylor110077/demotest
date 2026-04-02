# L9 动态沙盒 MVP

一个最小可运行实现，用于：

- 解析候选人 Markdown 报告
- 将结构化数据写入 SQLite
- 将语义文本块入库
- 提供 HR 自然语言混合检索接口

## 目录

```text
.
├── docs/
├── samples/
├── src/
├── tests/
├── pyproject.toml
└── README.md
```

## 本地准备

```bash
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn pytest httpx
```

## 运行测试

```bash
.venv/bin/pytest -q
```

## 启动服务

```bash
PYTHONPATH=src .venv/bin/uvicorn api.app:create_app --factory --reload
```

也可以在项目根目录放一个 `.env.local`，服务启动时会自动读取。建议先复制：

```bash
cp .env.local.example .env.local
```

## 接口示例

入库：

```bash
curl -X POST http://127.0.0.1:8000/ingest \
  -H 'Content-Type: application/json' \
  -d @- <<'JSON'
{
  "markdown_text": "# 候选人报告\n\n## 基本信息\n\n- 姓名：张三\n- 工作年限：6 年\n- 学历：本科\n- 候选人摘要：后端工程师，长期使用 Python，做过交易和订单系统，具备高并发系统设计经验。\n\n## 核心技能\n\n- Python\n- FastAPI\n\n## 工作经历\n\n### 星云科技 / 高级后端工程师 / 2021-03 至今\n\n- 负责支付与订单核心链路，峰值流量下支撑高并发请求。\n\n## AI 面试对话记录\n\n### 追问 1：线上系统突发流量翻倍，你会怎么处理？\n\n候选人回答：先确认瓶颈位置，必要时限流和降级。\n\n## AI 评分\n\n- Python 熟练度：9.0\n- 抗压能力：8.5\n\n## 评分理由\n\n- Python 熟练度：有多年 Python 后端经验。\n- 抗压能力：面对高压追问时回答结构稳定。"
}
JSON
```

搜索：

```bash
curl -X POST http://127.0.0.1:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "query": "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验",
    "top_k": 3
  }'
```

## 当前实现取舍

- 存储使用 `SQLite`
- 语义相关性默认使用本地轻量 token 相似度抽象，避免依赖外部模型服务
- 查询解析优先规则匹配
- 结果解释优先返回技能、评分和高并发经验命中原因
- `/search` 返回 `score_breakdown`，包含 `structured_score`、`semantic_score`、`preference_score` 等明细，便于 B 端解释和调权
- `/search` 返回 `search_meta`，包含 `total_candidates` 和 `considered_candidates`，可直接观察 SQL 预过滤效果
- 搜索链路会先走 SQL 预过滤，只把命中硬条件的候选人送入重排阶段

## 可选：切换到 OpenAI Embeddings

默认实现不依赖外部模型服务。若需要接真实 embedding，可设置：

```bash
export L9_EMBEDDING_PROVIDER=openai
export OPENAI_API_KEY=your_key
export L9_EMBEDDING_MODEL=text-embedding-3-small
```

说明：

- 默认模型是 `text-embedding-3-small`
- 若未设置 `OPENAI_API_KEY`，服务会在搜索阶段报错并阻止错误配置 silently fallback

## 可选：切换到阿里云百炼 Embeddings

当前代码支持通过阿里云百炼的 OpenAI-compatible embeddings 接口接入。

```bash
export L9_EMBEDDING_PROVIDER=aliyun
export DASHSCOPE_API_KEY=your_key
export L9_EMBEDDING_MODEL=text-embedding-v4
export L9_EMBEDDING_ENDPOINT=https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings
```

说明：

- 默认按百炼北京区的 OpenAI-compatible endpoint 接入
- 如需国际站，可把 `L9_EMBEDDING_ENDPOINT` 改为 `https://dashscope-intl.aliyuncs.com/compatible-mode/v1/embeddings`
- 重新入库后，chunk embedding 会按当前 provider 重建

## 可选：切换到阿里云百炼 Normalizer

当前代码支持通过阿里云百炼的 OpenAI-compatible chat completions 接口做简历归一化，默认要求模型输出严格 JSON，再转成内部标准 Markdown。

```bash
export L9_NORMALIZER_PROVIDER=aliyun
export DASHSCOPE_API_KEY=your_key
export L9_NORMALIZER_MODEL=qwen3.6-plus
export L9_NORMALIZER_ENDPOINT=https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
export L9_NORMALIZER_ENABLE_THINKING=false
```

说明：

- 截至 2026-04-02，阿里云官方文档显示 `qwen3.6-plus` 与 `qwen3.5-plus` 都支持 OpenAI 兼容接口
- `qwen3.6-plus`、`qwen3.5-plus` 默认开启思考模式；为降低 demo 延迟，normalizer 默认显式传 `enable_thinking=false`
- 若 `L9_NORMALIZER_PROVIDER=auto` 且检测到 `DASHSCOPE_API_KEY`，服务会优先走阿里云模型归一化
- 若模型请求失败，会降级到本地 rule fallback，避免 demo 直接中断
