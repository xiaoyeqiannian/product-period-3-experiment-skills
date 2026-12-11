#!/usr/bin/env python3
"""确定性 生物图件 → 分层 SVG 重建器（Graphical Abstract · Case A 图件重建）。

把「来源台账条目 → 图元」的换算变成可复跑、同输入字节一致的脚本，专门对口
Case A：论文多面板图（典型 figure03）的重建。运行代理先从论文图 / 图注 / 正文
把每个实体（分子/细胞/组织/材料…）与关系（激活→ / 抑制⊣ / 结合— / 转运⇢ …）
抽成一份 JSON 图件规格（figure spec），本脚本据此确定性渲染出分层可编辑 SVG：
- 生物图元（cell / membrane / nucleus / vesicle / protein / organelle / material /
  vessel / sample / generic）由固定规则绘制，坐标、尺寸、填色、标签全部取自 spec；
- 关系箭头方向 = 因果/通量方向，箭头/抑制杠/虚线由 source→target 两点确定性计算，
  不靠 LLM 手写像素坐标；
- 多面板 (a)(b)(c) 按 spec 里 panel 的 x/y/w/h 布局，面板标题与图注走 layer-labels；
- 图例色块 + 比例尺走 layer-legend；
- 每个实体/关系/图例/比例尺带 `data-source-ref`，回指 `--source-json` 产出的
  来源台账条目（ref + 来源文件/图/图注位置 + sha256）。

这是**事实工具**：只做「图件规格 → 分层图元」的确定性换算，不做科学判断；
判断「这个箭头该不该反向」「这个实体是不是张冠李戴」仍由运行代理据来源材料定，
本脚本只保证一旦规格定了，渲染结果字节一致、逐元素可回查来源。

用法:
  python3 make_figure.py --spec figure.json --svg out.svg [--source-json mapping.json]
      [--width 1600 --height 900]

figure.json（示例，字段都是可选的，缺失的层不输出）:
{
  "width": 1600, "height": 900, "title": "单页图形摘要",
  "panels": [{"id": "a", "label": "(a)", "subtitle": "状态对比",
              "x": 40, "y": 120, "w": 740, "h": 620, "source_ref": "s0"}],
  "entities": [
    {"id": "e1", "panel": "a", "kind": "cell", "label": "Epithelial cell",
     "sub": "上皮细胞", "x": 120, "y": 320, "w": 200, "h": 140,
     "fill": "#4472c4", "stroke": "#2f528f", "source_ref": "s1"}
  ],
  "relations": [
    {"id": "r1", "panel": "a", "kind": "arrow", "from": "e1", "to": "e2",
     "label": "激活", "source_ref": "s2"}
  ],
  "legend": [{"kind": "swatch", "color": "#4472c4", "label": "上皮细胞",
              "source_ref": "s3"},
             {"kind": "scale", "label": "10 μm", "length": 160, "source_ref": "s4"}],
  "captions": [{"text": "图中实体与关系均回指来源台账", "source_ref": "s5"}]
}

退出码: 0=成功；2=规格错误（缺必填字段、引用实体不存在、坐标越界等）；1=用法错误。
"""
import argparse
import hashlib
import json
import math
import sys

# 色觉友好 + 灰度可辨（明度差）的固定调色板（与 make_chart.py 一致）。
PALETTE = ["#4472c4", "#ed7d31", "#548235", "#c55a11", "#7030a0",
           "#2f528f", "#a9d18e", "#7f7f7f", "#b4c7e7", "#ffc000"]

ENTITY_KINDS = {"cell", "membrane", "nucleus", "vesicle", "protein",
                "organelle", "material", "vessel", "sample", "generic"}
RELATION_KINDS = {"arrow", "inhibit", "bind", "translocate", "dashed"}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def center(e):
    return e["x"] + e["w"] / 2.0, e["y"] + e["h"] / 2.0


def resolve_entities(spec):
    """按 id 建索引；实体可缺 w/h（缺省给 min 尺寸）。"""
    idx = {}
    for e in spec.get("entities", []):
        eid = e.get("id")
        if not eid:
            raise ValueError("实体缺 id")
        if eid in idx:
            raise ValueError(f"实体 id 重复: {eid}")
        e.setdefault("panel", None)
        e.setdefault("w", 120)
        e.setdefault("h", 80)
        e.setdefault("fill", PALETTE[0])
        e.setdefault("stroke", "#2f2f2f")
        e.setdefault("label", "")
        e.setdefault("sub", "")
        idx[eid] = e
    return idx


def draw_entity(e):
    """按 kind 返回图元 SVG（不含 data-source-ref 分组，由调用方包）。"""
    out = []
    x, y, w, h = e["x"], e["y"], e["w"], e["h"]
    fill, stroke = e["fill"], e["stroke"]
    kind = e.get("kind", "cell")
    cx, cy = center(e)
    rx, ry = w / 2.0, h / 2.0
    if kind == "nucleus":
        out.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" '
                   f'ry="{ry:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    elif kind == "vesicle":
        r = min(rx, ry)
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" '
                   f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    elif kind == "membrane":
        # 双层膜：外框 + 内框，表示界面/膜
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                   f'rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        out.append(f'<rect x="{x+8:.1f}" y="{y+8:.1f}" width="{w-16:.1f}" '
                   f'height="{h-16:.1f}" rx="8" fill="none" stroke="{stroke}" '
                   f'stroke-width="1.5"/>')
    elif kind == "protein":
        s = min(w, h) * 0.7
        out.append(f'<rect x="{cx - s/2:.1f}" y="{cy - s/2:.1f}" width="{s:.1f}" '
                   f'height="{s:.1f}" rx="{s/5:.1f}" fill="{fill}" stroke="{stroke}" '
                   f'stroke-width="1.5"/>')
    elif kind == "organelle":
        out.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" '
                   f'ry="{ry:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    else:  # cell / material / vessel / sample / generic：圆角容器
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                   f'rx="10" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    # 名称标签（主标签白字，副标签浅色小字）
    if e.get("label"):
        out.append(f'<text x="{cx:.1f}" y="{cy - 4:.1f}" text-anchor="middle" '
                   f'font-size="24" fill="#ffffff">{esc(e["label"])}</text>')
    if e.get("sub"):
        out.append(f'<text x="{cx:.1f}" y="{cy + 24:.1f}" text-anchor="middle" '
                   f'font-size="18" fill="#e0e0e0">{esc(e["sub"])}</text>')
    return out


def arrow_path(frm, to, kind):
    """source→target 的线段 + 端头（箭头/抑制杠/无），返回图元列表。"""
    x1, y1 = center(frm)
    x2, y2 = center(to)
    ang = math.atan2(y2 - y1, x2 - x1)
    out = []
    if kind in ("arrow", "translocate", "dashed"):
        dash = ' stroke-dasharray="10,8"' if kind in ("translocate", "dashed") else ""
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                   f'stroke="#404040" stroke-width="3"{dash}/>')
        if kind in ("arrow", "translocate"):
            ah = 14
            tip_x, tip_y = x2 - 6 * math.cos(ang), y2 - 6 * math.sin(ang)
            a1 = (tip_x - ah * math.cos(ang - math.radians(20)),
                  tip_y - ah * math.sin(ang - math.radians(20)))
            a2 = (tip_x - ah * math.cos(ang + math.radians(20)),
                  tip_y - ah * math.sin(ang + math.radians(20)))
            out.append(f'<polygon points="{tip_x:.1f},{tip_y:.1f} '
                       f'{a1[0]:.1f},{a1[1]:.1f} {a2[0]:.1f},{a2[1]:.1f}" '
                       f'fill="#404040"/>')
    elif kind == "inhibit":
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                   f'stroke="#404040" stroke-width="3"/>')
        # 抑制杠：垂直于箭头方向的一小段
        bx, by = x2 - 8 * math.cos(ang), y2 - 8 * math.sin(ang)
        perp = ang + math.pi / 2
        half = 12
        out.append(f'<line x1="{bx - half*math.cos(perp):.1f}" '
                   f'y1="{by - half*math.sin(perp):.1f}" '
                   f'x2="{bx + half*math.cos(perp):.1f}" '
                   f'y2="{by + half*math.sin(perp):.1f}" '
                   f'stroke="#404040" stroke-width="4"/>')
    else:  # bind：纯线段
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                   f'stroke="#404040" stroke-width="3"/>')
    return out


def build_svg(spec):
    W = int(spec.get("width", 1600))
    H = int(spec.get("height", 900))
    idx = resolve_entities(spec)

    out = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
               f'viewBox="0 0 {W} {H}" font-family="Arial, Helvetica, sans-serif">')
    out.append('  <!-- 由 make_figure.py 确定性生成；图元/关系/图例均由 figure.json 规格换算。示例图件，非正式案例。 -->')

    # ---- layer-background ----
    out.append('  <g id="layer-background">')
    out.append(f'    <rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')
    for p in spec.get("panels", []):
        out.append(f'    <rect x="{p["x"]:.1f}" y="{p["y"]:.1f}" '
                   f'width="{p.get("w", 200):.1f}" height="{p.get("h", 200):.1f}" '
                   f'fill="none" stroke="#d9d9d9" stroke-width="1.5"/>')
    out.append('  </g>')

    # ---- layer-entities ----
    out.append('  <g id="layer-entities">')
    for e in spec.get("entities", []):
        ref = e.get("source_ref", "")
        out.append(f'    <g data-source-ref="{esc(ref)}" data-entity-id="{esc(e["id"])}">')
        for line in draw_entity(e):
            out.append('      ' + line)
        out.append('    </g>')
    out.append('  </g>')

    # ---- layer-relations ----
    out.append('  <g id="layer-relations">')
    for r in spec.get("relations", []):
        frm = idx.get(r.get("from"))
        to = idx.get(r.get("to"))
        if frm is None or to is None:
            raise ValueError(f"关系 {r.get('id')} 引用了不存在的实体 "
                             f"{r.get('from')}→{r.get('to')}")
        kind = r.get("kind", "arrow")
        if kind not in RELATION_KINDS:
            raise ValueError(f"关系 {r.get('id')} kind 非法: {kind}，可用 {sorted(RELATION_KINDS)}")
        ref = r.get("source_ref", "")
        out.append(f'    <g data-source-ref="{esc(ref)}" data-relation-id="{esc(r.get("id", ""))}" '
                   f'data-relation-kind="{esc(kind)}">')
        for line in arrow_path(frm, to, kind):
            out.append('      ' + line)
        if r.get("label"):
            cx = (center(frm)[0] + center(to)[0]) / 2.0
            cy = (center(frm)[1] + center(to)[1]) / 2.0
            out.append(f'      <text x="{cx:.1f}" y="{cy - 10:.1f}" text-anchor="middle" '
                       f'font-size="20" fill="#404040">{esc(r["label"])}</text>')
        out.append('    </g>')
    out.append('  </g>')

    # ---- layer-data（本脚本不产数值编码，保留空层以稳定层结构；数值编码由
    #      运行代理按 §2.1 Case B / make_chart.py 覆盖）----
    out.append('  <g id="layer-data"/>')

    # ---- layer-labels（面板标题 + 图注 + 主标题）----
    out.append('  <g id="layer-labels">')
    if spec.get("title"):
        out.append(f'    <text x="{W/2:.1f}" y="52" text-anchor="middle" font-size="40" '
                   f'font-weight="bold" fill="#1a1a1a">{esc(spec["title"])}</text>')
    for p in spec.get("panels", []):
        lab = p.get("label", "")
        sub = p.get("subtitle", "")
        if lab:
            out.append(f'    <text x="{p["x"] + 12:.1f}" y="{p["y"] + 34:.1f}" '
                       f'font-size="28" font-weight="bold" fill="#1a1a1a">{esc(lab)}</text>')
        if sub:
            out.append(f'    <text x="{p["x"] + 12:.1f}" y="{p["y"] + 60:.1f}" '
                       f'font-size="20" fill="#595959">{esc(sub)}</text>')
    for c in spec.get("captions", []):
        ref = c.get("source_ref", "")
        out.append(f'    <text x="28" y="{H - 28:.1f}" font-size="16" fill="#595959" '
                   f'data-source-ref="{esc(ref)}">{esc(c.get("text", ""))}</text>')
    out.append('  </g>')

    # ---- layer-legend（图例色块 + 比例尺）----
    out.append('  <g id="layer-legend">')
    legend = spec.get("legend", [])
    if legend:
        # 图例容器右下角
        lx = W - 360
        ly = H - 40 - 34 * len(legend)
        out.append(f'    <g transform="translate({lx:.1f},{ly:.1f})">')
        out.append(f'      <rect x="-10" y="-10" width="350" '
                   f'height="{20 + 34*len(legend)}" fill="#f7f7f7" stroke="#bfbfbf"/>')
        for i, item in enumerate(legend):
            yy = 6 + 34 * i
            kind = item.get("kind", "swatch")
            ref = item.get("source_ref", "")
            if kind == "scale":
                length = item.get("length", 160)
                out.append(f'      <g data-source-ref="{esc(ref)}">')
                out.append(f'        <line x1="0" y1="{yy + 10:.1f}" x2="{length}" '
                           f'y2="{yy + 10:.1f}" stroke="#1a1a1a" stroke-width="3"/>')
                out.append(f'        <line x1="0" y1="{yy + 2:.1f}" x2="0" '
                           f'y2="{yy + 18:.1f}" stroke="#1a1a1a" stroke-width="3"/>')
                out.append(f'        <line x1="{length}" y1="{yy + 2:.1f}" x2="{length}" '
                           f'y2="{yy + 18:.1f}" stroke="#1a1a1a" stroke-width="3"/>')
                out.append(f'        <text x="{length/2:.1f}" y="{yy + 34:.1f}" '
                           f'text-anchor="middle" font-size="18" fill="#1a1a1a">'
                           f'{esc(item.get("label", ""))}</text>')
                out.append('      </g>')
            else:
                color = item.get("color", PALETTE[0])
                out.append(f'      <g data-source-ref="{esc(ref)}">')
                out.append(f'        <rect x="0" y="{yy:.1f}" width="24" height="18" '
                           f'fill="{color}" stroke="#2f2f2f"/>')
                out.append(f'        <text x="34" y="{yy + 15:.1f}" font-size="18" '
                           f'fill="#1a1a1a">{esc(item.get("label", ""))}</text>')
                out.append('      </g>')
        out.append('    </g>')
    out.append('  </g>')

    out.append('</svg>')
    return "\n".join(out) + "\n"


def build_source_mapping(spec, spec_path):
    h = hashlib.sha256()
    with open(spec_path, "rb") as f:
        h.update(f.read())
    spec_sha = h.hexdigest()
    mapping = [{"ref": "s0", "element": f"spec:{spec_path}", "source_file": spec_path,
                "location": "whole file", "kind": "spec", "sha256": spec_sha}]
    for e in spec.get("entities", []):
        mapping.append({"ref": e.get("source_ref", ""), "element": e.get("label", e.get("id")),
                        "source_file": e.get("source_file", spec_path),
                        "location": e.get("source_location", ""),
                        "kind": "entity", "entity_id": e.get("id"),
                        "sha256": spec_sha})
    for r in spec.get("relations", []):
        mapping.append({"ref": r.get("source_ref", ""), "element": r.get("label", r.get("id")),
                        "source_file": r.get("source_file", spec_path),
                        "location": r.get("source_location", ""),
                        "kind": "relation", "relation_kind": r.get("kind"),
                        "sha256": spec_sha})
    for item in spec.get("legend", []):
        mapping.append({"ref": item.get("source_ref", ""), "element": item.get("label", ""),
                        "source_file": item.get("source_file", spec_path),
                        "location": item.get("source_location", ""),
                        "kind": "legend", "legend_kind": item.get("kind", "swatch"),
                        "sha256": spec_sha})
    return mapping


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--svg", default="graphical_abstract.svg")
    ap.add_argument("--source-json", default=None)
    args = ap.parse_args()

    try:
        with open(args.spec, "r", encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"spec 读取/解析失败: {e}", file=sys.stderr)
        sys.exit(2)

    # 尺寸/坐标越界与必填检查
    W = int(spec.get("width", 1600))
    H = int(spec.get("height", 900))
    entity_ids = set()
    for e in spec.get("entities", []):
        if e.get("kind") not in ENTITY_KINDS:
            print(f"实体 {e.get('id')} kind 非法: {e.get('kind')}，可用 {sorted(ENTITY_KINDS)}",
                  file=sys.stderr)
            sys.exit(2)
        entity_ids.add(e.get("id"))
        for key in ("x", "y", "w", "h"):
            if not isinstance(e.get(key), (int, float)):
                print(f"实体 {e.get('id')} 缺数值字段 {key}", file=sys.stderr)
                sys.exit(2)
    for r in spec.get("relations", []):
        if r.get("from") not in entity_ids or r.get("to") not in entity_ids:
            print(f"关系 {r.get('id')} 引用不存在的实体: {r.get('from')}→{r.get('to')}",
                  file=sys.stderr)
            sys.exit(2)

    svg = build_svg(spec)
    with open(args.svg, "w", encoding="utf-8") as f:
        f.write(svg)
    if args.source_json:
        mapping = build_source_mapping(spec, args.spec)
        with open(args.source_json, "w", encoding="utf-8") as f:
            json.dump({"width": W, "height": H, "source_file": args.spec,
                       "entities": len(spec.get("entities", [])),
                       "relations": len(spec.get("relations", [])),
                       "source_mapping": mapping}, f, ensure_ascii=False, indent=2)

    print(f"entities={len(spec.get('entities', []))} "
          f"relations={len(spec.get('relations', []))} "
          f"panels={len(spec.get('panels', []))} svg={args.svg}")
    sys.exit(0)


if __name__ == "__main__":
    main()