#!/usr/bin/env python3
"""确定性 CSV → 分层图表 SVG 生成器（Graphical Abstract · Case B 数据图表）。

把真实表格数据（CSV）确定性映射为分层可编辑 SVG 柱状 / 折线 / 散点图：
- 数值标签、轴刻度、柱高、点坐标全部由源数值计算，可逐项回查 CSV 单元格；
- 同一输入重复运行产出**字节一致**的 SVG（无随机、无时间、无字典顺序漂移）；
- 输出 `layer-background / layer-entities(轴系) / layer-data(数据图元+数值标签) /
  layer-labels(标题/轴标签/条件/刻度) / layer-legend(系列图例)` 五层（平级，互不嵌套）；
- 每个数据图元带 `data-source-ref`，回指 `--source-json` 产出的来源台账条目
  （ref + 文件 + 行/列定位 + 单元格数值 + 文件 sha256）。

这是**事实工具**：它只做「源数据 → 图元」的确定性换算，不做科学判断。
读数据用标准库 `csv`，不依赖 pandas/matplotlib，缺第三方环境也能跑。

用法:
  python3 make_chart.py --csv data.csv --x treatment --y value \\
      [--series batch] [--kind bar|line|scatter] \\
      [--unit "mg/mL"] [--title "..."] [--subtitle "..."] \\
      [--width 1600 --height 900] [--svg out.svg] [--source-json mapping.json]

退出码: 0=成功；2=数据/参数问题（缺列、非数值、空数据）；1=用法错误。
"""
import argparse
import csv
import hashlib
import json
import math
import sys

# 色觉友好 + 灰度可辨（明度差）的固定调色板。
PALETTE = ["#4472c4", "#ed7d31", "#548235", "#c55a11", "#7030a0",
           "#2f528f", "#a9d18e", "#7f7f7f", "#b4c7e7", "#ffc000"]


def fmt_float(v):
    """确定性数值格式化：整数去 .0，浮点保留最多 6 位有效数字、去尾零。"""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, int):
        return str(v)
    return "%.6g" % float(v)


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        rows = list(csv.DictReader(f, dialect=dialect))
    if not rows:
        return rows, None
    return rows, [c.lstrip("\ufeff") for c in rows[0].keys()]


def to_float_or_none(s):
    try:
        return float(str(s).strip())
    except (ValueError, TypeError):
        return None


def pick_kind(rows, xcol, ycol, kind):
    if kind:
        return kind
    xs = [to_float_or_none(r.get(xcol)) for r in rows]
    if any(v is None for v in xs):
        return "bar"  # x 是类别名 → 柱状
    asc = all(xs[i] < xs[i + 1] for i in range(len(xs) - 1))
    if asc:
        return "line"
    return "scatter"


def build_source_mapping(path, rows, xcol, ycol, series_col):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    table_sha = h.hexdigest()
    mapping = [{"ref": "s0", "element": f"table:{path}", "source_file": path,
                "location": "whole file", "kind": "table", "sha256": table_sha}]
    ref = 1
    for i, r in enumerate(rows, start=2):  # 数据行从第 2 行起（第 1 行表头）
        yv = to_float_or_none(r.get(ycol))
        series = r.get(series_col) if series_col else None
        entry = {
            "ref": f"s{ref}",
            "element": f"value:{xcol}={r.get(xcol)}" + (f"|{series_col}={series}" if series else ""),
            "source_file": path,
            "location": f"row {i}, col {ycol}",
            "kind": "data",
            "value": yv,
            "label": fmt_float(yv),
            "sha256": table_sha,
        }
        if series:
            entry["series"] = series
        mapping.append(entry)
        ref += 1
    return mapping


def nice_ticks(lo, hi, n=5):
    """选 1/2/5×10^k 的整齐刻度。"""
    span = hi - lo if hi > lo else 1.0
    raw = span / max(1, n - 1)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1.0
    step = mag
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            step = m * mag
            break
    start = math.ceil(lo / step - 1e-9) * step
    ticks = []
    t = start
    while t <= hi + step * 1e-6:
        ticks.append(round(t, 12))
        t += step
    return ticks


def build_svg(kind, rows, xcol, ycol, series_col, unit, title, subtitle,
              width, height):
    W, H = width, height
    ml, mr, mt, mb = 90, 40, 120, 110
    px, py = ml, mt
    pw, ph = W - ml - mr, H - mt - mb

    xvals = [to_float_or_none(r.get(xcol)) for r in rows]
    yvals = [to_float_or_none(r.get(ycol)) for r in rows]

    series_vals = []
    for r in rows:
        s = r.get(series_col) if series_col else None
        if s not in series_vals:
            series_vals.append(s)

    def color_of(s):
        if s is None:
            return PALETTE[0]
        return PALETTE[series_vals.index(s) % len(PALETTE)]

    # 系列图例文字（无系列列时为空）
    legend_labels = series_vals if series_col else []

    out = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
               f'viewBox="0 0 {W} {H}" font-family="Arial, Helvetica, sans-serif">')
    out.append('  <!-- 由 make_chart.py 确定性生成；数值标签与轴刻度由源 CSV 计算。示例数据，非正式案例。 -->')

    # ---- layer-background ----
    out.append('  <g id="layer-background">')
    out.append(f'    <rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')
    out.append(f'    <rect x="{px}" y="{py}" width="{pw}" height="{ph}" '
               f'fill="#ffffff" stroke="#404040" stroke-width="1.5"/>')
    out.append('  </g>')

    # ---- layer-entities（轴系） ----
    ymin = min(0.0, min(yvals))
    ymax = max(yvals)
    yticks = nice_ticks(ymin, ymax)
    ymin_t, ymax_t = min(yticks), max(yticks)
    if ymax_t == ymin_t:
        ymax_t = ymin_t + 1.0
    ypos = lambda v: py + ph * (1.0 - (v - ymin_t) / (ymax_t - ymin_t))

    out.append('  <g id="layer-entities">')
    out.append(f'    <line x1="{px}" y1="{py}" x2="{px}" y2="{py + ph}" '
               f'stroke="#404040" stroke-width="1.5"/>')
    out.append(f'    <line x1="{px}" y1="{py + ph}" x2="{px + pw}" '
               f'y2="{py + ph}" stroke="#404040" stroke-width="1.5"/>')
    for t in yticks:
        yy = ypos(t)
        out.append(f'    <line x1="{px-6}" y1="{yy:.1f}" x2="{px}" y2="{yy:.1f}" '
                   f'stroke="#404040"/>')
        out.append(f'    <text x="{px-12}" y="{yy+5:.1f}" text-anchor="end" font-size="18" '
                   f'fill="#1a1a1a">{fmt_float(t)}</text>')
    out.append('  </g>')

    # ---- layer-data（数据图元 + 数值标签）+ x 刻度 ----
    xlabels = []  # (x_px, label)
    out.append('  <g id="layer-data">')
    if kind == "bar":
        n = len(rows)
        n_grp = max(1, len(series_vals))
        slot = pw / n
        bar_w = slot * 0.72 / n_grp
        y_base = ypos(max(0.0, ymin_t))
        for i, r in enumerate(rows):
            yv = yvals[i]
            s = r.get(series_col) if series_col else None
            gi = series_vals.index(s) if s in series_vals else 0
            c = color_of(s)
            x0 = px + i * slot + slot * 0.14 + gi * (slot * 0.72 / n_grp)
            y_top = ypos(yv)
            ry, rh = (y_top, y_base - y_top) if yv >= 0 else (y_base, y_top - y_base)
            out.append(f'    <g data-source-ref="s{i+1}">')
            out.append(f'      <rect x="{x0:.1f}" y="{ry:.1f}" width="{bar_w:.1f}" height="{rh:.1f}" '
                       f'fill="{c}" stroke="#2f2f2f" stroke-width="0.5"/>')
            out.append(f'      <text x="{x0 + bar_w/2:.1f}" y="{y_top - 8:.1f}" text-anchor="middle" '
                       f'font-size="20" fill="#1a1a1a">{fmt_float(yv)}</text>')
            xlabels.append((x0 + bar_w * n_grp / 2 + slot * 0.14, r.get(xcol)))
            out.append('    </g>')
    else:
        # line / scatter：x 数值 → 像素
        used_x = [v for v in xvals if v is not None]
        xmin, xmax = min(used_x), max(used_x)
        if xmax == xmin:
            xmax = xmin + 1
        xpos = lambda v: px + pw * (v - xmin) / (xmax - xmin)
        if kind == "line":
            groups = series_vals if series_col else [None]
            for s in groups:
                pts = sorted((xvals[i], yvals[i], i) for i in range(len(rows))
                             if (rows[i].get(series_col) == s) or (s is None and not series_col))
                if not pts:
                    continue
                c = color_of(s)
                poly = " ".join(f"{xpos(x):.1f},{ypos(y):.1f}" for x, y, _ in pts)
                out.append(f'    <polyline points="{poly}" fill="none" stroke="{c}" stroke-width="3"/>')
                for x, y, i in pts:
                    out.append(f'    <g data-source-ref="s{i+1}">')
                    out.append(f'      <circle cx="{xpos(x):.1f}" cy="{ypos(y):.1f}" r="5" fill="{c}"/>')
                    out.append(f'      <text x="{xpos(x):.1f}" y="{ypos(y)-10:.1f}" text-anchor="middle" '
                               f'font-size="18" fill="#1a1a1a">{fmt_float(y)}</text>')
                    out.append('    </g>')
        else:  # scatter
            for i, r in enumerate(rows):
                s = r.get(series_col) if series_col else None
                c = color_of(s)
                x, y = xvals[i], yvals[i]
                out.append(f'    <g data-source-ref="s{i+1}">')
                out.append(f'      <circle cx="{xpos(x):.1f}" cy="{ypos(y):.1f}" r="7" fill="{c}" '
                           f'stroke="#2f2f2f" stroke-width="0.5"/>')
                out.append(f'      <text x="{xpos(x):.1f}" y="{ypos(y)-12:.1f}" text-anchor="middle" '
                           f'font-size="18" fill="#1a1a1a">{fmt_float(y)}</text>')
                out.append('    </g>')
        xlabels = [(xpos(x), fmt_float(x)) for x in sorted(set(used_x))]
        if len(xlabels) > 12:
            step = (len(xlabels) - 1) // 11 + 1
            xlabels = xlabels[::step]
    out.append('  </g>')

    # ---- layer-labels ----
    out.append('  <g id="layer-labels">')
    if title:
        out.append(f'    <text x="{W/2:.1f}" y="52" text-anchor="middle" font-size="40" '
                   f'font-weight="bold" fill="#1a1a1a">{esc(title)}</text>')
    if subtitle:
        out.append(f'    <text x="{W/2:.1f}" y="84" text-anchor="middle" font-size="22" '
                   f'fill="#595959">{esc(subtitle)}</text>')
    for xx, lab in xlabels:
        out.append(f'    <text x="{xx:.1f}" y="{py + ph + 30:.1f}" text-anchor="middle" '
                   f'font-size="18" fill="#1a1a1a">{esc(lab)}</text>')
    out.append(f'    <text x="{px + pw/2:.1f}" y="{H-24}" text-anchor="middle" font-size="24" '
               f'fill="#1a1a1a">{esc(xcol)}</text>')
    ylabel = ycol + (f" ({unit})" if unit else "")
    out.append(f'    <text x="28" y="{py + ph/2:.1f}" text-anchor="middle" font-size="24" '
               f'fill="#1a1a1a" transform="rotate(-90 28 {py + ph/2:.1f})">{esc(ylabel)}</text>')
    out.append('  </g>')

    # ---- layer-legend ----
    out.append('  <g id="layer-legend">')
    if legend_labels:
        lx, ly = px + pw - 260, py + 12
        out.append(f'    <g transform="translate({lx:.1f},{ly:.1f})">')
        out.append(f'      <rect x="-8" y="-8" width="254" height="{12 + 30*len(legend_labels)}" '
                   f'fill="#f7f7f7" stroke="#bfbfbf"/>')
        for i, s in enumerate(legend_labels):
            yy = 10 + 30 * i
            out.append(f'      <rect x="0" y="{yy}" width="20" height="14" fill="{color_of(s)}"/>')
            out.append(f'      <text x="30" y="{yy+12}" font-size="18" fill="#1a1a1a">'
                       f'{esc(s if s is not None else "系列")}</text>')
        out.append('    </g>')
    out.append('  </g>')

    out.append('</svg>')
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--x", required=True)
    ap.add_argument("--y", required=True)
    ap.add_argument("--series", default=None)
    ap.add_argument("--kind", choices=["bar", "line", "scatter"], default=None)
    ap.add_argument("--unit", default=None)
    ap.add_argument("--title", default=None)
    ap.add_argument("--subtitle", default=None)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--svg", default="graphical_abstract.svg")
    ap.add_argument("--source-json", default=None)
    args = ap.parse_args()

    rows, cols = read_csv(args.csv)
    if not rows:
        print(f"CSV 空或不可读: {args.csv}", file=sys.stderr)
        sys.exit(2)
    if args.x not in cols:
        print(f"列 '{args.x}' 不存在，可用列: {cols}", file=sys.stderr)
        sys.exit(2)
    if args.y not in cols:
        print(f"列 '{args.y}' 不存在，可用列: {cols}", file=sys.stderr)
        sys.exit(2)
    if args.series and args.series not in cols:
        print(f"series 列 '{args.series}' 不存在，可用列: {cols}", file=sys.stderr)
        sys.exit(2)

    yvals = [to_float_or_none(r.get(args.y)) for r in rows]
    if any(v is None for v in yvals):
        bad = next(r.get(args.y) for r in rows if to_float_or_none(r.get(args.y)) is None)
        print(f"y 列 '{args.y}' 含非数值: {bad!r}（本工具只做数值编码，非数值请定性编码）",
              file=sys.stderr)
        sys.exit(2)

    kind = pick_kind(rows, args.x, args.y, args.kind)
    mapping = build_source_mapping(args.csv, rows, args.x, args.y, args.series)
    svg = build_svg(kind, rows, args.x, args.y, args.series, args.unit,
                    args.title, args.subtitle, args.width, args.height)

    with open(args.svg, "w", encoding="utf-8") as f:
        f.write(svg)
    if args.source_json:
        with open(args.source_json, "w", encoding="utf-8") as f:
            json.dump({"kind": kind, "unit": args.unit, "x": args.x, "y": args.y,
                       "series": args.series, "source_file": args.csv,
                       "source_mapping": mapping}, f, ensure_ascii=False, indent=2)

    print(f"kind={kind} points={len(rows)} svg={args.svg}")
    sys.exit(0)


if __name__ == "__main__":
    main()