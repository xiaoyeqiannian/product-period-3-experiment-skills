# 变更记录（CHANGELOG）

## v5 · 2026-12-11 · Case A 生物图件确定性重建（图元库 + 最小调用示例，本次候选，未提交）

在 v4（att-dd8ec31ef2，Case B 图表确定性生成）基础上做**单变量新增**（fork：att-b4d7e6c1d3 ← att-dd8ec31ef2）：
- SKILL.md §2.1 Case A 改为「逐面板抽实体/关系 → `figure.json` 图件规格 → `scripts/make_figure.py` 确定性生成分层 SVG → 再叠加面板/图注说明」；Case C 机制/流程示意复用同一 `make_figure.py`（arrow=激活、inhibit=抑制、bind=结合、translocate=转运、dashed=间接），使三类案例中 A+C 都走确定性图元路径；§6 自查脚本清单新增 `make_figure.py` 用法；
- 新增 `scripts/make_figure.py`：标准库 图件规格→分层生物图稿 SVG（图元 cell/membrane/nucleus/vesicle/protein/organelle/material/vessel/sample/generic，关系 arrow/inhibit/bind/translocate/dashed 箭头/抑制杠方向由 source→target 两点换算、不靠手写坐标），每个图元/关系 `data-source-ref` 回指台账条目，同输入字节一致；缺实体/非法 kind/关系引用不存在的实体非零退出；
- 新增 `examples/figure_basic/`：最小调用示例（示例 `figure.example.json` + 调用命令 + 真实生成 SVG/`source_mapping.json`，全部标注示例数据，非任何正式案例结果）；
- README 增补「生物图件确定性重建」方法与依赖说明。
- 目的：与 Case B `make_chart.py` 对称，补上 CyclePacket 记录的缺口「Case A figure03 生物图件重建仍无确定性图元库/重建模板」，对口 task.md 点名的「实体张冠李戴、通路方向与因果相反」高频失败；预期上探实际效果(结果正确性15+可核验性5)+可靠体验(运行稳定性4/异常处理3)。

## v4 · 2026-12-11 · 数据图表确定性生成 + 最小调用示例（本次候选，未提交）

在 v3（att-8b49ed91cf，案例分型+渲染管线）基础上做**单变量新增**（fork：att-dd8ec31ef2 ← att-8b49ed91cf）：
- SKILL.md §2.1 Case B 改为「数值列整理成 CSV → `scripts/make_chart.py` 确定性生成分层图表 SVG → 再叠加说明」；§6 自查脚本清单新增 `make_chart.py` 用法；
- 新增 `scripts/make_chart.py`：标准库 CSV→分层图表 SVG（bar/line/scatter 自动分型），数值标签/轴刻度/图例/单位由源数值计算，每点 `data-source-ref` 回指单元格行/列 + 文件 sha256，同输入字节一致，缺列/非数值非零退出；
- 新增 `examples/charts_basic/`：最小调用示例（示例 CSV + 调用命令 + 真实生成的 SVG/result.json/source_mapping.json，全部标注示例数据，非任何正式案例结果）；
- README 增补「数据图表确定性生成」方法与依赖说明。
- 目的：直接对口 task.md 点名的两类高频失败「图例颜色与数据编码不对应」「图中数字在来源材料里找不到对应记录」，并补齐交付要求里缺的「最小调用示例」；预期上探实际效果(结果正确性15+可核验性5)+可靠体验(运行稳定性4)+生态贡献(示例/分享4)。

## v3 · 2026-12-11 · 内核补强：确定性渲染管线 + 案例分型（本次候选，未提交）

在 v2（155221 冻结内容）基础上做**单变量内核补强**（fork：att-8b49ed91cf ← att-be5eb8b071）：
- SKILL.md §2.1 新增**案例分型**：A 图件重建（figure03 论文多面板图）/ B 数据图表（真实数据表）/ C 机制流程示意，给出各路径的具体工具与产出；
- SKILL.md §4 重写为**导出与渲染执行路径**：目标尺寸换算 → `render_svg.py` 确定性脚本（cairosvg→rsvg-convert→inkscape 后端降级 + IHDR/页对象自检）→ 平台工具后端（browser-automation/office-renderer）→ 渲染后核验 → 诚实失败降级（绝不伪造 PNG/PDF）；
- 新增 `scripts/render_svg.py`：纯 UTF-8 文本、无强制第三方依赖、失败非零退出。
- 目的：削弱「导出件缺失/伪造」与「案例类型选错」两类运行期失败，上探实际效果(40)+可靠体验(10)。

## v2 · 2026-12-11 · 原点重建纯文本 Skill（本次提交）

- 从 `task-source/`（challenge `graphical-abstract-7030fff2` 题面与评分维度）原点重建。
- 候选包为**纯 UTF-8 文本**（SKILL.md + 确定性校验脚本 + 分层可编辑 SVG 模板 + rubric + README）：
  修订 98957 教训——把二进制（PDF/PNG）放进 Skill 包会被预检以「unsupported Skill resource」拒绝。
  因此 PDF/PNG 仅为**运行期**产物，落在 `/app/output`，不进入 `/app/submission`。
- 校验脚本 `scripts/validate_output.py` 定位为**诚实事实清单**（把一致性事实摆在评审者面前），
  不充当本地刷分器（dir-1b2bb00c64 教训：本地契约审计高分与官方分不相关，官方分由 SKILL.md
  对运行 Agent 的实际引导质量决定）。
- 基线：official base = 74193（67.6667，scoreIsFinal）。本次提交目的：以可回退的独立 attempt
  实测「纯文本源绑定可编辑 Skill」在 3 个固定案例上的实际效果与使用增益。