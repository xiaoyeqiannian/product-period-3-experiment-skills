#!/usr/bin/env python3
"""确定性交付审计器（Graphical Abstract）。

只读校验 /app/output 与 /input/case.json 的一致性，产出结构化报告。
它把事实摆在面前，不替你通过或否决：任何检查项 FAIL 都应要么修复、要么在
result.json 的 uncertainty/export_checks/status 里如实说明。

用法:
  python3 validate_output.py --output /app/output --contract /input/case.json [--json]

退出码: 0=全部通过; 2=有失败项(MISS/FAIL); 1=用法错误。
"""
import argparse
import hashlib
import json
import os
import struct
import sys
import xml.etree.ElementTree as ET


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_svg_ids(path):
    """返回 SVG 内所有 <g>/<text>/<rect>/<path> 等元素的 id 集合。"""
    ids = set()
    try:
        tree = ET.parse(path)
    except ET.ParseError as e:
        return None, f"SVG 不可解析: {e}"
    for el in tree.iter():
        i = el.get("id")
        if i:
            ids.add(i)
    return ids, None


def png_dimensions(path):
    """读取 PNG IHDR 中的真实磁盘尺寸。"""
    with open(path, "rb") as f:
        sig = f.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            return None, "PNG 魔数错误"
        length_bytes = f.read(4)
        (length,) = struct.unpack(">I", length_bytes)
        chunk_type = f.read(4)
        if chunk_type != b"IHDR":
            return None, "首块不是 IHDR"
        (width, height) = struct.unpack(">II", f.read(8))
        return (width, height), None


def pdf_has_page(path):
    """PDF 头 + 至少一个 /Type /Page 对象。"""
    data = open(path, "rb").read()
    if not data.startswith(b"%PDF-"):
        return False, "PDF 头缺失"
    has_page = b"/Type" in data and (b"/Page" in data or b"/Pages" in data)
    return has_page, (None if has_page else "未发现 /Type /Page 对象")


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except Exception as e:
        return None, f"JSON 读取失败: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--contract", default="/input/case.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    report = {"checks": [], "summary": {"pass": 0, "fail": 0, "missing": 0}}

    def record(name, ok, detail):
        state = "PASS" if ok is True else ("MISS" if ok is None else "FAIL")
        if state == "PASS":
            report["summary"]["pass"] += 1
        elif state == "MISS":
            report["summary"]["missing"] += 1
        else:
            report["summary"]["fail"] += 1
        report["checks"].append({"check": name, "state": state, "detail": detail})
        return ok is True

    # 1. result.json
    result, err = load_json(os.path.join(args.output, "result.json"))
    record("result.json 存在且可解析", True if result is not None else None, err or "ok")
    if result is None:
        record("终止：无 result.json，其余项不可比较", None, None)
        _print_report(report, args.json)
        sys.exit(2)

    case_id = result.get("case_id")
    record("case_id 非空且非占位符",
           bool(case_id) and not str(case_id).startswith("runtime"),
           f"case_id={case_id!r}")

    # 2. 基线必需字段覆盖（result.json 的契约字段）
    required_base = ["case_id", "editable_source", "exports", "source_mapping",
                     "coverage_audit", "export_checks"]
    missing = [k for k in required_base if k not in result]
    record("result.json 基线必需字段覆盖", not missing, f"缺失: {missing}" or "齐")

    # 3. 可编辑源 SVG + 图层
    contract, _ = load_json(args.contract)
    oc = (contract or {}).get("output_contract") or {}
    es = result.get("editable_source") or {}
    svg = None
    for cand in [es.get("file"), "graphical_abstract.svg"]:
        p = os.path.join(args.output, cand) if cand else None
        if p and os.path.exists(p):
            svg = p
            break
    if svg:
        ids, serr = iter_svg_ids(svg)
        record("SVG 可解析", ids is not None, serr or f"元素数={len(ids or [])}")
        required_layers = (oc.get("required_layers")
                           or es.get("layers")
                           or ["layer-entities", "layer-relations", "layer-data", "layer-legend", "layer-labels"])
        if ids is not None:
            miss_layers = [L for L in required_layers if L not in ids]
            record("契约要求的图层 id 真实存在", not miss_layers, f"缺失图层: {miss_layers}" or "齐")
    else:
        record("可编辑 SVG 存在", None, "未找到 editable_source.file")

    # 4. 导出件
    exports = result.get("exports") or []
    for ex in exports:
        fmt = ex.get("format")
        fn = ex.get("file")
        fp = os.path.join(args.output, fn)
        if not os.path.exists(fp):
            record(f"导出件 {fn} 存在", None, "文件缺失")
            continue
        record(f"导出件 {fn} 存在", True, "ok")
        if fmt == "png":
            dims, derr = png_dimensions(fp)
            record(f"PNG {fn} 魔数与IHDR", dims is not None, derr or f"{dims[0]}x{dims[1]}")
            if dims is not None and ex.get("width") and ex.get("height"):
                match = (dims[0] == ex["width"]) and (dims[1] == ex["height"])
                record(f"PNG {fn} 磁盘尺寸=契约", match,
                       f"磁盘 {dims[0]}x{dims[1]} vs 契约 {ex['width']}x{ex['height']}")
        elif fmt == "pdf":
            ok, derr = pdf_has_page(fp)
            record(f"PDF {fn} 头与页对象", ok, derr or "ok")

    # 5. 来源映射 sha256
    srcs = result.get("source_mapping") or []
    if srcs:
        verified = 0
        bad = []
        for s in srcs:
            want = s.get("sha256")
            ref_file = s.get("source_file")
            if not want:
                bad.append(s.get("ref", "?"))
                continue
            p = os.path.join(args.output, ref_file) if ref_file else None
            # source_file 通常指向 /input 下的材料；此处只校验同一目录下能定位的文件
            actual = None
            if p and os.path.exists(p):
                actual = sha256_file(p)
            elif ref_file and os.path.exists(ref_file):
                actual = sha256_file(ref_file)
            if actual == want:
                verified += 1
            else:
                bad.append(f"{s.get('ref','?')}(actual={actual})")
        record("source_mapping sha256 可重算核对", len(bad) == 0,
               f"核对 {verified}/{len(srcs)}；不一致/无法定位: {bad}" or "全部一致")
    else:
        record("source_mapping 非空", None, "为空")

    # 6. coverage_audit 与 export_checks 一致性（诚实性）
    ca = result.get("coverage_audit") or {}
    if ca.get("pass") is True:
        unresolved = [k for k in ("unresolved_entities", "unresolved_relations", "unresolved_values")
                      if (ca.get(k) or [])]
        record("coverage_audit.pass=true 时 unresolved_* 为空", not unresolved, f"非空: {unresolved}" or "空")
    ec = result.get("export_checks") or []
    failed_ec = [c for c in ec if c.get("pass") is False]
    if failed_ec:
        explained = result.get("status") in ("partial", "failed") or result.get("uncertainty")
        record("export_checks 失败项已如实说明", explained,
               f"{len(failed_ec)} 项失败，status={result.get('status')}")
    else:
        record("export_checks 无非失败项", True, f"共 {len(ec)} 项")

    _print_report(report, args.json)
    sys.exit(0 if (report["summary"]["fail"] == 0 and report["summary"]["missing"] == 0) else 2)


def _print_report(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    for c in report["checks"]:
        print(f"[{c['state']}] {c['check']}: {c['detail']}")
    s = report["summary"]
    print(f"SUMMARY pass={s['pass']} fail={s['fail']} missing={s['missing']}")


if __name__ == "__main__":
    main()