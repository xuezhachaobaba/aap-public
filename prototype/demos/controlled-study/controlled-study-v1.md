# 完整受控交流案例：重跑与证据索引

状态：已执行的受控研究案例；完整档案为主人本地证据，公开面只含单独获准的报告。

一次调用在独立工作区执行两轮相同作者输入、声明方案和资源决定。

| 分支 | 初始状态 | 启动 | 实际指标 | 签认结果 | 最终成果信誉 |
|---|---|---|---|---|---|
| unconfirmed | not-requested | False | {} | not-requested | None |
| declined | not-requested | False | {} | not-requested | 0.5 |
| followed | not-requested | False | {} | not-requested | 0.5 |
| supported | supported | True | {"synthetic-four/accuracy": 0.75} | recorded | 0.5556 |
| wrong-claim | contradicted | True | {"synthetic-four/accuracy": 0.75} | recorded | 0.4444 |
| sensitive | supported | True | {"synthetic-four-sensitive/accuracy": 1.0} | not-requested | 0.5 |
| missing-authorization | not-executed | False | {} | blocked | 0.5 |
| refused-authorization | not-executed | False | {} | blocked | 0.5 |
| restricted-data | not-executed | False | {} | blocked | 0.5 |
| application-data | not-executed | False | {} | blocked | 0.5 |
| capacity-mismatch | not-executed | False | {} | blocked | 0.5 |
| scope-mismatch | not-executed | False | {} | blocked | 0.5 |
| budget-mismatch | not-executed | False | {} | blocked | 0.5 |
| timeout | incomplete | True | {} | blocked | 0.5 |
| execution-error | execution-error | True | {} | blocked | 0.5 |

## A1–A7 证据

位置为相邻 JSON 归档内的 JSON Pointer。完整响应和运行字节也可由 retained_files 恢复。

- A1: 通过。作者缺口、补充、确认和正式发现。 证据：`/runs/run-01/branches/unconfirmed`; `/runs/run-01/branches/supported`
- A2: 通过。显式兴趣、拒绝/关注不执行。 证据：`/runs/run-01/branches/declined`; `/runs/run-01/branches/followed`
- A3: 通过。真实 CPU 计算、独立作者变体和数值矛盾。 证据：`/runs/run-01/branches/supported`; `/runs/run-01/branches/sensitive`; `/runs/run-01/branches/wrong-claim`
- A4: 通过。授权、访问、容量、范围和预算前置；明确再授权后按原方案恢复。 证据：`/runs/run-01/branches/missing-authorization`; `/runs/run-01/branches/restricted-data`; `/runs/run-01/branches/application-data`; `/runs/run-01/branches/capacity-mismatch`; `/runs/run-01/branches/scope-mismatch`; `/runs/run-01/branches/budget-mismatch`
- A5: 通过。先私有、具体报告另行许可，许可不扩展到新报告。 证据：`/runs/run-01/branches/supported`; `/runs/run-01/branches/sensitive`; `/runs/run-01/branches/application-data`; `/runs/run-01/branches/capacity-mismatch`; `/runs/run-01/branches/scope-mismatch`; `/runs/run-01/branches/budget-mismatch`
- A6: 通过。正负签认、真实受阻/未完成不得签认、成果信誉不进路由。 证据：`/runs/run-01/branches/supported`; `/runs/run-01/branches/wrong-claim`; `/runs/run-01/branches/application-data`; `/runs/run-01/branches/timeout`
- A7: 通过。同一作者输入、方案、授权资源和环境两轮语义一致。 证据：`/replay`; `/runs/run-01`; `/runs/run-02`

## 真实与受控边界

- 作者转换、确认、关注、授权、公开和签认: 显式脚本角色输入；非真实用户或自主网络 Agent。
- 注册、发现、计划、检查、公开门槛及账本: 实际调用既有公开业务接口，严格类型化输入；不建立替代验证器。
- 冻结分类器: 普通 CPU 逐样本真实推理与指标计算；合成数据、冻结权重，无训练或外部论文复现。
- 受限数据与容量: 作者明确声明的情景化权限和自报 RAM/disk，不是实测缺内存或 GPU 任务。
- 运行异常: 明确人为超时/非零退出脚本；已启动与未执行分开。
- 未实现: 生产身份/权限、安全沙箱、跨平台适配、开放网络自主角色及真实用户收益。

## 重跑和版本

实际调用（argv）：

```json
["/mnt/hdd/students/xzz/aap/scratch/ikvqwi-workflow/.venv/bin/python", "scripts/run_controlled_study.py", "--workspace", "../scratch/ikvqwx-ikvqx2/t08/case-run-01", "--output", "demos/controlled-study-v1.json"]
```

源码和规范字节在 retained_files 的 source-snapshot/ 下；Python/依赖、系统和 CPU 记录在 environment；准确摘要在 snapshot。
两轮语义摘要逐分支相等。时间、耗时、随机报告/许可 ID 和本地路径另列于 replay.nonsemantic_observations，完整原值未删除。
规范 v1.7、原型 v0.7.0 保持；仅新增研究案例驱动，无公共模型、AID 或路由语义变更。全量测试结果另见 controlled-study-validation-vN.json。
论文 v7 是 T09 审阅稿；本案例的摘要/实验定稿与旧证据合并由 T10 完成。

本案例不证明真实用户收益、生产安全沙箱、真实身份、开放网络自主 Agent、外部论文复现或科学真实性。
