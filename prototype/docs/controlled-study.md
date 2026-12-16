# 完整受控交流案例（T08）

状态：**已实现的研究案例入口**。任务：[IKVQWX](https://gitee.com/rivercrab3/aap/issues/IKVQWX)；父规格：[IKVQHN](https://gitee.com/rivercrab3/aap/issues/IKVQHN)。本案例整合已有 T04–T07 的公开业务流程，不改变成果协议字段、AID、L1–L3 判定路由或既有 REST 行为。规范仍为 v1.7，原型仍为 v0.7.0；论文 v7 属于新叙事的审阅稿，最终实验整合由 T10 处理。

## 一次调用重跑

从 `prototype/` 运行，先激活安装了本项目及 dev 依赖的 Python 环境，使作者命令里的 `python` 指向同一环境。每次选择新的工作区和版本号；入口不会删除 store 或覆盖旧归档。

```bash
python scripts/run_controlled_study.py \
  --workspace ../scratch/controlled-study-run-02 \
  --output ../scratch/work-runs/experiments/controlled-study-v2.json
```

[统一入口](../scripts/run_controlled_study.py)每次执行两轮，各使用独立工作区和相同的作者材料、兴趣条件及明确角色决定。入口调用 `aap.workflow.run_exchange` 与 `aap.exchange_actions.run_exchange_action`，即 `aap exchange` 的公开业务入口；注册、检索、检查、真实子进程和账本均实际运行。没有为研究案例建立另一套验证器，也不依赖私有方法。

每条分支保存初始化输入，后续动作以带 `action` 的 JSON 保存；可用原有 CLI 逐步复核：

```bash
# scenario.json 用新的工作区；后续 action 输入继续操作同一工作区。
aap exchange <scenario.json> --workspace <new-workspace>
aap exchange <action.input.json> --workspace <same-workspace>
```

后续验证授权绑定具体计划，报告发布授权绑定具体报告；初始化重跑产生新的报告 ID 后，必须重新审查公开内容并给出新的发布许可。原始后续动作适用于其原工作区，不能把旧许可复制到新报告上。统一入口负责按各轮的实际结果形成这些显式决定。

## 流程、分支与证据

作者主动提供[合成分类器材料](../materials/frozen-classifier-v1/README.md)，缺省草稿故意缺少复现契约。论文贯穿场景中的林对应归档的 `AUTHOR`（作者脚本角色），陈对应 `OWNER`（验证主人脚本角色），`OTHER` 是可见性观察角色；这些别名均不表示真实参与者或认证账号。公开流程产生缺口，作者显式补充后再决定是否确认；补充前或未确认的草稿不可被正式检索。确认发布后，按主人给定的规则发现成果，并显示问题、方法、作者报告值和来源。

15 个分支共享同一入口：未确认、拒绝、仅关注；正常声明、独立的作者输入敏感性变体、人为错误声明；缺授权、拒绝授权、受限数据、须申请数据、容量不足、范围不匹配、预算不匹配；人为超时和非零退出。须申请数据、容量、范围和预算分支还展示再次明确授权后，按同一作者契约恢复执行。

| 验收 | 可观察结果 | 定位方式 |
|---|---|---|
| A1 | 草稿缺口可见；未确认不可发现，确认后可发现 | 归档 `/runs/run-01/branches/unconfirmed` 与 `supported` 的 `initial` |
| A2 | 结构化兴趣提供推荐依据；拒绝/仅关注不执行、信誉不变 | `declined`、`followed` 的 `initial`、`summary` 和公开视图 |
| A3 | 逐样本真实计算；作者输入变体改变指标；错误声明产生矛盾 | `supported`、`sensitive`、`wrong-claim` 的验证步骤、实际运行报告及预测文件 |
| A4 | 缺授权、权限、容量及越范围/预算时不启动；新决定恢复原方案 | 相应分支 `summary`、`initial-verification`、`restored-execution` |
| A5 | 私有报告在主人以外不可读；仅对具体报告另获许可后公开 | `before-permission`、`other-owner-view`、`separate-publication-permission`；恢复产生的新报告继续私有 |
| A6 | 只有有结果且另经人类签认的正负证据入账；真实受阻和超时报告即使公开也不能签认 | `separate-human-attestation`；正负分支 `same-scheme-after-reputation` 的检查状态与路由 |
| A7 | 两轮相同作者输入、计划范围、指标、检查状态、可见性及信誉一致 | `/replay/compared`、`/replay/nonsemantic_observations` 与两轮原始记录 |

每条分支的 `steps` 记录公开调用、显式输入、返回结果和可见性/两类信誉观察；`response_file` 定位保留的完整返回值。`initial` 保留正式注册、发现、草稿与关注记录，`final_public` 保留共享面。`acceptance` 给出可机读验收结论和 JSON Pointer；相邻可读报告由同一归档生成。

## 正式归档与恢复

复跑的 JSON 和同源可读报告写入指定的工作目录文件；完整工作目录保留在 `scratch/`。JSON 的 `retained_files.files` 将原始输入、输出、报告、计划/使用记录、公开许可、签认账本、作者资产、逐样本预测以及源码/规范快照的字节按 Base64 保存，每项含字节数与 SHA-256。脱离原机器也能先核验，再恢复证据；摘要不等于身份或防篡改认证。

```python
import base64
import hashlib
import json
from pathlib import Path

archive = json.loads(Path("demos/controlled-study/controlled-study-v1.json").read_text())
# 使用新目录；不要覆盖旧数据。先核验路径、摘要和大小。
destination = Path("../scratch/controlled-study-restored-01").resolve()
destination.mkdir(exist_ok=False)
for name, entry in archive["retained_files"]["files"].items():
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("invalid archive path")
    content = base64.b64decode(entry["bytes_base64"], validate=True)
    assert len(content) == entry["size_bytes"]
    assert hashlib.sha256(content).hexdigest() == entry["sha256"]
    path = destination / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(content)
```

恢复是字节和审查材料恢复；报告中的绝对路径仍描述原运行环境。`source-snapshot/` 保存源码、测试和规范，`author-input/` 保存入口实际读取的四份作者材料。环境包含 Python、平台、CPU 信息和安装依赖的准确版本。仓库没有依赖锁文件；归档的安装版本用于重建环境参考，不承诺跨机器绝对时延或无条件二进制可复现。

语义比较不删除原值：时间戳、耗时、随机报告/许可标识、数据 grant 有效期及工作目录路径单列为非语义差异，完整值仍在原始记录内。稳定比较含作者输入摘要、完整计划范围和批准决定、准确 AID、实际指标及差异、每层 verdict 和每个 check 的状态、公开/私有观察、恢复与成果信誉。全量回归与局部类型检查属于独立验证归档，不能用历史测试数量代替本次实跑。

## 能力和结论范围

| 步骤 | 实现/输入性质 | 限制 |
|---|---|---|
| 草稿、注册、查询、前置、检查、公开门槛、账本 | 已实现，真实公开业务调用 | 单写者本地工作区；既有 REST 未增加生产访问控制 |
| 作者关联、兴趣、确认、关注、各项授权与签认 | 显式受控角色输入 | 不验证真实身份，不招募真实用户，不是开放网络自主 Agent |
| 冻结分类器 | 真实 CPU 推理和指标计算 | 合成四点数据、冻结公式；无训练、外部论文复现或泛化结论 |
| 访问 grant、受限数据、RAM/disk 容量 | 情景化权限与自报容量 | 本地有字节不表示有许可；未测峰值内存，不伪称需要 GPU |
| 超时/执行异常 | 作者显式提供的人为脚本，真实启动并停止/退出 | 不把运行异常当成未尝试或数值反证 |
| 完整产品、生产身份治理、安全沙箱、跨平台及真实收益 | 未实现或待验证 | 本研究案例不提供这些效果证据 |

验证结论只限作者声明的方案、输入与条件。基础通过仍保留 L4 人类出口；受阻不是通过或科学证伪。公开许可、执行许可、数据访问许可与人类签认各是不同决定。源码层没有公共语义改动，故不为叙事升级规范或原型，也不重导出未变动的成果 schema。
