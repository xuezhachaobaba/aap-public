# 受阻恢复、报告公开与人类签认（T06 / T07）

状态：**已实现**。对应 [IKVQWN：T06](https://gitee.com/rivercrab3/aap/issues/IKVQWN) 与 [IKVQWV：T07](https://gitee.com/rivercrab3/aap/issues/IKVQWV)。沿用 [T05 的真实计算与私有报告](private-verification.md) 和父规格已确认的公开业务流程；不增加成果协议字段，不修改 AID 或 L1–L3 路由，规范 v1.7 / 原型 v0.7.0 与历史论文快照保持原版本。

## 同一入口重跑

激活已安装的开发环境，使作者命令中的 `python` 指向该环境。全部过程数据放在仓库内。脚本拒绝覆盖已有工作区或输出文件：

```bash
python scripts/run_verification_demo.py --with-controls \
  --workspace ../scratch/verification-controls-run-03 \
  --output ../scratch/work-runs/experiments/verification-controls-v3.json
```

[同一个场景驱动](../scripts/run_verification_demo.py) 先重跑 T05 的私有验证，再通过 `python -m aap.cli exchange <input.json> --workspace <same-workspace>` 输入后续决定。每次 CLI 调用的角色输入、完整输出及错误流都会保留。没有第二条验证流水线。

初始输入仍是 T04/T05 的 `ExchangeScenario`。后续输入增加 `action`，逐步恢复同一工作区：

| action | 必需输入 | 返回的本地结果 |
|---|---|---|
| `view` | 可选 `owner` | 共享视图；指定主人另附其私有报告 |
| `verification-plan` | `owner`、`artifact_aid`、`limits` | 完整作者契约、授权范围和当前前置缺口 |
| `verify` | `owner`、`artifact_aid`；可选 `authorization` | 私有报告；无许可也如实记录未执行 |
| `data-grant` | `owner`、`artifact_aid`、`dataset_id`、`by`、`approved` | 作者/数据管理者明确给出的访问许可 |
| `record-incomplete` | `owner`、`artifact_aid`、`note` | 明确标注的受控未完成样例，不声称执行 |
| `publication-plan` | `owner`、`report_id`；可选 `sections` | 待公开的精确内容及绑定摘要 |
| `publish-report` | `owner`、`report_id`；可选 `authorization` | 获单独许可后才形成公开报告快照 |
| `attest-report` | `owner`、`decision` | 获明确人类决定且证据符合要求才进入签认账本 |

后续动作的 CLI 输出为 `{"result": ..., "record": ...}`；它是调用者本地输出，不能整体当作已公开内容。无 `owner` 的 `view`、`workflow.public_reports()`、`workflow.feedback()` 与工作区的共享记录仅含获准公开的报告及签认。动作输入不会被直接追加到共享步骤中。错误类型或字符串化批准值在执行前被严格模型拒绝。

## 受阻与重新授权

执行前区分四种输入：作者声明的完整方法与资源、主人批准的执行范围与时限、验证方自报容量、针对具体成果/数据集/使用者的访问 grant。计划的 `preconditions` 显示 `data_access`、`author_resources`、`verifier_capacity`、`resource_shortfalls` 和实际将使用的 `effective_timeout_s`；运行时重新检查。

- 无访问许可、受限数据或作者声明资源超过自报容量时，作者进程不启动，保留 `ran=false`、具体缺口及 `unsupported → needs-human`。受阻既不是数值矛盾，也不是通过。
- 越出已审查的成果、声明、契约或预算会停止。已经由本主人批准并提交的计划在拒绝后也封存；修补原请求不能复活该计划。扩大范围或预算需重新审查计划并作出明确批准。
- 作者方案、输入、方法和容差保持原样。恢复数据访问，或给出足够容量后，新的有效执行授权才可让同一 AID、同一契约进入真实计算。仅有 grant 不等于主人同意执行。
- 当前整体复现契约不支持只批准一部分声明后运行全部任务；不静默裁剪或改写作者方案。
- 实际时限取作者时限与主人批准上限的较小值；已有进程组超时机制继续生效。超时记录 `ran=true`、`started=true`、`timed_out=true` 与部分输出；非零退出另为 `execution-error`，不伪装为从未尝试。完整输入、输出及日志延续 T05 的持久归档。

公开业务方法 `workflow.grant_data_access(owner, aid, dataset_id, by=author, approved=True, ...)` 复用现有 grant 账本，仅处理作者声明的 `application-required` 数据。`restricted` 不会因提供本地字节或 grant 而被绕过。演示中的作者/管理者是自报角色，不是身份认证；生产访问权管理仍未实现。

grant 的 `scope` 是描述文本，覆盖成果、数据集、使用者与过期时间，**没有实现单次消费计数**；单次尝试限制来自独立的主人执行计划。CPU RAM/disk 的比较是自报前置条件，演示明确标为情景模拟，不是实测内存不足、GPU 需求或生产级资源隔离。强制执行的资源限制仅为任务时限。

## 针对具体报告的公开许可

```python
from aap.feedback import ReportPublicationAuthorization

plan = workflow.report_publication_plan(owner, report_id, sections=["checks", "execution"])
# 人类可审查 plan["content"]，再给出针对这一快照的明确决定。
permission = ReportPublicationAuthorization(**plan["scope"], by=owner, approved=True)
published = workflow.publish_report(owner, report_id, authorization=permission)
```

许可绑定具体报告 ID、成果 AID、完整私有报告摘要、待公开内容摘要及选定部分。公开快照保留成果版本、作者契约、受检声明、结论和证据范围；`checks` 公开逐层检查及比对证据，`execution` 公开完整运行证据与资产摘要。检查项和运行证据中的日志、条件与本地路径会出现在待审查内容中，只有被明确批准的部分才公开。执行授权对象本身不随报告公开。

`sections=[]` 可仅公开报告摘要；缺省选定检查和执行证据。只批准 `checks` 不会自动公开 `execution`。改动报告、成果或选定内容后，原许可失配。每个获准内容快照以其内容摘要作为 `publication_id`，相同快照重复发布保持幂等；其他报告及后来产生的报告仍私有。

公开许可与签认互相独立。未公开的报告不能成为公开签认的证据；只有检查和执行证据都已获准公开的完整有结果报告才能进入本流程的签认入口。共享 Registry 的旧报告存储及旧 REST 入口没有获得本流程的生产权限保护，不应以它们代替本受控共享视图；`verified_only` 仍使用原 Registry 的评审口径。

## 人类签认与两种信誉

```python
from aap.feedback import HumanAttestationDecision

decision = HumanAttestationDecision(
    publication_id=published["publication"]["publication_id"],
    by=owner, approved=True, follower="aap-agent:controlled-follower#00000001",
    outcome="confirmed",  # 数值矛盾报告对应 contradicted
)
result = workflow.attest_report(owner, decision)
```

签认要求报告主人的明确人类 principal 决定，所选 outcome 必须与真实运行的数值结论一致。它是**受控声明，不是密码学身份认证**。`supported`/`contradicted` 且有实际数值、比较和成功结束的进程才具备入账条件；L2 仍有必需 `unsupported`/`skipped` 时，即使已观察到部分数值矛盾，也不能签认未完成的全部声明范围。缺授权、拒绝、无结果、执行异常、超时或未完成样例不具备入账条件。人工样例保留 `evidence_kind="controlled-unfinished-sample"`、原始 note 及 `ran=false`，公开后也不冒充真实受阻或计算结果。T07 的该样例独立于 T06 新增受阻分支；完整组合验收仍属 T08。

复用 v1.6 的 `ArtifactReputationLedger`：同一 principal 对同一 AID 只计最近一次签认，历史事件继续保留；正、负结果按现有 Beta 与签认前 follower 权重规则入账。相同报告快照重复提交决定不会重复增加活动事件。公开记录分别展示 `attention`、`public_verification`、`feedback`、`artifact_reputation` 与 `reviewer_reputation`。关注、仅执行、仅公开以及未完成都不会自动增加成果信誉。默认工作区通过已公开事件恢复账本，重开不会重复计分；调用者注入的既有内存账本仍由调用者管理。

签认和信誉没有进入确定性检查路径。对同一作者方案，在签认前后重新明确授权真实运行，L1–L3 检查状态、数值比较和路由保持一致；通过自动层仍保留 L4 人类出口。没有实现跨平台声誉、排行榜、抗合谋或真实身份治理。

## 证据与验证

实际执行及测试结果以新增的[场景归档](../demos/verification/verification-controls/verification-controls-v2.json)和[验证归档](../demos/verification/verification-controls/verification-controls-validation-v2.json)为准。前者保存完整 CLI 输入/输出、原始证据字节包、来源摘要及环境；属于主人本地归档，仅其中个别明确许可的报告快照进入受控公开面。

行为回归从[受阻恢复流程](../tests/test_blocked_verification_workflow.py)及[报告公开与签认流程](../tests/test_report_feedback_workflow.py)进入，复用现有真实超时、异常、防注入、数据访问和保守路由回归。无进程启动的分支在系统进程边界设置禁止启动断言；有执行的分支实际运行作者脚本，不模拟验证器返回。最终全量测试实际 **242 项通过**（T06/T07 新增 29 项公开行为测试），九个受影响入口的局部类型检查通过；原始日志及 JUnit 保存在仓库的 `scratch/research-tasks/T06-T07-verification-controls（ikvqwn-ikvqwv）/final-validation-02/`。历史 156、179 和 213 项分别保留其对应版本口径。场景实际完成 11 个初始分支及 51 次后续 CLI 动作，保留 491 个文件；访问/容量恢复均得到原契约的 `accuracy=0.75`。首次正、负签认的成果信誉分别为 `0.5556` / `0.4444`，未完成样例保持原分数，签认前后路由一致。
