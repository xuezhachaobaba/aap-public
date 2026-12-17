# T10 / IKVQX5 双语论文与复核包

任务：[整合实证并交付对齐的双语论文与复核包](https://gitee.com/rivercrab3/aap/issues/IKVQX5)；[父规格](https://gitee.com/rivercrab3/aap/issues/IKVQHN)。

已完成 T03/T08 实证整合、双语正文及数据图、全量回归、PDF 编译、关键页视觉复核和 A8 对齐。独立代码审查按 Standards／Spec 两轴另行记录于[审查报告](code-review.md)。

## 快照与证据

- 当前集成源码基线：`3afea73446498cb3e44be0312720f6b5cd9198f2`；规范 v1.7 工作草案、原型包 v0.7.0 保持。
- [源码适用性检查](source-validation.json)：T08 测试归档的 62 个文件指纹全部与当前实现相同。T08 记录中的 `db30665` 是提交前采集的 HEAD，新增文件由归档 SHA-256 清单界定；不能只用该 HEAD 代替完整源码快照。
- [T10 全量检查](checks.json)、标准输出（历史 `pytest.stdout.log`，未纳入 Git）、[JUnit](pytest.xml)：243 passed，1 条既有 Starlette/httpx 弃用警告，退出码 0。变更范围是归档数据图生成工具；受控业务源码与测试未改。
- [首次环境调用记录](first-attempt-checks.json)及输出（历史 `first-attempt-pytest.stdout.log`，未纳入 Git）：因未把已有虚拟环境的 `bin` 加入 PATH，作者契约中的 `python` 无法启动，产生 46 个失败；修正调用环境后全量通过，未修改被测实现或测试。
- 正式证据入口为[主张及验收索引](../../../paper/evidence/aap-paper-v7-evidence-index.md)、[T03 审计](../../../paper/evidence/aap-paper-v7-legacy-evidence-audit.md)、[T08 可读记录](../../../prototype/demos/controlled-study/controlled-study-v1.md)与相邻 JSON。

## 历史重现命令（原运行位置）

以下为当时从仓库根执行的命令记录，并非迁移后的直接执行指令；历史工具环境可能未入 Git，路径参见迁移索引（未包含于本快照）。

```bash
scratch/ikvqwi-workflow/.venv/bin/python prototype/scripts/gen_paper_figures.py --lang zh --output-dir paper/figs/v7
scratch/ikvqwi-workflow/.venv/bin/python prototype/scripts/gen_paper_figures.py --lang en --output-dir paper/figs/v7
python3 scratch/ikvqx5-final/run-checks.py
python3 scratch/ikvqx5-final/compile.py zh
python3 scratch/ikvqx5-final/compile.py en
python3 scratch/ikvqx5-final/validate-sources.py
PYTHONPATH="$PWD/scratch/ikvqwx-ikvqx2/paper/pythonlib" python3 scratch/ikvqx5-final/validate-pdfs.py
```

[编译脚本](compile.py)复用 T09 留存的 Tectonic 0.15.0、宏包缓存及字体，将新输出写到本目录的 `build-zh` 和 `build-en`，原 T09 构建记录保持。[PDF 检查脚本](validate-pdfs.py)检查新 PDF、最终 TeX 日志及标签页码，渲染关键页面；视觉检查后以 `--publish` 将新 PDF 复制到正式论文目录并再次核对指纹。[源文件核对](validate-sources.py)检查双语结构、引用、链接、主张、图表几何和历史文件完整性。

图表通过现有生成器新增的 `--output-dir` 保存到新版本子目录。时间图明确包含每个键的首位保持者，规模图以整次 L3 检查调用为计时单位；数据坐标不变，两种语言布局一致，规模图图例在轴下。历史图、旧论文、旧规范和正式 demos 不改。

## 尚存边界

作者、主人、身份、兴趣、授权及签认决定为脚本角色输入；合成样本上的冻结分类器确实进行逐样本 CPU 推理与指标计算。容量是自报情景，子进程加超时不是生产安全沙箱。真实用户收益、外部作者入网、跨平台互通、科学真实性、真实身份和抗合谋能力均未建立。阅读试点双满分且未测时延，摘要抽取的 0/10 不说明输入没有性能信息，旧唯一拒绝案例归因仍未独立复核，16/34 阈值差异以新增勘误解释。

线上 T03、T08、T09 在本次读取时仍为 open；本地已存在的交付及归档用于此次集成。此次只读取任务，未写评论、标签或关闭状态。

## 最终构建与视觉验收

| 语言 | 最终页数／字节 | SHA-256 |
|---|---|---|
| 中文 | 20 页／519756 字节 | `f9d05fd33a65aea99ab875d9dad9820e27572ecfc914fc411ade0defb23e5bc8` |
| 英文 | 22 页／155046 字节 | `dbb53b7ff007b4f6d5ddcf4f8e06268ff22f4cd9abac2939fd7226b30f62224c` |

两版编译命令均退出 0，源文件指纹与编译记录及正式 PDF 对应；见[中文命令](compile-zh.json)、[英文命令](compile-en.json)、[PDF 检查](pdf-validation.json)。正式副本已核对，不沿用 T09 PDF。最终日志未解析引用／交叉引用、overfull、Missing character 均为 0；PDF 无空白页或替代字符。

[源文件检查](source-consistency.json)确认十节、25 子节、50 标签、25 引用键、C1–C12 与链接集合成对一致；301 个受保护的旧论文、规范、源码、测试、正式 demos 和历史图文件未变。四份新图的双语几何相同，数据绘制坐标与历史归档图一致。

[结果表数值核对](numeric-parity.json)记录词法计数及人工解释；受控结果与主张表完全同值，离线表的差异只是中文重复的前 200 分母和英文拼写 ten，不是观测值差异。关键数值逐项回到证据索引。

[视觉检查](visual-review.json)记录首页／摘要、两语言交互图、信任边界、迁移图、受控表、C1–C12 长表、离线长表、规模／时间数据图、限制／结论及参考文献末页。已修正英文长提交号溢出，并阻止研究议程浮动表插入结论续段。规模图图例位于轴下，没有穿过曲线。

编译仍有局部 underfull；BibTeX 网页条目缺绝对年份、中文 Fandol 的 Script CJK 提示和 Tectonic 0.15.0 的 bbl 内部一致性／六轮停止提示保留于原始日志。这些提示未造成未解析引用、缺字或越界，不将编译成功写作全部 warning 为零。

本任务八项验收已按[最终证据索引](../../../paper/evidence/aap-paper-v7-evidence-index.md)核对：主张／A1–A8、历史勘误、真实与受控边界、双语数据／布局／快照、摘要结论效果范围、项目入口版本、成对 PDF 和最新适用测试归档均有去向。独立双轴审查和提交结果另见本目录审查报告。

## 独立审查与提交范围

[两轴审查](code-review.md)已完成：Standards 0 项发现，Spec 0 项发现。需求审查另行核验 T08 内嵌 1,100 个保留文件的大小及 SHA-256；规范审查独立再生成四份图并核对来源。补齐最终英文第 19 页截图后，其摘要与已提交素材一致。

原始编译输出：中文（历史 `compile-zh.stdout.log`，未纳入 Git）、英文（历史 `compile-en.stdout.log`，未纳入 Git）；最终 TeX 日志：中文（历史 `build-zh/aap-paper-v7.log`，未纳入 Git）、英文（历史 `build-en/aap-paper-v7-en.log`，未纳入 Git）。原始工具输出保留其换行和空白，不为满足补丁空白检查而改写；手写源文件单独通过差异空白检查。

任务交付在原先的 `main` 分支本地提交，不推送或修改任务跟踪器。仅包含 T10 文稿／PDF／图表／证据索引、项目当前入口、图形工具及本复核包；[原有改动保留核对](user-change-preservation.json)确认 Agent 指南的 23 行用户增补未被纳入提交，术语、领域文件和其他既有工作数据保持。
