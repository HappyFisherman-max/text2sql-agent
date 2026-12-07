# Text-to-SQL 数据分析 Agent

> 用自然语言直接查数据库，返回图表和结论——解决数据"最后一公里"问题。

一个**工业级目标**的 Text-to-SQL Agent：业务人员不会写 SQL 也能拿到数据。它用**四路 RAG**（Qdrant 语义检索 + Neo4j 图检索 + Value Linking 值检索 + Few-shot 示例检索）定位相关表、值和范例、用**多 Agent 协作**（规划 / 生成 / 审查 / 解读）生成可靠 SQL、用**报错反思闭环**保证正确性，支持**多轮对话 + 上下文压缩**，工具通过 **MCP** 标准协议暴露，用 **Execution Accuracy** 做确定性评测（自建评测集 100%）。

## 一、解决的问题

企业里不缺数据，缺的是「让不写 SQL 的人也能拿到数据」的能力。传统方案卡在三个痛点：

| 痛点 | 本质 |
|---|---|
| 取数依赖专家 | 所有查询都要经过数据分析师，形成瓶颈 |
| 门槛高 | 业务人员不懂 SQL、不懂几十张表的结构 |
| 灵活性被锁死 | 传统 BI（Tableau/Power BI）要**预先人工定义指标**（语义层），想查新指标得等数据团队定义 |

**一句话**：数据被锁在"会 SQL 的人"手里，而最需要数据做决策的业务人员，恰恰不会 SQL。

## 二、为什么用 LLM Agent

Text-to-SQL 是研究了几十年的老问题，传统方案各有硬伤：

| 方案 | 问题 |
|---|---|
| 规则/模板（槽位填充） | 覆盖窄，换种问法就崩 |
| 语义解析（句法分析） | 口语化、不完整句子解析不了 |
| Seq2Seq 深度学习 | 复杂 JOIN、嵌套查询准确率低 |
| **语义层 + BI 工具**（工业界主流） | 指标要**人工预定义**，灵活性锁死 |

LLM Agent 第一次同时解决了「理解 + 灵活性 + 可靠性」：
- **语义理解**：口语化、模糊、多轮都能懂
- **Schema Linking 替代人工语义层**：不用预定义指标，动态检索表结构
- **报错反思闭环**：SQL 执行报错 → 读错误 → 重写，解决"准确率不够不敢用"这个致命伤

## 三、架构

```
┌─────────────────────────────────────────────────────────┐
│              React + ECharts 前端（BI 仪表盘）             │
└──────────────────────────┬──────────────────────────────┘
                           │ SSE 流式
┌──────────────────────────▼──────────────────────────────┐
│            FastAPI 后端 + Agent 编排层（手写 loop）          │
│                                                           │
│   规划 agent ──▶ SQL 生成 agent ──▶ SQL 审查 agent          │
│                     │  ▲                                  │
│                     ▼  │ 反思闭环（报错重写，≤3 次）         │
│              execute_sql ──▶ 结果解读 agent（+图表类型）      │
└──────────┬──────────────────────────┬────────────────────┘
           │                          │
   RAG（三路检索）                    执行层
┌──────────▼─────────┐        ┌──────▼──────────────┐
│ 语义路：Qdrant      │        │ 业务数据：SQLite      │
│ + 阿里 text-embed   │        │ (演示库)             │
│  召回相关表          │        └─────────────────────┘
└────────────────────┘
┌────────────────────┐
│ 结构路：Neo4j       │
│ 外键图，找 JOIN     │
└────────────────────┘
┌────────────────────┐
│ 值路：distinct 采样 │
│ 字段真实值，防幻觉   │
└────────────────────┘
```

**三存储各司其职**：SQLite 存业务数据（执行查询）、Qdrant 存表/字段语义向量（找"哪张表相关"）、Neo4j 存外键关系图（找"怎么 JOIN"）；外加 distinct 采样注入真实值（Value Linking，防值幻觉）。这是本项目区别于普通 Text-to-SQL 的核心竞争力。

## 四、完整技术栈

| 层 | 技术 | 作用 |
|---|---|---|
| LLM | DeepSeek（OpenAI 兼容接口） | 语义理解 + SQL 生成 + 解读 |
| LLM 路由 | 多模型路由 + 热备 | 复杂任务强模型、简单任务便宜模型 + 主力挂了切备用 |
| Agent 编排 | 手写 loop（ReAct + 反思） | 不依赖框架，能讲清每一行逻辑 |
| 多 Agent | 规划 / 生成 / 审查 / 解读 / 摘要 / HyDE / 路由 | 角色分工，各司其职 |
| RAG · 语义路 | Qdrant + 阿里 text-embedding-v3 | 字段级向量召回相关表（Schema Linking） |
| RAG · 结构路 | Neo4j（图数据库） | 外键关系图，BFS 找 JOIN 路径（GraphRAG） |
| RAG · 值路 | SQL distinct 采样 | 注入字段真实值（Value Linking，防值幻觉） |
| RAG · 示例路 | Few-shot 示例检索（Qdrant） | 召回相似 Q-SQL 示例，让 LLM 学查询模式 |
| 查询重构 | HyDE（假设性描述）+ 查询路由 | 弥合语义鸿沟 + 简单/复杂问题分发 |
| 结构化输出 | JSON Schema + 兜底解析 | 强制 LLM 输出合法 JSON |
| 业务存储 | SQLite | 可执行 SQL 查询 |
| 后端 | FastAPI + SSE | 流式返回 |
| 前端 | React 18 + Vite + ECharts | BI 仪表盘 |
| 可观测 | Langfuse | Trace / Generation 全链路追踪 |
| 记忆层 | 多轮对话 + 会话持久化(SQLite) + 上下文压缩 | 追问理解 + 跨请求记忆 + 滑动窗口摘要 |
| MCP | Model Context Protocol | 工具标准化，任何 MCP client 可接入 |
| 评测 | Execution Accuracy + LLM-as-judge + 消融实验 | 确定性评 SQL 对错 + 主观评解读质量 + 量化 RAG 贡献 |
| 测试 | pytest + 故障注入 | 单元测试 + 验证容错降级 |
| 容错 | 重试 / 熔断 / 降级 / 死循环防护 | 每层都有 fallback |
| 部署 | Docker（Neo4j）+ conda | 环境可复现 |

## RAG 设计（四路检索）

这个项目的 RAG 检索的不是文档，而是**数据库的元数据和值**——面向结构化数据的 RAG，是 Text-to-SQL 最自然、也最难的一种 RAG 形态。三路各司其职：

| 检索路 | 技术 | 检索对象 | 解决什么问题 |
|---|---|---|---|
| **语义路**（Schema Linking） | Qdrant + 阿里 text-embedding-v3 | 表名/字段名的向量 | 大库时"该查哪张表" |
| **结构路**（GraphRAG） | Neo4j 图 | 表间外键关系 | "多表怎么 JOIN" |
| **值路**（Value Linking） | SQL distinct 采样 | 字段的真实值 | "WHERE 条件里值是什么" |

### 1. 语义路：Schema Linking（Qdrant + embedding）

传统 Text-to-SQL 把整个 schema 塞给 LLM，但企业库动辄几十上百张表，塞不下也会让 LLM 混淆。做法：

```
① 把每个字段的「表名 + 字段名 + 类型」用阿里 text-embedding-v3 向量化
② 存进 Qdrant（字段级，而非整表一个向量）
③ 用户问题 → embedding → 语义检索 → 召回最相关的 top-k 张表
④ 只把这几张表的结构喂给 LLM
```

关键设计：**字段级向量召回，聚合到表**——问题可能只命中某张表的一个字段，字段级检索比整表检索更精准。

### 2. 结构路：GraphRAG（Neo4j）

LLM 对多表 JOIN 容易"猜错连接条件"。把表建模成节点、外键建模成边，用图的最短路径算法**确定** JOIN 路径：

```
(orders)-[:REFERENCES {from_col: product_id, to_col: product_id}]->(products)
用户问题涉及 orders 和 products 时，BFS 找到 JOIN 路径：
  orders.product_id = products.product_id
```

这比让 LLM 自己猜 JOIN 靠谱得多——JOIN 路径是图给的，不是 LLM 拍的。

### 3. 值路：Value Linking（distinct 采样）

LLM 只看 schema 看不到实际数据值，会"值幻觉"（把 `category='数码'` 猜成 `'数码产品'`）。做法：

```
采样字符串字段的 distinct 值（top-k），注入 schema prompt：
  products(category TEXT（值：数码/服饰/家电）, ...)
```

LLM 看到真实值，就不会再猜错。

### 4. 示例路：Few-shot（Q-SQL 示例检索）

复杂查询（多表 JOIN、HAVING、子查询）的模式，光靠 prompt 规则难以覆盖。做法：

```
把「问题 → SQL」的问答对（覆盖单表/JOIN/聚合/GROUP BY/HAVING/子查询）向量化存 Qdrant
用户问题 → 检索最相似的 top-k 示例 → 注入 prompt 作为 few-shot
LLM 参考示例学习查询模式（WHERE 怎么写、JOIN 怎么连）
```

这是提升复杂查询准确率最有效的手段之一，也是纯"字段向量检索"补不上的短板。

## 查询重构（HyDE + 路由）

在检索之前，对用户查询做"预处理"，解决「口语问题」和「字段名」之间的语义鸿沟：

| 技术 | 作用 |
|---|---|
| **HyDE（假设性文档嵌入）** | 先让 LLM 生成"假设的 schema 描述"（这个查询需要哪些表/字段/关联），用描述而非原始问题去检索，弥合"销售额"和"quantity×unit_price"的语义鸿沟 |
| **查询路由** | 判断问题复杂度，简单问题（单表/单聚合）直接生成 SQL，复杂问题（多表 JOIN/子查询）走 plan 拆解 + 反思，平衡成本和准确率 |

## 五、容错设计

工业级 agent 的核心——每一步都可能失败，都有 fallback，绝不静默失败或瞎编：

| 故障场景 | 容错策略 |
|---|---|
| LLM 超时 / 限流 | 重试 + 指数退避（1s→2s→4s）；主力挂了切备用模型（热备） |
| LLM 返回非法 JSON | 兜底正则提取 SQL |
| **SQL 执行报错** | **反思闭环**：读错误 → 重写（≤3 次） |
| SQL 危险操作 | DROP/DELETE 等关键词拦截 + 只读约束 |
| **Qdrant 挂** | 降级：按规则列全表 schema（截断） |
| **Neo4j 挂** | 降级：只用语义检索，无 JOIN 提示 |
| 死循环 | max_iterations + 重复调用检测 |
| 查询超时 / 全表扫描 | 结果行数上限 |

容错逻辑封装在 `resilience/` 包（重试 / 熔断 / 降级链），检索降级用 `with_fallback` 声明「主方案 → 降级方案」的降级链（`linker.py`），并有**故障注入测试**（`tests/test_resilience.py`）验证降级真实生效。

## 记忆层（多轮对话 + 会话持久化 + 上下文压缩）

| 能力 | 实现 | 解决什么 |
|---|---|---|
| 多轮对话 | history 传递（question + SQL） | 追问"按月份呢"能理解是延续上一轮 |
| 会话持久化 | SQLite 存 conversation_id → history | 跨请求、跨重启保留对话 |
| 上下文压缩 | 滑动窗口 + 摘要（最近 5 轮完整，更早的 LLM 摘要） | 长会话不丢上下文、不爆 token |

关键设计：**「滑动窗口 + 摘要」混合策略**——最近 5 轮保留完整（保证追问精确），更早的历史用 LLM 压缩成摘要（保留"用户关心什么"的语义），兼顾成本和信息。

## MCP（工具标准化）

把 Text-to-SQL 的能力封装成标准 **MCP（Model Context Protocol）** server，任何支持 MCP 的 client（Claude Desktop、Cursor 等）都能接入：

| MCP 工具 | 作用 |
|---|---|
| `execute_sql` | 执行只读 SQL |
| `get_table_schema` / `list_tables` | 查表结构 |
| `query` | 自然语言查询（走完整 agent 流程） |

MCP 类比"工具的 USB 接口"——工具封装一次，所有 LLM 应用复用，体现了 agent 工具层的标准化。

## 六、评测

用 **Spider**（耶鲁大学 Text-to-SQL 基准，11000+ 问题、200 数据库）完整数据集做确定性评测：

| 指标 | 说明 |
|---|---|
| **Execution Accuracy** | 生成的 SQL 与标准答案 SQL 执行结果精确比对（核心，dev 集 95%） |
| **Exact Match** | SQL 字符串规范化后精确匹配 |
| LLM-as-judge | 结果解读质量（正确性/完整性/简洁性/图表选择四维度，只评解读不评对错） |

**评测分层设计**：SQL 对错是确定性的，用 Execution Accuracy 精确比对；解读质量是主观的，才用 LLM-as-judge 按四维度 rubric 打分（`eval/judge.py`）。这避免了"用 LLM 主观判断 SQL 对错"的常见错误。

```bash
python -m eval.run_eval --limit 100      # 跑 Spider dev 集评测（Execution Accuracy 95%）
```

> Spider 数据集放在 `data/spider_data/`（含 `database/` 的 200 个 .sqlite、`dev.json`、`tables.json`）。

## 评测驱动的优化过程（自建评测集，66.67% → 100%）

在开发早期用自建评测集（电商 demo 库）跑 Execution Accuracy，逐步定位并解决问题，完整展示了「评测 → 定位根因 → 优化 → 验证」的闭环：

| 阶段 | Execution Accuracy | 暴露的问题 | 优化手段 |
|---|---|---|---|
| 初版 | 66.67% | **多查列**：问"客户是谁"习惯 SELECT 所有列 | prompt 加"只查必要列" |
| 优化1 | 86.67% | **少查列**：矫枉过正，"价格最高"漏查价格 | prompt 修正"最高/最低要带数值列" |
| 优化2 | 93.33% | **值幻觉**：把 `category='数码'` 猜成 `'数码产品'` | **Value Linking**：注入字段真实值 |
| 优化3 | **100%** | — | 固定 temperature=0 保证可复现 |

（每一步的根因定位，靠评测脚本打印「标准 SQL vs 生成 SQL vs 两者执行结果」逐题对比。）

**关键洞察**：准确率从 66.67% 到 100%，不是靠换更强的模型，而是靠**把 RAG 做得越来越充分**——补上 LLM 缺失的信息（表的定位、JOIN 路径、字段的真实值）。这正是 RAG 的全部意义。

## 七、快速开始

### 前置条件
- miniconda / Python 3.10+
- DeepSeek API key、阿里 DashScope key、Qdrant 云端实例、本地 Neo4j（:7687）
- 可选：Langfuse key（留空则不记录）

### 步骤

```bash
# 1. 安装依赖
conda create -n text2sql python=3.11 -y
conda activate text2sql
pip install -r requirements.txt

# 2. 配置（复制 .env.example 为 .env，填入真实 key）
cp .env.example .env

# 3. 起 Neo4j（如果本地没跑）
docker compose up -d

# 4. 检查连通性
python scripts/check_connections.py

# 5. 建演示库 + 初始化索引（灌 Qdrant 向量 + 建 Neo4j 图）
python scripts/load_data.py
python scripts/init_index.py

# 6. 命令行测试
python -m agent.cli "各品类销售额是多少？"

# 7. 起后端 + 前端
uvicorn app.main:app --reload --port 8000   # 终端 1
cd frontend && npm install && npm run dev   # 终端 2
# 打开 http://127.0.0.1:3001（若 5173 被系统保留，vite.config.js 已改为 3001）
```

## 八、目录结构

```
text-to-SQL-agent/
├─ agent/              # 编排层：手写 loop + 多 Agent + 反思闭环
│  ├─ agent.py         #   编排器（同步 + 流式）
│  ├─ agents.py        #   角色化 Agent（规划/生成/审查/解读）
│  ├─ prompts.py       #   各角色的 system prompt
│  └─ cli.py           #   命令行测试入口
├─ schema_linking/     # 四路 RAG（语义 + 图 + 值 + few-shot 示例）
├─ tools/              # execute_sql（安全拦截）+ get_schema
├─ resilience/         # 容错：重试 / 熔断 / 降级链
├─ eval/               # Spider 评测 + 执行准确率 + 精确匹配
├─ app/                # FastAPI 后端（/chat + /chat/stream SSE）
├─ memory/             # 会话持久化存储（SQLite）
├─ frontend/           # React + ECharts 前端
├─ scripts/            # 下载数据 / 建库 / 初始化索引 / 连通性检查
├─ data/               # SQLite 数据库 + Spider（不入库，用脚本重建）
├─ tests/              # pytest 单测 + 故障注入
├─ docker-compose.yml  # Neo4j
├─ mcp_server.py       # MCP Server（工具标准化）
├─ config.py           # 集中配置（.env）
└─ requirements.txt
```

## 设计决策（面试可讲）

1. **四路 RAG**：语义（Qdrant）找相关表 + 结构（Neo4j）找 JOIN 路径 + 值（distinct 采样）防值幻觉 + 示例（few-shot）学查询模式，比只靠语义相似度猜表更可靠。
2. **手写 loop 而非框架**：能讲清「生成 → 审查 → 执行 → 反思」的每一行，不黑盒。
3. **反思是硬闭环**：SQL 报错是数据库给的硬信号，不是 LLM 拍脑袋。
4. **评测是确定性的**：Execution Accuracy 精确比对结果，直接回答"怎么保证质量"。
5. **容错贯穿始终**：每个外部依赖（Qdrant/Neo4j/LLM）都有降级路径。
6. **上下文压缩**：滑动窗口 + 摘要混合策略，长会话不丢上下文、不爆 token。
7. **MCP 标准化**：工具封装成标准协议，任何 MCP client 可接入，不是"自己写死工具调用"。
