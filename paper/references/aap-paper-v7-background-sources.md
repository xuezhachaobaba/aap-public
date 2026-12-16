# v7 背景事实与相关工作来源底稿

状态：**研究与引用底稿；不是正式 v7 论文，也不是新系统的执行或效果证据。** 任务：[T02 / IKVQW9](https://gitee.com/rivercrab3/aap/issues/IKVQW9)；父规格：[IKVQHN](https://gitee.com/rivercrab3/aap/issues/IKVQHN)；写作入口：[v7 蓝图的 E12 / T1](../evidence/aap-paper-v7-blueprint.md#L151)。核对日期：2026-11-16（Asia/Shanghai）。

本底稿为 C1（愿景论证）、C12（经核实的背景素材）及 A8 的来源切片提供输入。规范 v1.7、原型 v0.7.0、论文 v6 的版本关系保持不变；新受控流程、人类收益与跨平台互通仍按[蓝图主张清单](../evidence/aap-paper-v7-blueprint.md#L115)区分已实现、草案和未实现。T09/T10 应在成稿时引用这里的固定版本和原始来源，而非把检索摘要、旧稿或本底稿本身作为效果证据。

## 1. 使用结论与证据规则

可用于引言的保守事实是：**若干 AI/ML 会议的投稿规模达到万篇量级，并在相应官方统计中继续增长。** 这里的会议样例不构成全学科的时间序列；投稿量不是录用成果量，也不直接度量科研质量、研究人员注意力或评审失效。它可以为信息发现、筛选和验证的资源问题提供背景，不能证明 AI 导致增长、评审已被摧毁，或个人科研 Agent 系统必然被采用。

相关工作应承认既有机器可操作表示、声明溯源、运行封装、复现和人类参与机制。AAP 值得研究的连接是：由作者负责的结构化成果、作者声明范围内的检查、证据状态，以及验证和报告公开的不同决定。**本次资料比较不证明 AAP 首创这些单项机制、优于现有系统或已经与它们互通。**

采用规则：只将实际读过正文的官方规范、主办方统计、官方文档和作者原论文用于正面事实。下文“未核实”表示所读材料没有足够证据，不能转换成“不支持”；“规范要求/建议”不等于所有部署都实现了该行为。网页内容可能更新，短摘与固定版本、发布日期、访问日一并保留。未标明的日期不按访问年猜填。

原始核对笔记：会议统计、成果表示与复现、科研 Agent、通用协议及 FAIR/CRediT。有限短摘用于定位原文，其余文字均为归纳与明确限定的比较。

## 2. 会议数字：对象、分母与冲突

### 2.1 可引用的官方记录

所有记录的访问日为 2026-11-16（Asia/Shanghai）。年份是会议届次，发布日期单列；跨年投稿截止日期不能作为会议年份。

| ID | 届次及统计范围 | 投稿定义与数量 | 录用定义与数量 | 同比与分母 | 官方来源及发布日期 |
|---|---|---|---|---|---|
| B01 | ICLR 2026，主席对年会论文评审的回顾；不与 workshop 统计合并 | **19,525** 份 “valid, format-compliant submissions”；原始创建/初始投稿总数未给出 | **5,355** 篇 accepted；另报 **13,763** 份收到 accept/reject 最终决定 | 原文录用率 **27.4%**；数值上与 `5,355 / 19,525` 相符，不能称以最终决定数为分母的比率。本文不在缺少同定义基数时给 ICLR 同比 | [ICLR 2026 Program Chairs, *A Retrospective on the ICLR 2026 Review Process*](https://blog.iclr.cc/2026/03/31/a-retrospective-on-the-iclr-2026-review-process/)，2026-03-31 |
| B02 | CVPR 2025，官方 technical program 新闻；不是全部附属活动的合计 | **13,008** 份 “paper submissions”；新闻未区分初始、合规或进入评审的数 | 新闻原文 **2,872** accepted；与另一常见计数存在差异，见下表 | 新闻原文相对 2024 **+13%**；本次不据此倒推 2024 数，也不将它当精确增长率 | [IEEE CS / CVF, *New Research Presented at CVPR 2025 Demonstrates Breakthroughs in 3D Evaluation and Advanced Reasoning Capabilities*](https://cvpr.thecvf.com/Conferences/2025/News/Technical_Program)，2025-06-10 |
| B03 | CVPR 2026，官方 technical program 新闻；与 B02 同系列公告 | **16,092** 份 “paper submissions”；新闻仍未区分初始/有效 | 进入 technical program，**4,089 paper presentations**；不额外称为最终出版篇数 | 官方称相对 2025 **+24%**。用 B02 同名投稿字段复算 `(16,092 / 13,008 - 1) × 100 ≈ 23.71%`，为本底稿计算，不替代官方四舍五入口径 | [CVPR Program Committee, *CVPR 2026 Fields 16,000+ Paper Submissions on Technical Advances in AI*](https://cvpr.thecvf.com/Conferences/2026/News/Technical_Program)，2026-05-26 |
| B04 | ICLR 2026 官方 FINAL fact sheet，p.1 Program Committee Statistics；workshops 等另列 | **19,525 submissions**；PDF 本身未定义 initial/valid，与 B01 数值相同 | **5,357 accepted**；与 B01 的 5,355 不同，差异原因未说明 | 同页列 2025 **11,603 submissions / 3,704 accepted**；复算投稿增长 `(19,525 / 11,603 - 1) × 100 ≈ 68.28%`。这是同页字段比值，不证明两年筛选规则一致 | [*ICLR 2026 Fact Sheet*](https://media.iclr.cc/Conferences/ICLR2026/ICLR2026_Fact_Sheet.pdf)，PDF 未标明发布日期 |
| B05 | ICLR 2025 fact sheet，p.1 Program Committee Statistics；其他活动另列 | **11,603 submissions**；未定义初始/有效过滤，与 B04 的历史字段一致 | **3,704 accepted** | 原文称较上年多 4,341 投稿，但本底稿不倒推 2024；2026 同比见 B04 | [*ICLR 2025 Fact Sheet*](https://media.iclr.cc/Conferences/ICLR2025/ICLR2025_Fact_Sheet.pdf)，发布日期未标明，元数据标题含 draft，不称最终冻结版本 |
| B06 | ICML 2026 官方 fact sheet，p.1 **Main conference track** | **24,661 submissions**；未定义 initial/valid/reviewed，也未细述与其他赛道的计数关系 | **6,552 accepted papers** | 未核实 2025 同定义投稿基数；PDF 的历史参会人数不能作投稿基数，无同比结论 | [*43rd Annual International Conference on Machine Learning (ICML), 6–11 July 2026 Fact Sheet*](https://media.icml.cc/Conferences/ICML2026/ICML2026_Fact_Sheet.pdf)，发布日期未标明 |
| B07 | NeurIPS **2025 Main Program**；不是 2026，也不与 Datasets and Benchmarks / Position Paper Track 合并 | **21,575 valid paper submissions**；initial 未报告 | **5,290 accepted**，官方 **24.52%**，分母为同句 valid 数 | 未核实 2024 可比基数；不生成同比 | [PC Chair Team, *Reflections on the 2025 Review Process from the Program Committee Chairs*](https://blog.neurips.cc/2025/09/30/reflections-on-the-2025-review-process-from-the-program-committee-chairs/)，2025-09-30 |

短摘锚点：B01 的 “valid, format-compliant submissions”；B02 的 “13,008 paper submissions”；B03 的 “16,092, a 24% increase over 2025”；B04 p.1 的 “19,525 submissions, 5357 accepted”；B06 的 “Main conference track: 24,661 submissions”。PDF 已保存官方原件、正文提取及 SHA-256，入口见会议来源快照。正文推荐使用 B01 的有效投稿规模和 B03 的**有归因**同比；录用数字主要留作口径审计，不必全部塞进引言。

### 2.2 冲突与采用决定

| 项目 | 已观察到的问题 | 本文处理 |
|---|---|---|
| ICLR 2026 流程分项 | B01 同段还报 779 desk rejected、5,042 withdrawn；`19,525 - 779 - 5,042 = 13,704`，与所报最终决定数 13,763 相差 **59**。原文未解释分类是否重叠或快照不同 | 保留原始数字与未闭合事实；不猜测重叠、不改总数、不据此制造完整流程图或互斥分布。规模句只引用有效投稿数 |
| ICLR 2026 录用率 | B01 报 27.4%，但 `5,355 / 13,763 ≈ 38.91%`；原文没有清楚解释两种分母关系 | 清楚标注官方报值及可复算关系；若无必要，不在论文背景段写录用率 |
| ICLR 2026 两份官方记录 | B01 主席回顾报 5,355 accepted、18,054 reviewers；B04 FINAL fact sheet 报 5,357 accepted、21,674 reviewers。来源未解释差异；fact sheet 首页届序文字也与年份不符，故只称 ICLR 2026 | 两份均保留，不推断差别来自更新、撤稿或注册人数；不将一份的分子与另一份的其他流程分项拼接 |
| ICLR 投稿同比 | B04 同页提供 2026/2025 submissions，B05 独立重复 2025 基数，但 2025 的 initial/valid 过滤未明 | 68.28% 仅作为同页字段复算的备选描述；不能称“有效投稿同比增长68.28%”或对其给因果解释 |
| CVPR 2025 录用数 | B02 正文为 2,872；其他渠道常见 2,878，不能混成同一终态 | 常见数仅在本轮搜索候选/转载中出现，未用可读官方正文核实，不将其写成已核实的第二官方总数；不猜六篇差异原因 |
| ICML 2026 候选统计 | B06 报 24,661 submissions / 6,552 accepted；搜索候选常见 23,918 / 6,352，本轮未获对应一手定义 | 只按 B06 归因引用；两组整数都可产生约26.6%的比例，不能用相近比例证明两组数正确或猜成 initial/valid 差异 |
| CVPR 的 initial / valid 定义 | B02/B03 使用同名 “submissions”，未交代所有筛除、撤回与统计时点 | 只写“官方公告报告的投稿数”，不给它们添加 “valid” 标签；23.71% 是同名字段的描述性比值，非经独立清洗后的可比性证明 |
| AAAI / NeurIPS 2026 主赛道总数 | AAAI 官方候选返回403/机器人验证页；本次已读 NeurIPS 官方页面未取得2026主赛道总量。B07 是明确标年的2025备用例子 | 具体候选和访问结果见会议笔记的未决项。不以聚合站补缺，也不声称官方没有发布；NeurIPS journal track 数不充当 main track 数 |

## 3. 相关工作比较的维度

下表按所读材料的实际范围比较，避免二元勾选造成“没有找到 = 不支持”。**声明/契约**指作者声明与如何检查的约定；**证据状态**区分包装/元数据合法、执行完成、数值符合与科学结论；**人类控制**须说明控制什么；**互通语义**区分文件或消息可传输与接收方共享同一领域含义。

| 系统与固定来源 | 成果粒度 | 声明与验证契约 | 证据状态 | 人类控制 | 互通语义与未核实项 |
|---|---|---|---|---|---|
| Crossref，R01 | 作品、部件及类型化关联对象 | 元数据 deposit、标识和关系约束；声明执行契约未由所读材料核实 | DOI 关系目标存在性检查；不是研究内容核验 | 成员/claimant 提交；范围/预算及报告公开的控制未核实 | XML schema、DOI/其他标识、受控关系词表；不据此声称支持或排除应用扩展 |
| Nanopublications，R02 | assertion 及其溯源/发布信息；可含多条 triple | named graph 良构、内容完整性；领域检查依赖内容和应用 | 断言溯源、发布信息、Trusty URI；现行生态签名不证实断言为真 | creator/attribution；完整预算和报告公开契约未由所读材料核实 | RDF quads、URI、可扩展词汇；四图结构不是“四个科学检查层” |
| ORKG 2019，R03 | 研究贡献、问题—方法—结果及陈述 | 结构化获取和贡献比较；统一执行合格判据未核实 | 陈述溯源与比较；论文架构、实现和 roadmap 分开 | 作者、研究者、审阅者、curator 及用户选择比较对象 | 图陈述与第三方词汇；不能按2019 roadmap判2026产品缺功能 |
| Model Cards，R04 | 模型及版本、分组/条件下的表现 | 报告预期用途、指标、数据、局限；非独立认证 | 定量评测与 caveats，内容依赖创建者诚信 | 支持利益相关者判断适用性和风险 | 报告框架；统一跨平台运行状态契约未核实 |
| RO-Crate 1.2，R05 | 聚合资源、文件、上下文实体及脚本/动作 | JSON-LD、FormalParameter 和动作描述；描述接口不证明实际执行 | Create/UpdateAction、动作状态及 error；动作完成不是科学结论 | SHOULD 记录负责授权行动的人类 agent；不等同于完整交互/预算/公开许可 | schema.org、URI、Bioschemas、profiles；不限定单一压缩包格式 |
| Workflow Run RO-Crate 0.5，R06 | 工具运行、workflow 运行、步骤与中间值 | 分层 profile；实际值关联形式参数；再执行受环境/语言限制 | retrospective provenance、失败/error、可选资源用量；条件未执行步骤通常不记 Action | 记录执行人；完整预算和发布授权契约未核实 | 本次0.5以 RO-Crate **1.1** 为基础；不是基于1.2的发布，不声称最新版本 |
| Code Ocean，R07 | capsule 的代码、数据、环境和运行输出 | driver 执行与平台机械可复现核验；核验明确不检查与论文结果对应 | timeline成败、run details及平台核验过程；不是科学正确性判定 | 用户可发起/停止，另行提交出版/评审；staff核验 | DOI等发布机制；统一 claim-level 证据交换未核实；本票未实跑capsule |
| ACM 定义经 SIGIR 采纳页核验，R08 | 论文关联工件及后续研究的结果 | Functional/Reusable 工件质量与 Reproduced/Replicated 后续结果分别判定 | 工件评估、可用性和结果徽章；不证明科学真理 | 作者显式申请，AEC人工评估与协商 | 徽章定义提供共同术语，venue实施有差别；不能泛化SIGIR局部未实施项 |
| Binder，R09 | repository与环境构建的交互运行视图 | 环境配置、依赖固定和内容运行；结论判据未核实 | 镜像/commit、构建日志；成功启动不是研究验证结论 | 作者配置，访问者launch与交互 | repo2docker/BinderHub环境分享；未据此验证跨平台科学证据语义 |
| The AI Scientist，A01 | 想法、代码、实验、图表、论文和生成档案 | 基于方向与起始实验模板生成并迭代研究，含模拟评审 | 实验输出和评审评分；评分不等于真实会议录用或科学真实性 | 人设初始方向/模板；论文讨论事后检查及反馈 | 系统流程论文；所读 v3 未核实跨平台作者声明与验证报告的共同协议 |
| Agent Laboratory，A02 | 研究项目、实验、报告、代码仓库 | 人提供研究想法，分阶段执行、修订与报告 | 运行和报告、自动/人类评价分开；作者记录幻觉等失败 | co-pilot 在每个子任务后可批准继续或反馈重做 | 开放研究工作流；本文未核实跨个人 Agent 的统一成果验证契约 |
| AI co-scientist，A03 | 假设、研究提案及实验方案 | 科学家目标、偏好、约束下生成、讨论和排序 | 自动 Elo、专家评价和特定生物医学湿实验分开；不能互换 | 科学家细化目标、评议、加入假设、指定方向 | 本表限原论文 v1；系统能力不等于跨平台成果交换标准 |
| MCP 2025-11-25，P01 | 资源、提示、工具输入/输出；含结构化结果 | JSON Schema 输入与可选输出结构；应用定义学术字段和检查规则 | 工具错误/结果与实验性 Tasks 生命周期；不是学术声明支持状态 | 明确用户同意、数据隐私；Tools 建议人可拒绝调用，具体界面由应用决定 | JSON-RPC、能力协商和扩展；可承载领域信息，领域解释与适配仍需约定和测试 |
| A2A v0.3.0，P02 | Message、Task、Part 和任务输出 Artifact | Agent Card 描述能力、技能和认证；交换任务及通用结果 | input-required、auth-required、执行终态等交互语义；任务完成不等于声明被证实 | 支持人类介入交互；服务端授权取决于实现策略 | 独立 Agent 协作、结构化数据与多种传输；其 Artifact 不能直接当作 AAP 成果语义 |
| AAP 基线与本轮提案，L01 | 作者成果信封、claim、指标、资产、复现契约、准确版本 | 基线已有命令、容差、环境、资源声明；作者确认和完整执行授权链仍为草案 | 基线有分级检查及 fail/skipped/unsupported 路由、局部签认；检查通过不证明科学真实性 | 基线有人类出口与局部 principal 签认；验证授权与报告公开的完整区分待受控流程实现 | 单平台参考实现；MCP/A2A 适配、跨实现互通、真实身份及生产权限尚未由本票实现或验证 |

## 4. 一手证据与引用信息

来源 ID 用于追溯每格依据；[BibTeX 引用库](aap-paper-v7-background-sources.bib)提供可导入条目，包含确切版本和访问日，缺失出版日期没有补造。会议 ID 与键分别为 B01 `iclr2026review`、B02 `cvpr2025program`、B03 `cvpr2026program`、B04 `iclr2026facts`、B05 `iclr2025facts`、B06 `icml2026facts`、B07 `neurips2025review`；完整题名和发布日期在 §2.1。其余 ID 与键如下。精确适配或合规声明必须回到相应版本正文；这里没有执行第三方平台的登录、部署或跨平台实验。

### 4.1 成果表示、运行封装与复现

- **R01 / `crossrefRelationships`, `crossrefSchema2026`** — Crossref. *Relationships*（最后更新2020-04-08）与 *Metadata deposit schema*（最后更新2026-06-15）。[关系正文](https://www.crossref.org/documentation/schema-library/markup-guide-metadata-segments/relationships/)、[schema文档](https://www.crossref.org/documentation/schema-library/metadata-deposit-schema/)。短摘：“Non-DOI identifiers are not verified.” 类型关系包含版本、派生、评论等，DOI关系目标存在性检查不是内容核验；schema文档所列推荐完整deposit版本5.5.0，未逐项审计XSD或实际deposit。访问2026-11-16。
- **R02 / `nanopubGuidelines2026`** — Nanopublication Association. *Guidelines*，最后更新2026-11-04，未编号。[已读官方正文](https://nanopub.net/docs/guidelines/index.html)。短摘：“a set of RDF quads in four named graphs”。四图为 assertion、provenance、publication info、head，不能省略head而称三个图；一个assertion可有多条triple。内容哈希/当前生态签名不等于断言正确；人类预算与报告许可未核实。[官方工作草案blob](https://api.github.com/repos/Nanopublication/Guidelines/git/blobs/0f9f3e68615f6cf46700e3c8881cef6dc4fb806d)也已解码正文，日期未知，不混为现行编号推荐版。访问2026-11-16。
- **R03 / `jaradeh2019orkg`** — Mohamad Yaser Jaradeh et al. *Open Research Knowledge Graph: Next Generation Infrastructure for Semantic Scholarly Knowledge*. [作者预印本v3](https://arxiv.org/html/1901.10816v3)，2019-08-01；[正式版DOI](https://doi.org/10.1145/3360901.3364435)仅核对书目信息。§4.1–§4.2 描述 ResearchContribution 关联问题、方法与结果，并给陈述溯源和用户选择的贡献比较。短摘：“Users can adopt arbitrary third-party vocabularies”。这是超出书目的内容表示；历史roadmap不作为2026缺功能证据。访问2026-11-16。
- **R04 / `mitchell2019modelcards`** — Margaret Mitchell et al. *Model Cards for Model Reporting*. [正文v2](https://arxiv.org/html/1810.03993v2)，2019-01-14；FAT* 2019，[DOI](https://doi.org/10.1145/3287560.3287596)。§3–§4、§6 给模型版本、预期/范围外用途、指标、数据、局限及利益相关者决策依据，也承认卡片准确性依赖创建者诚信。透明报告不等同于独立验证。访问2026-11-16。
- **R05 / `rocrate12`** — Peter Sefton、Stian Soiland-Reyes（编辑）及社区作者. *RO-Crate Metadata Specification 1.2*，发布工件1.2.0，Recommendation，2025-06-04。[规范](https://www.researchobject.org/ro-crate/specification/1.2/)、[实体溯源正文](https://www.researchobject.org/ro-crate/specification/1.2/provenance.html)、[工作流与脚本](https://www.researchobject.org/ro-crate/specification/1.2/workflows.html)，[DOI](https://doi.org/10.5281/zenodo.13751027)。短摘：“An Action SHOULD have a human agent who was responsible for authorizing the action”。软件/输入/输出与动作状态、错误、人类授权者已有表达；`human agent` 是人类参与者，不能翻译成AI Agent。可选/建议项不代表每个crate都完备记录。访问2026-11-16。
- **R06 / `processRunCrate05`, `workflowRunCrate05`, `provenanceRunCrate05`, `leo2024workflowprovenance`** — Workflow Run RO-Crate working group. [*Process Run Crate specification* 0.5](https://www.researchobject.org/workflow-run-crate/profiles/0.5/process_run_crate/)、[*Workflow Run Crate specification* 0.5](https://www.researchobject.org/workflow-run-crate/profiles/0.5/workflow_run_crate/)、[*Provenance Run Crate specification* 0.5](https://www.researchobject.org/workflow-run-crate/profiles/0.5/provenance_run_crate/index.html)，版本记录日期均为2024-06-19，三者DOI分别为[12158562](https://doi.org/10.5281/zenodo.12158562)、[12159311](https://doi.org/10.5281/zenodo.12159311)、[12160782](https://doi.org/10.5281/zenodo.12160782)。短摘：“step executions and intermediate outputs”。它们细化事后运行溯源，0.5明确使用RO-Crate **1.1**；可选`resourceUsage`是已发生用量，不等于事前预算许可。Process profile缺省动作状态假定成功，Provenance profile条件跳过建议不记相应Action，不能直接当AAP检查结果枚举。Simone Leo et al. 的[*Recording provenance of workflow runs with RO-Crate*](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0309210)，PLOS ONE 19(9):e0309210，2024-09-10，说明再执行的CWL等适用限制。本票未运行其工具。访问2026-11-16。
- **R07 / `codeOceanRuns`, `codeOceanVerification`, `codeOceanPublishing`** — Code Ocean. [*Reproducible Runs*](https://docs.codeocean.com/user-guide/compute-capsule-basics/reproducible-runs)（站点导航v4.10.0）、[*Code Ocean's verification process for computational reproducibility & quality*](https://docs.codeocean.com/osl-guide/publishing-on-code-ocean/the-verification-process/code-oceans-verification-process-for-computational-reproducibility-and-quality)、[*Publishing on Code Ocean: an overview*](https://docs.codeocean.com/osl-guide/publishing-on-code-ocean/publishing-on-code-ocean-an-overview)。页面绝对发布日期未标明；OSL与User Guide不假定同一产品版本。核验FAQ短摘：“We do not. We are not performing peer review.” 对应问题是是否核对capsule结果与论文一致。平台核验是官方所述OSL出版过程的机械可复现性；用户发起/停止运行与提交出版是已记载的不同动作，不能称无人类控制。本票未独立审计平台或运行capsule。访问2026-11-16。
- **R08 / `sigirArtifactBadging`** — ACM SIGIR. [*ACM SIGIR Artifact Badging*](https://sigir.org/general-information/acm-sigir-artifact-badging/)。官方采纳页引述ACM v1.1（2020）定义；页面无自身发布日期，所引政策顶部“20 August”和各项“August 24”有差别。本轮[ACM主站](https://www.acm.org/publications/policies/artifact-review-and-badging-current/)403，采用的是已读SIGIR正文。Functional/Reusable评价工件；Results Reproduced与Results Replicated均要求另一人/团队的后续研究，分别使用部分作者工件/不使用作者工件。短摘：“not meant to be a measure of the scientific quality”。SIGIR局部未实施Replicated不能写成ACM没有该类别。访问2026-11-16。
- **R09 / `binderGettingStarted`, `binderReproducibility`** — The Binder Team. [*Get started with Binder*](https://mybinder.readthedocs.io/en/latest/introduction.html)与[*Ensure reproducibility for your Binder repository*](https://mybinder.readthedocs.io/en/latest/tutorials/reproducibility.html)。浮动latest文档，站点题为Binder0.1b，绝对发布日期未标明。官方说明repository环境构建、分享交互环境及固定依赖；本票未启动Binder，未据环境可启动推导科学结论或长期保存保证。访问2026-11-16。

完整作者、规范级别、更多短摘、已读章节与未覆盖项见成果与复现来源账本。


### 4.2 科研 Agent 系统

- **A01 / `lu2024aiscientist`** — Chris Lu, Cong Lu, Robert Tjarko Lange, Jakob Foerster, Jeff Clune, David Ha. *The AI Scientist: Towards Fully Automated Open-Ended Scientific Discovery*. arXiv:2408.06292v3，2024-09-01；初稿 2024-08-12。[正文 §3–§4、§8](https://arxiv.org/html/2408.06292v3)，[版本/作者](https://arxiv.org/abs/2408.06292v3)，[DOI](https://doi.org/10.48550/arXiv.2408.06292)。短摘：“a simulated review process for evaluation”。能支持研究生成、实验与模拟评价的能力描述，不能把自动分数当真实录用或把作者局部成本当 AAP 收益。访问 2026-11-16。
- **A02 / `schmidgall2025agentlab`** — Samuel Schmidgall et al. *Agent Laboratory: Using LLM Agents as Research Assistants*. arXiv:2501.04227v2，2025-06-17；初稿 2025-01-08。[正文 §3.3.1、§5–§6](https://arxiv.org/html/2501.04227v2)，[版本及完整作者](https://arxiv.org/abs/2501.04227v2)，[DOI](https://doi.org/10.48550/arXiv.2501.04227)。短摘：“a checkpoint at the end of each subtask”。人可决定继续或重做，不能在比较表写“无人类控制”；其人类评价与生成输出的边界应随能力保留。访问 2026-11-16。
- **A03 / `gottweis2025coscientist`** — Juraj Gottweis et al. *Towards an AI co-scientist*. arXiv:2502.18864v1，2025-02-26。[正文 §3.4、§4–§5](https://arxiv.org/html/2502.18864v1)，[版本页](https://arxiv.org/abs/2502.18864v1)，[DOI](https://doi.org/10.48550/arXiv.2502.18864)。短摘：“Provide manual reviews of generated hypotheses”。科学家介入和特定湿实验有明确记载，不能全部归类为模拟；Elo 不是独立真值。版本页列有 2026-06-29 的 v2，本次 v2 HTML 返回 404，表中不声称描述最新实现。访问 2026-11-16。

### 4.3 通用协议

- **P01 / `mcp20251125`** — Model Context Protocol contributors. *Model Context Protocol Specification*, version 2025-11-25。[总规范](https://modelcontextprotocol.io/specification/2025-11-25)、[Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)、[Tasks](https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/tasks)。页面另行更新日期未标明；固定日期为规范版本。短摘：“User Consent and Control”；Tasks 为 “currently considered experimental”。已读条目支持结构化 I/O、用户控制和任务生命周期，不能概括为纯传输。规范也说明自身不能强制全部安全原则。应用可以增加学术 schema，但本文没有实现或测试 AAP–MCP 适配。访问 2026-11-16。
- **P02 / `a2a030`** — A2A Project. *Agent2Agent (A2A) Protocol Specification*, tag v0.3.0。[固定官方源码](https://raw.githubusercontent.com/a2aproject/A2A/v0.3.0/docs/specification.md)，[发布页](https://github.com/a2aproject/A2A/releases/tag/v0.3.0)，[发布元数据](https://api.github.com/repos/a2aproject/A2A/releases/tags/v0.3.0)的 `published_at` 为 2025-07-30T17:05:22Z。§2、§4.5–§4.6、§5、§9.4、§10.1 支持能力发现、任务输出、次级凭据、人工输入与互补 MCP 的描述。短摘：“Authorization logic is implementation-specific”。源码含文档模板和历史字段措辞；本底稿不据此给出代码字段指南。渲染站和类型文件访问超时，已读的是固定源码正文。访问 2026-11-16。

### 4.4 原则、贡献描述与 AAP 定位

- **F01 / `wilkinson2016fair`** — Mark D. Wilkinson et al. *The FAIR Guiding Principles for scientific data management and stewardship*. Scientific Data 3, 160018，2016-03-15。[出版方全文](https://www.nature.com/articles/sdata201618)，[DOI](https://doi.org/10.1038/sdata.2016.18)。短摘：“not, themselves, a standard or a specification”。FAIR 明确涵盖计算 Agent、机器可操作性、溯源、许可和访问约束；丰富公开元数据与受限资源可以并存。不能把机器可读学术或许可感知归为 AAP 首创。访问 2026-11-16。
- **F02 / `niso2022credit`** — NISO. *Contributor Role Taxonomy (CRediT)*。[官方资源页](https://credit.niso.org/)记载 2022 年成为 ANSI/NISO 标准、14 个贡献角色；资源页更新日未标明。短摘：“a structured way to describe how research is produced”。该页明确讨论 accountability 等用途，不能概括为“仅署名页排版”。贡献角色本身不等于具体声明的验证结论或报告公开许可。访问 2026-11-16。
- **L01（本地定位依据）** — [规范 v1.7 §4.1、§4.7、§5.3、§6.1、§6.8、§8.2](../../spec/AAP-Spec-v1.7.md)与[蓝图的主张状态及流程边界](../evidence/aap-paper-v7-blueprint.md#L115)。本票不重新认证旧实验或完整一致性；旧规范中的历史测试数/草案措辞如有冲突，交由 T03 审计，不能用规范存在来宣称整条新授权链已实现。

## 5. 可直接用于双语正文的保守段落

以下中英文描述同一组事实与边界；方括号为来源 ID，写作时可替换为对应引用键。背景段优先保留投稿数，删去口径复杂且论证非必需的录用率。

### 5.1 信息规模与研究动机

**中文**：若干人工智能会议的投稿规模表明，成果发现、信息筛选与验证需要面对不断扩大的处理量。ICLR 2026 程序主席报告收到 19,525 份有效且格式合规的投稿；CVPR 2026 官方公告报告收到 16,092 份投稿，称较 2025 年增长约 24% [B01, B03]。这些统计具有各自的会议范围和投稿定义，不能据此断言 AI 造成了增长或现有评审体系已经失效。本文将其作为研究交流基础设施的背景，提出由个人科研 Agent 协助发现成果、并在科研人员明确授权后执行有范围验证的系统路径；真实效率与质量收益仍待评估。

**English**: Submission volumes at selected AI conferences illustrate the increasing amount of material that discovery, filtering, and verification processes must handle. The ICLR 2026 program chairs reported 19,525 valid, format-compliant submissions, while the official CVPR 2026 announcement reported 16,092 submissions, describing an increase of approximately 24% over 2025 [B01, B03]. These figures have conference-specific scopes and submission definitions; they do not establish that AI caused the growth or that existing review systems have failed. We use them as background for investigating communication infrastructure in which personal research agents assist with discovery and perform scoped verification under researchers' explicit authorization. Effects on research efficiency and quality remain to be evaluated.

### 5.2 成果表示与复现

**中文**：结构化学术交流已有多层基础。FAIR 明确关注人和计算 Agent 对研究对象的发现、访问与复用；Crossref 的类型关系、nanopublications 的断言与双层溯源、ORKG 的问题—方法—结果贡献表示，则提供不同粒度的描述与比较 [F01, R01–R03]。RO-Crate 1.2 可描述资源及生成动作，Workflow Run RO-Crate 0.5 进一步记录运行、步骤与中间值，已核验的0.5以RO-Crate 1.1为基础 [R05–R06]。运行溯源为有范围的检查提供证据，但动作完成不等于声明正确；其再执行能力也受工作流语言和环境等条件限制。

**English**: Structured scholarly communication already has foundations at several levels. FAIR explicitly addresses discovery, access, and reuse by people and computational agents; Crossref's typed relations, nanopublications' assertions and two layers of provenance, and ORKG's problem–method–result contribution model provide descriptions and comparisons at different granularities [F01, R01–R03]. RO-Crate 1.2 can describe resources and creation actions, while Workflow Run RO-Crate 0.5 records runs, steps, and intermediate values; the examined 0.5 profiles are based on RO-Crate 1.1 [R05–R06]. Run provenance supplies evidence for scoped checks, but completion of an action does not establish a claim's correctness, and re-execution remains subject to conditions such as workflow language and environment.

**中文**：复现过程和证据结论也应分开。Code Ocean 的官方出版核验说明明确将机械可复现性与论文结果对应、同行评审区分 [R07]；经官方SIGIR采纳页核对的ACM v1.1定义，则区分Functional/Reusable工件质量与Results Reproduced/Replicated后续结果证据，不能把安装运行成功一概称为独立复现 [R08]。AAP 研究这些基础如何与作者声明、限定条件、受阻/矛盾等证据状态及人类决定衔接，不将已有平台或规范所未论述的细节推定为能力缺失。

**English**: Reproduction processes and evidential conclusions also need to be distinguished. Code Ocean's documentation separates mechanical reproducibility in its publication verification process from checking correspondence to an article's results or conducting peer review [R07]. The ACM v1.1 definitions, checked through SIGIR's official adoption policy, distinguish Functional/Reusable artifact quality from Results Reproduced/Replicated evidence from subsequent studies; successful installation and execution should not automatically be described as independent reproduction [R08]. AAP investigates how these foundations can connect to author-declared claims, stated conditions, evidence states such as blocked or contradictory outcomes, and human decisions, without interpreting details not discussed in these sources as missing capabilities.

### 5.3 科研 Agent 与通用协议

**中文**：The AI Scientist 展示了研究构想、代码、实验与论文生成的流程；Agent Laboratory 提供子任务后的人工检查点，AI co-scientist 允许科学家评议、细化目标并引导假设探索 [A01–A03]。MCP 已规定结构化工具结果并讨论用户同意，A2A 则支持独立 Agent 的能力发现、任务状态与输出交换 [P01–P02]。这些工作为科研自动化和协作提供了基础。AAP 的问题是如何在共同领域约定中连接作者负责的成果、声明范围内的检查、证据状态和验证/公开的不同决定；把这些约定映射到通用协议，以及跨实现是否保持一致含义，仍需实现和检验。

**English**: The AI Scientist demonstrates workflows for generating ideas, code, experiments, and papers; Agent Laboratory provides human checkpoints after subtasks, and AI co-scientist enables scientists to review hypotheses, refine goals, and direct exploration [A01–A03]. MCP specifies structured tool results and addresses user consent, while A2A supports capability discovery, task states, and output exchange among independent agents [P01–P02]. These efforts provide foundations for research automation and collaboration. AAP asks how a shared domain agreement can connect author-responsible artifacts, checks within the declared scope, evidence states, and separate decisions to verify and disclose. Mapping these agreements to general protocols and preserving their meaning across implementations still require implementation and evaluation.

## 6. 新稿应纠正的旧表述

这些是 T09/T10 的修改依据，不就地覆盖历史论文或旧规范。

| 旧式概括 | 来源支持的替换方向 |
|---|---|
| “nanopublication 是表示格式”，比较格中验证/信任全部为否 | 承认断言与溯源结构以及所引用扩展的具体范围；区分基本格式和应用实现，不把未核实项写成不支持 |
| “RO-Crate 仅打包 + 元数据” | 同时说明运行溯源和 Workflow Run profile；内容包装、运行完成与声明被验证分别处理 |
| “复现平台一键运行即验证论文结论” | 精确说明环境、代码与数据的重跑条件；平台自述的机械可复现边界不能抹去 |
| “人类出口/作者责任是 AAP 独有” | FAIR、CRediT、科研 Agent 系统及通用协议已经涉及相关问题；说明 AAP 在声明、授权和证据链上连接了哪些明确职责 |
| “MCP 是传输与工具层，可运行于任何通用协议之上” | MCP 也有结构化输出、人类控制及实验性任务；对 AAP 只写可探索的映射/适配，完成独立实现与互通测试后才报告互通 |
| “每个性能声明都必须有可执行复现契约” | 按 AAP 的作者投稿与外部证据语义区分；第三方外部证据信封与新系统作者原生发布不是同一路径 [L01] |

## 7. 未决项、访问限制与交接

| 未决项 | 已做核对与采用决定 | 后续需要什么 |
|---|---|---|
| ICLR 分项差 59 与录用率分母措辞 | 已读主席原文并保留冲突；不据未闭合分项推导互斥分布 | 若必须画完整评审分布，需另有官方澄清；本票不联系组织者 |
| CVPR 2025 录用计数差异及初始/有效口径 | 投稿规模可按官方新闻归因；录用率不进入推荐背景段 | 如需精细比较，必须同年同赛道同阶段统计；不能以第三方表自动替换 |
| 其他 2026 会议具体数字 | 官方未读到的数不进入确定性陈述；没有用搜索摘要补缺 | 成稿若增加某个会议，逐项补齐本表字段和官方正文证据 |
| AI co-scientist 后续版本 | 本次采用已读 v1；版本页存在 v2，但 v2 HTML 404；Google 博客超时 | 若对比最新系统，重读 v2 或正式发表稿，不能将 v1 结论默认为最新能力 |
| A2A 类型模板/规范网站访问 | 固定 v0.3.0 文档源码已读；渲染站、类型文件及 proto 直取超时 | 本票只做能力层比较；适配实现需检查真实类型及版本兼容，不能照抄历史字段 |
| 第三方系统完整权限和公开策略 | 仅在有正文支持时写正面功能，其他项标“未核实” | 如需“某平台不支持某流程”的结论，须扩大证据或完成实际评估 |
| AAP 领域映射、完整授权链与真实收益 | T02 只给事实与论证，不改变实现状态；完整 A8 未因来源底稿完成而通过 | T04–T08 实现场景；T09/T10 接入引用、成对正文与最终交付；真实收益另行研究 |

## 8. T02 验收追溯

| 票面要求 | 本底稿与证据落点 |
|---|---|
| 会议届次、赛道、初始/有效、录用、同比、发布日期与来源 | §2.1 按来源分项；未定义字段明确留空义，来源笔记保留更多查阅细节 |
| 冲突与缺失不猜测 | §2.2、§7；ICLR 非闭合分项、CVPR 计数差异与不可比定义均保留 |
| 统计只支持规模变化 | §1、§5.1；无 AI 因果、评审崩溃或必然采用判断 |
| 表示、封装、复现、科研 Agent、通用协议的一手证据 | §3–§4 及三份原始核对笔记；检索摘要不作采用依据 |
| 按成果粒度、契约、证据状态、人类控制和互通比较 | §3；每一组来源均限定范围，未核实不转成否定格 |
| 可用于中英文稿的结论与引用，未决项与访问日期 | §4 的引用键/元数据、§5 的对应段落、§7 的交接；只完成 A8 的来源切片 |

交付核验、适用测试和两轴评审另见 T02 验收记录。
