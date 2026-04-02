# L9 动态沙盒设计文档

## 1. 设计目标

在 90 分钟内交付一个可运行的 MVP，满足以下原则：

- 主链路完整优先于过度抽象
- 结构化检索与语义检索并存
- 结果可解释
- 设计与测试一一对应
- 支持后续替换组件而不重写整体架构

## 2. 架构概览

系统分为四层：

1. Ingestion Layer
   - 读取 Markdown
   - 分段与抽取
   - 标准化
   - 构建入库对象与文本块
2. Storage Layer
   - 关系型存储保存候选人实体和业务字段
   - 向量索引保存文本块 embedding
3. Retrieval Layer
   - 查询理解
   - 结构化过滤
   - 语义召回
   - 混合重排
4. API Layer
   - `POST /ingest`
   - `POST /search`

## 3. 技术选型

### 3.1 MVP 方案

- 语言：Python
- 服务：FastAPI
- 结构化存储：SQLite
- 向量索引：FAISS 或内存向量索引抽象
- 测试：pytest

### 3.2 取舍说明

- 使用 `SQLite + 本地向量索引` 能最大化降低环境成本，适合 90 分钟交付。
- 若后续需要更统一的存储，可以迁移到 `PostgreSQL + pgvector`，接口层不变。
- 解析优先使用规则；只在规则明显无法覆盖时引入 LLM 抽取。

## 4. 模块划分

建议目录：

```text
.
├── docs/
├── samples/
├── src/
│   ├── api/
│   ├── domain/
│   ├── ingestion/
│   ├── retrieval/
│   └── storage/
└── tests/
    ├── unit/
    └── integration/
```

### 4.1 ingestion

- `markdown_reader`
- `section_splitter`
- `field_extractor`
- `chunk_builder`

### 4.2 storage

- `models`
- `repository`
- `vector_store`

### 4.3 retrieval

- `query_parser`
- `structured_filter`
- `vector_recall`
- `hybrid_ranker`

### 4.4 api

- `ingest_controller`
- `search_controller`

## 5. 数据模型

### 5.1 candidates

- `id`
- `name`
- `summary`
- `years_experience`
- `highest_degree`
- `raw_report_md`
- `created_at`

### 5.2 candidate_skills

- `id`
- `candidate_id`
- `skill_name`
- `skill_type`
- `confidence`

### 5.3 candidate_scores

- `id`
- `candidate_id`
- `dimension`
- `score`
- `evidence_text`

### 5.4 candidate_experiences

- `id`
- `candidate_id`
- `company`
- `title`
- `description`
- `is_high_concurrency`
- `is_ai_related`

### 5.5 candidate_chunks

- `id`
- `candidate_id`
- `chunk_type`
- `content`
- `metadata_json`
- `embedding`

## 6. 解析设计

### 6.1 处理流程

1. 读取 Markdown 原文。
2. 基于标题和语义标签切分 section。
3. 对 section 执行规则抽取。
4. 对字段进行标准化。
5. 构建候选人主实体、技能、评分、经历和文本块。
6. 为文本块生成 embedding 并写入索引。

### 6.2 规则优先策略

- 一级规则：标题识别、键值对解析、列表抽取、分数正则。
- 二级规则：维度名称别名标准化。
- 兜底策略：保留原文，必要时调用 LLM 结构化抽取接口。

### 6.3 文本切分策略

按业务语义切分，不采用简单固定窗口：

- 候选人摘要
- 每段工作经历
- 每段项目经历
- AI 面试对话片段
- 各评分维度的解释文本

这样可以保证命中理由具备业务可读性。

## 7. 查询解析设计

### 7.1 目标

将 HR 查询拆解为：

- 硬条件
- 软偏好
- 语义查询
- 评分权重

### 7.2 示例

输入：

`我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验`

解析输出：

- 硬条件
  - `skill = Python`
  - `stress_tolerance > 8`
- 软偏好
  - `high_concurrency_experience = true`
- 语义查询
  - `Python expert, stress tolerance, high concurrency`

### 7.3 实现策略

- 第一阶段使用规则和词典抽取明确约束。
- 第二阶段预留 LLM 解析器接口处理复杂自然语言表达。
- 查询解析结果必须可序列化，便于测试和调试。

## 8. 检索与排序设计

### 8.1 检索流程

1. 解析查询。
2. 使用硬条件进行结构化预过滤。
3. 对语义查询生成 embedding。
4. 在 `candidate_chunks` 中进行向量召回。
5. 按候选人维度聚合 chunk 结果。
6. 融合结构化命中、评分命中、语义相似度和偏好加分。
7. 输出排序结果和命中理由。

### 8.2 打分建议

初版采用可解释线性公式：

`final_score = 0.40 * vector_score + 0.25 * hard_filter_score + 0.20 * score_match_score + 0.15 * preference_score`

说明：

- `vector_score`：语义相似度
- `hard_filter_score`：技能和硬约束命中比例
- `score_match_score`：维度评分满足程度
- `preference_score`：软偏好满足情况

### 8.3 结果解释策略

每条结果至少返回 2 类理由中的 1 类：

- 结构化命中理由
  - 例如“Python 技能命中”
  - 例如“抗压能力评分 8.6”
- 语义证据理由
  - 例如“工作经历包含高并发系统经验”

## 9. API 设计

### 9.1 `POST /ingest`

请求：

- `markdown_text`

响应：

- `candidate_id`
- `parsed_summary`
- `chunk_count`

### 9.2 `POST /search`

请求：

- `query`
- `top_k`

响应：

- `query_parse`
- `results`
  - `candidate_id`
  - `name`
  - `match_score`
  - `reasons`

## 10. TDD 设计

### 10.1 开发顺序

1. 先写解析器失败测试。
2. 再写数据映射失败测试。
3. 再写查询解析失败测试。
4. 再写排序失败测试。
5. 最后写 API 集成测试。

### 10.2 测试分层

- 单元测试
  - `section_splitter`
  - `field_extractor`
  - `dimension_normalizer`
  - `query_parser`
  - `hybrid_ranker`
- 集成测试
  - `ingest_markdown`
  - `search_pipeline`
  - `api_end_to_end`

### 10.3 追踪矩阵

- 需求“可解析入库” 对应：
  - `test_split_markdown_sections`
  - `test_extract_candidate_profile`
  - `test_ingest_markdown_end_to_end`
- 需求“可自然语言检索” 对应：
  - `test_parse_hr_query`
  - `test_hybrid_rank_candidates`
- 需求“结果可解释” 对应：
  - `test_search_api_returns_match_score_and_reasons`

## 11. subagent 与 skill 协作策略

### 11.1 subagent 分工

- subagent A：补齐需求边界和验收定义。
- subagent B：补齐数据模型和检索链路。
- subagent C：独立审阅测试清单是否覆盖主链路。

### 11.2 skill 使用建议

- `openai-docs`：在接入模型 API 时核对接口格式。
- `playwright`：若提供演示入口，用于端到端冒烟。
- `security-best-practices`：后续若演进为外部服务时补充安全审视。

## 12. 风险与取舍

- Markdown 模板漂移会削弱规则抽取稳定性。
- 评分维度缺乏统一词典时，标准化存在歧义。
- 向量召回质量受 embedding 质量影响。
- 在 90 分钟约束下，不引入复杂 LTR 或多阶段模型，仅保留线性可解释方案。
