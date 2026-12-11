#!/usr/bin/env python3
"""Deterministic single-file HTML report renderer for reading-mirror.

Zero external dependencies (Python 3.8+ standard library only).
Validates business invariants (e.g., no action cards for '直接跳过'/'只收视角', at most 3 actions,
no host absolute paths leaked in basis) and escapes all user content against HTML/JS injection.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "report-template.html"

VERDICT_COLORS: Dict[str, str] = {
    "直接跳过": "#5C564D",
    "只收视角": "#355459",
    "小步试跑": "#1B3B5A",
    "长线校准": "#265C4B",
}

MODE_LABELS: Dict[str, str] = {
    "short_trial": "短期试跑",
    "long_horizon": "长线推演",
}

HOST_ABS_PATH_RE = re.compile(r"(/Users/[^\s/]+/|/home/[^\s/]+/|[A-Za-z]:\\Users\\[^\s\\]+\\)")


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def validate_payload(data: Dict[str, Any]) -> List[str]:
    errors: List[str] = []

    for field in ("title", "source_title", "verdict"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            errors.append(f"Missing or empty required string field: '{field}'")

    verdict = str(data.get("verdict", "")).strip()
    if verdict and verdict not in VERDICT_COLORS:
        errors.append(
            f"Invalid verdict '{verdict}'. Expected one of: {', '.join(VERDICT_COLORS.keys())}"
        )

    trio = data.get("trio")
    if not isinstance(trio, dict):
        errors.append("Missing required object: 'trio'")
    else:
        for k in ("drop", "truth", "stop"):
            if not isinstance(trio.get(k), str) or not trio[k].strip():
                errors.append(f"Missing or empty required field: 'trio.{k}'")

    stop_thing = data.get("stop_thing")
    if not isinstance(stop_thing, dict):
        errors.append("Missing required object: 'stop_thing'")
    else:
        for k in ("headline", "reason"):
            if not isinstance(stop_thing.get(k), str) or not stop_thing[k].strip():
                errors.append(f"Missing or empty required field: 'stop_thing.{k}'")

    screen_out = data.get("screen_out")
    if not isinstance(screen_out, list) or len(screen_out) == 0:
        errors.append("'screen_out' must be a non-empty list of screened-out premises")

    actions = data.get("actions") or []
    horizons = data.get("horizons") or []

    if verdict in ("直接跳过", "只收视角"):
        if actions:
            errors.append(f"Verdict '{verdict}' must not contain any action cards ('actions' must be empty)")
        if horizons:
            errors.append(f"Verdict '{verdict}' must not contain multi-year 'horizons'")
    elif verdict == "小步试跑":
        if not isinstance(actions, list) or not (1 <= len(actions) <= 3):
            errors.append("Verdict '小步试跑' requires 1 to 3 items in 'actions'")
    elif verdict == "长线校准":
        if not isinstance(horizons, list) or len(horizons) == 0:
            errors.append("Verdict '长线校准' requires non-empty 'horizons' (e.g., 3/5/10 year entries)")
        if actions:
            errors.append("Verdict '长线校准' should use 'first_step' (single item), not 'actions'")

    # Privacy guardrail: refuse leaking host absolute user paths into rendered basis/share_card.
    for key in ("basis", "boundary_note"):
        val = str(data.get(key) or "")
        if HOST_ABS_PATH_RE.search(val):
            errors.append(f"Field '{key}' contains a host absolute user path; use relative short filenames only")

    share_card = data.get("share_card") or {}
    if isinstance(share_card, dict):
        for k, v in share_card.items():
            if HOST_ABS_PATH_RE.search(str(v or "")):
                errors.append(f"Field 'share_card.{k}' contains a host absolute user path")

    return errors


def render_correction(correction: Optional[Dict[str, Any]]) -> str:
    if not isinstance(correction, dict):
        return ""
    why_off = [str(x).strip() for x in (correction.get("why_off") or []) if str(x).strip()]
    what_changed = [str(x).strip() for x in (correction.get("what_changed") or []) if str(x).strip()]
    if not why_off and not what_changed:
        return ""

    before_items = "".join(f"<li>{esc(item)}</li>" for item in why_off)
    after_items = "".join(f"<li>{esc(item)}</li>" for item in what_changed)
    return (
        '<section class="section correction-section">'
        '<div class="section-head">'
        '<h2 class="section-title"><span class="sec-num">纠偏</span>补齐信息后的前后变化</h2>'
        '<span class="section-hint">已按新补全的现实约束完整重算</span>'
        "</div>"
        '<div class="correction-grid">'
        '<div class="corr-box before"><div class="diag-kicker">上次为何照偏</div>'
        f'<ul class="diag-list">{before_items}</ul></div>'
        '<div class="corr-box after"><div class="diag-kicker">本次纠正了什么</div>'
        f'<ul class="diag-list">{after_items}</ul></div>'
        "</div></section>"
    )


def render_screen_out(sec_idx: int, items: List[Dict[str, Any]], keep_principles: List[str]) -> str:
    rows: List[str] = []
    for item in items:
        claim = esc(item.get("claim", ""))
        detail = esc(item.get("claim_detail", ""))
        reality = esc(item.get("reality", ""))
        reason = esc(item.get("reason", ""))
        detail_html = f'<span class="cell-note">{detail}</span>' if detail else ""
        rows.append(
            "<tr>"
            f'<td><span class="tag-drop">扔掉</span><span class="cell-strong">{claim}</span>{detail_html}</td>'
            f"<td>{reality}</td>"
            f"<td>{reason}</td>"
            "</tr>"
        )

    keep_html = ""
    cleaned_keep = [str(x).strip() for x in keep_principles if str(x).strip()]
    if cleaned_keep:
        li = "".join(f"<li>{esc(p)}</li>" for p in cleaned_keep)
        keep_html = (
            '<div class="keep-box">'
            '<div class="keep-title">筛完之后，值得留下来迁移的原则</div>'
            f'<ul class="keep-list">{li}</ul>'
            "</div>"
        )

    return (
        '<section class="section">'
        '<div class="section-head">'
        f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>先筛前提：这些原文说法不适合你</h2>'
        '<span class="section-hint">原文说法 × 你的现实 → 不合身即弃</span>'
        "</div>"
        '<table class="mine-table">'
        "<thead><tr>"
        '<th style="width: 30%;">原文说法</th>'
        '<th style="width: 34%;">撞上你的哪条现实</th>'
        '<th style="width: 36%;">为什么直接扔掉</th>'
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        f"{keep_html}"
        "</section>"
    )


def render_diagnosis(sec_idx: int, diag: Dict[str, Any]) -> str:
    hint = esc(diag.get("hint", "原文里真正照中你的核心机制"))
    left_title = esc(diag.get("left_title", "你手头的现实与家底"))
    left_items = "".join(f"<li>{esc(x)}</li>" for x in (diag.get("left_items") or []) if str(x).strip())
    right_title = esc(diag.get("right_title", "照出的深层习惯"))
    right_thesis = esc(diag.get("right_thesis", ""))
    right_detail = esc(diag.get("right_detail", ""))
    return (
        '<section class="section">'
        '<div class="section-head">'
        f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>核心真相：原文里真正照中你的地方</h2>'
        f'<span class="section-hint">{hint}</span>'
        "</div>"
        '<div class="split-grid">'
        f'<div class="diag-box"><div class="diag-kicker">{left_title}</div><ul class="diag-list">{left_items}</ul></div>'
        f'<div class="diag-box mirror-hit"><div class="diag-kicker">{right_title}</div>'
        f'<p class="diag-thesis">{right_thesis}</p>'
        f'<p class="diag-sub">{right_detail}</p></div>'
        "</div></section>"
    )


def render_actions(sec_idx: int, actions: List[Dict[str, Any]], actions_hint: str) -> str:
    cards: List[str] = []
    for a in actions:
        badge = esc(a.get("badge", "行动项"))
        cap = esc(a.get("cap", ""))
        title = esc(a.get("title", ""))
        how_label = esc(a.get("how_label", "具体怎么做"))
        how = esc(a.get("how", ""))
        go_sig = esc(a.get("go_signal", ""))
        halt_sig = esc(a.get("halt_signal", ""))
        cost = esc(a.get("cost", ""))
        cost_html = f'<div class="cost-strip"><strong>代价：</strong>{cost}</div>' if cost else ""
        cards.append(
            '<article class="action-card">'
            '<div class="action-head">'
            f'<div class="action-meta"><span class="action-badge">{badge}</span><span class="action-cap">{cap}</span></div>'
            f'<h3 class="action-title">{title}</h3>'
            "</div>"
            '<div class="action-body">'
            f'<div><div class="slot-label">{how_label}</div><p class="slot-text">{how}</p></div>'
            '<div class="signal-row">'
            f'<div class="signal-box go"><b>什么时候值得继续</b>{go_sig}</div>'
            f'<div class="signal-box halt"><b>什么时候立刻叫停</b>{halt_sig}</div>'
            "</div>"
            f"{cost_html}"
            "</div></article>"
        )

    grid_cls = "action-grid cols-1" if len(actions) == 1 else "action-grid"
    hint = esc(actions_hint or f"共 {len(actions)} 项低成本试跑，拿走即用")
    return (
        '<section class="section">'
        '<div class="section-head">'
        f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>14 天行动卡（仅 {len(actions)} 项，拿走即用）</h2>'
        f'<span class="section-hint">{hint}</span>'
        "</div>"
        f'<div class="{grid_cls}">{"".join(cards)}</div>'
        "</section>"
    )


def render_horizons(sec_idx: int, horizons: List[Dict[str, Any]], hint: str) -> str:
    cards: List[str] = []
    for h in horizons:
        year = esc(h.get("horizon", ""))
        stage = esc(h.get("stage", ""))
        routine = esc(h.get("routine", ""))
        structure = esc(h.get("structure", ""))
        freedom = esc(h.get("freedom", ""))
        cards.append(
            '<article class="horizon-card">'
            f'<div class="horizon-top"><span class="horizon-year">{year}</span><span class="horizon-stage">{stage}</span></div>'
            f'<div class="horizon-item"><b>日常节奏</b>{routine}</div>'
            f'<div class="horizon-item"><b>收入与资源结构</b>{structure}</div>'
            f'<div class="horizon-item"><b>掌控度与变化</b>{freedom}</div>'
            "</article>"
        )
    sec_hint = esc(hint or "按适配后的原则，推演真实底盘上的长期画面")
    return (
        '<section class="section">'
        '<div class="section-head">'
        f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>3 / 5 / 10 年具象画面推演</h2>'
        f'<span class="section-hint">{sec_hint}</span>'
        "</div>"
        f'<div class="horizon-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_conflicts(sec_idx: int, conflicts: Dict[str, Any]) -> str:
    gains = "".join(f"<li>{esc(x)}</li>" for x in (conflicts.get("gains") or []) if str(x).strip())
    clashes = "".join(f"<li>{esc(x)}</li>" for x in (conflicts.get("clashes") or []) if str(x).strip())
    return (
        '<section class="section">'
        '<div class="section-head">'
        f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>与现有规划的增量和冲突</h2>'
        '<span class="section-hint">补齐哪块缺口 × 和当下哪件事打架</span>'
        "</div>"
        '<div class="split-grid equal">'
        f'<div class="diag-box gain"><div class="diag-kicker">真实增量（补上的缺口）</div><ul class="diag-list">{gains}</ul></div>'
        f'<div class="diag-box clash"><div class="diag-kicker">正面冲突（必须直说）</div><ul class="diag-list">{clashes}</ul></div>'
        "</div></section>"
    )


def render_viewpoints_or_skip(sec_idx: int, verdict: str, viewpoints: List[str], skip_reason: str) -> str:
    if verdict == "只收视角":
        cards = "".join(f'<div class="vp-card">{esc(vp)}</div>' for vp in viewpoints if str(vp).strip())
        body = f'<div class="viewpoint-list">{cards}</div>' if cards else f'<p class="skip-note">{esc(skip_reason)}</p>'
        return (
            '<section class="section">'
            '<div class="section-head">'
            f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>留下来的判断坐标（不生成行动清单）</h2>'
            '<span class="section-hint">记入认知即可，不打散当前主线</span>'
            "</div>"
            f"{body}"
            "</section>"
        )
    note = esc(skip_reason or "筛掉不合身前提后，本文与你当前主线和现实约束不匹配，不生成行动清单，避免白耗精力。")
    return (
        '<section class="section">'
        '<div class="section-head">'
        f'<h2 class="section-title"><span class="sec-num">{sec_idx:02d}</span>为什么直接跳过（不生成行动清单）</h2>'
        '<span class="section-hint">挡掉一次盲目折腾，比硬凑待办更值钱</span>'
        "</div>"
        f'<p class="skip-note">{note}</p>'
        "</section>"
    )


def render_stop_and_first_step(stop_thing: Dict[str, Any], first_step: Optional[Dict[str, Any]]) -> str:
    headline = esc(stop_thing.get("headline", ""))
    reason = esc(stop_thing.get("reason", ""))
    fs_html = ""
    if isinstance(first_step, dict) and str(first_step.get("title", "")).strip():
        fs_title = esc(first_step.get("title", ""))
        fs_cap = esc(first_step.get("cap", ""))
        fs_how = esc(first_step.get("how", ""))
        fs_check = esc(first_step.get("check", ""))
        check_html = f'<p class="fs-check"><b>边界与核对：</b>{fs_check}</p>' if fs_check else ""
        fs_html = (
            '<div class="first-step-card">'
            f'<div class="fs-head"><h4 class="fs-title">本周最小起步动作（仅 1 个）：{fs_title}</h4>'
            f'<span class="fs-cap">{fs_cap}</span></div>'
            f'<p class="fs-body">{fs_how}</p>'
            f"{check_html}"
            "</div>"
        )
    return (
        '<section class="section">'
        '<div class="stop-banner">'
        '<div class="stop-stamp">最该停掉的事</div>'
        f"<div><h3>{headline}</h3><p>{reason}</p></div>"
        "</div>"
        f"{fs_html}"
        "</section>"
    )


def build_copy_summary(data: Dict[str, Any]) -> str:
    trio = data["trio"]
    lines = [
        f"【书文照镜｜{data['verdict']}】{data['source_title']}",
        f"- 扔掉 1 个前提：{trio['drop']}",
        f"- 照出 1 个真相：{trio['truth']}",
        f"- 本周停掉 1 件事：{trio['stop']}",
    ]
    actions = data.get("actions") or []
    if actions:
        lines.append("")
        lines.append("14 天行动卡：")
        for idx, a in enumerate(actions, 1):
            lines.append(f"{idx}. {a.get('title', '')}（{a.get('cap', '')}）")
    first_step = data.get("first_step")
    if isinstance(first_step, dict) and first_step.get("title"):
        lines.append("")
        lines.append(f"本周最小起步：{first_step['title']}（{first_step.get('cap', '')}）")
    return "\n".join(lines)


def render_html(data: Dict[str, Any]) -> str:
    if not TEMPLATE_PATH.is_file():
        raise FileNotFoundError(f"Template not found: {TEMPLATE_PATH}")
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    verdict = str(data["verdict"]).strip()
    mode_key = str(data.get("mode") or ("long_horizon" if verdict == "长线校准" else "short_trial"))
    mode_label = MODE_LABELS.get(mode_key, mode_key)
    date_str = str(data.get("date") or dt.date.today().isoformat())
    input_badge = str(data.get("input_badge") or "已核对原文")

    basis_parts: List[str] = []
    if data.get("basis"):
        basis_parts.append(f'<span><b>参考资料：</b>{esc(data["basis"])}</span>')
    if data.get("boundary_note"):
        basis_parts.append(f'<span><b>保守边界：</b>{esc(data["boundary_note"])}</span>')
    basis_html = "".join(basis_parts) if basis_parts else "<span><b>参考资料：</b>你本轮提供的个人现状</span>"

    sections: List[str] = []
    sec_idx = 1

    # Section 01: Screen-out premises (always present)
    sections.append(render_screen_out(sec_idx, data["screen_out"], data.get("keep_principles") or []))
    sec_idx += 1

    if verdict == "小步试跑":
        if isinstance(data.get("diagnosis"), dict) and data["diagnosis"]:
            sections.append(render_diagnosis(sec_idx, data["diagnosis"]))
            sec_idx += 1
        sections.append(render_actions(sec_idx, data["actions"], str(data.get("actions_hint") or "")))
        sec_idx += 1
    elif verdict == "长线校准":
        sections.append(render_horizons(sec_idx, data["horizons"], str(data.get("horizons_hint") or "")))
        sec_idx += 1
        if isinstance(data.get("conflicts"), dict) and data["conflicts"]:
            sections.append(render_conflicts(sec_idx, data["conflicts"]))
            sec_idx += 1
    else:
        # 直接跳过 / 只收视角
        sections.append(
            render_viewpoints_or_skip(
                sec_idx,
                verdict,
                data.get("viewpoints") or [],
                str(data.get("skip_reason") or ""),
            )
        )
        sec_idx += 1

    # Final section: Stop thing (+ optional single first step for Mode B)
    sections.append(render_stop_and_first_step(data["stop_thing"], data.get("first_step") if verdict == "长线校准" else None))

    disclaimer = str(data.get("disclaimer") or "").strip()
    disclaimer_html = f'<div class="disclaimer-bar">{esc(disclaimer)}</div>' if disclaimer else ""

    trio = data["trio"]
    share = data.get("share_card") if isinstance(data.get("share_card"), dict) else {}
    share_source = str(share.get("source_line") or data["source_title"])
    share_drop = str(share.get("drop") or trio["drop"])
    share_truth = str(share.get("truth") or trio["truth"])
    share_stop = str(share.get("stop") or trio["stop"])

    copy_json = json.dumps(build_copy_summary(data), ensure_ascii=False).replace("</", "<\\/")

    replacements = {
        "__PAGE_TITLE__": f"书文照镜｜{esc(data['title'])}",
        "__VERDICT_COLOR__": VERDICT_COLORS[verdict],
        "__VERDICT__": esc(verdict),
        "__MODE_LABEL__": esc(mode_label),
        "__INPUT_BADGE__": esc(input_badge),
        "__DATE__": esc(date_str),
        "__TITLE__": esc(data["title"]),
        "__SOURCE_TITLE__": esc(data["source_title"]),
        "__BASIS_HTML__": basis_html,
        "__TRIO_DROP__": esc(trio["drop"]),
        "__TRIO_TRUTH__": esc(trio["truth"]),
        "__TRIO_STOP__": esc(trio["stop"]),
        "__CORRECTION_HTML__": render_correction(data.get("correction")),
        "__SECTIONS_HTML__": "\n".join(sections),
        "__DISCLAIMER_HTML__": disclaimer_html,
        "__SHARE_SOURCE__": esc(share_source),
        "__SHARE_DROP__": esc(share_drop),
        "__SHARE_TRUTH__": esc(share_truth),
        "__SHARE_STOP__": esc(share_stop),
        "__COPY_TEXT_JSON__": copy_json,
    }

    output = template
    for token, value in replacements.items():
        output = output.replace(token, value)
    return output


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render a deterministic single-file HTML report for reading-mirror.")
    parser.add_argument("--input", required=True, help="Path to JSON payload, or '-' to read from stdin")
    parser.add_argument("--output", required=True, help="Output .html file path")
    args = parser.parse_args(argv)

    try:
        if args.input == "-":
            raw = sys.stdin.read()
        else:
            raw = Path(args.input).expanduser().read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("Top-level JSON payload must be an object")
    except Exception as exc:
        print(f"Error reading JSON payload: {exc}", file=sys.stderr)
        return 2

    errors = validate_payload(data)
    if errors:
        for err in errors:
            print(f"Validation error: {err}", file=sys.stderr)
        return 2

    html_output = render_html(data)
    out_path = Path(args.output).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_output, encoding="utf-8")
    print(f"Rendered report: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
