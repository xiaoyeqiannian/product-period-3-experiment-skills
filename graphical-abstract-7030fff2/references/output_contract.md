# output_contract 字段约定（result.json 参考，非硬编码）

`output_contract` 由 `/input/case.json` 动态下发，字段名与要求以 case.json 为准。运行代理必须**逐项覆盖**，禁止 `runtime-assigned` 之类的占位符。下面是本 Skill 约定的结果结构（与 SKILL.md §5 一致）：

- `case_id`：case.json 真实 id（字符串）。
- `status`：`ok | partial | failed`，诚实反映完成度，材料缺失/运行失败要说明。
- `editable_source`：可编辑源文件（SVG）路径与图层清单；图层 id 必须真实出现在 SVG 里。
- `exports`：导出件清单，每个含 `format`/`file`；PNG 额外含契约 `width`/`height`（磁盘 IHDR 尺寸须等于它）。
- `source_mapping`：`{ref, element, source_file, location, kind, sha256}`，逐图元可溯源。
- `coverage_audit`：`{unresolved_entities, unresolved_relations, unresolved_values, pass}`；`pass=true` 时三个 unresolved 必须为空。
- `export_checks`：`{artifact, check, expected, actual, pass}`；失败项须在 `status`/`uncertainty` 里说明。
- `uncertainty`：`{item, reason, handling}`，缺值/歧义/矛盾分别说明。
- `change_record`：`{version, what, why}`，版本化变更。
- `notes`：图注放不下的说明与局限。

> 已知坑：把二进制 PDF/PNG 放进 Skill 包会被预检以 "unsupported Skill resource" 拒绝（不扣次数）。渲染件是运行期产物，落在 `/app/output`，不进 `/app/submission`。