# AAP 参考实现

规范：[v1.7 工作草案](../spec/AAP-Spec-v1.7.md)；原型标签 **v0.7.0**。当前论文为 **v7.2 中英双语工作稿**（[中文源](../paper/v7.2/aap-paper-v7.2.tex)、[英文源](../paper/v7.2/aap-paper-v7.2-en.tex)），另有独立 arXiv 英文候选稿，未投稿。以下为历史 **v7 中英双语 T10 整合版**，合并 T03 历史证据核对／勘误与 T08 完整受控案例。中文：正文 / PDF；英文：正文 / PDF。[证据索引](../paper/evidence/aap-paper-v7-evidence-index.md)给出 C1–C12、A1–A8、JSON Pointer、实现状态及证据边界；最终 PDF 中文 20 页、英文 22 页，编译与关键页视觉检查完成；指纹、检查和独立审查状态见交付记录。

| 规范／原型 | 论文及状态 | 适用测试与边界 |
|---|---|---|
| v1.6／v0.6.1 | v5 源，历史 | 146 项历史快照；人类试点真实数据待收集。 |
| v1.7 工作草案／v0.7.0 | v6 英文与中文镜像，历史 | 156 项历史实现快照；旧规范和旧论文保持原样，口径差异由[新增勘误](../paper/evidence/aap-paper-v7-legacy-evidence-audit.md)解释。 |
| v1.7 工作草案／v0.7.0 | v7 中英，历史 T10 整合 | [T08 验证](demos/controlled-study/controlled-study-validation-v1.json)为 243 项及十个入口局部类型检查；图形工具变化后 T10 全量回归实际仍为 243 项通过。真实用户收益、安全隔离和跨平台互通未验证。 |

最终代码基线 `3afea73446498cb3e44be0312720f6b5cd9198f2`；源码适用性记录按 T08 捕获 HEAD 及源码摘要逐项核对 62 个文件，均与基线匹配。公共源码与测试沿用 T08，T10 图形工具变更独立记在最终检查；测试和论文版本不自动升级协议语义。

```bash
uv venv .venv && source .venv/bin/activate
uv pip install -e . --group dev
python -m pytest                 # 全量回归；v0.7.0 的 156 项仍为历史快照
python scripts/export_schemas.py # 导出字段级 JSON Schema
python scripts/count_loc.py      # 重新生成论文实现表的行数
python scripts/bench_levels.py   # 写入 ../scratch/work-runs/experiments/timing-v3.json
```

## 模块地图

| 模块 | 责任与范围 |
|---|---|
| `aap/models/`, `aap/ids.py`, `aap/prompts.py` | 成果信封（证据来源、数据可得性、类型化指引 guide；v1.6 作者问责：principal/contribution 词汇/claims[].responsible、类型化环境 EnvironmentBlock 与 run-record 资产；v1.7 生成块 Actor.generation、阅读需求 guide.processing、版本链 supersedes、使用政策 usage_policy、复现资源 repro.resources）、AID/URN、查询和评审状态；协议侧 prompt 模板与不可信标记渲染 |
| `aap/registry.py`, `aap/search.py` | 幂等注册、资产存储/安全物化；字面比较查询与方向感知排序；v1.7 `superseded_aids()` 视图与检索 `exclude_superseded` opt-in 未取代视图 |
| `aap/verify/static_checks.py` | L1 指标、资产和引用的静态检查；外部证据缺契约记 warn 而非 fail；v1.6 `run-record-consistency`（warn 级，仅对声明者触发）；v1.7 `lineage-resolution`（dangling/mismatch 告警）与 `processing-requirements`（chars/4 一致性） |
| `aap/verify/repro.py`, `runner.py` | L2 数据前置条件检查、运行声明命令、按 `abs(got-reported)/max(abs(reported),1e-9)` 比较；数值矛盾才 reject，证据不可用/超时/前置条件不满足/资源容量不足（v1.7 `repro-resource-capacity`，仅在验证方自知容量时） → unsupported 升级人类；子进程不是生产安全沙箱 |
| `aap/verify/comparison.py` | L3 当前注册语料中的显式 SOTA、CI 和 reproduces 数值关系 |
| `aap/verify/index.py` | L3 (benchmark, metric) 倒排索引；与线性扫描逐键等价（测试钉死） |
| `aap/trust/` | L1–L3 自动路由、Beta(2,2) 信誉（对称更新）、资格/门槛仲裁及人类升级；`data_access.py` 为访问申请/授权账本；`llm_arbiter.py` 为 LLM 盲测线束与评分；`freshness.py` 为判决时效（stamp/TTL/stale）；`attestation.py` 为 v1.6 成果级信誉（ReproAttestation 主人签认、principal 去重、签认时加权、负事件对称、TTL 刷新、`mutual_attestation_clusters` 环形可见性查询——信誉分永不进入路由） |
| `aap/corpus/` | PwC 评测归档解析、忠实信封构造（数值原样、方向推断记录在案、不代声明 SOTA）与 SOTA 时间线重建（`temporal.py`：纪录更迭/统治期/截尾） |
| `aap/citation/`, `aap/collab/` | 引用图谱、覆盖矩阵和演示性任务编队 |
| `aap/workflow.py`, `aap/verification.py`, `aap/feedback.py`, `aap/exchange_actions.py` | T04 发布、发现与关注；T05 契约与资源绑定的单次授权、真实计算和持久私有报告；T06 访问/容量恢复与重新授权；T07 具体报告的发布许可、独立人类签认及公开账本，均通过同一受控入口 |
| `aap/server/`, `aap/cli.py`, `aap/demo/` | REST（11 端点）、CLI 与六篇合成成果端到端场景（路由标签 = verdict，L2 验证为后缀注记）；新增 `aap exchange` 薄驱动 |

R1–R8 与上述模块、测试及缺口的对应关系见规范 §8.3 和论文的需求—原型证据表。156 项测试是原 v0.7.0 历史快照，不是完整规范一致性认证。T04 新增 23 项公开流程行为测试，[其验证归档](demos/verification/exchange-workflow/exchange-workflow-validation-v1.json)为 179 项通过；T05 的[私有验证归档](demos/verification/private-verification/private-verification-validation-v1.json)实际为 213 项全量通过（新增 34 项），七个受影响入口的局部类型检查通过。T06/T07 的[验证归档](demos/verification/verification-controls/verification-controls-validation-v2.json)记录全量 **242 项通过**（新增 29 项行为测试）及九个入口的局部类型检查。T04/T05 数字仍分别描述其历史快照。

## 作者确认发布、发现与关注（已实现）

[详细说明与可调用入口](docs/exchange-workflow.md) · [显式角色输入](materials/exchange-scenario-v1.json) · [三分支执行归档](demos/verification/exchange-workflow/exchange-workflow-v1.json)。复用现有注册检索，新增流程记录，不改变成果字段、AID 或验证路由。材料为作者侧提供的合成示例；身份与人类动作由脚本输入模拟。规则匹配不称兴趣学习；拒绝或关注不执行复现、不改变成果信誉。验证授权与私有报告现由 T05 接入；受阻恢复与公开反馈由 T06/T07 继续接入。

## 授权计算与完整私有报告（已实现）

[接口、授权范围与限制](docs/private-verification.md) · [作者合成计算材料](materials/frozen-classifier-v1/README.md) · [真实执行归档](demos/verification/private-verification/private-verification-v1.json)。通过同一 `aap exchange` 入口执行逐样本冻结分类器推理及指标计算，展示支持、作者错误声明的数值矛盾、独立的作者输入变体以及缺授权/资源/数据许可分支。原始字节日志、输入副本、环境、命令、时长、实际指标与检查结果先留在主人私有侧；不写共享报告或签认账本。批准时限实际生效，声明容量只作前置比较。基础通过保留 L4；本地归档不表示报告已公开，也不证明训练效果、外部论文或科学真实性。

```bash
python scripts/run_verification_demo.py \
  --workspace ../scratch/verification-demo-run-02 \
  --output ../scratch/work-runs/experiments/private-verification-v2.json
```

## 受阻恢复、报告公开与签认（T06/T07，已实现）

[接口与限制](docs/verification-controls.md) · [实际控制场景](demos/verification/verification-controls/verification-controls-v2.json) · [全量验证记录](demos/verification/verification-controls/verification-controls-validation-v2.json)。缺数据访问或声明容量不足时不启动进程；恢复条件后需新计划明确授权，按相同成果和作者契约重新执行。数据 grant 与主人授权分开，scope 文本不代表单次消费；容量比较是模拟的自报条件，只有获准时限强制执行。

报告按具体 ID、成果及内容摘要另获许可后才形成公开快照，签认再由人类 principal 独立决定。公开检查与执行证据均获准且有数值结果，才可按既有正负事件及 principal 去重入账。关注、拒绝、无结果和明确的未完成样例不计入可靠性；成果信誉与评审者活动信誉分别显示，信誉变化不改变 L1–L3 路由。生产认证、密码学身份与抗合谋均未实现。

```bash
python scripts/run_verification_demo.py --with-controls \
  --workspace ../scratch/verification-controls-run-03 \
  --output ../scratch/work-runs/experiments/verification-controls-v3.json
# 后续动作仍调用同一入口，工作区保持不变：
aap exchange <action.json> --workspace <existing-workspace>
```

## 完整受控案例（T08，已实现）

[重跑入口与证据索引](docs/controlled-study.md)将作者确认到另行公开和签认串为一次调用，执行两轮、每轮 15 分支；真实 CPU 计算与受控角色输入分开标识，真实受阻/超时报告即使公开也不能成为支持/矛盾签认。两轮语义结果一致，原始时间和运行路径等差异保留。[正式归档](demos/controlled-study/controlled-study-v1.json)与[可读报告](demos/controlled-study/controlled-study-v1.md)保存运行、作者资产、源码/规范快照和许可链；[本次验证归档](demos/controlled-study/controlled-study-validation-v1.json)记录 **243 项全量通过**及十个入口的局部类型检查。规范 v1.7 / 原型 v0.7.0 保持，不更改公共成果语义。

```bash
python scripts/run_controlled_study.py \
  --workspace ../scratch/controlled-study-run-02 \
  --output ../scratch/work-runs/experiments/controlled-study-v2.json
```

该档案是主人本地证据，只有单独获准的报告进入受控公开面；不提供真实用户收益、生产认证或安全隔离证据。当前双语 v7 在 T10 整合该档案及 T03 勘误，见[证据索引](../paper/evidence/aap-paper-v7-evidence-index.md)。[同源可读报告](demos/controlled-study/controlled-study-v1.md)仍写“T09 审阅稿／T10 待整合”，表示其生成时点；历史归档不修改，最终编译和复核另见交付记录。

## CLI 速查

```bash
aap seed --store ./store
aap list --store ./store
aap search --store ./store --domain cv.classification \
  --metric imagenet-1k/top1_acc/gte/84
aap verify <aid> --level 2 --store ./store
aap ancestry <aid> --store ./store
aap gaps --domain cv.classification
aap collab --goal "..." --domain cv.classification
aap demo --store ../scratch/demo-store
aap exchange materials/exchange-scenario-v1.json --workspace ../scratch/exchange-cli-run-01
aap serve
```

## 研究脚本与数据产物

以下链接指向已归档的研究结果。基准和实验脚本本次生成的文件通常写入仓库根目录下的 `scratch/work-runs/experiments/`；阅读试点写入其中的 `agent-pilot/` 子目录。图表预览写入 `scratch/work-runs/figures/`。这些目录均由 Git 忽略。支持 `--out`、`--output` 或 `--output-dir` 的命令可显式另选路径。核验后，再按 [正式档案索引](demos/README.md) 的分类保存为新版本。

- [PwC 实验脚本](scripts/run_pwc_experiments.py) → [历史三臂归档](demos/corpus-studies/pwc-experiment-v1.json)：投稿语义门禁、外部证据注册与生成顺序前 200 份评审、300 键各两类构造 SOTA 变体及规模曲线。不是作者原始声明准确率或外部研究复现。数据为 PwC 评测归档（CC-BY-SA，下载见脚本头）。
- `scripts/run_adversarial_suite.py` → `demos/robustness/adversarial-v1.json`：四类攻击（沙箱嗅探/容差滥用/范围操纵/语料投毒）与四种防御对比。
- `scripts/run_verdict_ttl_study.py` → `demos/temporal-studies/verdict-ttl-v1.json`：判决 TTL 回放校准（时间 TTL vs 语料增长触发）。
- `scripts/gen_agent_pilot_tasks.py` → `demos/agent-pilot/`：头对头阅读与写信封成本两个试点（含我的盲答与评分）。
- [时间与覆盖脚本](scripts/run_pwc_studies.py) → [历史研究归档](demos/corpus-studies/pwc-studies-v1.json)：1,889 键的 8,071 个纪录保持事件（含首位；76.6% 已被替代，已替代子集中位保持期 7.0 个月）；CV 域 1,309 个带缺评估项的方法条目和一个三项评估提案，批准来自固定模拟策略，实际计算被延后。归档缺口不代表创新机会。
- [签认模拟脚本](scripts/run_attestation_simulation.py) → [历史签认归档](demos/attestation/attestation-sim-v1.json)：principal 去重、构造环可见性、follower 加权与负事件。原 finding 写 34 次，但 Beta(2,2) 单位正事件首次达到 0.9 为 16 次；按[新增勘误与公式](../paper/evidence/aap-paper-v7-legacy-evidence-audit.md#L144)解读，旧归档不改。模拟不核实真实身份或阻止合谋。
- `scripts/bench_scale.py` → `demos/performance/scale-benchmark-v1.json`：合成语料 1k–10k 线性扫描 vs 倒排索引。
- [仲裁案例脚本](scripts/gen_arbiter_cases.py) → [30 案例](demos/agent-pilot/arbiter/llm-arbiter-cases.jsonl)与[历史评分](demos/agent-pilot/arbiter/llm-arbiter-results-v1.json)：同一模型、同一批数值案例两轮各 30/30；十个 edge 是五个 L2 容差边界和五个 L3 含平局值案例。不是通用争端裁决或人类判断效果。
- `scripts/bench_levels.py` → `demos/performance/timing-v3.json`：当前实现的 L1/L2/L3 中位计时。

## 归档与已知差距

- 历史快照已归档：`archive/`（`store/`、`store-v2/`、`examples/`、早期 `analysis-output.*`）与 `demos/archive/`（`demo-report*.json`、`timing.json`、早期 `store-v2/`）；正式实验档案在 `demos/`，人类实验材料与假数据样本在 `materials/`。
- L2 仅用 subprocess + timeout + 净化环境，生产部署需要容器/虚拟机隔离、资源限制及默认断网；不能对不可信代码宣称已安全隔离。
- 仲裁者的合成场景仍由策略函数驱动；LLM 盲测为单模型、30 个纯数值案例（[v7 证据索引 C9](../paper/evidence/aap-paper-v7-evidence-index.md)的边界声明适用）；人类 L4 质量未测量。
- L3 索引支持增量 remove/sync（等价测试钉死）；并发写一致性与分布式注册表未实现（单写者声明见 registry.py）。
- `api`/`tee-enclave`/`he-pipeline` 执行场所与 manifest 签名验证仅为声明词汇（无实现）；prompt 模板仅两枚且未经多模型行为评估（防注入语义有回归测试）。
- 信封永不携带可执行自由 prompt；作者内容在渲染产物中恒处于不可信标记内（规范 §5.6）。`data.grant` 信誉语义为草案。
- 来源分层证伪与判决时效为草案语义（有对抗/回放证据，未真实部署验证）；Agent 试点为单模型且存在天花板效应。
- 形式模型中的冻结语料/信誉快照、跨会话预算与跨版本命名空间适配器尚未实现；条件性终止和保守扩展定理不能被解释为这些功能已上线。
- v1.6 成果级信誉的已知边界：签认无密码学签名与防重放（部署层职责，明文不做）；principal 环形合谋**防不住**（模拟实测 k=10 环均分 0.8071）但 `mutual_attestation_clusters` 在已归档的四个构造环和一个诚实星型对照中均给出预期簇数；该局部结果不代表对所有合谋零漏检／零误报，仍是可见而非阻止；信誉聚合带口径随行且测试钉死其永不进入 L1–L3 路由。
