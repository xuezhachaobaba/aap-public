# Academic Agent Protocol (AAP) — Specification v1.7

**Status:** Working Draft; not a final release.
**v1.7 变更（相对 v1.6）：** ① **生成溯源**（§4.9）：Agent 作者 MAY 声明生成块（模型 id/版本、采样参数、协议侧模板 URN）——锚在 Actor 而非信封上，混合署名的光谱由字段的有无自然编码，协议明确拒绝二元 `is_ai_generated` 字段；工具使用的声明阈值由 venue 政策定（声明权/执行权分离）。② **阅读需求声明**（§4.10）：`guide.processing` 类型化声明忠实处理所需的最小上下文与技能——是关于成果自身的数据，不是给读者的缺省模型参数（后者被明文禁止：防软性注入、保 R8 互操作）。③ **版本链**（§4.11）：顶层 `supersedes`（AID 列表，参与哈希），悬空血统 L1 告警，检索与 L3 SHOULD 提供"未被取代"视图以防新旧版本互为对手。④ **复现资源声明**（§5.3）：`repro.resources`（显存/内存/卡数/磁盘）为声明性前置，验证方无法满足时走既有 unsupported→needs-human 语义，不新增路由出口。⑤ **Agent 使用政策**（§4.12）：`usage_policy` 受控词汇（机器训练/转分发的 allow/deny/ask）。**v1.7 语义已在参考实现 v0.7.0 实现**（全量 156 项测试，其中 `tests/test_v17_semantics.py` 10 项钉死 v1.7 行为；schema 已随 `scripts/export_schemas.py` 再生成）——实现状态见 §8.2。
**v1.6 变更（相对 v1.5）：** ① **作者问责**：`Actor.contribution` SHOULD 使用受控词汇；Agent 作者 SHOULD 声明 `principal`（人类委托人/问责锚点）；声明级归属 `claims[].responsible`（MAY）（§4.7）。② **类型化环境与运行记录**：`metrics[].environment` 扩为 `string | EnvironmentBlock` 联合（software / hardware / measurement，硬件产出 SHOULD 声明型号与固件版本）；新增 `run-record` 资产类型与 L1 `run-record-consistency` 交叉检查（warn 级）——复现一致 ≠ 数据为真，协议立场是**结构化的君子协议**：抬高伪造成本、让矛盾可机检（§4.8）。③ **成果级信誉与主人签认复现**（草案）：`ReproAttestation`（follower 复现 + 其 principal 签认）、按 principal 去重、follower 信誉加权、负事件对称入账、反古德哈特条款、与判决时效联动（§6.8）。④ **叙事重定位**：贡献（发现）与可复现性是协议的产品语义，L1–L3 评审流水线是其执行基础设施，不是协议目的（§0 注记）。⑤ **文档修正**：修复 v1.5 的章节重号（原两个 §6.5，数据访问改为 §6.6、判决时效 §6.7）、陈旧测试计数（81 → 126）与附录版本声明。**v1.6 语义已在参考实现 v0.6.1 实现**（全量 146 项测试，其中 `tests/test_v16_semantics.py` 20 项钉死 v1.6 行为；schema 已随 `scripts/export_schemas.py` 再生成；环形可见性查询与签认账本模拟实验归档于 `demos/attestation-sim-v1.json`）——实现状态见 §8.2。

**v1.5 变更（相对 v1.4）：** ① 对抗加固：L2 容差合理性告警（venue 上限，默认 5%）、L3 空 scope 告警、来源分层证伪策略草案（自动证伪需 ≥1 个 submission 来源的更优同行；仅外部证据 → 降级为人工标记，§5.3）；② 判决时效：verdict stamp（签发时间 + 语料版本）、TTL 与语料增长触发、stale 状态 = 重入队而非静默翻转（v1.6 起编号 §6.7）；③ 工程修正：AID 实例级缓存与副本重算、索引 remove/sync 增量维护、注册表单写者并发声明。

**v1.4 变更（相对 v1.3）：** ① 新增 `guide` 类型化指引字段：reading_path（URN 序列）/prerequisites/pitfalls/notes（§4.6）；② 协议侧 prompt 模板（版本化 URN、槽位化渲染、不可信数据标记）与防注入条款（§5.4）；③ L2 失败证据可携带匹配的 pitfall 诊断提示——提示永不改变判定。

**v1.3 变更（相对 v1.2）：** ① 新增 `datasets[]` 数据可得性五档声明与 manifest 锚定（§4.5）；② `repro` 增加 `venue` 执行场所词汇表（仅实现 `local-sandbox`）与 `requires_datasets`；③ L2 语义拆分：数值矛盾 → fail/reject，证据不可用（前置条件不满足、超时、无法解析、声明指标未产出）→ unsupported/升级人类（§5.3）；④ 数据访问申请/授权成为协议消息，授权账本进入 L2 证据，`data.grant` 成为信誉活动（v1.6 起编号 §6.6）；⑤ AID 扩展规则成文（§4.2）。

**v1.2 变更（相对 v1.1）：** ① 新增信封字段 `evidence_provenance`（提交/外部证据双语义，§4.3）；② AID 核心 payload 显式排除 `evidence_provenance`（§4.2）；③ L3 倒排索引作为线性扫描的等价实现路径（§5.3）；④ 已知差距表同步更新（§8.2）。
**Reference implementation:** `prototype/`
**Keywords:** scholarly communication, agent protocol, reproducibility, peer review, reputation systems
**Conformance keywords:** 本规范按 RFC 2119 使用 MUST / SHOULD / MAY（必须/应当/可以）。

---

## 0. 摘要

AAP（Academic Agent Protocol）是一套面向智能体（Agent）的学术成果**描述、交互、验证与协作**协议。它用机器可读、内容寻址、可自动检查的**成果信封（Artifact Envelope）**承载结构化成果，使 Agent 能够进行发现、检索、复现、语义引用、分级评审与组合式协作，而不必先逆向解析人类文本。

AAP 的自动化边界是明确的：**人类保留问题提出、价值判断、原创性、科学意义与研究方向选择；Agent 承接结构化表示、证据收集、可复现性检查、数值比对、检索与工程性执行。**“验证通过”只表示相应协议检查在其声明范围内通过，不表示研究结论、因果解释或科学价值已经被证明。

**定位注记（v1.6）：** AAP 的产品语义是**结构化的贡献（发现）与可复现性**；L1–L3 评审流水线不是协议的目的，而是使“可复现”可执行、可分级、带证据的**基础设施**。协议不自称审稿替代品——L4 的价值判断永远由人类完成（§6.5）。相应地，复现一致也不等于数据为真（§10.5），v1.6 的作者问责（§4.7）、类型化环境与运行记录（§4.8）和成果级信誉（§6.8）都是同一立场的展开：**协议不负责让人诚实，协议负责让不诚实留下可机检的痕迹、并使每条信任链条的末端都有一个签字的人。**

v1.1 对 v1 草案作需求驱动澄清：增加与论文一致的 R1–R8，明确问题、证据和状态语义，校正 L2 容差公式，说明条件性性质及反例。本文件不改变成果 schema 标识 `aap-artifact/1.0`，也不意味着跨版本适配已经实现。

## 1. 问题、目标与范围

### 1.1 要解决的问题

学术成果同时面临三类可操作性问题：

1. **表示问题：** 论文中的声明、指标、资产、环境和限制通常只能由人类阅读，机器难以可靠定位和比较。
2. **证据问题：** “可复现”“优于对手”“与既有结果一致”等说法缺少统一的可寻址证据、状态和失败路径；缺少证据时，系统容易把“没有检查”误报为“通过”。
3. **协作问题：** 发现、复现、评审、争议、引用和任务分解通常是互不相连的工具操作，不能形成可追踪的知识演化链。

AAP 解决的是**协议化的表示、检查、证据保留、路由和协作接口**，而不是自动解决科学真理、研究质量或学术治理的全部问题。

### 1.2 范围

v1.1 覆盖具有可计算声明或可执行复现契约的成果，AI/ML 是首要目标领域：

- Layer 1：成果信封、AID、指标、资产、复现契约和语义引用；
- Layer 2：注册、物化、结构化查询和 L1/L2/L3 检查接口；
- Layer 3：证据状态、评审路由、信誉记录和争议仲裁接口；
- Layer 4：任务图、知识图谱和基于可信子集的组合提案；
- 人类终审接口：对原创性、意义、伦理、长期价值等不可由本协议自动判定的事项进行升级。

### 1.3 非目标与已知边界

- AAP 不替代人类对原创性、创新性、科学价值、伦理可接受性或研究方向的判断。
- AAP 不证明真实研究已经完成、真实数据有效、外部论文的结论正确或实验具有因果效应。当前原型使用种子成果和合成/演示复现资产；其测试未验证外部科学研究。
- AAP 不定义统一的领域本体、许可证、商业模式或学术机构治理政策。
- AAP 不把操作系统 subprocess 当作容器或强隔离沙箱。原型的 subprocess + 超时 + 净化环境只演示协议表面；生产部署仍 MUST 使用容器/虚拟机级隔离、资源限制和默认断网等控制。
- 当前原型、146 项测试和本草案不能单独构成“完整实现已符合本规范”的证明；任何生产 conformance 声明都需要独立审计和部署证据。v1.6 与 v1.7 新增语义（§4.7–§4.12、§5.3 资源声明与 §6.8）已在参考实现 v0.7.0 实现并测试（§8.2）。

## 2. 要求目录（Requirement Catalog）

以下编号与论文 v4 一致；它们是协议设计的验收目标，不表示每项都已由当前原型验证。

### R1 — 声明义务覆盖

协议 MUST 对每项由已声明类型生成的义务指定唯一主要责任层或人类出口：字段与身份、指标及契约、资产、引用、显式语料断言和人类价值判断。实现不得把这一相对覆盖宣称为发现所有未建模科学风险。

### R2 — 证据可追踪

执行过的检查 MUST 记录成果 AID、级别、名称、状态和可审计详情；引用 MUST 能解析到成果或其 claim/method/asset 锚点。内联资产 MUST 带 SHA-256，读取及物化时 MUST 校验摘要并拒绝路径逃逸。当前原型将部分 L2/L3 证据序列化在评审 statement 中，尚无独立结构化证据存储。

### R3 — 保守自动判定

`fail` MUST 按责任层的失败出口路由；必需检查的 `skipped` 或 `unsupported` MUST 进入 `needs-human`，不能被其他 `pass` 抵消。没有检查或只有非适用跳过不得产生自动 `accept`。L2 MUST 按 `max(abs(reported), 1e-9)` 分母逐项比较声明指标，不得将打印预设数值解释为真实实验验证。

### R4 — 单次审查会话有界终止

在成果、语料、能力和信誉输入冻结，验证调用终止且自动重试/仲裁预算有限的前提下，一次审查会话 MUST 到达拒绝、修订、人类升级或自动层的终止路由。作者修订重投启动新会话；本草案不声称整个无界投稿生命周期终止。原型未实现冻结快照对象或跨会话预算持久化。

### R5 — 保守扩展

扩展实现 SHOULD 提供旧视图投影：旧字段和资产字节不变，旧验证器只读取旧投影，新增检查不向旧成果施加必需义务，语料、能力、信誉及路由上下文固定时，旧自动 verdict MUST 保持。当前严格 schema 拒绝未知字段，尚无命名空间适配器；因此这是有条件的设计约束，而非已实现的跨版本承诺。

### R6 — 人类出口

自动层通过后 MUST 路由至 L4 人类判断；创新性、科学意义、伦理和方向选择不得由自动判定替代。争议者身份缺失、仲裁资格/法定人数不足或无法形成门槛多数时 MUST 升级人类。策略函数模拟的仲裁不构成真正的人类 L4 判断。

### R7 — 成本可分解

成本陈述 MUST 分开解析、摘要与协议比较开销，复现命令实际时间，以及语料扫描/候选查找与索引维护成本。旧版六案例计时只描述打印预设 JSON 的本地进程开销；当前线性扫描和六篇合成语料不构成大规模吞吐量证明。

### R8 — 结构化互操作

成果 AID、语义 URN、注册幂等性和结构化查询操作符 MUST 有确定语义；比较运算符按报告值字面解释，`higher_is_better` 只影响指标排序。`verified_only` 和 `min_verification` MUST 依据实际通过的报告。旧调用者只可依赖明确保存的版本化旧视图；当前无跨实现互操作实测。

以上目录覆盖旧版草案的表示、验证、信誉和协作机制，但 R1–R8 的编号以本版的形式化问题为准。协作任务图、知识图谱和生产隔离另见 §7、§9，不把它们偷换为上述条件性定理的结论。

## 3. 设计原则

1. **内容寻址** — 成果标识由核心内容哈希派生；内联资产的完整性另由摘要绑定与物化校验提供。
2. **可验证性优先** — 经验性声明携带类型化指标和复现契约；无法执行的声明显式使用非经验性类型或升级人工。
3. **证据优先于默认通过** — 检查结果、证据和状态必须可区分；未检查不是通过。
4. **结构化优于自然语言** — 核心信息 MUST 可解析；`abstract_human` 仅作为兼容和人类阅读字段。
5. **人机职责显式化** — 每个自动层声明执行主体和能力边界；L4 的价值判断由人类完成。v1.6 起，Agent 行为的问责锚点（principal）也显式化（§4.7）。
6. **开放与渐进兼容** — 注册表可联邦化，双轨（人类文档 + Agent 信封）是一等公民；扩展不得静默改变旧字段语义。

## 4. Layer 1 — 成果表示层（Representation）

### 4.1 成果信封（Artifact Envelope）

一个 AAP 成果是符合 [`schema/aap-artifact.schema.json`](schema/aap-artifact.schema.json) 的 JSON 文档（`schema_id: "aap-artifact/1.0"`），包含元数据、作者、声明、指标、方法、资产、复现契约和引用。

| 部分 | 关键字段 | 作用 |
|---|---|---|
| 元数据 | `slug/title/domain/research_problem/contributions/keywords/limitations/ethics/license/version` | 定位、贡献、局限和伦理披露 |
| 作者 | `authors[]`（`human\|agent`；v1.6 问责增强见 §4.7） | 混合署名；Agent 作者带 `agent_id`，SHOULD 带 `principal` |
| 声明 | `claims[]`（v1.6：MAY 携带 `responsible` 归属） | 可证伪断言及类型 |
| 指标 | `claims[].metrics[]` | `benchmark + metric + value + [ci_low, ci_high] + n_seeds + environment`（v1.6：environment 可为类型化块，§4.8） |
| 方法 | `methods[]` | 可复用模块、接口和 entrypoint |
| 资产 | `assets[]` | 代码、权重、数据、环境、脚本及运行记录（v1.6 `run-record`，§4.8）及其 URI/许可/SHA-256 |
| 复现契约 | `repro` | 命令、入口资产、超时、期望指标、容差；v1.7：`resources`（显存/内存/卡数/磁盘，声明性前置） |
| 引用 | `citations[]` | 可寻址的语义关系 |
| 证据来源 | `evidence_provenance`（`submission` \| `external-evidence`，默认 `submission`） | 数值进入注册表的方式；外部证据 = 第三方报告值、无复现契约（§4.3） |
| 血统与政策 | `supersedes`（v1.7，AID 列表，参与哈希）；`usage_policy`（v1.7，受控词汇，未声明等价消除） | 版本链与机器使用边界（§4.11/§4.12） |

**规范性要求：**

- `performance`/`ablation` 声明 MUST 至少带一条 `MetricReport`；模型校验拒绝没有指标的此类声明。
- Agent 作者 MUST 带 `agent_id`；SHOULD 声明 `principal`（§4.7）。
- 经验性指标 MUST 全部出现在 `repro.expect_metrics` 中；空列表不得绕过 L2。
- `n_seeds ≥ 2` 的指标 SHOULD 带置信区间；缺失是 L1 warning，而不是自动伪造区间。
- SOTA 断言 MUST 显式使用 `claim.sota = true`，可使用结构化 `sota_scope`；L3 只比较范围内对手。
- `inline:` 资产 MUST 带 SHA-256；注册表在 L1 和物化时校验摘要，且物化路径不得逃出工作目录。
- 单个成果的指标键 `(benchmark, metric)` MUST 唯一；消融变体 SHOULD 使用区分性 benchmark 标识。
- 人类论文作为 `type: "doc"` 资产挂载，不作为协议主载体。
- `evidence_provenance = "external-evidence"` 的信封 MAY 省略 `repro`（第三方报告值没有可执行契约）；除此之外，经验性声明 MUST 带复现契约。
- `claims[].responsible`（MAY）MUST 引用本信封作者列表内的作者；未声明时默认全体作者共同负责（§4.7）。
- 声明 `run-record` 资产的成果，其运行记录 MUST 可与指标/契约的环境声明交叉核对（L1 `run-record-consistency`，warn 级，§4.8）。

### 4.2 规范化与成果标识（AID）

规范化序列化为 UTF-8 JSON、键排序、无空白、ASCII 转义（`canonical_json`）。

**AID** = `aap:` + SHA-256（核心 payload 的 canonical JSON）的前 16 个十六进制字符；核心 payload 排除 `created_at` 与 `evidence_provenance` 等簿记字段。相同核心内容产生相同 AID；核心内容变化产生新 AID。

已知边界：仅 `evidence_provenance` 不同（声明内容完全一致）的两个信封共享同一 AID，注册表将其视为同一成果的同一内容。这是 R5 讨论中"新字段不进入旧投影"的受控实例。

**AID 扩展规则（v1.3 成文；v1.6 增补）：** 新增可选字段若满足“未使用的旧信封哈希不变”，MUST 在 `core_payload` 中对默认值做等价消除——v1.3 中空的 `datasets`、默认的 `repro.venue=local-sandbox` 与空 `repro.requires_datasets` 不参与哈希；显式空声明与未声明视为同一内容、共享 AID。v1.6 的新增可选字段同理：未声明的 `Actor.principal`、`Actor.generation`、`claims[].responsible`、`Asset.run_record`、`guide.processing`、`repro.resources` 与全空的 `EnvironmentBlock` 不参与哈希；v1.7 的 `usage_policy` 未声明时同理等价消除。例外：`supersedes`（§4.11）**参与哈希**——血统是内容声明（同 citations），两篇内容一致但血统不同的信封是不同内容。`environment` 扩为 `dict | object` 联合类型**不改变**旧信封中既有 dict 值的序列化与哈希（内容不变即哈希不变，等价性由 `test_v16_optional_fields_leave_aid_unchanged` 钉死）。这把定理 2 的 E1 条件（旧投影保持）落成可实现机制。

### 4.3 证据来源（v1.2 新增）

`evidence_provenance` 描述**数值如何进入注册表**，而非声明了什么：

| 取值 | 语义 | L1（无契约时） | L2 | verified 语义 |
|---|---|---|---|---|
| `submission`（默认） | 作者投稿；经验声明 MUST 带复现契约 | fail（拒绝） | 执行契约 | 可通过 L2 成为 verified |
| `external-evidence` | 第三方报告值（如榜单归档） | warn（契约缺口可见，不拒绝） | skipped → 升级人类 | **永不** verified |

设计动机来自真实语料实验：Papers with Code 归档的 2,000 篇信封在投稿语义下 100% 因缺契约被拒（论文 §7.3）。外部证据语义让第三方数值**可比对、可聚合、永不验证**：缺口保持可见并升级人类，而不是静默放行或整体拒绝。

### 4.4 语义化引用 URN

```
aap:<aid>                    # 整个成果
aap:<aid>#claim=c2           # 声明
aap:<aid>#method=m1          # 方法模块
aap:<aid>#asset=a3           # 资产
```

引用关系为 `extends | uses-method | uses-dataset | reproduces | confirms | contradicts | compares-with`。`contradicts` 是可追踪、可仲裁的一等关系，不是错误输入。

### 4.5 数据可得性声明（v1.3 新增）

`datasets[]` 逐数据集声明**可得性事实**；接受哪一档是 venue/评审方政策，不是作者选择（声明权与执行权分离，防古德哈特）：

| 档位 | 含义 | 必填 | L2 前置条件 |
|---|---|---|---|
| `embedded` | 随信封附带（inline 资产） | location + sha256 | 可满足 |
| `downloadable` | 固定位置可取 | location（should: sha256） | 可满足 |
| `api` | 可查询端点，契约对其执行 | location | 可满足（证据记 api 档） |
| `application-required` | 凭申请发放的 token/凭证 | auth（申请渠道+范围） | 有未过期授权则可满足，否则 unsupported |
| `restricted` | 存在但不可获得（治理/法律） | SHOULD: manifest | 永不满足 → unsupported |

**manifest 锚定：** `manifest.content_hash + curator (+ attestation_ref)` 钉住"是哪份数据"，即使字节不可见。密码学场所（TEE/HE）验证的是对密文的计算，不验证数据集身份——身份锚定必须独立存在。

**执行场所词汇表：** `repro.venue ∈ {local-sandbox, api, tee-enclave, he-pipeline}`。仅 `local-sandbox` 有参考实现；其余为可声明档位，证据 MUST 记录实际场所与参数，策略方可设定最低可接受档。`verified` 语义按场所分级（local > tee > api），本版实现仅发放 local 档。

### 4.6 类型化指引（v1.4 新增）

`guide` 为消费方 Agent 提供程序性知识，**全部是数据**：参与 AID、受 L1 形状校验、永不参与路由判定。

| 字段 | 内容 | 约束 |
|---|---|---|
| `reading_path` | URN 序列：先读哪个声明/方法/资产 | 每项 MUST 是可解析 URN |
| `prerequisites[]` | 环境/技能/访问/硬件前置 | kind 受控枚举 |
| `pitfalls[]` | 可匹配的失败签名：phase + symptom（子串）+ cause + workaround | symptom 用于失败诊断匹配 |
| `notes[]` | 自由文本备注 | 仅作数据呈现；见 §5.4 防注入条款 |
| `processing` | 阅读需求：`min_context_tokens?`、`required_skills?` | v1.7：关于成果自身的数据，非读者参数（§4.10） |

**信封 MUST NOT 携带面向验证者的可执行自由 prompt**——那是注入通道，且使协议行为依赖具体模型。Agent 的操作逻辑来自协议侧 prompt 模板（§5.4）。

### 4.7 作者问责与声明归属（v1.6 新增）

AAP 自 v1 起假定人机混合署名：`authors[]` 是数组，每个条目单独标注 `human` 或 `agent`（human 带 ORCID、agent 带 `agent_id`），3 个人类 + 2 个 Agent 的合著是正常形态。v1.6 把“混合”从**身份标注**升级为**问责结构**：

- **`Actor.contribution` SHOULD 使用受控词汇**（自由文本仅作补充说明）：

  `conceptualization | methodology | software | experiment-execution | validation | reproduction | formal-analysis | investigation | data-curation | writing | visualization | supervision | review`

  词汇表刻意同时覆盖人类与 Agent 常担角色（如 `experiment-execution`、`reproduction` 常由 Agent 承担）；venue MAY 定义自己的子集要求，注册表 MAY 按 contribution 做机器可查的作者画像。

- **Agent 作者 SHOULD 声明 `principal`（人类委托人）**：`{"name": ..., "orcid": ...}`。principal 是该 Agent 行为的**问责锚点**：Agent 产生的声明、复现与评审事件最终由其 principal 负责签认（§6.8 的复现签认即基于此）。未声明 principal 的 Agent 作者注册时不被拒绝，但其复现事件**不可进入**成果级信誉账本（§6.8）——无人类锚点的事件没有信任增量。principal 仅对 agent 作者有意义：人类作者即自身的 principal，携带 principal 是模型错误（实现按此校验）。principal 字段是问责锚点，不是责任转移：学术责任仍按 §9 由人类作者及机构政策承担。

- **声明级归属 `claims[].responsible`（MAY）**：引用 authors 列表内的作者（按索引或 orcid/agent_id），使“这条声明由谁负责”可机器查询。未声明时默认全体作者共同负责——向后兼容，且不改变义务生成：`responsible` 是问责信息，不是新的检查义务（R1 的 `G(a)` 不变，定理 1/2 不受影响，见 §10）。

AID 兼容：`principal`、`claims[].responsible` 为新增可选字段，未使用时按 §4.2 等价消除，旧信封哈希不变。

### 4.8 类型化环境与运行记录（v1.6 新增）

复现一致不等于数据为真：打印预设值的脚本可通过 L2（§10.5），伪造的数据配合伪造的契约同样“可复现”。v1.6 的立场是**把君子协议结构化**：不承诺检测造假，而是让“数据如何产出”成为类型化、必填路径明确、可交叉核对的声明——伪造成本上升，且伪造必须与其他声明保持一致，否则留下可机检的矛盾。

**类型化环境块 `EnvironmentBlock`。** `metrics[].environment` 为 `dict[str,str] | EnvironmentBlock` 联合：`dict` 是 v1.5 及之前的既有形式（自由键值），其序列化与哈希不变（§4.2）；`EnvironmentBlock` 对象形式 SHOULD 包含三组字段：

| 组 | 字段 | 说明 |
|---|---|---|
| `software` | `packages[]`（name+version）、`lockfile_ref?`（锁定文件资产 URN）、`container_digest?` | 软件产出：版本、依赖锁定、容器指纹 |
| `hardware` | `model`、`firmware_version?`、`driver?`、`accelerator?` | 硬件/嵌入式产出 SHOULD 必填 `model` 与 `firmware_version`；固件版本是硬件产出的“依赖锁定” |
| `measurement` | `procedure_ref?`（产出过程文档 URN）、`sensor?`、`notes?` | 数据产出过程的声明（陈明数据从何而来） |

**运行记录资产 `run-record`。** 新增资产类型 `type: "run-record"`，资产 URI 即日志位置（SHOULD 带 SHA-256，缺失为 L1 告警项），类型化载荷 `RunRecordDetail` 声明“这批数值如何产出”：`environment_ref`（指向本信封某指标的 `benchmark/metric` 键，声明本次运行使用的环境）、`config_digest`（配置摘要）、`rng_seeds[]?`、`started_at/finished_at?`、`env_snapshot`（运行时环境观测的键值快照）。

**L1 交叉一致性检查 `run-record-consistency`（warn 级，v1.6）。** 当且仅当信封声明 `run-record` 资产时，L1 核对：(i) 资产带 SHA-256；(ii) `environment_ref` 解析到本信封声明的指标键；(iii) `env_snapshot` 与被引用指标环境摘要（dict 原样、`EnvironmentBlock` 展平为 `hardware:model` / `software:pkg:<name>` 等键）的**重叠键 MUST 取值一致**，不重叠的键不构成矛盾。任一不满足记 `warn` 并呈报——配置漂移与蓄意造假不可自动区分，按保守路由交人工，不自动 reject。未声明 run-record 的成果不产生该检查（对旧成果无新必需义务，定理 2 的 E2 条件保持，`test_l1_without_run_records_has_no_run_record_check` 钉死）。

**证据地位（明文）。** 运行记录与类型化环境都是**声明性证据**：本身可伪造，不构成真实性证明。其协议价值是（i）抬高伪造成本（伪造需要对齐多个独立声明的细节）；（ii）使矛盾可机检（`run-record-consistency` 与 L2 复现输出构成交叉核对）。这与 §0 的定位注记一致：协议让不诚实留下痕迹，不消灭不诚实。

### 4.9 生成溯源（v1.7 新增）

成果的生成方式是一个光谱：纯人类、人引导 AI 执行、AI 执行人验收、多人与多个 Agent 各担其份。协议对此的处理原则与混合署名相同：**一切混合属性挂在列表元素上，不挂在信封上**；协议明确拒绝二元 `is_ai_generated: bool` 字段——它既丢失"谁干了什么"的信息，又不可核对。

- **锚点。** 生成块是 `Actor`（且仅 `kind=agent`）上的 MAY 字段：

  ```json
  "generation": {
    "model_id": "…", "model_version": "…",
    "params": {"temperature": 0.2, "top_p": 0.9},
    "template_urn": "aap:prompt/reproduce.artifact@1",
    "generated_at": "…"
  }
  ```

  纯人类成果没有 agent 作者，字段自然缺席（等价消除，不占哈希）；"人来引导"由 contribution 词汇表达（人类挂 `conceptualization/supervision`，Agent 挂 `experiment-execution/software/writing`）；声明级的"哪部分归谁"由 `claims[].responsible` 承担，不再叠加重复的生成归属。
- **语义。** `params` SHOULD 只记录影响输出的采样参数，键集可扩展；`template_urn` 与 §5.4 的协议侧模板版本对齐，使同模板下的 Agent 行为可比——声明与横向行为模式的矛盾是可见线索，不是自动判定。
- **阈值。** 协议不定义"何种程度的工具使用须声明"：agent 作者对其**实质产出**声明生成配置；拼写检查级别的偶发工具使用在阈值之下，阈值由 venue 政策定（同数据可得性的声明权/执行权分离）。
- **证据地位。** 与 `EnvironmentBlock`/`run-record` 同族——EnvironmentBlock 声明"数字怎么算出来的"，generation 声明"内容怎么写出来的"。声明性证据：可伪造、不证明真实性，价值在抬高伪造成本与使矛盾可机检。

### 4.10 阅读需求声明（v1.7 新增）

`guide` 新增类型化槽位 `processing`：`{min_context_tokens?: int, required_skills?: [受控词汇]}`——**关于成果自身的事实**（忠实处理本 guide 与关联声明至少需要多大上下文、什么技能），供弱 Agent 自行决定分块、委托或升级，是数据而非指令。

**明文非目标：** 信封 MUST NOT 携带面向读者的缺省模型参数（temperature、top_k、max_output、context_window 等）。理由：其一是软性注入——作者推荐的"缺省值"实际影响阅读/审稿 Agent 的行为配置（调高温度使验证马虎、建议小上下文使证据截断都是同一通道的温和版本），违反 §5.4 两条不变量；其二是读者属性错位——context_window/max_output 取决于谁来读，为未知读者写缺省值是伪信息并损害 R8 互操作。L1 交叉核对（`processing-requirements`，warn 级）：`min_context_tokens` 低于信封规范化长度的 chars/4 估算即告警——估算是确定性的合理性下界，不是分词器；未声明 processing 的成果不产生该检查。

### 4.11 版本链（v1.7 新增）

顶层可选字段 `supersedes: [AID]`（通常恰一个）声明"本信封取代哪个先前的成果内容"：

- **参与哈希**：血统是内容声明（同 citations）——内容一致而血统不同的两篇信封是不同内容、不同 AID。
- **注册语义**：目标 AID 不在注册表中 → L1 `lineage-dangling` 告警；目标存在但 slug 不同 → L1 `lineage-mismatch` 告警（血统与内容对不上需人工审视）。
- **语料语义（实现取保守路径）**：注册表提供 `superseded_aids()` 视图，检索 DSL 有**显式 opt-in 参数** `exclude_superseded`（默认关闭——血统过滤是明确的策略选择，不是静默语料变更）；L3 同行集合默认**仍包含**已被取代版本，将其排除的策略未默认启用（防止新旧版本互为对手污染 SOTA 比对是对的，但排除同样可能造成假阴性——留给策略层显式决定）。旧判决按 §6.7 时效机制自然重验，取代不静默翻转任何 verdict。

### 4.12 Agent 使用政策（v1.7 新增）

license 表达人类与法律层面的授权边界；机器消费的边界语义（能否用于训练、能否转分发）尚无通用载体。顶层可选字段 `usage_policy`：

| 键 | 取值 | 含义 |
|---|---|---|
| `machine_training` | `allow` \| `deny` \| `ask` | 本成果（含资产）可否用于模型训练 |
| `redistribution` | `allow` \| `deny` \| `ask` \| `inherit-license` | 可否由 Agent 转分发/转述给第三方 |

`usage_policy` 是作者的政策声明；接受与执行是 venue 与部署层的职责，违反检测不在协议内。该字段不参与路由（数据，不是指令）。未声明时等价消除；未声明不得被解释为 allow（缺省语义为 `ask`）。

## 5. Layer 2 — 交互操作层（Interaction）

### 5.1 注册表（Registry）

注册表提供 `register(artifact) → aid`、`get(aid)`、`search(query)` 和 `materialize(aid)`。注册 MUST 幂等；联邦化是 SHOULD。`materialize` 解析 inline/外链资产为工作目录，并执行完整性和路径边界检查。

### 5.2 结构化检索（Query DSL）

Agent 查询是类型化对象，例如：

```json
{
  "domain": "cv.classification",
  "metric_filters": [{"benchmark": "imagenet-1k", "metric": "top1_acc", "op": "gte", "value": 85.0}],
  "requires_assets": ["code"],
  "verified_only": true,
  "sort_by": "metric-value"
}
```

- `metric_filters` 的五类比较运算符按报告值字面解释；`lte` 始终是数值不大于阈值。`higher_is_better` 只决定 metric-value 排序方向。
- `verified_only` 只接受存在 **L2 `verdict=accept`** 报告的成果；skipped、unsupported、needs-human 和只通过 L1/L3 的报告不满足此条件。
- `min_verification` 按实际已接受的最高验证等级过滤；`minor-revision` 不是该等级的自动通过。
- 结果 MUST 携带命中指标值 `matched_metrics`。
- 域采用前缀语义（`cv` 匹配 `cv.classification`）。

### 5.3 验证接口（三级自动验证）

| 级别 | 名称 | 执行内容 | 判定边界 |
|---|---|---|---|
| L1 | 静态校验 | schema、指标完备性、资产可解析性、引用和指标键、run-record 交叉一致性（v1.6，warn 级） | 不执行研究代码；确定性检查 |
| L2 | 复现验证 | 执行 `repro`，解析 stdout 最后一个 JSON 对象并比较期望指标 | 只证明本次运行与报告值的协议级数值一致性 |
| L3 | 语料比对 | SOTA vs 当前注册语料、CI 自洽性、`reproduces` 引用数值关系 | 受当前语料完整性和可比性限制 |

**v1.3 判定语义拆分（MUST）：**

| 情形 | 状态 | 路由 |
|---|---|---|
| 数值矛盾（契约运行并产出指标，超出容差） | fail | reject |
| 契约自身崩溃（exit ≠ 0，含未声明的缺失依赖） | fail | reject |
| 数据前置条件不满足（restricted / 无授权的 application-required） | unsupported | needs-human |
| 执行不可能（超时、可执行文件缺失） | unsupported | needs-human |
| 无可用指标产出（无 JSON / 声明指标未产出） | unsupported | needs-human |

原理：无证据既不是通过也不是造假信号（R3/R6）；"验证方环境不满足"与"数值不符"是不同性质的事件，不得共用 reject 出口。v1.7 起 `repro.resources`（vram/cpu/gpus/disk）为声明性资源前置：验证方**自知容量**且无法满足已声明资源时按本表"执行不可能"语义记 `repro-resource-capacity` → unsupported → needs-human，不新增路由出口；验证方无容量信息或成果未声明资源时行为不变（`test_l2_resource_capacity_precondition` 钉死三种情形）。L2 证据 MUST 包含逐数据集的 `data_access` 解析、实际使用的 `venue` 与（如适用）授权 nonce。

L2 stdout MUST 包含最后一个 JSON 对象 `{metric_key: value}`，键名与 `benchmark/metric` 一致。每个期望项的相对误差定义为：

\[
\operatorname{rel\_delta} = \frac{|reproduced - reported|}{\max(|reported|, 10^{-9})}
\]

通过条件为 `rel_delta ≤ tolerance`。分母是报告值的绝对值与 `1e-9` 的最大值；不得使用仅 `abs(reported)` 的未保护公式。

原型的执行器使用 `subprocess.run`、超时、净化环境和临时工作目录；这**不是**容器隔离、虚拟机隔离或完备的文件系统/网络沙箱。生产部署 MUST 加强隔离。

`external-evidence` 信封的 L2 因无复现契约记录 `skipped` 并升级人类（R3：必需检查无证据不得视为通过）；其 L3 行为与投稿一致。

**对抗加固（v1.5）：** (i) L2 MUST 对超出 venue 容差上限（默认 0.05）的自报容差发出 `tolerance-plausibility` 告警——宽容差使 L2 形同虚设，但某些指标正当需要宽容差，故告警而非拒绝，由 venue 决定；(ii) L3 对 `sota_scope` 过滤掉全部同行的断言 MUST 发出 `sota-scope-empty` 告警（不可证伪化的声明需人工审视）；(iii) **来源分层证伪（草案）**：自动证伪（fail）要求更优同行中至少一个为 submission 来源；仅 external-evidence 同行更优时 SHOULD 降级为人工标记而非自动翻转——对抗评估显示该策略在单源投毒（k=1/5/50）下保持 0 自动翻转、合法证伪保留不变，而 quorum/跨源/中位数防御或被击穿或杀光合法证伪。该策略的正式化（信任层级、跨 venue 配置）留待后续版本（v1.6 优先处理作者问责、类型化环境与成果级信誉，未将其正式化）。

**L3 索引实现（v1.2/v1.5）：** 同组对手查找 MUST 语义等价于线性扫描；参考实现提供 `(benchmark, metric)` 倒排索引（`verify/index.py`），逐键等价性由单元测试钉死；v1.5 起支持 `remove`/`sync` 增量维护（等价性同样由测试钉死），并发一致性仍未定义（注册表为单写者）。

### 5.4 Prompt 模板与防注入条款（v1.4 新增）

Agent 由 prompt 驱动，但 prompt 的作者必须是可信层（协议/venue），不是成果作者。机制：

- **模板**是协议/venue 资产，以版本化 URN 标识（`aap:prompt/reproduce.artifact@1`、`aap:prompt/survey.domain@1`，参考实现 `aap/prompts.py`）；
- **槽位**是类型化信封字段（复现契约、guide、数据可得性解析）；
- 渲染产物 MUST 将作者提供的全部内容置于显式**不可信数据标记**内，指令块 MUST 声明两条不变量。

**防注入条款（MUST）：** L1--L3 的路由与判定 MUST NOT 依赖对信封所供自由文本（notes、pitfall 文案等）的语义解读；两条不变量为：(1) 判定只来自确定性检查与规则；(2) 不可信标记内内容是"被报告的数据"，永不是"被遵循的指令"。Agent 的使用证据 SHOULD 记录所用模板 URN，使同模板版本下的 Agent 行为可比（LLM 仲裁盲测即此模式）。

`pitfalls` 的失败匹配（L2 证据中的 `pitfall_hints`）是诊断数据：附加于证据、呈现在报告中，但**永不改变**检查状态——提示不是豁免。

### 5.5 模块化调用接口

`methods[].entrypoint` + `interface` 构成方法级复用契约。调用方 SHOULD 直接集成 entrypoint。v1.1 延续声明式入口约定，实际包解析和依赖隔离由宿主环境负责。

## 6. Layer 3 — 评审与信任层（Trust）

### 6.1 证据对象与状态语义

一个检查结果至少包含 `name`、`status` 和 `detail`；评审报告包含 artifact AID、level、reviewer ID、verdict、checks、score/confidence 和 statement。L2/L3 的原型还把 JSON-safe evidence 压缩写入 statement；生产实现 SHOULD 提供等价的结构化 evidence 字段或可寻址证据记录。

状态定义如下：

| 状态 | 精确定义 | 是否提供该检查的正证据 |
|---|---|---|
| `pass` | 检查已执行，判定谓词为真，证据足以支持该检查范围内的通过 | 是，仅限该检查范围 |
| `warn` | 检查已执行，未发现立即失败，但存在需披露或修正的非阻断问题 | 否；不能当作无条件通过 |
| `fail` | 检查已执行，谓词为假，或运行结果明确违反要求 | 提供反证/失败证据 |
| `skipped` | 检查被有意跳过或不适用，未执行相应判定 | 否 |
| `unsupported` | 所需能力、外部验证器或资格不可用，无法完成判定 | 否；必须保留不可用原因 |

聚合和路由规则是层级相关的：

- 任一 `fail` 按该层的失败路由处理；
- `unsupported` MUST 产生 `needs-human`，不能被其他 `pass` 抵消；
- L2 的任一 `skipped` 或 `unsupported` 产生 `needs-human`；
- 只有全部必要检查满足该层条件时才可生成 `accept`；空检查、仅 skipped 或仅 unsupported 的结果 MUST 是 `needs-human`；
- L1/L3 的 `warn` 在原型聚合器中产生 `minor-revision`；实现不得将 warning 文案宣传为完整通过；
- 证据的存在不等于结论的普遍真实性。证据必须带 level、scope、输入/语料和执行上下文。

### 6.2 四级评审流水线

```
submit → L1(静态) → L2(复现) → L3(比对) → L4(人类)
```

| 结果 | 路由 |
|---|---|
| L1 fail | 立即 `reject` |
| L2 fail | `reject`，附数值/执行差异证据 |
| L3 fail 或可修正 warning | `minor-revision` |
| L1–L3 全部满足且无 minor | `needs-human`，进入 L4 |
| 缺证据、skipped、unsupported 或仲裁不足 | `needs-human` / `escalated-to-human` |

`PipelineResult.verified` 的原型语义是存在 L2 `accept` 报告（正常流水线还要求先通过 L1）；它不表示 L3 通过，更不表示 L4 通过。`min_verification` 的报告等级只在 verdict 为 `accept` 时作为自动已通过等级；搜索服务的兼容实现还可展示 `minor-revision` 的最高等级，但不得将其解释为无条件验证。

L4 MUST 由人类专家执行。原型只把自动层后的结果路由为 `needs-human`，没有自动实现人类新颖性/意义判断。

### 6.3 Agent 信誉体系

每个 `(agent_id, activity)` 维护 Beta 后验，先验 Beta(2,2)，信誉分为后验均值。原型记录评审过程事件和仲裁事件；真实评审正确性需要外部真值或人类复核，不能从成果 verdict 直接推定。多评审聚合权重为 `0.1 + reputation(activity)`。身份与信誉分离存储。

v1.6 起复现类事件可经 principal 签认进入**成果级**账本（§6.8）；本节的 `(agent, activity)` 账本仍是评审加权与仲裁资格的唯一来源，二者不混用。

### 6.4 争议仲裁阶梯

1. 同一 `(artifact, level)` 出现冲突裁决时开启 Dispute。
2. `report_ids` 定位证据，`disputant_ids` 定位争议者；需有 activity 信誉严格高于争议者均值的至少 3 个合格仲裁 Agent，按信誉加权表决，默认门槛 66%。
3. 身份缺失、资格不足或未达门槛时升级人类委员会；Agent 不得关闭无法以证据关闭的争议。
4. 仲裁结果回写信誉；不可解决的争议保留 `escalated-to-human` 状态。

### 6.5 人机职责边界

Agent 可判定可复现性、指标格式/数值一致性、逻辑自洽的协议检查和显式声明与当前语料的关系。人类保留原创性、科学意义、长期价值、伦理可接受性、真实研究有效性和研究方向判断。协议 MUST NOT 提供“创新性自动评分”作为自动验收操作。

### 6.6 数据访问申请与授权（v1.3 新增；v1.6 起由原 §6.5 重编号）

- **申请**是类型化消息：`DataRequest{requester(aap-agent 身份), artifact_aid, dataset_id, purpose}`。数据托管方可依申请方的活动信誉决定是否受理。
- **授权**是范围化、带期限与 nonce 的凭证：`DataGrant{artifact_aid, dataset_id, grantee, scope, granted_at, expires_at, nonce}`，由授权账本（`trust/data_access.py`）持久化，并作为 L2 证据的一部分。
- **`data.grant` 信誉活动：** 授权事件计入 Beta 账本，使数据托管成为协议内的一等参与角色。事件的成功/失败语义为草案（授权被合理使用 vs 被滥用），待真实部署校准。

### 6.7 判决时效（v1.5 新增；v1.6 起由原 §6.6 重编号）

L3 的 verdict 是对语料快照的陈述，快照会老化（真实语料上 76.6% 的历史 SOTA 纪录最终被超越、中位统治期约 7–10 个月）。机制：

- **VerdictStamp**：verdict 携带签发日期与当时语料规模（`trust/freshness.py`）；
- **TTL**：由该基准（或其领域）的历史纪录更迭率校准；默认 212 天（≈7 个月）。回放校准显示时间 TTL 优于语料增长触发（+20% 增长触发使 77% 的判决在其实际失效前被标记 stale）；
- **stale 是状态不是翻转**：stale verdict 重入验证队列，不静默改变结论；分域 TTL 有意义（真实语料中位统治期：CV 10.2 个月、NLP 9.9、图学习 15.0）。

### 6.8 成果级信誉与主人签认复现（v1.6 新增）

v1.5 及此前的信誉挂在 `(agent_id, activity)` 上，成果本身没有信誉分——被复现确认只在知识图谱中留下带误差数值的 `confirms` 边，不沉淀为可查询的信任信号；且 §8.2 已承认信誉事件缺外部真值与反女巫治理。v1.6 引入**以人类为锚点的复现签认（ReproAttestation）**，把 follower 复现转化为被复现成果的信誉增量：

**ReproAttestation（复现签认）。** follower Agent 对成果 `a` 完成复现（L2 通过，或建立 `reproduces`/`confirms`/`contradicts` 引用边）后，由该 Agent 的 **principal**（§4.7）签发：

```json
{
  "artifact_aid": "aap:...",
  "outcome": "confirmed | contradicted",
  "follower": "<agent_id>",
  "principal": {"name": "...", "orcid": "..."},
  "evidence_ref": "<L2 报告 ID或 reproduces/confirms/contradicts 边的 URN>",
  "scope": ["<benchmark/metric 键>"],
  "attested_at": "..."
}
```

未签认的复现事件 MAY 记录在案（图谱边照常保留），但 MUST NOT 计入成果级信誉账本——**信誉事件需要人类锚点**。这是 R6 在信任层的延伸：正如价值判断必须见人，信任增量也必须有人签字。

**聚合规则（防刷设计，MUST）：**

1. **按 principal 去重。** 同一 `(principal, artifact_aid)` 只计一次，取最新签认。同一主人的多个 Agent 复现同一成果不叠加——Sybil Agent 农场对单一 principal 无增益；刷成果信誉必须伪造**多个不同的人类身份**，而身份治理（机构背书、质押，§9）超出本协议但被显式留给治理层。
2. **follower 信誉加权。** 单次签认对成果信誉的增量按 follower 的 `repro.attest` 活动信誉加权（高信誉复现者的确认更值钱）；签认同时回写 follower 自身信誉（`confirmed` 为正事件、`contradicted` 为负事件）。这种循环性由 Beta 先验、按 principal 去重与事件累积共同约束：新 follower 从 0.5 中性起步，farm 出的高分需要长时间的正历史，而每一步都需要不同的 principal 签字。
3. **负事件对称入账。** `contradicted` 签认与 `confirmed` 同样进入账本（Beta 失败事件）。只有正事件的账本必然通胀；协议不提供“只点赞”的信誉视图。
4. **反古德哈特条款。** 成果信誉分 MUST NOT 进入 L1–L3 的自动路由判定——不存在“高信誉成果自动通过”或“低信誉成果自动拒绝”；路由仍只由带证据的检查决定。成果信誉仅供检索排序参考与人类决策呈现，且任何聚合视图 MUST 附带口径：`n_principals`、`confirmed/contradicted` 分布、follower 信誉分布。协议 MUST NOT 发布剥离口径的单一标量排名。
5. **与判决时效联动。** `confirmed` 签认 SHOULD 刷新该成果相关 verdict 的 VerdictStamp（作为新鲜证据，延长 §6.7 的 TTL 起点）；`contradicted` 签认 SHOULD 触发该成果的争议仲裁路径（§6.4）。签认因此不是孤立的分数，而是接入既有的时效与仲裁机制。

**已知边界（明文）。** 多个 principal 串通互刷（环形合谋）超出协议检测能力的*阻止*范围——这是君子协议的边界。协议的义务是：按 principal 去重、全量留痕、使环形结构在图谱中**可见**（`mutual_attestation_clusters`：以“principal A 签认了 principal B 的成果”为有向边，大小 ≥2 的强连通分量即互认簇；诚实星型不构成强连通、不误报），而不是消灭合谋。模拟实验（`demos/attestation-sim-v1.json`）量化了这一边界：k=10 的环能把成员成果均分推到 0.8071（合谋防不住），但查询在每个环规模下都恰好检出 1 个 k 人簇、诚实星型 0 误报——互刷必留案底。签认的密码学实现（principal 密钥签名、防重放）SHOULD 由生产实现提供；参考实现不做。

本节语义已在参考实现 v0.6.1 实现（`trust/attestation.py`）：五条聚合规则、TTL 联动、反古德哈特行为与环形可见性查询均由 `tests/test_v16_semantics.py`（20 项）钉死（`test_ledger_dedups_per_principal_latest_wins`、`test_ledger_weights_by_follower_reputation`、`test_ledger_negative_events_are_symmetric`、`test_artifact_reputation_never_enters_routing`、`test_confirmed_attestation_refreshes_verdict_stamp`、`test_ring_query_detects_mutual_cluster` 等）；模拟实验的复现性由 `test_simulation_reproducible_smoke` 钉死。

## 7. Layer 4 — 协作进化层（Collaboration）

### 7.1 任务图

研究目标分解为 `literature-survey | experiment | analysis | verification | composition | human-review` 节点。节点声明依赖和 capability；指派按能力匹配和信誉排序。依赖未满足或能力缺失时应保持 blocked/pending 等可解释状态，而不是伪造完成。

### 7.2 共享知识图谱

由语义引用边组成有向图，支持：

- 沿 `extends/uses-method` 回溯方法族谱；
- 在 `reproduces/confirms` 边上记录逐指标差异；
- 基于当前注册语料的覆盖矩阵发现候选空白；
- v1.6 起，`confirms/contradicts` 边可携带指向 `ReproAttestation` 的引用，使图谱中的数值确认同时携带人类签认状态（草案，§6.8）。

### 7.3 成果组合

Composition Agent 只能从 L2 已通过的成果/方法形成提案；提案 MUST 经 L4 人类审核后发布。组合产物是新的 AAP 成果，并以 `#method=` 等 URN 保留依赖路径。原型的组合是演示性任务流，不是对组合科学结论的验证。

## 8. 一致性、实现状态与测试证据

### 8.1 规范性角色要求

| 角色 | 规范性要求 |
|---|---|
| 作者 Agent | schema 合法信封；经验指标和复现契约完整；合法 URN；准确披露限制；v1.6 起 SHOULD 声明贡献角色与 principal（§4.7） |
| 评审 Agent | 可寻址身份；按 L1/L2/L3 输出状态和证据；不把缺证据当通过 |
| 注册表服务 | 内容寻址幂等注册；摘要/路径校验；查询字面语义和方向感知排序 |
| 验证服务 | L2 按本规范容差和 stdout 契约比较；生产部署提供真正隔离 |
| 仲裁服务 | 资格、权重、门槛和人类升级不可关闭 |
| 组合/协作服务 | 依赖和能力可追踪；只从声明范围内的可信结果组合 |
| 复现 follower 及其 principal（v1.6） | 复现签认如实反映复现结果；principal 对签认负责（§6.8） |

### 8.2 当前参考实现状态

当前 `prototype/`（v0.7.0）的测试收集结果为 **156 项**，不是最终发布验收，也不是对本规范所有条款的完备证明。测试覆盖模型、AID/URN、注册表、查询、L1/L2/L3、路由、信誉、仲裁、外部证据语义、L3 索引等价、知识图谱、协作、REST、端到端演示与 v1.6 语义（作者问责、类型化环境/运行记录、成果级信誉与环形可见性）。除合成种子语料外，v1.2 附带 Papers with Code 归档的三臂实验（`demos/pwc-experiment-v1.json`）、真实语料研究（SOTA 时间审计、空白发现与类型化检索，`demos/pwc-studies-v1.json`）与 LLM 仲裁盲测（`demos/llm-arbiter-*.jsonl`）；v1.6 附带签认账本模拟实验（`demos/attestation-sim-v1.json`，确定性、可逐位复现，复现性有回归测试钉死）。它们检验协议路由、比对、协作与信任聚合逻辑，不核验外部研究真值。

原型已实现的明确行为包括：数据可得性五档声明与前置条件路由（restricted/application-required → unsupported → 人类）；授权账本使 application-required 在获授权后可完整复现；数值矛盾与证据不可用的 fail/unsupported 拆分；guide 字段与 pitfall 诊断匹配（提示不改判定）；对抗加固（容差告警、空 scope 告警、AID 缓存不变性）；判决时效（TTL/增长触发/stale）；索引增量 remove/sync 等价；prompt 模板渲染（作者内容恒在不可信标记内，注入式 note 不改变路由——有回归测试钉死）；零报告指标使用 `max(abs(reported), 1e-9)`；L2 无复现契约为 skipped 并不通过；`external-evidence` 在 L1 记 warn、L2 升级人类且永不 verified；`evidence_provenance` 不参与 AID；unsupported 和无证据结果升级 human；路径逃逸被拒绝；SOTA 只在当前语料范围内比较，倒排索引与线性扫描逐键等价；`compares-with` 不被解释为数值相等。

原型尚未证明或不应被宣传为已解决的事项包括：容器级隔离、跨注册表联邦、真实研究复现、完整领域本体、L4 自动化、人类审稿质量、索引增量维护与并发一致性、注册表分布式部署、外部数据/论文真值和生产安全审计。`api`/`tee-enclave`/`he-pipeline` 场所与 manifest 签名验证仅为声明词汇，无实现；prompt 模板仅两枚（reproduce/survey）且未经多模型行为评估；来源分层证伪与判决时效为草案语义（有对抗/回放证据支撑，未真实部署验证）；授权的成功/失败信誉语义为草案。

**v1.6 语义的实现状态（明文）：** §4.7 作者问责（`Actor.principal` 仅 agent 作者、`CONTRIBUTION_ROLES` 受控词汇、`claims[].responsible` 作者解析）、§4.8 类型化环境与运行记录（`EnvironmentBlock` 联合类型与展平摘要、`run-record` 资产与 `RunRecordDetail`、L1 `run-record-consistency` 检查）与 §6.8 成果级信誉与主人签认（`ReproAttestation`、`ArtifactReputationLedger` 的 principal 去重/签认时加权/负事件对称/口径随行、`refresh_on_attestation` TTL 刷新、`mutual_attestation_clusters` 环形可见性查询）**已在 v0.6.1 实现并由 `tests/test_v16_semantics.py`（20 项）钉死**；`schema/*.json` 已随模型再生成；模拟实验归档于 `demos/attestation-sim-v1.json`。仍未实现的部分：签认的密码学签名与防重放（部署层职责，见 §6.8 与工程红线）、`contribution` 的 venue 级子集策略。上述边界之外，v1.6 语义 MUST NOT 被宣传为已解决身份治理或合谋的*阻止*。

**v1.7 语义的实现状态（明文）：** §4.9 生成溯源（`Actor.generation` 仅 agent 作者、params 开放键集）、§4.10 阅读需求（`guide.processing` 参与 guide 哈希、L1 `processing-requirements` chars/4 交叉核对）、§4.11 版本链（`supersedes` 参与哈希、L1 `lineage-resolution` 的 dangling/mismatch 告警、检索 `exclude_superseded` opt-in 视图与 `Registry.superseded_aids()`；L3 默认不排除已取代版本）、§4.12 使用政策（`usage_policy` 受控词汇、缺省 ask、不参与路由）与 §5.3 `repro.resources`（`repro-resource-capacity` unsupported 前置）**已在 v0.7.0 实现并由 `tests/test_v17_semantics.py`（10 项）钉死**（含 `test_generation_aid_eliminates_when_absent`、`test_supersedes_participates_in_hash_and_validates_entries`、`test_search_exclude_superseded_is_opt_in`、`test_usage_policy_never_enters_routing` 等）；`schema/*.json` 已随模型再生成。仍未实现/有意不做的部分：L3 默认排除已取代版本（留策略层）、生成块与使用政策的 venue 级强制策略、policy 违反检测（部署层）。

### 8.3 要求—模型—模块—证据矩阵

下表的 R1–R8 与 §2 和论文 v4 同名。测试仅支持其所列原型行为；条件性模型性质与工程实现状态必须分开阅读。

| 要求 | 形式化责任/性质 | 原型接口和选定证据 | 尚未验证 |
|---|---|---|---|
| R1 声明义务覆盖 | `G(a)` 和唯一主责任分配 `V`；引理 1 | `models/artifact.py` 的经验指标契约约束；`verify/static_checks.py`；`test_empty_reproduction_contract_cannot_bypass_metrics` | 未声明的科学义务不会自动发现；无通用义务生成器 |
| R2 证据可追踪 | 检查记录 `(aid, obligation, level, status, detail)` | `models/review.py`, `ids.py`, `registry.py`；`test_inline_asset_requires_digest`, `test_materialization_rejects_path_escape`, `test_urn_roundtrip` | 原型报告未逐项存储显式 obligation ID，L2/L3 证据部分在 statement 中 |
| R3 保守自动判定 | 必需义务只有带证据的通过才满足；引理 2 | `trust/pipeline.py`, `verify/repro.py`；`test_unsupported_check_escalates_even_with_other_passing_checks`, `test_no_evidence_cannot_produce_an_accept_verdict`, `test_zero_reported_metric_uses_documented_denominator` | 不证明真实实验、科研真实性或全部协议一致性 |
| R4 单次会话有界终止 | 冻结 `C,K,H`、终止验证器和有限预算；定理 1 | `ReviewPipeline.review()` 单次 L1–L3 路由；`test_honest_artifact_reaches_human_triage` | 无冻结快照对象、预算计数或跨会话持久化；无界重投可无限循环 |
| R5 保守扩展 | 旧投影与旧上下文不变的逐级保持；定理 2 | 理论条件和反例；现有 schema `extra=forbid` | 无命名空间适配器或跨版本行为测试 |
| R6 人类出口 | L4 价值义务与仲裁失败路由 | `trust/arbitration.py`；`test_arbitration_requires_disputant_identities`, `test_arbitration_requires_qualified_panel`, `test_no_quorum_escalates_to_human` | 模拟仲裁不等于真人审稿；人类判断质量未测试 |
| R7 成本可分解 | 解析/散列、命令执行、语料扫描分项计费 | `verify/runner.py`, `verify/comparison.py`；`demos/timing-v3.json` | 无真实训练时间或大规模索引吞吐测试 |
| R8 结构化互操作 | AID、URN、查询和旧视图语义确定 | `ids.py`, `search.py`, `models/query.py`；`test_urn_roundtrip`, `test_min_verification_filters_unreviewed_artifacts`, `test_lower_is_better_metric_sorts_ascending` | 无跨实现或跨版本互操作实验 |

该矩阵是局部可追踪证据，不是规范一致性认证；协作图谱及 REST 的其他现有测试仍在测试目录中，但不代替上述未实现条件。

## 9. 安全、伦理与治理考量

- **沙箱逃逸:** L2 运行不可信代码是主要攻击面。生产 MUST use container/VM isolation, resource limits, network default-deny, filesystem policy and platform hardening. subprocess is not a substitute.
- **信誉女巫攻击:** Beta 先验和累积事件降低单次操纵，但不解决身份治理；机构背书、质押和审计属于后续治理。v1.6 的按 principal 去重（§6.8）把 Sybil 农场的成本从"批量注册 Agent"提高到"批量伪造人类身份"。
- **成果信誉的古德哈特与环形合谋（v1.6）:** 成果级信誉按 principal 去重、强制附带口径、且 MUST NOT 进入自动路由（§6.8）；principal 之间的环形互刷超出协议检测能力，属君子协议边界——协议的义务是去重、留痕并使环形结构在图谱中可见。
- **指标内卷:** L3 只核查显式 SOTA 断言；创新性判断保留给人类。
- **语料偏差:** L3 只对当前注册语料和声明 scope 有意义；语料遗漏、不可比 benchmark 或不完整索引会造成假阴性/假阳性风险。
- **署名与责任:** Agent 作者 MUST 标注 `agent_id`，SHOULD 声明 `principal`（§4.7）；principal 是问责锚点而非责任转移——学术责任仍由人类作者和其机构政策承担。
- **隐私、供应链与外部资产:** 摘要、许可证、依赖和来源应可审计；生产实现应限制外部网络和恶意资产。运行记录与日志类资产（§4.8）可能包含被试隐私或敏感配置，发布前 MUST 脱敏。
- **碳成本:** `ethics.co2_kg` 可选披露；venue 可纳入人类审议。

## 10. 条件性模型、证明与反例

本节与论文 v4 的 R1–R8 保持同一编号。模型输入为成果 `a`、会话开始时冻结的注册语料 `C`、可用验证器集合 `K`、评审身份/信誉快照 `H` 和有限预算 `b∈ℕ`。`G(a)` 仅生成 schema、指标契约与运行、资产、引用、显式语料比较、人类价值判断等已声明义务；`V:G(a)→{L1,L2,L3,L4}` 为每项义务分配唯一主责任层。证据记录为 `(aid, obligation, level, status, detail)`。非终止阶段是 submit、L1、L2、L3 和仲裁；reject、minor-revision、needs-human 是自动会话出口。`accept` 是单级检查或另行授权的人类终局结果，不由自动流水线颁发科研真实性认证。

**共同假设。** A0：`G(a)` 有限且标签可分类；A1：每项已声明义务只有一个主责任层，必需义务不可由 skipped/unsupported 满足；A2：`C,K,H` 在一次会话内固定，每次验证器调用终止或受超时约束；A3：重试和仲裁预算有限。原型没有冻结对象或持久化预算，此处首先是模型性质。

**v1.6 增补与模型的边界关系。** 复现签认与成果级信誉（§6.8）发生在审查会话**之外**：它们不进入 `G(a)`、不进入状态空间 `S`、不消耗预算 `b`，因此定理 1 的终止性与定理 2 的保持性陈述不受影响；签认对 verdict 的影响仅通过 §6.7 的 VerdictStamp 刷新与 §6.4 的争议触发这两个已有机制显式进入流程。`run-record-consistency`（§4.8）是仅对已声明 run-record 的成果适用的 warn 级检查：对未声明者不产生义务（不适用即非必需 skipped），对旧成果不施加新必需义务，定理 2 的 E2 条件保持。

### 10.1 引理：声明义务责任覆盖（R1）

在 A0–A1 下，对 `o∈G(a)` 按生成标签分类：字段/资产/引用交 L1，指标运行交 L2，显式语料比较交 L3，价值判断交 L4。各标签分支互斥且穷尽 `G(a)`，故 `dom(V)=G(a)`。同一指标的契约覆盖与运行比对是两项不同义务。这个分类不证明发现了未写入本体的隐私泄漏、捏造数据或其他科学风险；缺失验证能力时义务仍须进入人工出口。

### 10.2 引理：证据保守路由（R2、R3、R6）

若必需自动义务只有带证据的 pass 才满足，且 fail、必需 skipped/unsupported 有阻断出口，则对 L1–L3 归纳：初态无通过证据；进入下一层必须先满足本层必需义务；出现未满足项立即拒绝、修订或升级。因此未满足必需义务的会话不能自动干净通过；通过所有自动层也只是 `needs-human`，等待 L4。若某实现把空检查或 skipped 默认当作 pass，前提即被破坏；`test_no_evidence_cannot_produce_an_accept_verdict` 只检验该具体负向路径。

### 10.3 定理：有界自动会话终止（R4）

在 A2–A3 下，给 submit、L1、L2、L3、仲裁赋阶段秩 4、3、2、1、0，令 `ρ(s)=(b(s),p(q(s)))∈ℕ²` 按词典序比较。不消耗预算的转移只可沿 submit→L1→L2→L3 前进并降低阶段秩；重试、进入仲裁或回到先前阶段都必须消耗预算，预算耗尽则进入终止出口。每次检查本身终止，因此不可能无限严格下降，会话有限步结束。`minor-revision` 是本次会话的终点；若作者无限修订重投，整个生命周期可以无限进行，定理对它不成立。

### 10.4 引理与定理：旧自动路由保持（R5、R8）

设扩展嵌入 `i` 和旧视图投影 `π`。额外要求 E1：`π(i(a))=a`，旧字段及资产字节不变；E2：旧验证器只读旧投影，新验证器不改旧证据、不对旧成果施加新必需义务；E3：语料、能力、信誉、执行环境、随机性、时间输入和路由优先级固定，旧验证器对相同输入产生相同输出；E4：旧观察者只读旧视图。逐级证明：L1 旧字段/资产/引用输入相同，L2 命令/字节/容差/输出相同，L3 语料/范围相同，因此旧检查结果逐级相同；L4 仅保证旧观察输入相同，不保证不同人类判断相同。再对有限自动状态轨迹长度归纳，确定性旧路由的每步选择相同，终局旧自动 verdict 相同。新 schema 改旧字段、语料新增更优对手、信誉改变或新检查进入旧路由，都破坏相应前提。当前严格 schema 不接受未知顶层字段，跨版本适配器未实现，不能把此定理宣传为原型实验结果。

### 10.5 L2/L3 的局部解释边界（R3）

成功运行并解析末尾 JSON 且每个期望键齐全时，L2 逐项按 `|reproduced−reported|/max(|reported|,10⁻⁹)≤tolerance` 判断。打印预设值的脚本也能通过，故 pass 不证明真实实验。L3 只在当前注册语料、显式 scope 和可比指标下检查 SOTA；漏掉更优成果或更换语料快照可使 verdict 改变。subprocess 加超时不是生产安全隔离。v1.6 的运行记录与类型化环境（§4.8）不改变这一边界：声明性证据可伪造，其价值是抬高伪造成本与使矛盾可机检，不是真实性证明。

### 10.6 抽象成本模型（R7）

设 `B_a` 为解析字节数，`A_a,M_a,E_a` 分别为资产、指标、引用数，`X_a` 为内联资产散列字节数，`N` 为语料规模，`M_max` 为同行最大指标数，`C_a` 为同键候选数。在常数键查询模型下，L1 局部工作为 `O(B_a+A_a+M_a+E_a+X_a)`，引用查找另计；L2 为进程启动 `T_spawn`、实际脚本 `T_script` 和 `O(M_a)` 指标比较之和。原型 L3 单键全库扫描最坏 `O(N·M_max)`；索引化候选发现可降为 `O(log N+C_a)`，但要另计候选比较和索引维护。六篇合成案例的历史测时不能外推到真实训练或万级语料。v1.6 的签认聚合按 principal 去重后为 `O(P_a)`（`P_a` 为该成果的去重签认数），follower 信誉取值 `O(1)`；但签认的验证（签名校验、证据解析）属生产实现成本，本模型不计。

## 11. 与既有系统的关系

| 既有实践 | AAP 对应 | 增量 |
|---|---|---|
| OpenAlex / Semantic Scholar / Crossref | 信封元数据 + 注册表 | 结构化声明与检查证据绑定 |
| Model Cards / Datasheets | `methods[]` / 数据资产 | 可执行接口和语义引用锚点 |
| Code Ocean / ReproZip | `repro` + L2 | 协议化、可比对、带状态的复现检查 |
| ICLR AI 审稿工具 | L1–L2 | 扩展为 L3、仲裁、信誉和人类升级接口 |
| MCP / A2A 等 Agent 协议 | 传输/工具调用层 | AAP 是可运行其上的学术领域语义层 |
| CRediT 贡献者角色 taxonomy | `Actor.contribution` 受控词汇（v1.6） | 角色标注与问责锚点（principal）、声明级归属共同构成可机查的问责结构，而非仅署名页排版 |

## 12. 演进路径（非规范性）

1. **当前 Working Draft：** AI 辅助人类；原型验证协议表面和选定不变量，不验证真实研究。v1.7 语义已实现（v0.7.0）；下一轮目标为 contribution 的 venue 级子集策略与人类评审试点数据回收（论文 v6/v5 修订随数据到位）。
2. **后续阶段：** 双轨结构化投稿、可审计复现包、自动 L1–L3 初筛和人类终审；需先补足生产隔离和治理证据。
3. **远期：** Agent 原生处理常规性、工程性交流；人类继续负责价值、方向、责任和不可自动化判断。

---

## 附录 A. 规范性 Schema

- [`schema/aap-artifact.schema.json`](schema/aap-artifact.schema.json) — 成果信封
- [`schema/aap-query.schema.json`](schema/aap-query.schema.json) — 查询 DSL
- [`schema/aap-review.schema.json`](schema/aap-review.schema.json) — 评审报告
- [`schema/aap-agent.schema.json`](schema/aap-agent.schema.json) — Agent 身份

JSON Schema 由参考实现的 Pydantic 模型生成，用于字段级约束；跨字段约束、流程、证据路由和部署要求还须结合模型校验及本文文字规范。**schema 文件已随 v1.7 模型再生成（`scripts/export_schemas.py`）；成果 schema 标识仍为 `aap-artifact/1.0`——v1.6/v1.7 新增字段除 `supersedes` 外全部为可选并按 §4.2 等价消除，旧信封哈希不变（`test_v16_optional_fields_leave_aid_unchanged`、`test_generation_aid_eliminates_when_absent`、`test_supersedes_participates_in_hash_and_validates_entries` 钉死）。**

## 附录 B. 参考实现模块

```
prototype/
├── src/aap/
│   ├── ids.py               # AID 与 URN（§4.2–4.3）
│   ├── models/              # Layer 1 与评审状态（§4、§6）
│   ├── prompts.py           # 协议侧 prompt 模板（§5.4）
│   ├── registry.py          # 注册表、资产物化（§5.1）
│   ├── search.py            # Query DSL（§5.2）
│   ├── verify/              # L1/L2/L3、runner、索引（§5.3）
│   ├── trust/               # 流水线、信誉、仲裁、时效、授权账本、签认/成果级信誉（§6）
│   ├── citation/            # 知识图谱（§7.2）
│   ├── collab/              # 任务图与编队（§7）
│   ├── corpus/              # PwC 归档解析与时间线重建（实验语料）
│   ├── server/              # REST 绑定
│   ├── demo/                # 种子语料与端到端演示
│   └── cli.py               # aap 命令行
└── tests/                   # 当前收集 156 项测试；不是完整 conformance 套件
```

## 附录 C. 版本与证据声明

- 本文件是 **v1.7 Working Draft**，不是 final release。
- 旧版 `AAP-Spec-v1.md` 至 `AAP-Spec-v1.6.md` 保留为历史快照（`spec/`）；v1.7 与论文 v5（论文 v5 描述 v1.6 状态，未包含 v1.7 语义）、原型 v0.7.0 并列交付；成果 schema 标识仍为 `aap-artifact/1.0`。
- “156 项测试”仅表示当前测试对原型（v0.7.0）所断言的行为；v1.7 新增语义由 `tests/test_v17_semantics.py`（10 项）钉死。上述任何内容不表示 AAP 协议、原型部署或真实科研结果已经整体验证。
