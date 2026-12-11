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
5. **案例分型**（SKILL.md §2.1）：A 图件重建 / B 数据图表 / C 机制流程示意，先判类型再选执行路径。
6. **数据图表确定性生成**（Case B）：`scripts/make_chart.py` 从真实 CSV 确定性生成分层图表 SVG——数值标签、轴刻度、图例与单位全部由源数值计算，每个数据图元 `data-source-ref` 回指单元格 + 文件 sha256；同输入字节一致，杜绝「图中数字与来源表对不上」。
7. **生物图件确定性重建**（Case A）：`scripts/make_figure.py` 从图件规格（`figure.json`：面板/实体/关系/图例/比例尺）确定性生成分层生物图稿 SVG——细胞/膜/核/泡/蛋白等图元与关系箭头/抑制杠方向由规格换算、不靠手写坐标，每个图元/关系 `data-source-ref` 回指台账条目；同输入字节一致，避免「实体张冠李戴 / 通路方向因果相反」。

## 依赖与版本
- 校验脚本 `validate_output.py`：Python 3 标准库（无第三方依赖）。
- 图表脚本 `make_chart.py`：Python 3 标准库（`csv`/`argparse`/`hashlib`/`json`/`math`/`xml`），无 pandas/matplotlib 依赖。
- 图件脚本 `make_figure.py`：Python 3 标准库（`argparse`/`hashlib`/`json`/`math`），无第三方依赖。
- 渲染脚本 `render_svg.py`：优先用 cairosvg，其次 `rsvg-convert`、`inkscape`；仅检出可用后端，均缺则非零退出并写明原因，不伪造渲染件。平台另提供 `office-renderer` / `browser-automation`（见 `environment/resources.yaml`）作为后备。
- 渲染往返 SVG→PNG/PDF 依赖案例环境的上述渲染后端，失败会如实记录到 result.json 的 export_checks/uncertainty 而非伪造。

## 限制与失败处理
- 缺关键数值→改用定性编码并在 `uncertainty` 说明；实体歧义→按来源语境取舍并记录备选；文字溢出/字体缺失/画布超限/导出失败→见 SKILL.md §7，保留可编辑源、记录失败原因，绝不伪造渲染件或科学数据。

## 示例
- `templates/graphical_abstract_template.svg` 是分层空模板；`SKILL.md §5` 给出一份 result.json 结构示意（示意输出已标注为示例，不代表任何正式案例结果）。
- `examples/charts_basic/` 是最小调用示例：一份示例 CSV + 调用命令 + 由 `make_chart.py` 真实生成的 `graphical_abstract.svg`、`source_mapping.json`、`result.json`（全部标注示例数据，不是任何正式案例结果）。PNG/PDF 预览由 `render_svg.py` 在运行期（平台渲染后端）生成，示例目录只放纯文本件。
- `examples/figure_basic/` 是 Case A 最小调用示例：一份示例图件规格 `figure.example.json` + 调用命令 + 由 `make_figure.py` 真实生成的分层 SVG 与 `source_mapping.json`（全部标注示例数据，不是任何正式案例结果）。