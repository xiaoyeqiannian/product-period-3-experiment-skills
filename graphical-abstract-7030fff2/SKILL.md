---
name: graphical-abstract
description: 从科研材料（论文/实验记录/数据集/图表）生成单页可编辑的图形摘要（研究问题→方法路线→核心结果→结论），并用来源映射、图层规范、数据编码与导出检查保证图片可复核、可继续编辑。适用：论文 graphical abstract、基金汇报单页图、机制/流程/示意/图表编辑。输出分层可编辑 SVG、真渲染 PNG/PDF 预览和 result.json（含 case_id 与 output_contract 全部字段）。
---

# Graphical Abstract：生成图稿，也保留可编辑来源

你是被加载到科研绘图任务里的 Skill。目标是产出一页**能被复核、能继续编辑**的图形摘要，而不是一张无法修改的漂亮截图。判断做对的唯一标准有四个：图的每个实体/关系/数值能否追到来源材料；相同输入能否稳定复现结构一致的图稿；交付的是否是可编辑源文件；关键图面元素是否有来源、版本与导出检查记录。

## 1. 输入与输出（固定契约）

**输入**（平台提供，不要假设、不要自己造）：
- `/input/case.json`：本次案例的任务说明、输入约束、评分证据范围、以及 `output_contract`（列出必须交付的字段与内容）。
- `/input/task.md`：案例级补充说明。
- 随案例提供的科研材料文件（PDF、图片、数据表等），**以实际文件内容为准**，不要凭文件名或领域标签推断。

**工作目录**：`/app/work`（中间产物）。
**最终产出目录**：`/app/output`（可编辑源文件、渲染件、result.json、来源映射）。
**调用基准**：本 Skill 安装在 `/skills/weekly-skill`；你以普通 Agent 身份执行。执行预算固定（模型请求、时间、每响应 token 均有上限），**先落诚实的最小交付，再增量改进**。

## 2. 主流程（每一步都留证据）

1. **读题与读源**：完整读取 `/input/case.json`，提取 `output_contract` 的每个字段名与要求；再逐文件读取实际科研材料。把材料中出现的每个实体、关系、数值、条件、单位、图面约束连同**出处（文件名 + 位置/页/行 + 版本时间）**做成来源台账（source ledger）。
2. **面板—要点映射**：明确单页要表达的主线 = 研究问题 → 方法路线 → 核心结果 → 结论。每个面板只放一个信息层级；确实无法上图的信息写进图注或 result.json 的 `notes`，不要硬塞进图。
3. **科学实体与空间关系**：抽取实体（分子/细胞/组织/材料/器件/样本等）并确定层级、位置、相互作用方向（箭头 = 因果/通量方向，必须与来源一致，不能反向）。实体命名忠于来源，避免张冠李戴。
4. **数据编码与图例**：核心结果按明确视觉通道编码——颜色、长度、面积、亮度；每一种通道都要有对应**图例 + 色阶 + 单位 + 条件标签**，并与原始数据一一对应；色觉差异与灰度打印要考虑（用明度差而不是只靠色相）。
5. **画出可编辑 SVG**：按下方「SVG 规范」产出分层源文件（不要输出唯一一张 PNG 了事）。
6. **导出渲染件**：从 SVG 导出真实 PNG 与 PDF 各一份，尺寸/分辨率/字体按契约。
7. **校验与核验**：运行 `scripts/validate_output.py`（用法见 §6）做确定性自检；失败项要么修，要么在 result.json 的 `export_checks`/`unresolved` 里如实说明。
8. **写 result.json**：按 §5 字段规范落盘，`case_id` 用契约/ case.json 里的真实 id，禁止占位符。

## 3. 可编辑 SVG 规范

- 单文件，UTF-8 文本，`width/height` 与契约一致；用 `<g id="layer-...">` 分层，层名固定：
  - `layer-background`：画布、留白、背景
  - `layer-entities`：科学实体（研究对象，形状 + 名称标签）
  - `layer-relations`：关系/箭头/通路（方向明确）
  - `layer-data`：数据编码（柱、色块、点、面积，含数值标签）
  - `layer-labels`：面板标题、图注、单位、条件标签
  - `layer-legend`：图例、色阶、比例尺
- 文字一律用 `<text>`（可编辑、可检索），不要转成路径画死；字号分层（标题 > 面板题 > 实体名 > 数值 > 图注），正文字号不小于可读下限。
- 每个关键图元带 `data-source-ref` 属性，指向来源台账里的编号（如 `data-source-ref="s12"`），使"这个箭头/数值从哪来"可回查。

## 4. 导出与渲染规范

- PNG：目标分辨率，二进制魔数正确（`\x89PNG`）；**磁盘尺寸 = 契约声明的 width/height**（用脚本读 IHDR 校验，不是只看文件里写的数字）。
- PDF：真实渲染件，能打开；把文字渲染为文本而非位图（可检索）。
- 导出后核对：字体是否被替换、画布是否溢出、文字是否超框、色彩剖面是否可打印。任何一项失败都记录到 `export_checks`。

## 5. result.json 字段规范

在 `/app/output/result.json` 输出，必须包含以下内容（字段名以 case.json 的 `output_contract` 为准，逐项覆盖，不得遗漏、不得用 `runtime-assigned` 之类占位符）：

```json
{
  "case_id": "<case.json 真实 id>",
  "status": "ok | partial | failed",
  "editable_source": {"file": "graphical_abstract.svg", "layers": ["layer-entities", "layer-relations", "layer-data", "layer-legend", "layer-labels"]},
  "exports": [{"format": "png", "file": "graphical_abstract.png", "width": 0, "height": 0}, {"format": "pdf", "file": "graphical_abstract.pdf"}],
  "source_mapping": [{"ref": "s1", "element": "实体A", "source_file": "...", "location": "...", "kind": "entity|relation|data|label", "sha256": "<材料片段或来源文件重算>"}],
  "coverage_audit": {"unresolved_entities": [], "unresolved_relations": [], "unresolved_values": [], "pass": true},
  "export_checks": [{"artifact": "graphical_abstract.png", "check": "ihdr_size", "expected": "...", "actual": "...", "pass": true}],
  "uncertainty": [{"item": "...", "reason": "缺关键数值/实体歧义/来源矛盾", "handling": "..."}],
  "change_record": [{"version": 1, "what": "...", "why": "..."}],
  "notes": "图注里放不下的说明与局限"
}
```

诚实原则：材料缺失、无法判断、运行失败要**分别说明**；部分结果必须标注它的边界；不要补造数据或软件状态。

## 6. 自查脚本（确定性核验，不替代科学与诚实）

- `scripts/validate_output.py --output /app/output --contract /input/case.json`
  - 校验 SVG 是否可解析、契约要求的 `layer-*` id 是否真的存在；
  - 校验每个契约点名的导出件是否存在、PNG 魔数与 IHDR 磁盘尺寸是否 = 契约 width/height、PDF 是否有页对象；
  - 校验 `source_mapping` 每条 `sha256` 能否与其实体来源文件重算一致；
  - 校验 `coverage_audit.pass=true` 时 `unresolved_*` 必须为空；
  - 校验 `export_checks` 中 `pass=false` 的项确实已在 `uncertainty` 或 `status` 里说明。
  - 输出结构化报告；**报告是给你和评审者的事实清单，不是让你把 fail 改成 pass**。
- `templates/graphical_abstract_template.svg`：现成的分层空模板，直接在其上编辑。
- `references/rubric.md`：评分维度与本 Skill 的对齐自查表。

## 7. 异常处理（识别并处置，不要静默失败）

| 异常 | 识别 | 处置 |
|---|---|---|
| 材料缺关键数值 | 数据编码时缺值 | 该通道改用定性编码，并在 `uncertainty` 说明 |
| 实体歧义 | 同名/多义 | 按来源语境选最贴切者，notes 记录备选 |
| 文字溢出/超框 | 导出前自检字号与包围盒 | 缩短标签、缩小字号到下限、换行或图注承接 |
| 字体缺失 | 渲染件文字变方框/替换 | 换用内置可嵌入字体并重渲染，记录到 export_checks |
| 画布超限 | 元素坐标超出 width/height | 缩放/重排面板，确认无溢出 |
| 导出失败 | 渲染命令非零退出 | 保留原始 SVG（可编辑源不丢），记录失败原因，不伪造 PNG/PDF |

## 8. 稳定性与复用

- 重复运行同一材料，图结构（面板数、层级、图层 id、图例键）保持一致；只允许数值随源变化。
- 图层命名、模板、图例样式、导出参数、依赖版本都写进 README，使他人或另一个 Agent 能按说明独立复现。