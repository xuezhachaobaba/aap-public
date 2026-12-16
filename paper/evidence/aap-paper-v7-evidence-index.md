# v7 最终整合证据索引（T10 / IKVQX5）

本索引供中文、英文 v7 共同使用，按父规格的 C1–C12、A1–A8 定位论证、实际归档与限制。T10 将 [T03 核对及勘误](aap-paper-v7-legacy-evidence-audit.md)和 [T08 完整受控案例](../../prototype/docs/controlled-study.md)整合到同一对论文；已完成双语源文件、结果数值、引用、归档完整性及关键 PDF 页面的复核，A8 通过；T10 编译与复核记录保存实际命令、指纹、页码和检查结果，独立双轴审查状态单列于其中。

- 中文：LaTeX 正文 / PDF；英文：LaTeX 正文 / PDF。最终 PDF 分别 20 页、22 页，正式副本与已检查构建指纹一致；对应记录见PDF 验证。
- 规范仍为 [v1.7 工作草案](../../spec/AAP-Spec-v1.7.md)，原型仍为 **v0.7.0**；叙事与证据整合不自动升级协议或实现版本。v6 英文与v6 中文镜像保留其历史 156 项测试快照。
- 受控业务源码基线为提交 **`3afea73446498cb3e44be0312720f6b5cd9198f2`**。T08 记录的执行前 HEAD 为 `db30665f477ef5606c814c45deec61841fdc724a`；其新增文件当时尚未提交，因此须同时核对源码摘要，不能把提交号不同当成执行代码必然不同。
- “已实现／草案／未实现”是实现轴；“愿景／条件性理论／受控执行证据／离线归档证据／待验证”是证据轴。软件已实现和回归通过不证明真实科研人员收益、科学真实性、生产部署或网络采用。

## 1. 读法与论文定位

下表用两稿共有的 LaTeX `sec:*` 标签定位，章名和节号用于阅读；后续分页不改变标签含义。章节来自[蓝图](aap-paper-v7-blueprint.md)，最终对应关系已按 A8 核对，分页见最终 PDF 记录。JSON Pointer 遵循 RFC 6901，数组下标从 0 起；键中的 `/` 写成 `~1`、`~` 写成 `~0`。文本来源没有 JSON Pointer，使用具名小节或引用键，不虚构机器字段。

| 论文部分（两稿共用标签） | 证据职责 |
|---|---|
| §1 引言 `sec:intro`；§2 相关工作 `sec:related` | 提案动机及有归因的背景统计；不从规模推出 AI 因果、评审崩溃或必然采用。 |
| §3 愿景、角色与交互 `sec:vision` | 林／陈、两个个人科研 Agent、单平台；脚本角色与真实业务调用区分。 |
| §4 设计要求与 AAP `sec:protocol`，`sec:assumptions`、`sec:extension` | R1–R8、A0–A3、E1–E4、反例与实现缺口；只给条件性性质。 |
| §5 原生发布与生产者迁移 `sec:migration`、`sec:conversion` | 作者主动提供材料、草稿缺口、补充、确认、正式发现；不包括消费侧代作者发布。 |
| §6 范围受限的验证与反馈 `sec:verification`，`sec:preconditions`、`sec:reports`、`sec:feedback` | 执行授权、资源访问、私有报告、另行公开及人类签认的不同含义。 |
| §7 参考实现与受控场景 `sec:implementation`，`sec:source`、`sec:computation`、`sec:status` | 源码快照、真实计算、分支和实现／证据双轴状态；表标签 `tab:controlled`、`tab:claims`。 |
| §8 离线技术证据 `sec:offline`，`sec:evidence-scope`、`sec:negative` | 历史归档、分母、零差异、负面结果、勘误和未决归因；表标签 `tab:offline`。 |
| §9 讨论与研究议程 `sec:discussion`，`sec:adoption`、`sec:governance`、`sec:interoperability`、`sec:human`；§10 `sec:conclusion` | 未实现的产品、身份治理、安全隔离、互通与真实收益；摘要及结论不得超出这些边界。 |

## 2. C1–C12：主张、实现状态和证据状态

本表中的 T08 定位均指[正式受控 JSON](../../prototype/demos/controlled-study/controlled-study-v1.json)；对应的[可读报告](../../prototype/demos/controlled-study/controlled-study-v1.md)是同源历史产物。T03 引用均需连同[勘误底稿](aap-paper-v7-legacy-evidence-audit.md)读取，原始归档保持不变。

| ID 与最终论证去向 | 实现状态 | 证据状态及精确来源 | 可使用范围与明确限制 |
|---|---|---|---|
| C1 原生交流路径：§1、§3、§9、§10；`sec:intro`、`sec:vision`、`sec:discussion` | 草案：愿景／架构提案；完整个人 Agent 系统未实现 | 愿景。[蓝图 §1–4](aap-paper-v7-blueprint.md)、[背景与相关工作 §3–4](../references/aap-paper-v7-background-sources.md)；文本无 JSON Pointer | 提出值得研究的路径；无外部作者入网、开放网络自主 Agent、生态形成或必然趋势的证据。 |
| C2 表达、发现与分级检查：§4、§7；`sec:semantics`、`sec:source`、`sec:status` | 已实现：模型、注册检索、L1–L3 及受控公开流程 | 受控执行证据＋条件性理论。[模型](../../prototype/src/aap/models/artifact.py)、[注册表](../../prototype/src/aap/registry.py)、[检索](../../prototype/src/aap/search.py)、[流水线](../../prototype/src/aap/trust/pipeline.py)；[T08 验证](../../prototype/demos/controlled-study/controlled-study-validation-v1.json) `/pytest`、`/checks`、`/snapshot/source_sha256` | T08 为 243 passed；历史 v6 为 156。不是完整一致性认证；冻结 C/K/H、跨会话预算、跨版本适配尚未实现。最终适用性与 T10 新一轮 243 项回归见第 5 节。 |
| C3 作者负责的认领转换：§3、§5、§7；`sec:migration`、`sec:conversion`、`sec:computation` | 已实现于受控流程：草稿、缺口、补充、确认和注册 | 受控执行证据。T08 `/acceptance/A1`、`/runs/run-01/branches/unconfirmed/initial`、`/runs/run-01/branches/supported/initial`；[公开流程](../../prototype/docs/exchange-workflow.md) | 作者侧结构化材料映射，非任意 PDF 抽取；身份关联与人类决定是脚本输入。不证明著作权、内容真伪、快速或低成本迁移。 |
| C4 验证授权与公开许可分开：§6–7；`sec:decisions`、`sec:reports`、`sec:feedback` | 已实现于受控流程：计划绑定、私有返回、单独公开与恢复 | 受控执行证据。T08 `/acceptance/A4`、`/acceptance/A5`；`/runs/run-01/branches/supported/steps`、`/runs/run-01/branches/application-data/steps`；[权限流程说明](../../prototype/docs/verification-controls.md) | 数据 grant、执行授权、报告发布授权和人类签认是不同决定。受控可见性不等于生产认证；旧 REST 共享端点不因此获得生产权限体系。 |
| C5 真实计算和范围明确的报告：§6–7；`sec:preconditions`、`sec:reports`、`sec:computation` | 已实现：依输入计算、完整运行证据和未执行／异常区分 | 受控执行证据。T08 `/acceptance/A3`；`/runs/run-01/branches/supported/summary`、`/runs/run-01/branches/sensitive/summary`、`/runs/run-01/branches/wrong-claim/summary`；完整字节 `/retained_files/files`；[作者材料](../../prototype/materials/frozen-classifier-v1/README.md) | 正常准确率 0.75；独立作者输入变体 1.0；人为错误声明 1.0 对实际 0.75，差异 0.25。合成四点冻结分类器 CPU 推理，不训练、不复现外部论文、不证明泛化或科学真实性。 |
| C6 离线门禁与数值比较：§8；`sec:evidence-scope`、`sec:negative` | 已实现：离线构造与检查，T03 已审口径 | 离线归档证据。[PwC](../../prototype/demos/corpus-studies/pwc-experiment-v1.json) `/corpus`、`/arm_a_submission_refusal`、`/arm_b_external_routing`、`/arm_c_sota_consistency`；[审计摘录](../../prototype/demos/evidence-audit/legacy-evidence-audit-v1.json) `/observations/C6_external_routing`、`/observations/C6_constructed_sota` | 2,000 信封、30,344 报告值；生成顺序前 200：199 needs-human、1 reject、0 verified；300 键两类构造变体各 300/300。非随机、非自然作者 SOTA 准确率。唯一拒绝原因未独立复核，见第 4 节。 |
| C7 给定路径的索引成本：§4、§8；`sec:evidence-scope` | 已实现：可选索引 add/remove/sync；默认长期自动维护未实现 | 离线归档证据。[合成规模](../../prototype/demos/performance/scale-benchmark-v1.json) `/rows/3`；[PwC 曲线](../../prototype/demos/corpus-studies/pwc-experiment-v1.json) `/arm_c_scale_curve`；[索引代码](../../prototype/src/aap/verify/index.py) | 合成 10k 的线性／索引中位 163.31/0.065 ms，构建另计 86.3 ms，每规模 20 探针。历史精确硬件未保存；合成和 PwC 探针粒度不同。不推出端到端、人类省时、并发写或跨硬件绝对性能。 |
| C8 时间与覆盖：§8；`sec:evidence-scope`、`sec:negative` | 已实现：静态归档分析和模拟提案 | 离线归档证据。[时间／覆盖](../../prototype/demos/corpus-studies/pwc-studies-v1.json) `/s1_sota_temporal`、`/s2_gap_swarm`、`/s2_gap_swarm/swarm_trace`；[稳健性](../../prototype/demos/temporal-studies/temporal-robustness-v1.json) 根对象 | 1,889 键、8,071 纪录保持事件含首位，6,182 已被替代；CV 1,309 为带缺口方法条目。日期／命名不全，CI 未独立重算；覆盖缺口不是创新机会，固定策略 approve 不是人类批准，计算 deferred 不是研究完成。 |
| C9 试点边界：§5、§8–9；`sec:conversion`、`sec:negative`、`sec:adoption` | 已做有限试点；通用迁移和开放争端仲裁未实现 | 离线归档证据。[阅读](../../prototype/demos/agent-pilot/results.json) `/A_prose`、`/B_typed`、`/_meta/caveats`；[摘要转换](../../prototype/demos/agent-pilot/authoring/envelope-authoring-pilot-v1.json) `/head_finding`、`/per_paper`；[仲裁](../../prototype/demos/agent-pilot/arbiter/llm-arbiter-results-v1.json) `/run1`、`/run2`、`/run_consistency`；[新增审计](../../prototype/demos/evidence-audit/legacy-evidence-audit-v1.json) `/recomputed/arbiter_edge_family_counts` | 阅读两臂不同键，各三个问题 20/20，未测时延。0/10 是旧抽取未产出性能三元组的自报，输入仍有性能信息。仲裁单模型同 30 案两轮一致，10 个 edge 为 5 个 L2 边界＋5 个 L3 含平局值，不是 60 个独立案例或通用裁决能力。 |
| C10 局部签认与负证据：§4、§6–8；`sec:feedback`、`sec:status`、`sec:negative` | 已实现：受控公开资格、签认、principal 去重、加权、负事件及路由不变量；完整治理未实现 | 受控执行证据＋离线模拟。[T08](../../prototype/demos/controlled-study/controlled-study-v1.json) `/acceptance/A6`、`/runs/run-01/branches/supported/summary`、`/runs/run-01/branches/wrong-claim/summary`；[签认模拟](../../prototype/demos/attestation/attestation-sim-v1.json) `/arms`；[新增勘误](../../prototype/demos/evidence-audit/legacy-evidence-audit-v1.json) `/recomputed/threshold_0_9` | 正负分支成果信誉 0.5556/0.4444；关注、无结果、未完成不增加可靠性；成果信誉不进 L1–L3。principal 是声明身份，环可见而不可阻止。follower 活动信誉达到 0.9 为 16 次，旧说明 34 为勘误。 |
| C11 真实科研效率和质量：§9、§10；`sec:human`、`sec:conclusion` | 未实现：真实参与者效果研究未完成 | 待验证。[人类实验 SOP](../../人类实验操作手册.md)、[材料](../../prototype/materials/)、[研究议程](aap-paper-v7-blueprint.md) §8；无真实收益结果的 JSON Pointer | 只能写研究问题。假数据、SOP、技术测试和受控案例均不能替代真实被试数据；真实人类数据不是本篇有限证据完成前提。 |
| C12 投稿规模背景：§1；`sec:intro` | 不属于软件能力；T02 完成选定来源核对 | 有归因的官方背景证据。[来源底稿](../references/aap-paper-v7-background-sources.md) §2.1 B01/B03、§2.2 冲突表及 [BibTeX](../references/aap-paper-v7-background-sources.bib) `iclr2026review`、`cvpr2026program`；文本无 JSON Pointer | ICLR 2026：19,525 有效且格式合规；CVPR 2026：16,092 投稿，官方称同比约 24%，不额外标 valid。不采用其他口径拼接，不推 AI 因果、全学科代表性或评审崩溃。 |

## 3. A1–A8：行为验收与交付验收

A1–A7 的“通过”是 [T08 归档](../../prototype/demos/controlled-study/controlled-study-v1.json)内 `/acceptance/A1` 至 `/acceptance/A7` 的已有观测，限其两轮受控单平台场景。它们不是 T10 新测试结果。以下列出第一轮的完整路径；第二轮对应 `/runs/run-02/branches`。代码片段中的 `=值` 只标示观测值，不属于 JSON Pointer。

| ID／论文去向 | 实现状态 | 证据状态、精确指针与核对内容 | 限制／未决事项 |
|---|---|---|---|
| A1 作者缺口、确认与发现：§5、§7 `sec:conversion`、`sec:computation` | 已实现 | 受控执行证据；`/acceptance/A1`；`/runs/run-01/branches/unconfirmed/initial`、`/runs/run-01/branches/supported/initial`；`/runs/run-01/branches/unconfirmed/summary/discoverable=0`、`/runs/run-01/branches/supported/summary/discoverable=1` | 作者材料及确认由脚本输入；不证明任意 PDF 转换或身份核验。 |
| A2 推荐、拒绝与关注：§3、§7 `sec:branches`、`sec:computation` | 已实现 | 受控执行证据；`/acceptance/A2`；`/runs/run-01/branches/declined/initial`、`/runs/run-01/branches/followed/initial` 及各自 `/summary`；`execution_requested=false`、成果信誉均 0.5 | 规则兴趣不称兴趣学习、自主推送；关注不启动复现、不增加可靠性。 |
| A3 真实执行、输入敏感及矛盾：§6–7 `sec:reports`、`sec:computation` | 已实现 | 受控执行证据；`/acceptance/A3`；`/runs/run-01/branches/supported/summary/metrics/synthetic-four~1accuracy=0.75`、`/runs/run-01/branches/sensitive/summary/metrics/synthetic-four-sensitive~1accuracy=1.0`；`/runs/run-01/branches/wrong-claim/summary/deltas/synthetic-four~1accuracy`；各分支 `/steps` | 每个输入变体有自己的作者声明；人为错误声明不是消费侧静默改方法后的反证。 |
| A4 不执行及恢复：§6–7 `sec:preconditions`、`sec:computation` | 已实现 | 受控执行证据；`/acceptance/A4`；`/runs/run-01/branches/missing-authorization`、`/runs/run-01/branches/refused-authorization`、`/runs/run-01/branches/restricted-data`、`/runs/run-01/branches/application-data`、`/runs/run-01/branches/capacity-mismatch`、`/runs/run-01/branches/scope-mismatch`、`/runs/run-01/branches/budget-mismatch` 的 `/summary`、`/steps`；恢复分支 `/summary/same_author_contract`、`/summary/restored_metrics` | 初始未启动与后续获准运行分开读。容量为自报情景，访问恢复不替代新的执行授权；无结果不是通过或科学证伪。 |
| A5 私有、另行公开与准确报告：§6–7 `sec:reports`、`sec:feedback` | 已实现于受控入口 | 受控执行证据；`/acceptance/A5`；`/runs/run-01/branches/supported/summary/private_before_permission`、`/runs/run-01/branches/supported/steps`、`/runs/run-01/branches/sensitive/final_public`；恢复四分支 `/summary/restored_report_still_private`；完整响应由 `/steps` 内 `response_file` 定位 | 公开许可绑定具体报告及选定内容；旧许可不延伸到新报告。本地完整研究归档不表示全部报告公开，操作系统同账户仍能访问磁盘。 |
| A6 有结果签认、负证据与路由：§6–7 `sec:feedback`、`sec:computation` | 已实现 | 受控执行证据；`/acceptance/A6`；`/runs/run-01/branches/supported/summary/initial_attestation`、`/runs/run-01/branches/wrong-claim/summary/initial_attestation`；两者 `/summary/routing_unchanged_after_reputation=true`；`/runs/run-01/branches/application-data/summary/initial_attestation`、`/runs/run-01/branches/timeout/summary/initial_attestation` 为 blocked；各自 `/steps` | 真实受阻／超时报告获准公开仍不能支持／矛盾签认。声明性签认不等于密码学身份、防重放或抗合谋。 |
| A7 同输入两轮一致：§7 `sec:source`、`sec:computation` | 已实现：案例驱动与语义比较 | 受控执行证据；`/acceptance/A7`、`/replay/matched=true`、`/replay/compared/run-01`、`/replay/compared/run-02`、`/replay/nonsemantic_observations`；环境 `/environment`、作者材料 `/author_materials` | 每轮 15 分支。时间戳、耗时、随机标识、有效期和路径单列，原值保留。无跨机器绝对时延或二进制可复现承诺。 |
| A8 双语、README、图表与快照：摘要、§7–10及本索引 | 文稿／入口整合已完成；不属于新增协议功能 | 文稿与交付审查，**通过**；双语结构与历史完整性、PDF 验证、视觉记录。中文正文、英文正文、[项目入口](../../README.md)、[原型入口](../../prototype/README.md)、[图形生成器](../../prototype/scripts/gen_paper_figures.py)、本索引；最终结果见 T10 复核记录 | 两版均实际编译并检查关键页、长表、交互／数据图、引用及限制；最终源码与 PDF 指纹绑定。独立双轴审查状态见复核记录，T09 构建未用作本次验收。 |

完整 T08 字节位于 `/retained_files/files`：每项含 `bytes_base64`、`size_bytes`、`sha256`。源码／测试／规范在 `source-snapshot/`，实际作者材料在 `author-input/`；路径键包含斜杠，使用 JSON Pointer 时须按 `~1` 转义。[恢复示例](../../prototype/docs/controlled-study.md#L45)要求新目录、路径校验和摘要核对，禁止覆盖旧记录。

## 4. 必须随数字保留的新增勘误与未决项

1. **签认阈值 16，而非 34。** [原模拟](../../prototype/demos/attestation/attestation-sim-v1.json) `/arms/weighting/finding` 硬编码 34，但 `/arms/weighting/farming_cost/2` 为 `weight_threshold=0.9, successes_needed=16`。[新增审计](../../prototype/demos/evidence-audit/legacy-evidence-audit-v1.json) `/recomputed/threshold_0_9` 按 Beta(2,2) 及公开活动账本核对：`r(n)=(2+n)/(4+n)`，全为单位权重正事件、无负事件或衰减时首次达到 0.9 是 `n=16`；15 次为 `17/19`，34 次为 `36/38`。这是 follower 活动信誉，不是成果信誉或主体数。原脚本、原归档及旧论文均保留，以[新增勘误 §7](aap-paper-v7-legacy-evidence-audit.md#L144)解释。
2. **唯一拒绝原因仍未独立确认。** [PwC 汇总](../../prototype/demos/corpus-studies/pwc-experiment-v1.json) `/arm_b_external_routing/verdict_distribution` 确认 199/1；旧正文的 RefCOCO 命名坍缩机制在代码上可解释，但原始 Parquet、被拒信封、AID、逐项报告和前 200 清单未保存。不能将时间异常中的另一个 RefCOCO 线索认作原案，不能虚构原案身份或更改分布。采用[审计 §2.3](aap-paper-v7-legacy-evidence-audit.md#L47)的有界未决说明。
3. **成本与时间结果不补造环境。** 历史规模测量精确硬件未保存；T08 的 Linux／CPU 信息不能倒填旧基准。8,071 是含首位保持者的事件，1,309 是带缺口方法条目；模拟批准与延后计算不写作真实人类批准或已完成研究。稳健性 CI 仅引用历史自报，未独立重算。
4. **保留零差异与失败抽取。** 双臂各三个问题 20/20、无时延；摘要转换的 0/10 是抽取归档自报而输入仍含性能信息；同模型同 30 案重复两轮不等于普适仲裁。不能写阅读更准／更快、自动迁移低成本或科学真实性。
5. **历史文档时态保留。** [T08 同源可读报告](../../prototype/demos/controlled-study/controlled-study-v1.md#L57)和[受控案例说明](../../prototype/docs/controlled-study.md)仍写“T09 审阅稿／T10 待整合”，表示其生成时点，不能被当作最终 v7 尚无整合的证据，也不能为使入口统一而手改归档。[蓝图](aap-paper-v7-blueprint.md)和 [T03 底稿](aap-paper-v7-legacy-evidence-audit.md)同理保留各自时点的未实现描述；当前受控流程状态由 T08 证据说明。

## 5. 测试、源码适用性及最终交付记录

| 记录 | 已有内容／应核对的字段 | 当前可作结论 |
|---|---|---|
| T03 历史测试与[审计摘要](aap-paper-v7-legacy-evidence-audit.md#L138) | v0.7.0 原快照 156 passed、1 warning；历史规范 v1.6 的 146 属 v0.6.1 | 仅代表 T03 与 v6 的历史实现快照。 |
| [T08 验证归档](../../prototype/demos/controlled-study/controlled-study-validation-v1.json) | `/pytest/tests="243"`，`/pytest/failures="0"`、`/pytest/errors="0"`、`/pytest/skipped="0"`；`/checks/0/exit_code=0` 为十个受影响入口局部类型检查，`/checks/1/exit_code=0` 为全量 pytest；stdout 记 243 passed、1 warning | 已有适用测试证据，不是全仓库类型检查或真实科学验证。历史 warning 为 Starlette/httpx 弃用提示。 |
| [T08 场景快照](../../prototype/demos/controlled-study/controlled-study-v1.json)及[验证快照](../../prototype/demos/controlled-study/controlled-study-validation-v1.json) | 场景 `/snapshot/git_head`、`/snapshot/source_sha256`；验证 `/snapshot/git_head_before_task_commit`、`/snapshot/source_sha256`；场景还保留 `/environment`、`/command`、`/retained_files` | 比较实际源文件字节，不能只比提交号或重述“243”。 |
| 最终源码适用性核对 | `/baseline` 为集成前业务源码提交；`/capture_head` 为 T08 捕获 HEAD；`/file_matches` 共 62 项，`/all_match=true`；`/archived_pytest` 保留 T08 243 项原值 | 已核对这 62 项源码／测试／两项研究驱动与基线相符。图形工具不在此清单，其改动和摘要另见最终检查。 |
| T10 最终全量检查及原始 stdout（历史 `pytest.stdout.log` 未纳入 Git；见同目录检查记录） | `/baseline`、`/command`、`/started_at`、`/finished_at`、`/figure_generator_sha256`、`/exit_code=0`；`/pytest/tests="243"`，errors/failures/skipped 均为 `"0"`；stdout 记 243 passed、1 warning | 图形工具变更后已实际重跑全量 243 项，通过；不是新增研究样本或最终 PDF 视觉验收。首次环境配置故障独立保留，不覆盖最终成功记录。 |
| 最终编译、视觉与评审记录 | 两稿编译日志、最终 PDF 与源文件摘要、页数、图形来源、关键页／长表／引用视觉检查、负责人评审结论和未决项 | 最终编译与关键页视觉复核完成，中文 20 页、英文 22 页；两版无 overfull、缺字、未解析引用或空页。A8 通过，独立双轴审查状态见复核记录。 |

本索引只增加解释和入口；T10 不修改旧版论文、规范、实验 JSON 或协议 schema，Agent 指南仅同步当前版本入口，保留用户既有未提交改动；术语／领域文档保持。最终交付的真实性边界仍是：人类保留问题提出、价值判断与方向选择，Agent 依明确授权执行有范围的验证、比对与工程工作。

## 6. 复现入口

从 `prototype/` 激活开发环境后，用新工作区与新版本号运行：

```bash
python scripts/run_controlled_study.py \
  --workspace ../scratch/controlled-study-run-02 \
  --output demos/controlled-study-v2.json
```

该入口每次运行两轮独立工作区，复用真实公开业务流程、检查与账本。安装说明见[原型入口](../../prototype/README.md)，逐步公开 CLI、权限绑定与字节恢复见[受控案例说明](../../prototype/docs/controlled-study.md)。后续动作必须绑定新运行生成的准确计划和报告，不能复制旧许可。数字图表由[既有图形生成器](../../prototype/scripts/gen_paper_figures.py)按 `--lang zh` 与 `--lang en` 从归档构造，两稿布局及数据坐标一致、图例置轴下；T10 使用 `--output-dir ../paper/figs/v7` 单独输出四份图源（两类图各有中英文），不覆盖历史图。最终生成与编译结果以 T10 记录为准。
