"""Generate a self-contained bilingual map report with the installed Route Lab package."""
from __future__ import annotations

import argparse
from functools import partial
from pathlib import Path
import sys

from routelab import Grid, alerts, benchmark, dstar_planner, limited


def _t(zh, en):
    return f'<span lang="zh">{zh}</span><span lang="en">{en}</span>'


NAMES = {
    "hybrid": _t("混合策略", "Hybrid"),
    "cap0": _t("只走最短路", "Zero extra"),
    "cap2": _t("最多多走 2 步", "Up to 2 extra"),
    "global": _t("全局重算", "Full search"),
    "local": _t("局部优先", "Local first"),
    "rule": _t("规则", "Rule"),
    "ml": _t("机器学习", "Model"),
}
DSTAR_LABEL = _t("D* Lite 增量", "D* Lite")


def _map(grid, event, results):
    def point(i):
        return (i % grid.width) * 36 + 18, (i // grid.width) * 36 + 18

    def points(cells):
        return " ".join(f"{x},{y}" for x, y in map(point, cells))

    width, height = grid.width * 36, grid.height * 36
    parts = [f"""<div class="canvas" tabindex="0">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"
     role="img" aria-label="仓库地图 / Warehouse routes"
     style="min-width:{12*grid.width}px;max-width:{max(300, 64*grid.width)}px">
<defs>
<pattern id="cell" width="36" height="36" patternUnits="userSpaceOnUse">
<rect width="36" height="36" fill="#fafbf9" stroke="#dce5e4" stroke-width="1.5"/>
</pattern>
<pattern id="shelf" width="36" height="36" patternUnits="userSpaceOnUse">
<rect x="1" y="1" width="34" height="34" rx="3" fill="#294555"/>
<path d="M7 10H29M7 18H29M7 26H29" stroke="#43606c" stroke-width="2"/>
</pattern>
</defs><rect width="{width}" height="{height}" fill="url(#cell)"/>"""]
    walls = "".join(f"M{x-18} {y-18}h36v36h-36z" for i, wall in enumerate(grid.walls)
                    if wall for x, y in [point(i)])
    if walls:
        parts.append(f'<path fill="url(#shelf)" d="{walls}"/>')
    parts.append(f'<polyline points="{points(event.path)}" fill="none" '
                 'stroke="#82929b" stroke-width="5" stroke-dasharray="8 6"/>')
    for result in results:
        if result.route:
            parts.append(f'<polyline class="route {result.policy}" points="{points(result.route)}" '
                         'fill="none" stroke="#00816d" stroke-width="8" '
                         'stroke-linejoin="round" stroke-linecap="round"/>')
    for i, text in ((grid.start, "S"), (event.goal, "G")):
        x, y = point(i)
        parts.append(f'<circle cx="{x}" cy="{y}" r="14" fill="#10374a"/>'
                     f'<text x="{x}" y="{y+6}" font-size="18" font-weight="700" '
                     f'text-anchor="middle" fill="white">{text}</text>')
    x, y = point(event.start)
    parts.append(f'<circle cx="{x}" cy="{y}" r="14" stroke="#ec9e21" stroke-width="5" '
                 f'fill="{"none" if event.start == grid.start else "#fff1cc"}"/>')
    if event.start != grid.start:
        parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#10374a"/>')
    x, y = point(event.blocked_cell)
    parts.append(f'<g transform="translate({x} {y})"><rect x="-15" y="-15" width="30" height="30" '
                 'rx="6" fill="#cf4737"/><path d="M-7 -7L7 7M7 -7L-7 7" stroke="white" '
                 'stroke-width="4" stroke-linecap="round"/></g></svg></div>')
    return "".join(parts)


def _decision(r):
    if not r.reachable:
        return _t("停车 · 已无可达路线", "Stopped · no route remains")
    if r.over_budget:
        return _t("绕行超出预设上限，重新搜索", "Detour exceeded the bound. Replan globally.")
    if r.fallback:
        return _t("局部失败后全局重算", "Local repair failed, then full search")
    if r.local:
        return _t("局部绕行，接回原路", "Local detour to rejoin the route")
    return _t("全局重算到终点", "Full search to the goal")


def _summary(r):
    if r.policy.startswith("cap"):
        limit_text = r.policy[3:]
        unit = "step" if limit_text == "1" else "steps"
        note = _t("先按混合策略选路。局部修复比原路线剩余长度多出 " + limit_text + " 步以上时，重新搜索最短路。",
                  f"Start with Hybrid. Search globally if the patch exceeds the old length by more than {limit_text} {unit}.")
    elif r.policy == "hybrid":
        note = (_t("规则确认存在短绕路，跳过模型。", "The rule found a short bypass and skipped the model.")
                if not r.model_calls else
                _t("规则未能确认短绕路，交给模型选择。", "The rule could not certify a bypass, so the model chose."))
    elif r.policy == "ml":
        note = _t("模型根据原路线和封路点周围的格子作出判断。", "The model uses the old route and cells near the closure.")
    elif r.policy == "rule":
        note = _t("最多检查六格，只有确认短绕路时才尝试局部修复。",
                  "Probe up to six cells. Try a local repair only for a confirmed bypass.")
    elif r.policy == "local":
        note = _t("先在附近寻找绕路，找不到就重新搜索终点。", "Try a local repair before resorting to full search.")
    elif r.policy == "dstar":
        note = _t("复用出发前建立的反向搜索表，途中仅增量更新受封路影响的节点。",
                  "Reuses the pre-closure backward search tree and updates only inconsistent states.")
    else:
        note = _t("从收到通知的位置直接重新搜索终点。", "Search from the alert position directly to the goal.")
    if r.reachable:
        step_word = "step" if r.extra == 1 else "steps"
        extra = (_t(f"比最短路多走 {r.extra} 步", f"{r.extra} extra {step_word} versus the shortest route")
                 if r.extra else _t("与最短路一样长", "Matches the shortest distance"))
    else:
        extra = _t("封路后无法到达", "Goal unreachable after closure")
    unit_label = _t("状态更新数", "State updates") if r.policy == "dstar" else _t("搜索格数", "A* pops")
    head = (_t("增量修复到终点", "Incremental repair to the goal")
            if (r.policy == "dstar" and r.reachable) else _decision(r))
    return (f'<article class="summary {r.policy}"><b>{head}</b><p>{note}</p>'
            f'<div><strong>{r.nodes}</strong>{unit_label}</div>'
            f'<div><strong>{r.steps if r.reachable else "—"}</strong>{_t("剩余步数", "Steps left")}</div>'
            f'<p>{extra}</p></article>')


def _row(r, labels):
    if r.policy == "dstar":
        choice = _t("增量", "Incr.")
    else:
        choice = _t("局部", "Local") if r.local else _t("全局", "Full")
    retry = _t("超限", "Limit") if r.over_budget else (_t("无路", "Failed") if r.fallback else "—")
    values = [choice, retry, r.nodes, r.probes, r.model_calls, r.steps, r.extra]
    cells = "".join(f'<td>{v if v is not None else "—"}</td>' for v in values)
    return f'<tr class="{r.policy}"><th scope="row">{labels[r.policy]}</th>{cells}</tr>'


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#eff4f3;color:#123444;font:15px/1.55 'Segoe UI','Microsoft YaHei',sans-serif}
main{max-width:1070px;margin:auto;padding:28px 22px 50px}header,nav,.legend{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
header{justify-content:space-between}header b{letter-spacing:2px}header em{color:#007360;font-style:normal}
h1{font-size:clamp(23px,4.2vw,36px);line-height:1.25;margin:28px 0 6px}h2{font-size:20px;margin:26px 0 12px}
p{margin:6px 0;color:#516976}label{background:white;border:1px solid #cddcdb;border-radius:9px;cursor:pointer;padding:8px 14px;font-weight:600}
label:hover{border-color:#007561}input{position:absolute;clip-path:inset(50%);width:1px;height:1px}
#english:not(:checked)~main [lang=en],#english:checked~main [lang=zh],.route,.summary{display:none}
nav{margin:20px 0 12px}.grid{display:grid;grid-template-columns:minmax(0,1fr) 235px;gap:14px}
.frame,.scroll,.summary{border-radius:14px;border:1px solid #dce6e4;background:white;overflow:hidden}
.frame{padding:14px}.canvas,.scroll{overflow:auto}.canvas{max-height:65vh}svg{display:block;width:100%;margin:auto}
.legend{margin:12px 0 0;gap:8px 16px;font-size:13px;color:#435a66}.legend i{display:inline-block;margin-right:6px;vertical-align:middle}
.dot,.cross{width:12px;height:12px;display:inline-block}.dot{border-radius:50%;border:3px solid #ec9e21}.cross{background:#cf4737;border-radius:2px}
.line,.old{width:22px;border-top:4px solid #00816d}.old{border-top:3px dashed #82929b}
.summary{background:#123444;color:white;padding:21px;gap:14px;grid-template-columns:1fr 1fr;align-content:center}
.summary b,.summary p{grid-column:1/-1}.summary b{font-size:18px}.summary p,.summary div{color:#d3e6e7;font-size:14px;margin:0}
strong{display:block;color:#93f2ce;font-size:31px}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;white-space:nowrap}
th,td{padding:12px 14px;text-align:right;border-bottom:1px solid #e3ecea}th:first-child{text-align:left}
thead{background:#e1ebe9;font-size:13px}tbody tr:last-child>*{border:none}footer{margin-top:16px;font-size:14px}
@media(max-width:800px){.grid{grid-template-columns:minmax(0,1fr)}.summary{padding:15px;gap:6px}main{padding:18px 12px}nav{gap:6px}label{padding:7px 10px}.frame{padding:9px}}
@media print{body{background:white}.scroll,.canvas{overflow:visible;max-height:none}.summary,.summary div,.summary p,strong{color:#123444;background:white}th,td{padding:5px}label[for=english]{display:none}}
"""


def render(grid: Grid, lead: int = 1, block: int | None = None, *, include_dstar: bool = False) -> str:
    """Compare five built-in policies, two distance caps, and optional D* Lite on the same alert."""
    if grid.width * grid.height > 40_000:
        raise ValueError("The HTML map supports at most 40,000 cells. Use a smaller map or export CSV.")
    event, = alerts(grid, leads=(lead,), block=block)
    labels = dict(NAMES)
    caps = {"cap0": limited, "cap2": partial(limited, max_extra=2)}
    if include_dstar:
        labels["dstar"] = DSTAR_LABEL
        caps["dstar"] = dstar_planner(grid)
    rows = benchmark(grid, leads=(lead,), block=block, custom=caps)
    by_name = {r.policy: r for r in rows}
    results = [by_name[k] for k in labels]
    initial, shortest = by_name["hybrid"], by_name["cap0"]
    if initial.reachable and initial.extra:
        save_word = "step" if initial.extra == 1 else "steps"
        headline = _t(f"同一处封路，能少走 {initial.extra} 步吗？", f"Can we save {initial.extra} {save_word} on this route?")
        hint = _t(f"对比「混合策略」与「只走最短路」，观察绿色路线如何从 {initial.steps} 步缩短至 {shortest.steps} 步。",
                  f"Switch from Hybrid to Zero extra. Follow the green line as it drops from {initial.steps} to {shortest.steps} steps.")
    else:
        headline = _t("通道封闭后，怎么少走冤枉路？", "How far does the robot need to travel?")
        hint = _t("切换方案，查看绿色路线与剩余步数。","Switch policies to compare the green route and distance remaining.")
    css, radios, tabs = [STYLE], [], []
    for key, name in labels.items():
        radios.append(f'<input type="radio" name="policy" id="{key}"'
                      + (" checked" if key == "hybrid" else "") + ">")
        tabs.append(f'<label for="{key}">{name}</label>')
        root = f"#{key}:checked~main"
        css.append(f"{root} .route.{key}{{display:inline}}{root} .summary.{key}{{display:grid}}"
                   f"{root} tr.{key}{{background:#d9f6eb;color:#005444}}"
                   f"{root} label[for={key}]{{background:#006a58;color:white;border-color:#006a58}}")
    for key in (*labels, "english"):
        css.append(f"#{key}:focus-visible~main label[for={key}]{{outline:3px solid #b26f00}}")
    headings = [_t("策略", "Policy"), _t("首选", "First"), _t("回退", "Retry"),
                _t("搜索格数", "A* pops"), _t("预检格数", "Probes"), _t("模型调用", "Model calls"),
                _t("剩余步数", "Steps left"), _t("额外步数", "Extra steps")]
    move_word = "move" if lead == 1 else "moves"
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Route Lab · 封路实验 / Replanning</title><style>{''.join(css)}</style></head>
<body><input type="checkbox" id="english">{''.join(radios)}
<main>
<header><b>ROUTE LAB <em> / 07</em></b><label for="english">{_t('English','中文')}</label></header>
<h1>{headline}</h1>
<p>{hint}</p>
<p>{grid.width} × {grid.height}　·　{_t(f'原路第 {event.block} 步封闭，提前 {lead} 格通知', f'Closure at step {event.block}, with {lead} {move_word} of advance notice')}</p>
<nav aria-label="选路策略 / Policy">{''.join(tabs)}</nav>
<div class="grid">
<section class="frame">{_map(grid, event, results)}
<div class="legend">
<span>S / G　{_t('起点与终点','Start and goal')}</span>
<span><i class="dot"></i>{_t('收到通知','Alert')}</span>
<span><i class="cross"></i>{_t('封路','Closure')}</span>
<span><i class="old"></i>{_t('原路线','Original')}</span>
<span><i class="line"></i>{_t('新路线','Replanned')}</span>
</div></section>
{''.join(_summary(r) for r in results)}
</div>
<h2>{_t('逐项对照','Per-policy results')}</h2>
<div class="scroll" tabindex="0"><table>
<thead><tr>{''.join('<th scope="col">'+h+'</th>' for h in headings)}</tr></thead>
<tbody>{''.join(_row(r, labels) for r in results)}</tbody></table></div>
<footer>
<p>{_t('局部找不到路或绕路超过限制时，改做全局搜索。两次搜索都计入。预检和模型计算单列，搜索格数不能直接代表耗时。','Full search follows a failed or over-limit patch. Both searches count. Probes and model calls are separate. Search counts do not measure time.')}</p>
<p>{_t('从收到通知的位置计算剩余步数。额外步数以封路后的最短路为准。横线表示无法到达。','Steps start at the alert. Extra steps are measured against the shortest remaining route after closure. A dash means the goal is unreachable.')}</p>
</footer></main></body></html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lead", type=int, default=1)
    parser.add_argument("--block", type=int)
    parser.add_argument("--dstar", action="store_true", help="Include incremental D* Lite")
    args = parser.parse_args(argv)
    try:
        text = render(Grid.load(args.input), args.lead, args.block, include_dstar=args.dstar)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(text)
    except FileExistsError:
        print("Output already exists. Choose a new filename.", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"Cannot render map. {exc}", file=sys.stderr)
        return 2
    print(f"Saved {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
