#!/usr/bin/env python3
"""确定性 SVG → PNG/PDF 渲染器（Graphical Abstract 运行期脚本）。

把分层可编辑 SVG 渲染成真实 PNG（磁盘 IHDR 尺寸 = 目标尺寸）与真实 PDF
（含 /Type /Page 页对象），并在渲染后立即自检魔数/尺寸/页对象；任何后端失败
都会尝试下一个后端，全部失败则**如实退出非零**，绝不伪造 PNG/PDF。

这是**事实工具**：成功时你拿到真实渲染件 + 一份自检报告；失败时你拿到
清楚的失败原因（缺哪个工具/后端），把它写进 result.json 的
export_checks/uncertainty，而不是把 .txt 改名成 .png 糊弄评审。

后端优先级（任一成功即停）:
  1. cairosvg（Python 库，scientific-python 常带）
  2. rsvg-convert（librsvg）
  3. inkscape

用法:
  python3 render_svg.py --svg in.svg --png out.png --pdf out.pdf \
      --width 1600 --height 900 [--json]

退出码: 0=PNG 与 PDF 均真实生成且自检通过; 2=部分/全部失败; 1=用法错误。
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys


def render_cairosvg(svg, png, pdf, width, height):
    try:
        import cairosvg  # noqa: F401 (延迟导入，缺库时走下一后端)
    except Exception:
        return False, "cairosvg 不可用"
    try:
        if png:
            cairosvg.svg2png(url=svg, write_to=png,
                             output_width=width, output_height=height)
        if pdf:
            cairosvg.svg2pdf(url=svg, write_to=pdf)
        return True, "cairosvg"
    except Exception as e:  # noqa: BLE001 后端失败要能降级
        return False, f"cairosvg 失败: {e}"


def render_cli(svg, png, pdf, width, height, exe, args_fn):
    exe_path = shutil.which(exe)
    if not exe_path:
        return False, f"{exe} 不可用"
    try:
        for out, args in args_fn(exe_path, png, pdf, width, height):
            subprocess.run(args, check=True, timeout=180)
        return True, exe
    except Exception as e:  # noqa: BLE001
        return False, f"{exe} 失败: {e}"


def rsvg_args(exe, png, pdf, width, height):
    cmds = []
    if png:
        cmds.append((png, [exe, "-w", str(width), "-h", str(height),
                           "-f", "png", "-o", png, svg]))
    if pdf:
        cmds.append((pdf, [exe, "-f", "pdf", "-o", pdf, svg]))
    return cmds


def inkscape_args(exe, png, pdf, width, height):
    cmds = []
    if png:
        cmds.append((png, [exe, svg, "--export-type=png",
                           f"--export-width={width}", f"--export-height={height}",
                           f"--export-filename={png}"]))
    if pdf:
        cmds.append((pdf, [exe, svg, "--export-type=pdf",
                           f"--export-filename={pdf}"]))
    return cmds


def svg_viewbox_size(svg):
    """缺 --width/--height 时从 SVG viewBox 读取目标尺寸。"""
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(svg).getroot()
    except Exception:
        return None
    vb = root.get("viewBox")
    if vb:
        parts = vb.split()
        if len(parts) == 4:
            try:
                return int(float(parts[2])), int(float(parts[3]))
            except ValueError:
                pass
    try:
        return int(float(root.get("width"))), int(float(root.get("height")))
    except (TypeError, ValueError):
        return None


def png_dimensions(path):
    with open(path, "rb") as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            return None, "PNG 魔数错误"
        (length,) = struct.unpack(">I", f.read(4))
        if f.read(4) != b"IHDR":
            return None, "首块不是 IHDR"
        (width, height) = struct.unpack(">II", f.read(8))
        return (width, height), None


def pdf_has_page(path):
    data = open(path, "rb").read()
    if not data.startswith(b"%PDF-"):
        return False, "PDF 头缺失"
    return (b"/Type" in data and (b"/Page" in data or b"/Pages" in data)), None


def _check(png_path, pdf_path, width, height, report):
    ok = True
    if png_path and os.path.exists(png_path):
        dims, err = png_dimensions(png_path)
        if dims is None:
            ok = False
            report["png"] = {"file": png_path, "state": "FAIL", "detail": err}
        elif width and height and (dims[0] != width or dims[1] != height):
            ok = False
            report["png"] = {"file": png_path, "state": "FAIL",
                             "detail": f"IHDR {dims[0]}x{dims[1]} != 目标 {width}x{height}"}
        else:
            report["png"] = {"file": png_path, "state": "PASS",
                             "detail": f"IHDR {dims[0]}x{dims[1]} 且魔数正确"}
    else:
        report["png"] = {"file": png_path, "state": "MISS", "detail": "未生成"}
        ok = False
    if pdf_path and os.path.exists(pdf_path):
        has, err = pdf_has_page(pdf_path)
        if has:
            report["pdf"] = {"file": pdf_path, "state": "PASS", "detail": "%PDF 头 + /Page 对象"}
        else:
            report["pdf"] = {"file": pdf_path, "state": "FAIL", "detail": err}
            ok = False
    else:
        report["pdf"] = {"file": pdf_path, "state": "MISS", "detail": "未生成"}
        ok = False
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--svg", required=True)
    ap.add_argument("--png", default=None)
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--width", type=int, default=None)
    ap.add_argument("--height", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not args.png and not args.pdf:
        print("至少指定 --png 或 --pdf 之一", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(args.svg):
        print(f"SVG 不存在: {args.svg}", file=sys.stderr)
        sys.exit(1)
    if not (args.width and args.height):
        guess = svg_viewbox_size(args.svg)
        if guess:
            args.width, args.height = guess
        elif args.png:
            print("缺 --width/--height 且无法从 SVG 推断尺寸", file=sys.stderr)
            sys.exit(1)

    report = {"svg": args.svg, "target": [args.width, args.height],
              "attempts": [], "png": None, "pdf": None}

    backends = [
        lambda: render_cairosvg(args.svg, args.png, args.pdf, args.width, args.height),
        (lambda: render_cli(args.svg, args.png, args.pdf, args.width, args.height,
                            "rsvg-convert", rsvg_args)),
        (lambda: render_cli(args.svg, args.png, args.pdf, args.width, args.height,
                            "inkscape", inkscape_args)),
    ]
    chosen = None
    for backend in backends:
        ok, why = backend()
        report["attempts"].append(why)
        if ok:
            chosen = why
            break

    if chosen is None:
        report["result"] = "FAIL"
        report["reason"] = "；".join(report["attempts"])
        _emit(report, args.json)
        sys.exit(2)

    report["backend"] = chosen
    report["result"] = "PASS" if _check(args.png, args.pdf, args.width, args.height, report) else "FAIL"
    _emit(report, args.json)
    sys.exit(0 if report["result"] == "PASS" else 2)


def _emit(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    for attempt in report["attempts"]:
        print(f"[attempt] {attempt}")
    for key in ("png", "pdf"):
        if isinstance(report.get(key), dict):
            r = report[key]
            print(f"[{r['state']}] {key}: {r['detail']}")
    print(f"RESULT backend={report.get('backend')} result={report.get('result')} "
          f"reason={report.get('reason')}")


if __name__ == "__main__":
    main()