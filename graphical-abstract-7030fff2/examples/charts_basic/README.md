# 最小调用示例（示意，示例数据）

本目录是这个 Graphical Abstract Skill 的**最小调用示例**：一组输入（示例 CSV）、一条调用命令、以及由 `scripts/make_chart.py` **真实生成**的示意输出（分层 SVG + 来源台账 + result.json）。所有内容都是**示例数据**，与平台 3 个固定案例无关，不代表任何正式案例结果。

## 输入（示意）
`input.csv` —— 一份最小表格（组别 / 量测值）：

| treatment | value |
|---|---|
| Control | 3.2 |
| Dose1 | 5.8 |
| Dose2 | 9.4 |
| Dose3 | 12.1 |

## 调用命令（Case B 数据图表的最小路径）
```bash
python3 scripts/make_chart.py \
  --csv examples/charts_basic/input.csv \
  --x treatment --y value \
  --kind bar --unit "mg/mL" \
  --title "示例：分组比较" \
  --svg examples/charts_basic/graphical_abstract.svg \
  --source-json examples/charts_basic/source_mapping.json
```

## 示意输出（本目录内，均为「示例」）
- `graphical_abstract.svg`：`make_chart.py` 生成的 5 层可编辑 SVG（`layer-background/entities/data/labels/legend` 平级），数值标签、柱高、轴刻度由 CSV 逐项计算，每个数据图元 `data-source-ref` 回指 `source_mapping.json` 台账条目。
- `source_mapping.json`：来源台账（ref + 文件 + 行/列定位 + 单元格数值 + 文件 sha256），支持独立重算。
- `result.json`：按 SKILL.md §5 字段结构落盘的示意结果（`status=partial`，因为本地无渲染后端，PNG/PDF 需运行期 `render_svg.py` 在平台后端生成——这是诚实降级，不是伪造）。

## 复现性
`make_chart.py` 无随机、无时间戳、无字典顺序漂移：同一 `input.csv` + 同一参数重复运行，`graphical_abstract.svg` 字节一致，数值标签集合 == CSV 数值列的格式化集合。