# v1 → v1-revision 更新说明

- 基线：`arxiv/v1/main.tex`（冻结稿，未改动）
- 修订稿：`arxiv/v1-revision/main.tex`
- 修订日期：2026-12-14 至 2026-12-15
- 状态：尚未发表，最终以 v1 名义发布

本轮只修改了 `main.tex`。参考文献（`.bib`）、全部图源（`figs/`）和 `docs/` 下的四份管理文档与 v1 逐字节一致，未改动。

## 一、修改内容

### 1. 摘要（提交前必须修改）

| 项目 | v1 | v1-revision |
|---|---|---|
| 纯文本字符数 | 约 2,290，超出 arXiv 上限 | **1,831**，低于 1,920 上限 |
| LaTeX 标记 | 含 `\textbf`、`\,` | 已全部去除，可直接粘贴进 arXiv 表单 |
| 开头 | 两句宏观背景 | 直接进入研究问题，保留「载体分散」的问题陈述 |
| 实验口径 | 混述 | 明确为：两轮各 15 个受控分支（脚本化角色决策）→ PwC 语料前 200 个信封 → 10,000 个合成信封上的 L3 延迟 |
| 结尾 | 「本工作确立了……」 | 改为受控条件声明，并明确真实研究者收益、跨平台互操作、生产级隔离三项待评估 |

### 2. 引言

- 「an inevitable direction」改为「a widely discussed direction」，去掉不可讨论的断言式措辞。

### 3. 相关工作

- §2 开头新增三句引导段，说明相关工作分三条线索，并对应 AAP 的三个组成部分。

### 4. 首页与元数据

- 日期行：`20 November 2026 v7.2 revision` → `14 December 2026 v7.2 arXiv`。
- PDF 内部标题（`pdftitle`）改为与首页打印标题逐字一致。

### 5. 长难句拆分（9 处）

以下各句只在分号或从句处断句，措辞与数字不变：

- 摘要第 2 句
- §3.1 角色模型（四个核心实体逐个成句）
- §3.3 条目一（变体与扩展评估）
- §4.3 层间推进规则
- §5.1 自动提取的风险
- §6.4 签认准入的三个条件
- §6.4 更严格的受控签认 profile
- §8.1 离线实验的三类评估功能
- §9.1 社区层面的长期追踪

### 6. 工件路径与复跑命令

- 正文引用和附录表格中的 13 处工件路径，从仓库整理前的旧位置改为整理后的新位置，涉及 `prototype/demos/` 下各主题子目录、`paper/evidence/` 和 `scratch/research-tasks/` 下的 T10 目录。
- 附录复跑命令的输出路径由 `demos/` 改为 `../scratch/work-runs/experiments/`，不再写入正式归档目录。
- 修改后，论文引用的 28 个路径全部能在当前仓库中找到。

### 7. 内部任务编号与分支标识

- 正文去掉仓库内部任务编号 T07、T08，改为描述性说法（§7.2 第二条观察、§7.3 表 C4 行）。Q01 的修正本身保留。
- §7.2 受控观察表的「作者输入变体」行，在分支标识 `sensitive` 后加括注说明。

### 8. 排版

- 收紧参考文献条目间距（`\bibsep`），消除新增引导段导致的参考文献孤页，全文仍为 34 页。

### 9. 作者、机构与通讯作者

- 作者由占位 `AAP Working Group` 改为 Chao Zhu、Lin Sun、Zengwei Zheng、Zhengzhe Xiang。
- 机构：School of Computer and Computing Science, Hangzhou City University, Hangzhou 310025, China。
- Zhengzhe Xiang 标为通讯作者（`xiangzz@hzcu.edu.cn`）。
- `pdftitle`/`pdfauthor` 同步更新。

### 10. 附录公开工件地址

- 将「public access location … remain to be confirmed」替换为公开工件仓库地址：`https://github.com/xuezhachaobaba/aap-public`。
- 公开仓库包含论文引用的 `scratch/research-tasks/T10-final-delivery（ikvqx5-final）/` 验收子集，以及正文附录表格中的 `spec/`、`prototype/`、`paper/evidence/` 等路径对应材料。

## 二、保留未改的内容

- PwC 唯一拒绝案例的归因，保持与 v7.2 母稿一致的表述。
- 全部实验数字、C1–C12 主张编号、章节顺序和交叉引用。
- 真实研究者收益尚未验证的边界表述。

## 三、待作者决定的事项

- arXiv 投稿表单：主分类、提交人（论文许可已定：arXiv Non-exclusive Distribution License）。

## 四、验证结果

- PDFLaTeX 三遍加 BibTeX 编译通过，34 页。
- 无未定义引用，无 Overfull。
- 摘要 1,831 字符，不含 LaTeX 标记。

## 五、本目录说明

- `main.tex`、`main.pdf`：修订稿源文件和编译成品。
- `docs/`：v1 建稿时的四份管理文档，内容未随本轮修订更新。
- `todo/`、`tmp/`：修订过程中的待办清单和改前改后对照稿，不参与论文编译。
