# 变更记录（CHANGELOG）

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