#!/usr/bin/env python3
"""Scan a workspace for personal/project context files, compute freshness, and flag potential topic gaps.

Zero external dependencies (Python 3.8+ standard library only).
Read-only: never modifies any file in the target workspace.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Ensure UTF-8 output on Windows / mixed locales.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Root-level files treated as candidate context anchors (multi-Agent compatible).
ROOT_ANCHOR_FILES = [
    "mirror-profile.md",
    "USER.md",
    "SOUL.md",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "MEMORY.md",
    "PROFILE.md",
    "GOALS.md",
    "PLAN.md",
    "README.md",
]

# Subdirectories that commonly store workspace memory / planning context.
CONTEXT_DIRS = [
    "memory",
    "context",
    "profile",
    "profiles",
    "goals",
    "plans",
    "planning",
]

# Output directory is indexed shallowly (names/summaries only) to avoid context bloat.
SHALLOW_INDEX_DIRS = ["output", "projects"]

# Directories and filename patterns strictly excluded for safety and noise reduction.
IGNORED_DIRS = {
    ".git",
    ".svn",
    ".hg",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    ".cache",
    ".idea",
    ".vscode",
}

SENSITIVE_NAME_RE = re.compile(
    r"(^|/)\.env(\.|$)|secret|credential|password|passwd|private[_-]?key|api[_-]?key|"
    r"token|cookie|auth|session|wallet|keystore|keychain|vault|"
    r"id_rsa|id_ed25519|id_ecdsa|\.pem$|\.key$|\.p12$|\.pfx$|\.jks$",
    re.IGNORECASE,
)

# Default auto-scan restricts to human-authored prose docs to avoid local tool JSON/YAML configs.
DEFAULT_TEXT_EXTENSIONS = {".md", ".markdown", ".txt"}
EXTRA_TEXT_EXTENSIONS = {".md", ".markdown", ".txt", ".yaml", ".yml", ".json"}
MAX_READ_BYTES = 65536  # Read at most 64 KB per file for heading/keyword indexing.
EXPLICIT_DATE_HEADER_LINES = 30  # Only inspect file header/frontmatter for document updated date.

# Explicit date annotations inside doc headers (helps when file mtime was reset by clone/copy).
EXPLICIT_DATE_RE = re.compile(
    r"(?:updated|last[_\s-]?updated|修订|更新日期|最后更新|更新于)\s*[:：]\s*(20\d{2}[-/.]\d{1,2}[-/.]\d{1,2})",
    re.IGNORECASE,
)
HEADING_RE = re.compile(r"^\s{0,3}(#{1,3})\s+(.+?)\s*$")
MISSING_PLACEHOLDER_RE = re.compile(
    r"暂未补充|未补充|待补充|暂留空|留空|暂无|未提供|尚未补充|尚缺|空白|待填|待确认|"
    r"不含|不包含|不收|不收录|未收录|not\s+provided|not\s+included|tbd|n/a|missing",
    re.IGNORECASE,
)

# Domain-level heuristic checks for high-impact blind spots (advisory only).
DOMAIN_CHECKLISTS: Dict[str, List[Tuple[str, List[str]]]] = {
    "wealth": [
        ("现金流与收支底账", ["现金流", "流水", "收支", "月收入", "月支出", "开支", "budget", "cashflow", "income", "expense"]),
        ("风险兜底与保险规划", ["保险", "重疾", "医疗险", "意外险", "兜底", "安全垫", "应急金", "insurance", "runway", "emergency"]),
        ("负债与刚性支出", ["负债", "房贷", "车贷", "贷款", "月供", "刚性", "debt", "mortgage", "loan"]),
        ("资产配置与投资约束", ["资产", "储蓄", "投资", "理财", "基金", "股票", "asset", "invest", "portfolio"]),
    ],
    "business": [
        ("主攻业务与现金跑道", ["主攻", "现金流", "跑道", "营收", "利润", "月流水", "revenue", "runway"]),
        ("时间与精力约束", ["时间", "小时", "精力", "精力底账", "本职", "兼职", "hours", "bandwidth"]),
        ("渠道与验证记录", ["渠道", "获客", "转化", "成交", "预售", "客户访谈", "channel", "distribution", "conversion"]),
        ("不可触碰红线", ["红线", "底线", "绝不", "禁止", "原则", "red line", "non-negotiable"]),
    ],
    "career": [
        ("当前角色与核心资本", ["职位", "职业", "能力", "资历", "作品", "经验", "career", "skills"]),
        ("收入底线与家庭约束", ["月收入", "底线", "家庭", "城市", "房贷", "约束", "salary", "family"]),
        ("每周可投入试错时间", ["时间", "小时", "业余", "周末", "hours", "bandwidth"]),
    ],
    "productivity": [
        ("当前 1-2 个主攻目标", ["主攻", "核心目标", "优先级", "重点", "goal", "priority"]),
        ("日常刚性日程与精力上限", ["日程", "作息", "时间", "精力", "小时", "schedule", "energy"]),
        ("历史卡点或逃避模式", ["卡点", "拖延", "教训", "舒适区", "逃避", "bottleneck", "blocker"]),
    ],
    "life": [
        ("长期目标与核心价值观", ["长期", "愿景", "价值观", "规划", "原则", "vision", "values", "plan"]),
        ("现实约束与不可破底线", ["红线", "底线", "家庭", "健康", "约束", "constraint", "boundary"]),
        ("财务与时间底盘", ["现金流", "月收入", "保险", "时间", "储蓄", "cashflow", "savings", "time"]),
    ],
}


def parse_date(date_str: str) -> Optional[dt.date]:
    cleaned = date_str.replace("/", "-").replace(".", "-")
    parts = cleaned.split("-")
    if len(parts) != 3:
        return None
    try:
        return dt.date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def classify_freshness(age_days: int) -> str:
    if age_days <= 30:
        return "fresh"
    if age_days <= 90:
        return "aging"
    return "stale"


def is_within_root(resolved_path: Path, root_resolved: Path) -> bool:
    try:
        common = os.path.commonpath([str(resolved_path), str(root_resolved)])
        return common == str(root_resolved)
    except ValueError:
        return False


def is_sensitive_path(path_str: str) -> bool:
    normalized = path_str.replace("\\", "/")
    return bool(SENSITIVE_NAME_RE.search(normalized))


def extract_substantive_text(raw_text: str) -> str:
    """Return lowercased body text excluding markdown headings, bullet field labels, and missing-placeholder clauses."""
    kept_lines: List[str] = []
    label_re = re.compile(r"^\s*[-*+]\s*[^：:\n]{1,24}[：:]\s*")
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or HEADING_RE.match(stripped):
            continue
        body = label_re.sub("", stripped)
        cleaned = re.sub(
            r"[（(][^（）()]*[）)]",
            lambda m: "" if MISSING_PLACEHOLDER_RE.search(m.group(0)) else m.group(0),
            body,
        )
        clauses = re.split(r"[；;。！？!?\n]+", cleaned)
        valid_clauses = [c for c in clauses if c.strip() and not MISSING_PLACEHOLDER_RE.search(c)]
        if valid_clauses:
            kept_lines.append(" ".join(valid_clauses))
    return "\n".join(kept_lines).lower()


def inspect_text_file(
    path: Path,
    display_path: str,
    today: dt.date,
    category: str,
    keywords: List[str],
) -> Dict[str, object]:
    stat = path.stat()
    mtime_date = dt.date.fromtimestamp(stat.st_mtime)
    size_bytes = stat.st_size

    raw_text = ""
    try:
        with path.open("rb") as f:
            raw_bytes = f.read(MAX_READ_BYTES)
        raw_text = raw_bytes.decode("utf-8", errors="replace")
    except OSError:
        raw_text = ""

    lines = raw_text.splitlines()
    headings: List[str] = []
    for line in lines:
        m = HEADING_RE.match(line)
        if m:
            headings.append(f"{m.group(1)} {m.group(2).strip()}")
            if len(headings) >= 8:
                break

    # Only read explicit doc updated date from header/frontmatter lines, ignoring future dates (> today).
    header_text = "\n".join(lines[:EXPLICIT_DATE_HEADER_LINES])
    explicit_dates: List[dt.date] = []
    for m in EXPLICIT_DATE_RE.finditer(header_text):
        parsed = parse_date(m.group(1))
        if parsed is not None and parsed <= today:
            explicit_dates.append(parsed)

    explicit_date = max(explicit_dates) if explicit_dates else None
    if explicit_date is not None:
        effective_date = explicit_date
        date_source = "explicit_doc_date"
    else:
        effective_date = mtime_date
        date_source = "file_mtime"

    age_days = max(0, (today - effective_date).days)
    freshness = classify_freshness(age_days)

    lower_text = raw_text.lower()
    lower_rel = display_path.lower()
    matched_keywords: List[str] = []
    for kw in keywords:
        if not kw:
            continue
        k = kw.lower()
        if k in lower_text or k in lower_rel:
            matched_keywords.append(kw)

    return {
        "path": display_path,
        "category": category,
        "size_bytes": size_bytes,
        "mtime_date": mtime_date.isoformat(),
        "explicit_date": explicit_date.isoformat() if explicit_date else None,
        "effective_date": effective_date.isoformat(),
        "date_source": date_source,
        "age_days": age_days,
        "freshness": freshness,
        "headings": headings,
        "matched_keywords": matched_keywords,
        "keyword_hits": len(matched_keywords),
        "_substantive_text_lower": extract_substantive_text(raw_text),
    }


def scan_workspace(
    root: Path,
    today: dt.date,
    domain: Optional[str],
    keywords: List[str],
    extra_paths: List[str],
    max_depth: int = 3,
) -> Dict[str, object]:
    root_resolved = root.resolve()
    files_info: List[Dict[str, object]] = []
    seen: set[Path] = set()
    shallow_dirs: Dict[str, List[str]] = {}
    skipped_unsafe = 0

    def add_workspace_file(fp: Path, category: str) -> None:
        nonlocal skipped_unsafe
        try:
            resolved = fp.resolve(strict=True)
        except OSError:
            return
        if not resolved.is_file():
            return
        # Block symlinks escaping the target workspace root.
        if not is_within_root(resolved, root_resolved):
            skipped_unsafe += 1
            return
        if fp.suffix.lower() not in DEFAULT_TEXT_EXTENSIONS or resolved.suffix.lower() not in DEFAULT_TEXT_EXTENSIONS:
            return
        rel_posix = fp.relative_to(root).as_posix()
        resolved_rel = resolved.relative_to(root_resolved).as_posix()
        if is_sensitive_path(rel_posix) or is_sensitive_path(resolved_rel) or is_sensitive_path(resolved.name):
            skipped_unsafe += 1
            return
        if resolved in seen:
            return
        seen.add(resolved)
        files_info.append(inspect_text_file(resolved, rel_posix, today, category, keywords))

    # 1. Root anchor files
    for name in ROOT_ANCHOR_FILES:
        candidate = root / name
        if candidate.exists():
            cat = "mirror_profile" if name == "mirror-profile.md" else ("readme" if name == "README.md" else "root_anchor")
            add_workspace_file(candidate, cat)

    # 2. Context / memory subdirectories (do not follow symlinks across directory boundaries)
    for sub in CONTEXT_DIRS:
        sub_path = root / sub
        if not sub_path.is_dir() or sub_path.is_symlink():
            continue
        for current_root, dirs, files in os.walk(sub_path, followlinks=False):
            cur = Path(current_root)
            rel_depth = len(cur.relative_to(sub_path).parts)
            dirs[:] = sorted(
                d for d in dirs if d not in IGNORED_DIRS and not d.startswith(".") and not (cur / d).is_symlink()
            )
            if rel_depth >= max_depth:
                dirs[:] = []
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                add_workspace_file(cur / fn, f"dir:{sub}")

    # 3. Shallow index of output / projects directories (names only, prevents bloat)
    for sub in SHALLOW_INDEX_DIRS:
        sub_path = root / sub
        if sub_path.is_dir() and not sub_path.is_symlink():
            entries = sorted(
                e.name for e in sub_path.iterdir() if not e.name.startswith(".") and e.name not in IGNORED_DIRS
            )
            if entries:
                shallow_dirs[sub] = entries[:40]

    # 4. Explicit extra paths supplied by caller (checked against full resolved path for sensitivity)
    for raw_extra in extra_paths:
        ep = Path(raw_extra).expanduser()
        if not ep.is_absolute():
            ep = root / ep
        try:
            resolved = ep.resolve(strict=True)
        except OSError:
            continue
        if not resolved.is_file():
            continue
        if resolved.suffix.lower() not in EXTRA_TEXT_EXTENSIONS:
            continue
        if is_sensitive_path(str(ep)) or is_sensitive_path(str(resolved)):
            skipped_unsafe += 1
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        display = resolved.relative_to(root_resolved).as_posix() if is_within_root(resolved, root_resolved) else resolved.name
        files_info.append(inspect_text_file(resolved, display, today, "extra", keywords))

    non_readme_files = [f for f in files_info if f["category"] != "readme"]
    non_readme_count = len(non_readme_files)
    has_workspace_context = non_readme_count > 0

    # Evaluate domain checklist coverage (advisory only):
    # Only run when real workspace context exists, and exclude stale (>90d) files and README.md.
    combined_corpus = "\n".join(
        str(item.get("_substantive_text_lower", ""))
        for item in non_readme_files
        if item.get("freshness") != "stale"
    )
    potential_gaps: List[Dict[str, object]] = []
    covered_dimensions: List[str] = []
    if domain and domain in DOMAIN_CHECKLISTS and has_workspace_context:
        for dim_name, probes in DOMAIN_CHECKLISTS[domain]:
            hits = [p for p in probes if p.lower() in combined_corpus]
            if hits:
                covered_dimensions.append(dim_name)
            else:
                potential_gaps.append({
                    "dimension": dim_name,
                    "note": "未在有效（非过期）档案正文中命中实质信息，建议读正文复核是否缺失该拼图",
                })

    # Strip internal text cache before output
    public_files: List[Dict[str, object]] = [
        {k: v for k, v in item.items() if not k.startswith("_")} for item in files_info
    ]

    # Sort: mirror_profile first, then root anchors (USER/MEMORY/AGENTS), then keyword hits, then recency
    priority_rank = {"mirror_profile": 0, "root_anchor": 1, "extra": 2}
    public_files.sort(
        key=lambda x: (
            priority_rank.get(str(x["category"]), 3 if str(x["category"]).startswith("dir:") else 4),
            -int(x["keyword_hits"]),
            int(x["age_days"]),
            str(x["path"]),
        )
    )

    stale_files = [f["path"] for f in public_files if f["freshness"] == "stale" and f["category"] != "readme"]
    aging_files = [f["path"] for f in public_files if f["freshness"] == "aging" and f["category"] != "readme"]

    return {
        "root_name": root_resolved.name,
        "today": today.isoformat(),
        "domain": domain,
        "keywords": keywords,
        "has_workspace_context": has_workspace_context,
        "recommended_mode": "workspace_context" if has_workspace_context else "cold_start_4q",
        "summary": {
            "total_context_files": non_readme_count,
            "fresh_count": sum(1 for f in public_files if f["freshness"] == "fresh" and f["category"] != "readme"),
            "aging_count": len(aging_files),
            "stale_count": len(stale_files),
            "aging_files": aging_files,
            "stale_files": stale_files,
            "skipped_unsafe_count": skipped_unsafe,
        },
        "domain_check": {
            "domain": domain,
            "covered_dimensions": covered_dimensions,
            "potential_gaps": potential_gaps,
        },
        "shallow_indexes": shallow_dirs,
        "files": public_files,
    }


def format_markdown(result: Dict[str, object]) -> str:
    lines: List[str] = []
    summary = result["summary"]
    lines.append("# 工作区档案扫描摘要")
    lines.append("")
    lines.append(f"- 工作区：`{result['root_name']}`")
    lines.append(f"- 基准日期：`{result['today']}`")
    lines.append(f"- 建议路径：`{result['recommended_mode']}`（有效档案 {summary['total_context_files']} 份）")
    lines.append(
        f"- 时效统计：30天内 {summary['fresh_count']}｜31-90天 {summary['aging_count']}｜超90天 {summary['stale_count']}"
    )

    if summary["stale_files"]:
        lines.append(f"- 超 90 天疑似过期：{', '.join(summary['stale_files'])}")
    if summary["aging_files"]:
        lines.append(f"- 超 30 天待核对：{', '.join(summary['aging_files'])}")

    domain_check = result["domain_check"]
    if domain_check["domain"] and result["has_workspace_context"]:
        lines.append("")
        lines.append(f"## 主题盲区初筛（领域：`{domain_check['domain']}`）")
        covered = domain_check["covered_dimensions"]
        gaps = domain_check["potential_gaps"]
        lines.append(f"- 已命中维度：{', '.join(covered) if covered else '无'}")
        if gaps:
            for g in gaps:
                lines.append(f"- ⚠️ 疑似缺口：**{g['dimension']}**（{g['note']}）")
        else:
            lines.append("- 未检出明显维度缺口（仍需读正文核实具体约束）。")

    lines.append("")
    lines.append("## 候选档案清单")
    files = result["files"]
    if not files:
        lines.append("- 未发现本地档案，建议直接进入 4 问冷启动。")
    else:
        for f in files:
            kw_note = f"｜命中词：{', '.join(f['matched_keywords'])}" if f["matched_keywords"] else ""
            lines.append(
                f"- `{f['path']}` [{f['category']}] — `{f['freshness']}` ({f['effective_date']}, {f['age_days']}天前, {f['date_source']}){kw_note}"
            )
            if f["headings"]:
                lines.append(f"  - 目录提要：{' / '.join(f['headings'][:5])}")

    shallow = result["shallow_indexes"]
    if shallow:
        lines.append("")
        lines.append("## 浅层产出目录索引")
        for dirname, entries in shallow.items():
            lines.append(f"- `{dirname}/` ({len(entries)}项)：{', '.join(entries[:15])}")

    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan workspace context files for reading-mirror.")
    parser.add_argument("--root", default=".", help="Workspace root directory to scan (default: .)")
    parser.add_argument(
        "--domain",
        choices=sorted(DOMAIN_CHECKLISTS.keys()),
        default=None,
        help="Article domain for advisory blind-spot checklist",
    )
    parser.add_argument("--keywords", default="", help="Comma-separated keywords from the article")
    parser.add_argument("--extra-path", action="append", default=[], help="Optional extra context file path")
    parser.add_argument("--today", default=None, help="Override today's date (YYYY-MM-DD) for deterministic tests")
    parser.add_argument("--format", choices=["json", "md"], default="json", help="Output format")
    args = parser.parse_args(argv)

    root = Path(args.root).expanduser()
    if not root.exists() or not root.is_dir():
        print(f"Error: root directory does not exist or is not a directory: {root}", file=sys.stderr)
        return 2

    if args.today:
        today = parse_date(args.today)
        if today is None:
            print(f"Error: invalid --today date (expected YYYY-MM-DD): {args.today}", file=sys.stderr)
            return 2
    else:
        today = dt.date.today()

    keywords = [k.strip() for k in re.split(r"[,，;；\s]+", args.keywords) if k.strip()]
    result = scan_workspace(root, today, args.domain, keywords, args.extra_path)

    if args.format == "md":
        print(format_markdown(result))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
