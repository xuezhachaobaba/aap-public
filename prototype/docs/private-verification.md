# 授权后的真实计算与完整私有报告（T05）

状态：**已实现**。对应 [IKVQWK](https://gitee.com/rivercrab3/aap/issues/IKVQWK)，覆盖父规格 [IKVQHN](https://gitee.com/rivercrab3/aap/issues/IKVQHN) 的 C4/C5、A3/A4/A5/A7 中的执行与私有报告切片。沿用 [T04 发布、发现与关注流程](exchange-workflow.md)。本票没有增加成果协议字段，没有修改 AID 规则、旧规范、论文快照或既有共享评审入口；原型版本仍为 v0.7.0。

## 通过公开入口重跑

在 `prototype/` 激活已安装的开发环境，使声明命令中的 `python` 可用。所有过程数据位于仓库的 `scratch/`。输出和工作区必须是新路径，脚本不会清空已有 store 或覆盖历史归档。

```bash
python scripts/run_verification_demo.py \
  --workspace ../scratch/verification-demo-run-02 \
  --output ../scratch/work-runs/experiments/private-verification-v2.json
```

[场景驱动](../scripts/run_verification_demo.py) 为每个变体保存完整角色输入，再实际调用同一个薄 CLI：

```bash
# scenario.json 是场景驱动保存的角色输入；选择新的目标工作区。
python -m aap.cli exchange <scenario.json> \
  --workspace ../scratch/verification-cli-run-02
```

CLI 的标准输出是主人的流程视图，含其完整私有报告。目标工作区的 `record.json` 是共享视图；不会把验证授权、报告或其结果塞进公开步骤。发布与关注仍可独立运行，旧 T04 场景缺省不请求验证。

## 分步授权接口

[公开业务入口](../src/aap/workflow.py) 允许主人先审查计划，再明确批准：

```python
from aap.models import ReproResources
from aap.verification import ExecutionLimits, VerificationAuthorization

# workflow 已按 T04 完成作者确认发布、主人发现及 follow。
plan = workflow.verification_plan(owner, aid, limits=ExecutionLimits(
    timeout_s=2,
    capacity=ReproResources(cpu_ram_gb=0.25, disk_gb=0.05),
))
# 此时可审查 plan["author_contract"]、scope 和资源政策。
permission = VerificationAuthorization(
    **plan["scope"], plan_id=plan["plan_id"], by=owner, approved=True,
)
report = workflow.verify(owner, aid, authorization=permission)
report = workflow.private_report(owner, report["report_id"])
owner_view = workflow.record(owner)
shared_view = workflow.record()
```

授权类型定义于 [verification.py](../src/aap/verification.py)。作用域绑定成果 AID、全部受检声明 ID、作者完整信封的 SHA-256、一次请求的 ID、执行时限与声明容量，另记录批准人和严格布尔批准值。计划摘要包含范围与主人；计划持久保存，修改返回对象不会改写已审查计划。摘要用于内容比对，不是身份签名。

执行前重新校验当前信封与资产，避免信任可变对象的 AID 缓存。无授权、明确拒绝、主人不符、没有先关注、成果/声明/契约不符、修改已审查资源限制或已消费授权，均返回私有的未执行报告，不启动作者任务。每份计划只容许一次尝试；失败或前置条件不足也不会自动循环重试。再次审查计划会产生新的请求 ID，需要新的明确批准。场景 JSON 中的 `verification.authorization` 携带相同的完整授权；`verification: {"authorization": null}` 明确请求生成缺授权报告；缺省 `verification` 则保持 T04 行为。

当前成果只有一个整体复现命令，因此本切片只支持授权整个契约及其全部声明，不支持裁剪声明后静默运行更大范围的任务。授权不会改写作者命令、数据、容差或 `repro.timeout_s`，也不改写成果 AID。非 `local-sandbox` 场所会在私有执行前被标为 `unsupported`。

## 计算任务与结论范围

[作者材料](../materials/frozen-classifier-v1/README.md) 明确声明合成样本、冻结系数、公式、命令、适用条件和容差。[执行程序](../materials/frozen-classifier-v1/classify.py) 逐样本读取特征，计算 `score = 2*x1 - x2 - 0.5`，以 `score >= 0` 分类，再用实际正确数除以样本数得到准确率；不读取预设最终指标。

基础案例、作者提供的输入敏感性变体和人为构造的错误声明分别正式发布，各自授权、运行与比较。敏感性变体不是消费侧擅改原输入后对原声明的反证。受限数据分支是作者明确声明的合成许可情景；容量不匹配分支是自报条件的受控模拟，不把小型 CPU 任务描述成真实 GPU 工作负载。

这是真实 CPU 推理及指标计算，**不是训练、外部论文复现、泛化评估或科学真实性证明**。角色身份、兴趣和人类决定由脚本显式提供；不代表真实身份核验、兴趣学习或自主 Agent 网络。

## 私有报告与完整证据

报告在 `workspace/private/<owner-hash>/reports/`，计划和消费记录也在该私有树下。执行证据位于其中独立的 `runs/<report-id>/`：

- `inputs/`：运行前复制的作者资产；保留内容，即使作者程序修改自己的工作副本。
- `workdir/`：实际运行目录，包括逐样本预测输出；执行后保留。
- `stdout.bin` / `stderr.bin`：完整原始字节流，放在作者工作目录之外。报告内同时保存完整解码文本；非 UTF-8 字节以替代字符显示，原始字节仍可复核。
- 结构化报告：作者完整契约与声明、授权、资产声明和实际摘要、输入/输出文件摘要、实际环境与命令、起止时刻、退出状态、时长、生效时限、实际指标、相对差异与每项确定性检查。

[私有执行入口](../src/aap/trust/pipeline.py) 使用现有 L1–L3 检查及同一 L2 判定策略，不调用会写共享报告的 `review()` 或会自动记评审者事件的 `run_l2()`。它保留结构化证据，不依赖 `statement` 的 400 字符摘要、500 字符输出尾部或被删除的临时目录。

`record()`、共享 Registry 报告列表和 `verified_only` 发现不会读到未公开的私有报告，另一位主人通过受控读取入口也不能取得它。`record(owner)` 与 CLI 标准输出是主人的本地导出，**不表示已获得报告发布授权或已公开**。本票没有报告公开操作、公开反馈事件或签认；这些仍属于后续切片。不得把旧 REST 的共享验证接口当作此私有入口。

报告状态区分 `not-executed`、`supported`、`contradicted`、`execution-error` 与 `incomplete`。数值矛盾保留 `fail`，进程非零退出沿用既有失败路由；超时、缺失/不可用指标、权限或容量不足沿用 `unsupported` 升级人类。坏 JSON、NaN、Infinity 和布尔值不会成为数值支持证据。基础检查通过的总体判定仍为 `needs-human`，保留 L4。作者提示不改变确定性路由；关注、执行和未签认结果都不自动修改成果或 Agent 信誉。

## 执行限制

实际任务时限取作者时限与主人批准上限中的较小值。POSIX 下任务使用独立进程组；到期即终止该组并回收直接子进程，保留已产生的输出。主进程正常退出后也清理同组后代。本票没有内存、磁盘、网络、GPU 或货币成本的生产级隔离；能够脱离进程组的任意恶意代码仍需要部署层安全沙箱。

`capacity` 沿用 v1.7 的自报容量比较，只检查已声明且可比较的维度。示例 RAM/disk 是明确的情景声明，不是实测峰值或强制预算。私有目录限制本地文件访问，但姓名/ORCID 仍是模拟身份，同一 OS 账户可直接读取项目文件；不声称为旧 REST 服务补齐了生产认证或权限系统。工作区仍要求单写者。

## 验证与归档入口

[真实场景归档](../demos/verification/private-verification/private-verification-v1.json) 保存实际 CLI 记录、完整报告、来源摘要、环境与执行证据原始字节的 Base64 副本，支持脱离原工作区复核；它是主人本地证据归档。本次八个分支实际完成，基础独立重跑的 AID、指标及比较结果一致；归档包含 169 个持久文件。基础准确率为 0.75，作者输入变体为 1.0，人为错误声明的实际 0.75 与报告 1.0 产生相对差 0.25；八个分支的共享报告数均为 0。

[验证归档](../demos/verification/private-verification/private-verification-validation-v1.json) 保存本次 **213 项全量测试通过**（含新增 34 项公开流程行为测试）、七个受影响执行入口的局部类型检查及实际输出。T04 的 179 项和论文 v6 的 156 项仍描述各自历史快照。

[行为测试](../tests/test_private_verification_workflow.py) 从已确认的公开流程与 CLI 进入，执行真实进程、比较独立的手算期望值、检查超时后代的延迟副作用、重开工作区检查证据及私有性，并比较预置的非默认信誉。仅在验证“应当没有进程”的分支拦截系统进程入口，不模拟验证器结果。

```bash
python -m pytest tests/test_private_verification_workflow.py
python -m pytest
python -m mypy --follow-imports=silent --ignore-missing-imports \
  src/aap/workflow.py src/aap/verification.py src/aap/cli.py \
  src/aap/verify/runner.py src/aap/verify/repro.py \
  src/aap/trust/pipeline.py scripts/run_verification_demo.py
```

局部类型检查不代表整个历史代码库已通过静态类型检查。原始验证日志与 JUnit 位于仓库的 `scratch/research-tasks/T05-private-verification（ikvqwk-verification）/`；新增流程层模型不更改成果 schema，因此没有重导出历史成果 JSON Schema。
