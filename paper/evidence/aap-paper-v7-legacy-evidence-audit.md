# v7 旧实验核对、勘误与实现状态底稿

状态：**T03 审计已完成；本文件是新增的来源与勘误底稿，不是正式 v7 论文或新增受控交流场景。** 任务：[IKVQWB](https://gitee.com/rivercrab3/aap/issues/IKVQWB)；父规格：[IKVQHN](https://gitee.com/rivercrab3/aap/issues/IKVQHN)。核对日期：2026-11-17（Asia/Shanghai）。

固定证据基线为 `0eda9368344c77dd5c35fcd78eb1a9f0889c48ef`：规范 v1.7、原型 v0.7.0、论文 v6 中英文。此次工作从 `028b6496d6fd768b6e415479b75985c2b8d14b0c` 开始；所涉历史实验和实现与固定基线一致。后续双语写作按[蓝图的 C2、C6–C10 / E01–E10](aap-paper-v7-blueprint.md#L119)使用本底稿，不直接复制旧正文中的冲突数字。

**引用规则**：数字引用原始归档的相应字段；修正和限制同时引用本底稿。可计算摘录、39 个来源文件的 SHA-256、阈值计算和已存仲裁答案的重新评分见[新增审计产物](../../prototype/demos/evidence-audit/legacy-evidence-audit-v1.json)。该产物标明每项来源和 JSON Pointer；摘录保留历史自报，不将它们提升为独立核验过的科研真值。完整命令、测试、调查边界与评审见交付验收记录。

## 1. 主张—来源—分母—可使用结论

实现状态和证据类型分别表述；“已实现”限所列代码边界。归档语料是消费侧整理的离线输入，**不代表作者原生发布、作者确认入网、真实 L2 复现或实际 Agent 网络**。

| 主张 | 实现状态 / 证据类型 | 来源与分母 | 可使用结论与必须随行的限制 |
|---|---|---|---|
| C2 表达、发现与声明范围内分级检查 | 已实现：既有模型、注册检索、L1–L3；证据为代码和既有实现回归 | [流水线](../../prototype/src/aap/trust/pipeline.py#L49)、[注册表](../../prototype/src/aap/registry.py)、[检索](../../prototype/src/aap/search.py)；本票全量测试的实际结果另存运行记录 | 支持已断言行为；完整作者确认、验证授权、私有报告及公开反馈链尚未实现。测试数量不是协议完整一致性认证或真实用户效果。 |
| C6 离线门禁与数值比对 | 已实现：转换和实验脚本；离线归档证据 | [PwC 结果](../../prototype/demos/corpus-studies/pwc-experiment-v1.json#L7)：2,000 信封 / 30,344 指标；顺序前 200 评审；300 键 × 两类构造变体 | 注册与评审分母分开；199 needs-human / 1 reject，0/200 verified；最优 300/300、非最优 300/300。不是随机抽样、作者原始 SOTA 声明准确率或独立外部真值验证。 |
| C7 给定语料的比较成本 | 已实现：可选倒排索引；离线归档证据 | [合成规模结果](../../prototype/demos/performance/scale-benchmark-v1.json#L6)：1k/2k/5k/10k，每规模 20 探针；[真实归档规模结果](../../prototype/demos/corpus-studies/pwc-experiment-v1.json#L53)：100/250/500/1k/2k，各 20 探针 | 仅对应单次 SOTA 检查调用路径；须并列注册、构建成本及硬件记录缺失。不能推成端到端吞吐、人类省时、并发写性能或流水线默认使用索引。 |
| C8 时间记录与覆盖缺口候选 | 已实现：静态归档分析和策略编队；离线归档证据 | [时间与覆盖结果](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L8)：1,889 日期足够的键 / 8,071 纪录保持事件；CV 域 1,309 信封，综述分支另取 100 | 时间结果含每键首位纪录；覆盖的 1,309 是带缺口的方法条目数。提案和模拟 approve 不等于创新机会、真实人类批准或新研究完成。 |
| C9 阅读、摘要转换及数值仲裁边界 | 已实现：三组有限试点；离线归档证据 | [阅读结果](../../prototype/demos/agent-pilot/results.json#L12)：每臂 20 个不同键、三个问题；[摘要转换](../../prototype/demos/agent-pilot/authoring/envelope-authoring-pilot-v1.json#L1)：10 篇；[仲裁](../../prototype/demos/agent-pilot/arbiter/llm-arbiter-results-v1.json#L1)：同一模型 30 案两轮 | 阅读两臂均满分且未测时延；0/10 是旧抽取归档的自报，不是摘要客观皆无性能信息；仲裁是同一数值规则的小样本一致性，非开放争端或人类判断能力。 |
| C10 局部签认、去重、负证据与环形可见性 | 已实现：局部声明模型和账本；离线确定性模拟及实现回归 | [签认模拟](../../prototype/demos/attestation/attestation-sim-v1.json#L6)：单 principal 的 2/10/50 agents；2/3/5/10 人环；一个诚实星型；四档历史权重及一组负事件 | 声明 principal、签认时权重、正负事件可以执行；不验证真实身份、证据真实性或人类确曾同意。环可见而不能阻止，公开许可完整链未实现，成果信誉不进自动路由。 |

## 2. C6：注册、评审和构造 SOTA 变体

### 2.1 三个不同的总体

[转换代码](../../prototype/src/aap/corpus/pwc.py#L162)按 `(paper_url, model_name)`聚合，按指标数量优先选择，形成 2,000 个信封。原始统计为解析 54,301 行、7,879 榜单、28,191 候选组，所选信封含 30,344 指标、1,798 个代码链接；代码链接不等于可执行复现契约。论文日期范围为 2002-05-17 至 2025-09-24。这些字段都在[归档 corpus 对象](../../prototype/demos/corpus-studies/pwc-experiment-v1.json#L7)。

- **投稿模式重验证**：`/arm_a_submission_refusal` 的 2,000/2,000 因缺复现契约而失败；这是该转换输入的模式约束结果，不能外推所有论文必然无法形成契约。
- **外部证据注册**：`/arm_b_external_routing/registered=2000`、`aid_collisions=0`；评审明确使用[生成列表的前 200 个](../../prototype/scripts/run_pwc_experiments.py#L65)，没有随机抽样。`verdict_distribution` 为 199 needs-human、1 reject；契约准备度 warn 为 200/200，verified 为 0/200。
- **数值变体测试**：`/arm_c_sota_consistency` 使用另一路直接 L3 检查，不能与前 200 的流水线路由混作同一个任务。

[流水线](../../prototype/src/aap/trust/pipeline.py#L97)在 reject 或 needs-human 时提前返回。前 200 的“调用完整流水线入口”不表示每一篇执行到 L3；[无契约 L2](../../prototype/src/aap/verify/repro.py#L59)返回 skipped、`ran:false`。旧摘要和结论中的“2,000 全部升级人类”须改用上述可观察分布，不能把未评审的 1,800 个补成相同路由。

### 2.2 300 个键、600 个构造声明

[归档 Arm C](../../prototype/demos/corpus-studies/pwc-experiment-v1.json#L41)记录 7,267 键、0 方向冲突、3,048 个至少三条同行条目的合格键，按组大小选择前 300。每键人为给最优条目和首个严格较差条目设置 SOTA 标志；完全平局键跳过。具体[变体构造与比对](../../prototype/scripts/run_pwc_experiments.py#L118)保存的结果为：

| 归档字段（前缀 `/arm_c_sota_consistency`） | 值 | 使用边界 |
|---|---:|---|
| `keys_tested` / `variants_tested` | 300 / 600 | 构造案例，非作者原始 SOTA 声明样本 |
| `agreement` / `disagreement` | 600 / 0 | 比较结果与同一数值归档上另一计算路径的一致性 |
| `top_variants_passed` | 300/300 | 对应构造的最优变体 |
| `non_top_variants_falsified` | 300/300 | 对应构造的非最优变体 |

英文 v6:1344与中文 v6:538的 133/133、131/131 及“其余平局成立”与归档不符。新稿采用 300/300 + 300/300；原始信封构造不替作者声明 SOTA。独立计算路径不意味着拥有独立的科学真值、随机代表性或归档数值真实性保证。

### 2.3 唯一 reject 的调查结论

英文 v6:1332和中文 v6:536将拒绝归因于 `RefCOCO+ val` 与 `RefCoCo val` 规范化为同一指标键，列值 72.47 / 82.19。现有[名称规范化代码](../../prototype/src/aap/corpus/pwc.py#L34)确实会让两个名字都成为 `refcoco-val`；[L1 唯一性检查](../../prototype/src/aap/verify/static_checks.py#L95)也会将重复键判 fail。因此**失效机制可解释，原案对应关系未独立复核**。

调查实际覆盖固定的两份 PwC 汇总、时间稳健性汇总、旧合成 store、仓库的 Parquet / `eval-*` 路径及工作数据内的 PwC / reject 线索。默认输入缓存目录 `scratch/data/pwc` 不存在，仓库未找到 Parquet 输入、被拒信封、200 项对象清单或逐项拒绝报告。Arm B 使用临时注册表，只返回汇总，未保存该案 AID、slug、rationale 或 checks。未下载或重建外部输入。

[时间异常明细](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L76)保存了 `refcoco-val/mean-iou`、`deris-l`、2025-07-02、同日更优值 85.72，但没有拒绝对象身份及原始两个数据集名，也不同于正文的 72.47 / 82.19；不能据此把两个事件认作同一案例。新稿只能说“正文已有命名坍缩归因，缺逐案材料，未独立复核”，不得补造案例或将该归因列为已确认事实。

## 3. C7：索引任务、探针与成本

[合成生成器](../../prototype/scripts/bench_scale.py#L28)使用固定 seed `20260924`，每信封一个指标；50 个 benchmark，每个使用 `score`（概率 0.8，越大越好）或 `error-rate`（概率 0.2，越小越好），共 100 个键，数值在 0–100 内合成。它不运行训练、数据集评估或论文复现。

[计时代码](../../prototype/scripts/bench_scale.py#L48)对各规模抽取 20 个探针（有放回随机选已有信封），深拷贝后设置 SOTA 标志；先计线性 `check_l3`，再计索引 `check_l3(index=...)`，各取 20 次调用的中位数。计时不含变体拷贝、注册和索引构建，这些成本另列；既无反复重建的独立测量批次，也无端到端流水线计时。

| 语料 / 信封数 | 键数 | 探针数 | 注册 ms/篇 | 构建 ms | 线性中位 ms | 索引中位 ms |
|---|---:|---:|---:|---:|---:|---:|
| 合成 1,000 | 100 | 20 | 0.077 | 8.7 | 16.12 | 0.015 |
| 合成 2,000 | 100 | 20 | 0.067 | 17.1 | 32.31 | 0.020 |
| 合成 5,000 | 100 | 20 | 0.067 | 43.5 | 80.00 | 0.032 |
| 合成 10,000 | 100 | 20 | 0.074 | 86.3 | 163.31 | 0.065 |
| PwC 100 | 1,120 | 20 | 0.341 | 15.1 | 32.61 | 0.203 |
| PwC 250 | 2,408 | 20 | 0.268 | 28.0 | 72.53 | 0.204 |
| PwC 500 | 3,678 | 20 | 0.220 | 43.3 | 132.98 | 0.205 |
| PwC 1,000 | 5,311 | 20 | 0.195 | 77.0 | 248.43 | 0.207 |
| PwC 2,000 | 7,267 | 20 | 0.167 | 103.3 | 470.09 | 0.208 |

来源分别为[合成 rows](../../prototype/demos/performance/scale-benchmark-v1.json#L6)和[PwC scale curve](../../prototype/demos/corpus-studies/pwc-experiment-v1.json#L53)。真实规模曲线使用生成顺序前 N 个信封；[探针候选](../../prototype/scripts/run_pwc_experiments.py#L207)来自指标条目足够多的键，取最前的至多 20 个信封，给首个 claim 加 SOTA 标记。真实信封的一个 claim 可含多个指标，计时是每探针完整 `check_l3` 调用，并未按单个 MetricReport 归一；“单断言”只能用于每篇一指标的合成设置。两种探针选择不同，不能据此做合成与真实任务难度的因果比较。

**环境缺口**：两份原始 JSON 和基准脚本均未归档 CPU 型号、核心数、内存、OS、依赖锁定、探针逐项耗时或重复批次分布。旧文的 Apple Silicon / Python 3.12明确出现在六篇合成案例计时段，不能据此独立认定规模实验的硬件。此次 Linux 回归环境也不能倒填为历史基准环境。新稿应将表标为“历史单机归档测量，精确硬件未保存”；不声称跨硬件可复现的绝对时延、稳定加速倍数或人类效率提升。未为补齐环境而重跑并覆盖旧基准。

旧规模段的 0.015–0.197 ms 与上述归档不符；合成范围为 0.015–0.065 ms，PwC 为 0.203–0.208 ms。两组范围应分开引用。索引生命周期的实现与接线边界见第 6 节。

## 4. C8：时间保持事件、覆盖条目与模拟提案

### 4.1 时间范围与分母

[时间分析](../../prototype/scripts/run_pwc_studies.py#L55)仅取至少五条有日期指标条目的键，不保证五条来自不同论文或方法；日期为归档论文日期，快照固定在 2025-09-24。指标方向按名称推断；无日期条目不参加时间游走，却可进入“今日索引”。

[时间结果](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L8)记录 1,889 键、8,071 个 `record_setters_total`、6,182 个已被超越、1,889 个仍保持者。`6,182 / 8,071 ≈ 76.6%` 是时间游走里**历史纪录保持事件**被替代的比例；全部事件的中位保持期 10.2 个月，已被替代子集的中位 7.0、P90 25.6 个月。这不是成果被拒率或科研结果失效比例。

[纪录算法](../../prototype/src/aap/corpus/temporal.py#L29)把每键第一位保持者也计入，后续严格提高才闭合前一保持期，平局不设新纪录。因此 8,071 不能无说明地称为“8,071 次严格超越”；若专指数值严格更迭，则按聚合字段为 `8,071 − 1,889 = 6,182` 次，来源和算法假设须一起说明。仍保持者的时长是截至快照的截尾值，不能混作已结束保持期。

时间游走与今日索引有 5 项不一致；[明细](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L26)中 4 项显式列出无日期更优条目，第 5 项是上述 RefCOCO 线索，其“命名坍缩导致自我超越”仍缺原始信封独立复核。不得把时间替代比例直接当成当前流水线路由：L3 overclaim 在[流水线](../../prototype/src/aap/trust/pipeline.py#L80)为 minor-revision，归档外部证据还可能先在 L2 升级。

[稳健性汇总](../../prototype/demos/temporal-studies/temporal-robustness-v1.json#L1)自报 5,000 次 percentile bootstrap：全部保持期中位的 95% CI 为 [9.8, 10.5]，已被替代子集为 [6.9, 7.3]；四域记录数 5,542 / 249 / 1,498 / 782 加总为 8,071。现有脚本目录未找到该 CI 的生成代码，汇总也没有全部逐案保持期，故此次仅核对文件自报与计数，**未独立重算 CI**；不得仅据 CI 是否重叠作显著差异结论。

[旧演化链示例](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L201)只截取前八条；CAMoE 的 `reign_months=2.0`，不能如中文 v6 表格将它标为截至快照仍居榜首。记录年度分布反映此静态样本及覆盖变化，不能独立证明整个学科科研加速。

### 4.2 覆盖统计的单位

[覆盖汇总](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L363)的域信封数为 CV 1,309、NLP 336、misc 270、graph 68、speech 17，总计 2,000。`find_gaps` 的列实际是 `benchmark/metric`，输出为每个方法 slug 的缺失列表；脚本的 `gaps_per_domain` 计的是列表长度。因此 **CV 的 1,309 是带至少一个缺失评估项的方法条目数，不是方法×基准空白格数**。参见[覆盖矩阵和返回结构](../../prototype/src/aap/citation/graph.py#L106)。

CV 在 `min_shared=5/10/25` 时均 1,309 个带缺口条目，50 时 1,264；前五个 `top_gaps` 每个 `n_missing=1235`，完整缺失单元格总数未归档。0.13 s 是该覆盖扫描的归档耗时。阈值仅表示至少多少方法报告同列，不能保证方法与所有列具有科学可比性，缺失也不等于未研究、可行任务或创新机会。

### 4.3 编队的可执行与模拟部分

[编队 trace](../../prototype/demos/corpus-studies/pwc-studies-v1.json#L438)综述 100 篇、1,103 个指标列，L2 verified 0/100；分析分支另扫域内覆盖，默认 `min_shared=2`，与上面的独立阈值 5 扫描分开。全图 `edges_in_graph=0`，这里的候选来源是覆盖矩阵，非真实语义引用网络。

该次编队仅形成 a2j 在 OCHuman test/validation AP 和 SARDet-100k box mAP 的一个三项评估提案，耗时 10.13 s。`human_decision=approve` 来自[固定策略函数](../../prototype/src/aap/collab/swarm.py#L146)对 `submitted` 的判断，不能称真实人类批准。实验执行分支返回 `deferred-to-compute-plane`；没有新成果或真实计算完成证据。旧正文的 0.14 s / 10.3 s 应以归档 0.13 s / 10.13 s 为准，也不能把 1,309 个条目说成形成了 1,309 个获批任务。

## 5. C9：保留零差异和抽取限制

### 5.1 阅读试点

[阅读归档](../../prototype/demos/agent-pilot/results.json#L1)自报 GLM-5.3、无工具、单模型自管：A 为自然语言、B 为结构化表格，**每臂 20 个互不相同的键**，不是同 20 个键的成对比较。每臂 Q1 最优模型、Q2 声明判断、Q3 精确值均 20/20。正确配对是[A 答案](../../prototype/demos/agent-pilot/answers-A.jsonl)与[A 真值](../../prototype/demos/agent-pilot/ground-truth.json)、[B2 答案](../../prototype/demos/agent-pilot/answers-B2.jsonl)与[B2 真值](../../prototype/demos/agent-pilot/ground-truth-B2.json)；不要误用沿用 A 键的旧 B 任务文件。两组真值中的 `claim_holds` 均为 false，缺少声明成立的 Q2 正例。无可观察准确率差异，存在天花板效应；未测时延，不能称更快。`pa-mpjpe` 的方向按归档声明处理，归档本身已提示其与误差语义可能矛盾。该试点不能证明作者化质量、跨文献推理、普适阅读优势或研究人员收益。

### 5.2 摘要生成信封：0/10 的适用范围

[作者化结果](../../prototype/demos/agent-pilot/authoring/envelope-authoring-pilot-v1.json#L1)自报“0/10 含可作者化的性能三元组；2/10 只抽出描述性计数，10/10 产生能力/理论声明及元数据”。保留该**旧抽取结果及其负面发现**，但不能将它重述为对输入摘要内容的独立完整标注。

直接核对[当时的摘要输入](../../prototype/demos/agent-pilot/arxiv-abstracts.json)发现：Rolling-WAM 声称 4.5× replanning speedup；TrackEverything 在 TAPVid-3D 上声称 >20% APD 提升；WanPE 摘要明确提到 WanPEval、人类偏好及 5–15 秒的 10.66–18.84 点、30 秒的 50.86 点提升，而[对应抽取项](../../prototype/demos/agent-pilot/authoring/envelope-authoring-pilot-v1.json#L263)只保留模型参数和训练规模。至少可以确认：**不能说这十篇摘要客观均无性能信息**。

相对提升、区间和比较条件不自动等于无歧义的绝对值三元组；本票没有重新建立标注准则、逐篇作者确认、补造绝对值或计算新的成功率。因此 0/10 仅可写成“该次转换未产出可用于经验性能声明的三元组（归档自报），输入中仍有未充分处理的性能描述”。完整十份生成信封和专用汇总生成入口未归档，`envelope_valid=true` 也不能在此独立重验。不能据此证明抽取召回正确、摘要必然不足、完整作者迁移成功或成本低。约 10–15 分钟/10 篇也只是归档备注，缺逐项计时和人类修订成本测量；没有全文表格对照来证明成本主要落在表格抽取。

### 5.3 单模型数值仲裁

[仲裁归档](../../prototype/demos/agent-pilot/arbiter/llm-arbiter-results-v1.json#L1)为 GLM-5.3 manual harness 的同 30 案两轮：三类各 10 案（L2 mismatch、L3 SOTA、missing evidence），第二轮重排案例和同行顺序。两轮各回答 30/30、缺失/非法为 0、对确定性预期判定一致率 1.0、跨轮一致率 1.0。本票通过现有[公开评分接口](../../prototype/src/aap/trust/llm_arbiter.py#L23)重算已存答案，与旧评分相符；**未调用新模型**。

旧正文称十个 L2 案例都在 0.85τ–1.15τ 附近，实际[生成器](../../prototype/scripts/gen_arbiter_cases.py#L42)只把其中五个标为 edge，另五个 edge 来自 L3 强制包含平局值的案例。因此十个 edge 的正确口径是 **5 个 L2 容差边界 + 5 个 L3 含平局值**；L3 含平局不表示没有更优同行。两轮使用同一批案例，不能算作 60 个独立案例；案例归档带 `expected_verdict`，未保存完整模型输入与响应会话，实际盲法和轮次独立性仅为实验自述，重新评分不能独立核实。小样本、算术规则、单模型两轮及缺少真实争端的限制必须保留，不能推成通用仲裁或人类价值判断的替代。

## 6. C2：按代码核对实现状态

| 能力 | 基线实际状态与代码依据 | 尚缺什么 / 新稿可使用口径 |
|---|---|---|
| 表达、注册、结构化检索及三级检查 | **已实现**：[成果模型](../../prototype/src/aap/models/artifact.py)、[注册表](../../prototype/src/aap/registry.py)、[检索](../../prototype/src/aap/search.py)、[流水线](../../prototype/src/aap/trust/pipeline.py) | 单平台局部能力；完整作者认领确认、兴趣服务与新交流流程尚未实现。 |
| 索引 add/remove/sync | **已实现**：[索引](../../prototype/src/aap/verify/index.py#L28)能追加、按 AID 删除、同步消失与新增项；已有[等价和生命周期回归](../../prototype/tests/test_verify_trust.py#L219) | sync 仍扫描注册表及索引条目；注册不会自动维护一个长期索引，流水线 run_l3 默认不传 index。并发一致性、分布式部署未实现，不能从“增量接口已有”推成全流程已接通。 |
| 容量前置 | **已实现于底层公开边界**：[check_l2(capacity=...)](../../prototype/src/aap/verify/repro.py#L48)在声明需求和自报容量都存在且不足时，返回 unsupported、`ran:false`；[现有测试](../../prototype/tests/test_v17_semantics.py#L192)含缺容量/缺声明仍执行两分支 | [流水线 run_l2](../../prototype/src/aap/trust/pipeline.py#L64)、[CLI verify](../../prototype/src/aap/cli.py#L80)、[REST 请求](../../prototype/src/aap/server/app.py#L61)未传容量。不能称整体流水线已按资源阻止执行，也不能把自报容量当实际硬件探测。 |
| 私有报告与完整运行证据 | **完整流程未实现**；[流水线](../../prototype/src/aap/trust/pipeline.py#L156)会写共享 review，证据 JSON 截前 400 字符；[REST](../../prototype/src/aap/server/app.py#L117)写入并提供 reviews 查询 | [L2](../../prototype/src/aap/verify/repro.py#L114)只保留 stdout 尾 500 字符，运行器保留 stderr 尾 2,000，工作目录最终清理。旧接口不能直接充当私有完整归档；执行授权和报告发布许可待 T05–T07。 |
| v1.6/v1.7 可选语义 | **已实现**：问责、类型化环境/运行记录、局部签认；生成溯源、processing、supersedes、资源声明和 usage_policy，见[规范状态块](../../spec/AAP-Spec-v1.7.md#L506)和相应现有回归 | 新语义行为案例、venue 强制策略、L3 默认排除 superseded 等缺口保留。未改公共模型、AID、schema 或路由；不升级版本。 |
| 身份、授权、治理和生产隔离 | **完整能力未实现**；局部访问 grant、声明 principal 与人类出口已有 | 未完成生产身份验证、密码学签名、防重放、完整预算/发布权限链和容器隔离；数据 grant 不替代验证授权或发布授权。 |

### 6.1 146 / 156 的历史和本次运行

规范 v1.6 顶部的 146 描述 v0.6.1（含 v1.6 语义 20 项）；[规范 v1.7 顶部](../../spec/AAP-Spec-v1.7.md#L4)和 v6 论文的 156 描述 v0.7.0（再含 v1.7 语义 10 项）。v1.7 §1.4 仍提 146、§8.2 一处仍列“增量索引未实现”，与同文件的已实现状态冲突；历史文件不就地修改，以本底稿解释。

本票先运行六个既有针对性回归：索引等价和生命周期四项、底层容量前置一项、签认模拟复现一项，结果 **6 passed**，见针对性运行。随后完整既有回归结果为 **156 passed，1 warning，退出码 0**；实际命令、时间、环境和状态保存在本票全量记录及输出。该 warning 为既有 Starlette TestClient 对 httpx 的弃用提示。只有该记录能代表本票执行结果，最终集成交付仍须重跑。没有新增产品行为，不新增镜像实现或文档常量的测试；项目未配置类型检查器，类型检查不适用。

## 7. C10：0.9 阈值勘误与局部信誉边界

### 7.1 明确勘误：16 次，不是 34 次

[原模拟](../../prototype/demos/attestation/attestation-sim-v1.json#L92)的 `arms.weighting.finding` 写 34 次，`arms.weighting.farming_cost[2]` 却是 `weight_threshold=0.9, successes_needed=16`。[生成脚本](../../prototype/scripts/run_attestation_simulation.py#L152)用公式计算数值行，却在 finding 中硬编码 34；同一错误还出现在[原型说明](../../prototype/README.md#L53)、英文 v6:1639和中文 v6:654。

对[Beta(2,2) follower 活动信誉](../../prototype/src/aap/trust/reputation.py#L16)，若每次正事件权重为 1，且无负事件或衰减，则：

\[
 r(n)=\frac{2+n}{4+n},\quad r(n)\ge0.9
 \iff 2+n\ge0.9(4+n)\iff n\ge16.
\]

`r(15)=17/19≈0.8947`，`r(16)=18/20=0.9`；34 次得到 `36/38≈0.9474`，不是首次达到 0.9。本票以精确有理数计算，并通过 `ReputationLedger.record_event/score` 观察相同结果，新增证据在[审计产物 recomputed.threshold_0_9](../../prototype/demos/evidence-audit/legacy-evidence-audit-v1.json)。这讨论的是 follower 的活动信誉，不能混作被确认成果的信誉或不同 principal 数。

另外通过原模拟 CLI 的显式 `--out` 重跑到本票独立副本，所有 `arms` 与历史归档完全相同，**错误 finding 也一起复现**；新旧 `prototype_version` 分别为 0.7.0 / 0.6.0，是元数据差异。[旧 smoke 回归](../../prototype/tests/test_v16_semantics.py#L372)仅比较整个 arms 相等，所以通过不等于文字正确。历史脚本和产物保留，新稿应引用本勘误并使用 16，不为消除差异而手改历史输出。

### 7.2 其余模拟的结论范围

- 单 principal 部署 2/10/50 个 agents，成果聚合分数恒 0.5556；朴素按 agent 计数的 50 个事件为 0.9310。这证明声明身份键的去重效果，不证明能识别伪造的不同人类身份。
- 2/3/5/10 人环各检出一个簇；10 人环均分 0.8071，诚实星型对照检出 0。它们只对应这四个构造环和一个对照，不能泛称对所有合谋零漏检零误报；高分环依然存在，协议不能阻止合谋。
- 0/10/30/100 次正历史的 follower 单次确认后，成果分数由 0.5556 至 0.5985；三次不同主体 confirmed 后的一次 contradicted 使 0.6364 降至 0.5833。都是合成确定性事件。
- [签认模型与账本](../../prototype/src/aap/trust/attestation.py#L59)要求 principal、evidence_ref 和 confirmed/contradicted 等字段，按声明的 principal 键保留最新签认、以签认前 follower 权重聚合；它不自行核实证据所指报告的真实结果或人类签字。未来流程需保证关注、无结果尝试和未完成不构造支持/矛盾签认，并把公开许可单独接入。
- 成果信誉不进入 L1–L3 自动判定；既有评审者信誉加权与成果信誉是两种对象，不能混为同一禁止规则。

## 8. 新增勘误清单与未决项

历史规范、论文、脚本和原始实验均保留；下表为新稿的纠正依据，不能解释成旧版本已被覆盖。

| ID | 旧出处 / 差异 | 新稿采用决定 | 审计状态 |
|---|---|---|---|
| E01 | v6 中文摘要、结论及对应英文把外部证据全部升级 | 明确注册 2,000，生成顺序前 200 评审，199 needs-human / 1 reject；未评审部分不补路由 | 已由归档和选择代码解释 |
| E02 | v6 英文:1344 / 中文:538的 133/131 和平局余项 | 采用 300/300 最优、300/300 非最优，说明人为构造变体 | 已由归档和生成代码解释 |
| E03 | v6 英文:1332 / 中文:536的唯一 reject 原因 | 保留“正文归因，机制可解释；原案未独立复核” | 未决；允许按明确限制结案 |
| E04 | v6 中文规模段及对应英文索引时延范围 | 按两份归档分列合成 0.015–0.065、PwC 0.203–0.208 ms；硬件未保存 | 数值已解释；历史环境未决 |
| E05 | v6 中文 L3/成本/局限及对应英文、[v1.7 §8.2](../../spec/AAP-Spec-v1.7.md#L504)称增量未实现 | remove/sync 已实现；自动接线、并发一致性与分布式能力仍缺 | 已按代码解释 |
| E06 | [v1.7 §1.4](../../spec/AAP-Spec-v1.7.md#L58)沿用 146 | 146 属 v0.6.1，156 属 v0.7.0；本次以实际运行记录为准 | 历史口径已解释 |
| E07 | [原模拟 finding](../../prototype/demos/attestation/attestation-sim-v1.json#L94)、[原脚本](../../prototype/scripts/run_attestation_simulation.py#L161)、v6 中文 / 英文写 34 | Beta(2,2)、单位权重全正事件首次达到 0.9 为 16 次 | 已以公式、公开账本和新重跑核对 |
| E08 | v6 中文时间段 / 英文称 8,071 次严格更迭 | 称 8,071 个纪录保持事件（含首位）；后续严格更迭聚合为 6,182 | 已按算法与汇总解释 |
| E09 | v6 中文演化链 / 英文称 CAMoE 仍居榜首 | 仅前八条示例，CAMoE 保持 2.0 个月，不能当完整终点 | 已由归档和截取代码解释 |
| E10 | v6 中文覆盖段 / 英文的 1,309、0.14 s、10.3 s 及人类批准 | 1,309 个带缺口方法条目；0.13 s 扫描、10.13 s 策略编队；一个提案，模拟 approve | 已由返回结构、归档和策略代码解释 |
| E11 | [摘要试点 head_finding](../../prototype/demos/agent-pilot/authoring/envelope-authoring-pilot-v1.json#L5)与输入性能信息不一致 | 保留 0/10 为旧抽取结果自报；不宣称输入客观没有性能信息，不重估成功率 | 输入差异已确认；完整召回/可作者化标注未做 |
| E12 | v6 中文仲裁段 / 英文称十个 L2 案均在边界 | 三类各十案，十个 edge 是五个 L2 边界加五个 L3 含平局值 | 已由案例及生成代码解释 |
| L01 | [稳健性 CI 汇总](../../prototype/demos/temporal-studies/temporal-robustness-v1.json)缺完整保持期与生成代码 | 仅按历史自报引用、注明未独立重算；不推出显著差异 | 未决；不重建缺失逐案数据 |

## 9. 可直接用于双语稿的保守表述

**中文**：我们核对了固定快照中的离线协议实验。PwC 归档形成 2,000 个信封和 30,344 条报告值；按生成顺序评审前 200 个时，199 个升级人类、1 个被拒，未产生已验证成果。对 300 个比较键分别构造的最优和非最优 SOTA 变体各为 300/300 与数值基准一致；这些是构造声明的规则一致性结果，不是自然作者声明准确率或外部研究复现。唯一拒绝案例的正文命名归因因逐案材料缺失而未独立复核。历史合成 10k 基准的线性与索引调用中位数为 163.31 ms 和 0.065 ms，另有 86.3 ms 索引构建成本；精确硬件未保存，不能外推端到端或人类收益。

**English**: We audited offline protocol experiments from a fixed snapshot. The PwC archive yielded 2,000 envelopes containing 30,344 reported values. Reviewing the first 200 envelopes in generation order produced 199 human escalations and one rejection, with no verified artifacts. For 300 comparison keys, constructed best and non-best SOTA variants each agreed with the numerical reference in 300/300 cases. These results concern rule consistency on constructed claims, rather than the accuracy of authors' original claims or reproduction of external research. The naming-based explanation for the sole rejection was not independently confirmed because case-level materials were missing. In the historical synthetic 10k benchmark, median linear and indexed calls took 163.31 ms and 0.065 ms, with a separate 86.3 ms index build; exact hardware was not preserved, limiting interpretation of absolute latency and any extrapolation to end-to-end or researcher benefits.

**中文**：阅读试点两臂在三个问题上均为 20/20，且未测时延；摘要转换的 0/10 仅描述该次未产出性能三元组的抽取记录，输入仍含性能信息；同一模型的 30 个数值仲裁案例在两轮中均与确定性规则一致。时间分析的 8,071 是含首位纪录的保持事件，覆盖扫描的 1,309 是带缺失评估项的方法条目，提案批准来自固定模拟策略。签认模拟显示局部去重、加权和负事件规则可执行，但不能阻止环形合谋；Beta(2,2) follower 在单位权重全正事件下首次达到 0.9 需要 16 次，旧说明的 34 次为勘误。以上均不证明作者入网、真实人类批准、完整治理或真实用户效果。

**English**: Both arms of the reading pilot scored 20/20 on all three questions, and latency was not measured. The authoring pilot's 0/10 describes its archived failure to produce performance triples; the inputs still contained performance information. A single model agreed with deterministic rules on the same 30 numerical arbitration cases in two rounds. The temporal count of 8,071 includes initial record holders, while the coverage count of 1,309 denotes method entries with missing evaluations; proposal approval came from a fixed simulated policy. Attestation simulations exercised local deduplication, weighting and negative-event rules but did not prevent collusion rings. With a Beta(2,2) prior and unit-weight positive events only, a follower first reaches 0.9 after 16 events; the historical prose value of 34 is erroneous. These results do not establish author participation, actual human approval, complete governance or benefits to real users.

## 10. 验收与后续交接

| IKVQWB 验收项 | 本票交付与结论 |
|---|---|
| 2,000 / 前 200、199 / 1、两类各 300/300，排除随机和自然声明解释 | 第 1–2 节；新增审计产物逐字段指回原始归档。 |
| 唯一 reject 追查及缺失边界 | 第 2.3 节、E03：不下载重建，明确机制可解释而原案未复核。 |
| 索引任务、探针、耗时/构建，三组试点限制 | 第 3、5 节：包含环境缺失、双满分/无时延、0/10 的抽取口径、单模型范围及新增仲裁边界勘误。 |
| 34 / 16 与公式，保留合谋边界 | 第 7 节、E07：新增公式/公开账本计算、原模拟独立重跑；环可见而不可阻止。 |
| remove/sync、历史测试、容量及真实执行状态 | 第 6 节：明确已有接口与未接通流程；当前全绿只以本票实际记录为依据。 |
| C2、C6–C10 的来源、分母、范围与结论 | 第 1 节总表及各主张专节；第 9 节提供同源双语保守文本。 |
| 只增证据、不改历史，允许缺原始输入项目有界结案 | 旧实验、旧规范和双语 v6 均未覆盖；交付检查核对全部预存跟踪文件的摘要。 |

T09/T10 应消费此底稿和原始字段，更新双语新稿、图表及实现状态，不将本票视为新增受控交互、完整 A8、最终实现快照或外部用户研究完成。图形仍从归档经既有生成入口构造；正式 v7 双语 LaTeX/PDF、新场景执行与最终回归属于后续任务。此次不修改规范/原型版本或既有论文快照。
