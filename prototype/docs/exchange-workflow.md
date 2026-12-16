# 作者确认发布、发现与关注（T04）

状态：**已实现**。对应 [IKVQWI](https://gitee.com/rivercrab3/aap/issues/IKVQWI)，父规格 [IKVQHN](https://gitee.com/rivercrab3/aap/issues/IKVQHN) 的 C2/C3、A1/A2 切片。此流程层复用 v1.7 / v0.7.0 的成果模型、AID、注册和检索，不增加成果协议字段、不改变验证路由。论文 v6 与旧规范中的测试数仍描述各自历史快照。

## 重跑

在 `prototype/` 的已安装开发环境中执行：

```bash
# 显式选择新工作区；stdout 和工作区 record.json 都是结构化 JSON。
aap exchange materials/exchange-scenario-v1.json \
  --workspace ../scratch/exchange-cli-run-01

# 同一公开业务流程，分别运行未确认、确认后拒绝、确认后关注。
# 归档只新增；重跑时选择新的工作区和带版本的输出名。
python scripts/run_exchange_demo.py \
  --workspace ../scratch/exchange-demo-run-02 \
  --output ../scratch/work-runs/experiments/exchange-workflow-v2.json
```

`exchange` 必须显式传入 `--workspace`，不读取 `AAP_STORE`。新工作区必须为空；已拥有的流程工作区可再次打开，保留注册成果和步骤。传入已有用户 store 或其他非空目录时拒绝运行，不调用 `Registry.reset()`。工作区使用单写者文件存储，不支持并发进程写入。

公开的可调用入口在 [workflow.py](../src/aap/workflow.py)：

```python
from aap.workflow import ExchangeScenario, run_exchange

scenario = ExchangeScenario.model_validate_json(input_path.read_text(encoding="utf-8"))
record = run_exchange(workspace, scenario)
```

需要分步人类交互时，使用 `ExchangeWorkflow.prepare(material)`、`publish(draft_id, confirmed=..., by=...)`、`discover(owner, interest)`、`choose(owner, aid, decision=...)` 和 `record()`。正式成果可通过公开的 `workflow.registry.get(aid)` 读取；`record()` 同时给出注册成果、公开报告列表和关注记录。确认只绑定已保存的草稿快照，调用方之后修改输入或返回对象不会改写待确认内容。

## 材料与显式决定

[场景输入](../materials/exchange-scenario-v1.json) 全部为作者侧主动提供的合成材料。初稿故意缺少作者列表和指标值，并且没有复现契约；`provided_by` 仅记录材料提供者，不会被自动填成作者。作者在 `author_completion` 中明确补齐作者、声明和复现条件。转换只复制已有字段，不解析任意 PDF、不猜测作者、指标或条件。

- `material.fields` 使用现有 `Artifact` 字段词汇；模型校验错误作为 `gaps` 返回。作者发布仅接受 `submission` 来源，不能借 `external-evidence` 绕过复现契约要求。原有第三方证据入口保持原有语义。
- `material.inline_contents` 按已声明的 inline 资产 ID 提供文本；缺失、摘要不符或未声明内容都会列为阻塞缺口。摘要检查不执行材料中的代码。
- `author_completion` 只替换点名的顶层成果字段；数组或嵌套对象需由作者完整提供。`inline_completion` 补充对应资产文本。修订形成新的草稿记录。
- `confirmation` 缺省时不发布；`confirmed` 必须为 JSON 布尔值。只有 `true`、确认人与材料提供者的自声明关联一致、草稿通过模型及材料完整性检查时，才真实调用 `Registry.register()`。`false` 不发布，有缺口时返回 `blocked`。
- `owner` 与 `interest` 必须显式提供。兴趣是现有 `Query` 的领域、关键词、数值和其他结构化条件。推荐保留实际 Query、匹配指标和匹配说明，问题来自原成果字段，方法和作者报告效果附对应 URN。没有提供的方法或指标保留为空；作者报告值不称为验证结果。
- `decision` 缺省时不记录关注；`decline` 只记录拒绝动作，`follow` 才记录关注。同一主人对同一成果重复关注不会增加关注条数。选择关联到该主人实际看到的推荐步骤；拒绝推荐不会取消此前已有的关注。场景驱动只对本轮正式发布且被兴趣条件命中的成果应用决定。

身份关联由姓名或声明的 ORCID 锚定。提供者需自声明为成果的人类作者或 Agent 作者的 principal；确认动作和主人选择都来自场景 JSON / 调用参数。**这些均为受控模拟，不是真实身份、著作权或密码学认证。**

## 证据与验证

正式归档为 [三分支流程记录](../demos/verification/exchange-workflow/exchange-workflow-v1.json)；它保存输入、初稿与缺口、作者补充、确认、查询、推荐出处、选择、注册表和信誉观察，以及环境和源文件 SHA-256。该次执行得到：

| 分支 | 正式成果 | 关注记录 | 公开评审报告 |
|---|---:|---:|---:|
| 未确认，脚本虽请求关注 | 0 | 0 | 0 |
| 作者确认，主人拒绝 | 1 | 0 | 0 |
| 作者确认，主人关注 | 1 | 1 | 0 |

[行为测试](../tests/test_exchange_workflow.py) 在已确认的公开业务流程入口观察确认前后可发现性、材料缺口、原字段出处、拒绝与关注、跨实例恢复和已有用户 store 保护；在外部进程边界拦截 `Popen`，并比较已有非默认成果信誉及 Agent 信誉的前后状态。针对性运行实际通过 23 项测试。全量测试、类型检查的实际输出与源文件摘要见 [验证归档](../demos/verification/exchange-workflow/exchange-workflow-validation-v1.json)。

```bash
python -m pytest tests/test_exchange_workflow.py
python -m pytest
# 仓库原来没有静态类型检查配置；本票对受影响入口作局部检查。
python -m mypy --follow-imports=silent --ignore-missing-imports \
  src/aap/workflow.py src/aap/cli.py scripts/run_exchange_demo.py
```

mypy 为本次验证环境安装的工具，不增加原型的运行时依赖。局部类型检查不会被表述为整个既有代码库已通过静态类型检查。验证原始日志、JUnit 和 CLI 实跑输出保存在仓库的 `scratch/research-tasks/T04-exchange-workflow（ikvqwi-workflow）/`。

## 能力与限制

已实现的证据范围是受控发布与发现，不是完整个人科研 Agent 产品。推荐为显式规则筛选，不包含兴趣学习、自主持续检索或推送。作者代码在本切片中仅作为资产存储；拒绝、关注和发布不启动复现，不生成支持或矛盾验证结论，不创建签认，也不更新成果信誉。

默认流程使用空的场景信誉账本。可调用入口允许注入现有 `ArtifactReputationLedger`，仅通过其公开 `score()` 观察状态；记录注明账本来源。该账本仍遵循既有的内存生命周期，不在此票增加持久化。重开流程后需要调用方重新传入原账本，才能继续观察它；持久化的关注记录不会重放为签认或可靠性证据。

T04 本身不请求验证。[后续 T05 切片](private-verification.md) 已在同一流程中接入契约绑定的验证授权、真实计算与完整私有报告；报告公开授权与有结果的签认仍由后续切片实现，不以本地档案代表已公开报告。此流程不声称具备生产身份核验、权限体系、安全代码沙箱或科学真实性判定，也不改写历史实验与论文结果。
