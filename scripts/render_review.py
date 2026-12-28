"""Validate a completed review and optionally render a standalone HTML copy."""
import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path
import re

LEVEL = ("重大", "一般", "待核实", "建议")
STATE = ("满足", "部分满足", "未满足", "待核实")
TONE = {"通过":"ok","满足":"ok","未通过":"bad","未满足":"bad","重大":"bad",
        "一般":"warn","部分满足":"warn","待核实":"warn","无法判定":"neutral","建议":"neutral"}

def check(condition, message):
    if not condition:
        raise ValueError(message)

def unique_keys(pairs):
    obj = {}
    for k, v in pairs:
        check(k not in obj, f"重复字段 {k}")
        obj[k] = v
    return obj

def fields(obj, names, where):
    check(isinstance(obj, dict), f"{where} 应为对象")
    for name in names.split():
        v = obj.get(name)
        check(isinstance(v, str) and v.strip(), f"{where} 缺少文字字段 {name}")
        obj[name] = v.strip()

def validate(d):
    fields(d, "报告 依据 范围 用途", "总览")
    check(d["依据"] in ("完整", "不全", "缺失"), "依据取值不正确")
    rows, issues = d.get("要求"), d.get("发现")
    check(isinstance(rows, list) and isinstance(issues, list), "要求和发现都必须是数组")
    check(d["依据"] != "缺失" or not rows, "缺少原需求时不可虚设条款")
    check(d["依据"] != "完整" or rows, "完整依据至少应有一条要求")
    check(isinstance(d.get("返修", ""), str), "返修应为文本")
    by_id, must = {}, []
    for i, r in enumerate(rows, 1):
        fields(r, "编号 性质 来源 要求 状态 证据", f"要求 {i}")
        key = r["编号"]
        check(key not in by_id, f"编号重复 {key}")
        check(r["性质"] in ("必需", "偏好") and r["状态"] in STATE, f"{key} 性质或状态不正确")
        by_id[key] = r
        if r["性质"] == "必需":
            must.append(r["状态"])
    linked = {key:set() for key in by_id}
    for i, f in enumerate(issues, 1):
        fields(f, "级别 问题 证据 影响 处理 复验", f"发现 {i}")
        check(f["级别"] in LEVEL, f"发现 {i} 级别不正确")
        refs = f.get("关联")
        check(isinstance(refs, list) and all(isinstance(k,str) and k in by_id for k in refs),
              f"发现 {i} 关联了不存在的编号或关联格式错误")
        check(len(set(refs)) == len(refs), f"发现 {i} 关联编号重复")
        for key in refs:
            linked[key].add(f["级别"])
    for key,r in by_id.items():
        levels = linked[key]
        if r["状态"] == "待核实":
            check("待核实" in levels, f"{key} 请补充待核实发现与取证办法")
        elif r["状态"] != "满足":
            check(levels, f"{key} 没有关联发现")
            check(levels - {"待核实"}, f"{key} 已确认的缺口不能仅关联待核实发现")
            if r["性质"] == "必需":
                check(levels.intersection({"重大","一般"}), f"{key} 已确认的缺陷应有关联的重大或一般发现")
    if any(f["级别"] != "建议" for f in issues):
        fields(d, "返修", "总览")
    if d["依据"] == "缺失":
        return "无法判定"
    if any(x in ("部分满足","未满足") for x in must):
        return "未通过"
    if "待核实" in must or d["依据"] == "不全" or not must:
        return "待核实"
    return "通过"

def h(s):
    return escape(str(s),quote=True)

def badge(s):
    return f'<span class="tag {TONE[s]}">{h(s)}</span>'

def compare(current, previous):
    """Report recorded transitions. Matching IDs alone do not establish a fix."""
    old = {r["编号"]: r for r in previous["要求"]}
    new = {r["编号"]: r for r in current["要求"]}
    changes = []
    for key in dict.fromkeys([*old, *new]):
        a, b = old.get(key), new.get(key)
        if a is None:
            label = "本次新增"
        elif b is None:
            label = "本次未列"
        elif any(a[k] != b[k] for k in ("要求", "性质", "来源")):
            label = "条款有变"
        elif a["状态"] != b["状态"]:
            label = "状态变化"
        elif b["状态"] != "满足":
            label = "仍需关注"
        else:
            continue
        changes.append((key, label, a, b))
    return changes


def comparison_html(current, previous):
    if previous is None:
        return ""
    items = []
    for key, label, a, b in compare(current, previous):
        def describe(r):
            if not r:
                return "未列出"
            return (badge(r["状态"]) + " " + h(r["要求"]) +
                    f'<small>{h(r["性质"])} · {h(r["来源"])} · {h(r["证据"])}</small>')
        items.append(f'<article><h3>{h(key)} · {label}</h3><dl>'
                     f'<dt>上次</dt><dd>{describe(a)}</dd>'
                     f'<dt>本次</dt><dd>{describe(b)}</dd></dl></article>')
    body = "".join(items) or "<p>未发现条款变化或未解决条款。请另查独立质量问题。</p>"
    return (f'<div class="bar"><h2>复验对照</h2><small>上次 · {h(previous["报告"])}</small></div>'
            '<p class="muted">按编号比较两次记录，略去条款未变且两次均满足的项目。'
            '未列出或条款变动不代表已修复。独立质量问题需另行复核。</p>'
            f'<div class="grid changes">{body}</div>')


def render(d, verdict, previous=None):
    rows = d["要求"]
    issues = sorted(d["发现"],key=lambda f: LEVEL.index(f["级别"]))
    counts = Counter(r["状态"] for r in rows if r["性质"] == "必需")
    tally = Counter(f["级别"] for f in issues)
    if tally["重大"]:
        warning = "有重大问题，先暂停采信受影响的结论。"
    elif tally["待核实"]:
        warning = "部分证据尚待核实。"
    elif tally["一般"]:
        warning = "发现局部问题，详见修正办法。"
    elif verdict in ("待核实", "无法判定"):
        warning = "验收依据有限，按下列范围使用。"
    else:
        warning = "在已查范围内未发现实质问题。"
    cards = []
    refs = {r["编号"]:[] for r in rows}
    for i,f in enumerate(issues,1):
        for k in f["关联"]:
            refs[k].append(f'<a href="#i{i}">#{i:02d}</a>')
        links = " · ".join(h(k) for k in f["关联"]) or "独立质量检查"
        lines = "".join(f'<dt>{k}</dt><dd>{h(f[k])}</dd>' for k in ("证据","影响","处理","复验"))
        cards.append(f'<article id="i{i}"><div class="meta">{badge(f["级别"])}<small>#{i:02d}　{links}</small></div><h3>{h(f["问题"])}</h3><dl>{lines}</dl></article>')
    trs = []
    for r in rows:
        key = r["编号"]
        links = " ".join(refs[key])
        flag = int(r["状态"] != "满足" or bool(links))
        trs.append(f'<tr data-flag="{flag}"><td><b>{h(key)}</b><small>{h(r["性质"])}</small></td>'
                   f'<td>{h(r["要求"])}<small>{h(r["来源"])}</small></td><td>{badge(r["状态"])}<div>{links}</div></td><td>{h(r["证据"])}</td></tr>')
    reply = d.get("返修","").strip()
    values = {
        "changes":comparison_html(d, previous), "title":h(d["报告"]), "verdict":badge(verdict), "basis":h(d["依据"]),
        "scope":h(d["范围"]), "usage":h(d["用途"]), "warning":warning,
        "must":str(sum(counts.values())), "prefer":str(len(rows)-sum(counts.values())),
        "stats":"".join(f'<div><strong>{counts[s]}</strong><span>{s}</span></div>' for s in STATE),
        "issues":"".join(cards) or "<p>已审范围内没有需单列的发现。</p>",
        "summary":"　".join(f"{s} {tally[s]}" for s in LEVEL if tally[s]),
        "rows":"".join(trs), "hide_table":"" if rows else "hidden",
        "hide_none":"hidden" if rows else "", "hide_reply":"" if reply else "hidden", "reply":h(reply)
    }
    template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    return re.sub(r"@@([a-z_]+)@@", lambda m:values[m[1]], template)

def read_review(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        return data, validate(data)
    except ValueError as err:
        raise ValueError(f"{path.name} · {err}") from err


def main():
    parser = argparse.ArgumentParser(description="检查验收记录并生成离线验收单")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path,nargs="?")
    parser.add_argument("--previous", type=Path, help="同一报告上次的验收 JSON，按编号对照")
    args = parser.parse_args()
    try:
        data, verdict = read_review(args.input)
        previous = read_review(args.previous)[0] if args.previous else None
        if args.output is not None:
            check(args.output.suffix.lower() == ".html", "输出需使用 .html 后缀")
            doc = render(data, verdict, previous)
            with args.output.open("x", encoding="utf-8") as out:
                out.write(doc)
        if previous is not None:
            counts = Counter(entry[1] for entry in compare(data, previous))
            print("复验对照 | " + (" · ".join(f"{k} {n}" for k, n in counts.items()) or "无变化或待处理条款"))
        print(f'需求符合度 {verdict} | 要求 {len(data["要求"])} | 发现 {len(data["发现"])}')
    except (ValueError, OSError) as err:
        parser.error(str(err))

if __name__ == "__main__":
    main()
