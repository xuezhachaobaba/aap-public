# 冻结分类器：作者提供的合成计算材料（T05）

这组材料用于验证授权后的真实 CPU 推理与指标计算。作者提供输入、冻结系数、公式、命令、指标、容差和适用条件；程序逐样本运算，最后根据预测计算 accuracy。它不进行训练，不复现外部论文，也不证明科学真实性或泛化能力。姓名、确认和授权来自脚本模拟的人类角色输入。

## 精确材料与作者方案

- [classify.py](classify.py) 是作者入口：读取两个 JSON 文件，按冻结公式计算每个样本的 score、prediction、label 和 correct；逐行写 stdout，在工作目录生成完整预测文件 `predictions.json`，向 stderr 写任务说明，最后打印实际计算的指标 JSON。程序没有预设最终 accuracy。
- [weights.json](weights.json) 的完整参数如下；`training` 只是作者说明，不触发训练：

```json
{
  "weights": [2, -1],
  "bias": -0.5,
  "threshold": 0,
  "training": "none; author-frozen coefficients"
}
```

- [samples.json](samples.json) 明确设置 `synthetic: true`，benchmark 为 `synthetic-four`，完整四点数据如下。

| id | features | label | score = 2*x1 - x2 - 0.5 | prediction = int(score >= 0) | correct |
|---|---|---:|---:|---:|---|
| s1 | [1, 0] | 1 | 1.5 | 1 | true |
| s2 | [0, 1] | 0 | -1.5 | 0 | true |
| s3 | [1, 1] | 1 | 0.5 | 1 | true |
| s4 | [0, 0] | 1 | -0.5 | 0 | false |

因此作者基础声明为 `synthetic-four/accuracy = 3/4 = 0.75`。

- [samples-sensitive.json](samples-sensitive.json) 同样明确设置 `synthetic: true`，benchmark 为 `synthetic-four-sensitive`；前三点完全相同，第四点为 `{"id": "s4", "features": [1, 0], "label": 1}`。第四点 score 为 1.5、prediction 为 1，四点均正确，因此这个**单独作者发布的敏感性变体**声明 `synthetic-four-sensitive/accuracy = 4/4 = 1.0`。它不是消费侧擅改输入后对原成果作出的反证。

每个作者变体都将选定的样本作为 inline 资产物化为 `samples.json`；输入源文件名和原始字节仍在演示归档中保留。命令固定为：

```bash
python classify.py samples.json weights.json
```

作者明确声明环境为 **Python >=3.11、CPU、仅 Python 标准库**，并写入每个变体的指标 `environment`；无下载、外部服务或随机种子依赖。实际运行使用的解释器版本、平台和净化环境另在执行证据中记录。作者契约时限为 30 秒，容差为 `0.001`，比较公式为 `abs(actual-reported) / max(abs(reported), 1e-9)`。演示主人明确授权一次执行、2 秒墙钟上限，自报容量为 CPU RAM 0.25 GB、磁盘 0.05 GB。作者资源前置声明为 CPU RAM 0.01 GB、磁盘 0.001 GB。**这些 RAM/磁盘数值都是情景声明，既非实测峰值，也不代表系统强制限制了内存或磁盘。** 获准墙钟时限由运行器执行；轻量子进程不是生产级全资源隔离沙箱。

## 演示分支与预期

[演示脚本](../../scripts/run_verification_demo.py) 为每个分支提供明确的作者材料、发布确认、兴趣查询、关注动作和独立执行授权输入。它先在独立 `plan-preview/` 目录通过公开 `ExchangeWorkflow` 发布并展示完整计划，预览不执行任务；随后把完整 `ExchangeScenario` 保存为 JSON，每个实际分支启动相同 `python -m aap.cli exchange` 入口。

| 分支 | 作者条件与主人决定 | 实际执行 | 预期报告 |
|---|---|---|---|
| supported | 原始四点；声明 0.75；批准 | 逐样本 CPU 计算得到 0.75 | supported；保留 L4 人类出口 |
| supported-replay | 与基础分支相同，另一个全新工作区与独立单次授权 | 重新计算得到 0.75 | 同一 AID、指标与比较结果 |
| sensitive | 作者另发敏感性样本与独立 benchmark，声明 1.0；批准 | 逐样本计算得到 1.0 | supported；保留 L4 人类出口 |
| wrong-claim | **人为构造错误声明**：原始四点与公式，故意声明 1.0；批准 | 计算仍得到 0.75 | contradicted / reject；相对差 0.25 |
| missing-authorization | 原始作者材料；提出验证但未给执行授权 | 不启动复现 | not-executed / needs-human |
| refused-authorization | 原始作者材料；主人明确拒绝执行授权 | 不启动复现 | not-executed / needs-human |
| restricted-data | 作者单独声明 d1 为 restricted 的合成权限情景；批准执行仍不等于数据许可 | 前置受阻，不启动复现 | not-executed / needs-human |
| capacity-mismatch | 作者单独声明容量情景；主人自报 CPU RAM 0.005 GB，小于声明需求 0.01 GB | 前置受阻，不启动复现 | not-executed / needs-human |

restricted 分支虽随材料保留合成样本字节，访问声明仍是独立前置；不以本地拥有字节替代许可。capacity 分支没有实际制造或测量资源短缺，也没有把这个 CPU 任务包装成 GPU 计算。所有受阻情况都不被解释为成果被科学证伪。

## 重跑与完整私有证据

在 `prototype/` 已安装开发环境中运行，显式选择新空工作区和新的带版本输出；已有非空工作区或已有输出会被拒绝，脚本不重置用户 store：

```bash
python scripts/run_verification_demo.py \
  --workspace ../scratch/private-verification-run-01 \
  --output ../scratch/work-runs/experiments/private-verification-v2.json
```

可用 `--materials <目录>` 显式提供另一个作者材料根目录；该目录须包含上面四个同名文件，演示的手算预期保持不变。不同任务应另建有对应声明和独立预期的作者案例。

归档保留每个完整场景、预览契约、CLI 命令与主人视图、公开视图、实际状态、指标与比较、环境、git HEAD 和当前源码/规范 SHA-256；HEAD 之外的未提交改动通过源码摘要标明。所有工作区持久文件——包括完整字节 stdout/stderr、输入副本、资产、预测、私有报告、授权计划、CLI 原始输出与公开记录——逐个附相对路径、长度、base64 字节与 SHA-256。校验摘要后解码 `retained_files.files[path].bytes_base64` 到新的恢复根目录即可独立恢复；报告中的绝对路径描述原运行位置，不会自动重写。源工作区保留，临时文件也限定在该工作区的 `tmp/` 内。重复基础运行比较 AID、状态、路由、实际指标和 deltas，不要求随机报告 ID、时间戳或路径相同。

完整归档是**验证主人本地持有的私有材料**。把它写到本地演示输出目录不表示主人许可报告公开，也不表示报告已进入共享面。脚本检查另一主人读不到私有报告、共享 reviews 为空、私有报告在重开工作区后可读、无签认时成果信誉保持无签认状态。报告公开授权、人类签认和共享反馈由后续独立流程处理；不要把本文件或归档当成生产身份核验、生产权限系统或科学真实性判定证据。
