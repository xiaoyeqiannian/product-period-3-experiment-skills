# 最小调用示例（示意，示例图件）

本目录是这个 Graphical Abstract Skill 的 **Case A 图件重建**最小调用示例：一份示例图件规格（`figure.example.json`）、一条调用命令、以及由 `scripts/make_figure.py` **真实生成**的示意输出（分层 SVG + 来源台账）。所有内容都是**示例数据**，与平台 3 个固定案例无关，不代表任何正式案例结果；PNG/PDF 预览由 `render_svg.py` 在运行期（平台渲染后端）生成，示例目录只放纯文本件。

## 输入（示意）
`figure.example.json` —— 一份两面板信号通路图件规格：面板 (a) 配体→受体→入核、面板 (b) 抑制剂 ⊣ 激酶→下游靶标；每个实体/关系/图例/比例尺都带 `source_ref`（示例里为占位编号，真实运行须回指来源台账条目）。

摘要字段：
- `panels[]`：面板 `id/label/subtitle/x/y/w/h`；
- `entities[]`：图元 `id/panel/kind/label/sub/x/y/w/h/fill/stroke/source_ref`，`kind ∈ {cell, membrane, nucleus, vesicle, protein, organelle, material, vessel, sample, generic}`；
- `relations[]`：关系 `id/panel/kind/from/to/label/source_ref`，`kind ∈ {arrow, inhibit, bind, translocate, dashed}`（方向 = 因果/通量方向，来自来源材料，不手写坐标）；
- `legend[]`：`kind=swatch|scale` 图例色块 / 比例尺。

## 调用命令（Case A 图件重建的最小路径）
```bash
python3 scripts/make_figure.py \
  --spec examples/figure_basic/figure.example.json \
  --svg examples/figure_basic/graphical_abstract.svg \
  --source-json examples/figure_basic/source_mapping.json
```

## 示意输出（本目录内，均为「示例」）
- `graphical_abstract.svg`：`make_figure.py` 生成的 6 层可编辑 SVG（`layer-background/entities/relations/data/labels/legend` 平级）。细胞/膜/核/泡/蛋白/细胞器等图元、关系箭头与抑制杠全部由规格换算，每个图元/关系带 `data-source-ref`（`data-entity-id` / `data-relation-id` / `data-relation-kind`）。
- `source_mapping.json`：来源台账（ref + 文件 + 定位 + 种类 + sha256），支持独立重算。

## 复现性
`make_figure.py` 无随机、无时间戳、无字典顺序漂移：同一 `figure.example.json` 重复运行，`graphical_abstract.svg` 字节一致；规格缺必填字段、关系引用不存在的实体、`kind` 非法均以非零退出码 + 明确原因拒绝，不放行坏图件。