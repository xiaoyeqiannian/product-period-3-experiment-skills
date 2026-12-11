# Graphical Abstract Skill —— 使用与方法说明

生成图稿，也保留可编辑来源：从科研材料产出单页可编辑的图形摘要（研究问题→方法→核心结果→结论），并把每个关键图元的来源、版本与导出检查写进可复核记录。

## 调用方式（平台固定）
平台把本 Skill 安装到 `/skills/weekly-skill`，由官方 DeepSeek Harness 在本题 3 个固定案例上运行：
- 输入：`/input/case.json`（含 `output_contract`）+ `/input/task.md` + 案例科研材料。
- 输出：`/app/output/` 下的 `graphical_abstract.svg`（可编辑源）、`graphical_abstract.png` / `graphical_abstract.pdf`（真渲染预览）、`result.json`（含 `case_id` 与全部 `output_contract` 字段）、脚本审计报告。

## 关键方法
1. **来源台账 → 图元溯源**：先建实体/关系/数值的出处台账，每个 SVG 图元用 `data-source-ref` 回指台账编号；`source_mapping` 里每条带来源文件 sha256，支持独立重算。
2. **分层可编辑 SVG**：`layer-background / layer-entities / layer-relations / layer-data / layer-labels / layer-legend` 六层，命名固定、文字用 `<text>`、字号分层、方向箭头忠于来源。
3. **数据编码 + 图例/单位/比例尺**：颜色/长度/面积/亮度各自配图例与单位，兼顾色觉差异与灰度打印。
4. **确定性审计**：`scripts/validate_output.py` 校验 SVG 图层、PNG 魔数与 IHDR 尺寸、PDF 页对象、source_mapping sha256、coverage_audit/export_checks 诚实性。

## 依赖与版本
- 校验脚本：Python 3 标准库（无第三方依赖）。渲染往返 SVG→PNG/PDF 依赖案例环境提供的 office-renderer / browser-automation / latex-compiler（见 `environment/resources.yaml`），失败会如实记录而非伪造。

## 限制与失败处理
- 缺关键数值→改用定性编码并在 `uncertainty` 说明；实体歧义→按来源语境取舍并记录备选；文字溢出/字体缺失/画布超限/导出失败→见 SKILL.md §7，保留可编辑源、记录失败原因，绝不伪造渲染件或科学数据。

## 示例
`templates/graphical_abstract_template.svg` 是分层空模板；`SKILL.md §5` 给出一份 result.json 结构示意（示意输出已标注为示例，不代表任何正式案例结果）。