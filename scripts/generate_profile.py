#!/usr/bin/env python3
"""
Generate gitascii-styled SVG widgets for iamdivyanshukumar's GitHub Profile README.
Pure Python 3 standard library (zero external dependencies).

Usage:
  python3 scripts/generate_profile.py --input stats.json
  GITHUB_TOKEN=... python3 scripts/generate_profile.py --fetch
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import time
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

USERNAME = "iamdivyanshukumar"

# Palette from gitascii.json globalStyles + asciiprofile-heatmap widget
BG = "#060606"
SURFACE = "#0d0d0d"
BORDER = "#252525"
BORDER_BRIGHT = "#383838"
TEXT = "#e5e5e5"
MUTED = "#7a7a7a"
DIM = "#4a4a4a"
ACCENT = "#c5ff4a"      # electric lime from gitascii.json globalStyles.accentColor
HEAT = ["#141414", "#4a2b10", "#8a4e1c", "#cc782d", "#ffa657"]  # amber ramp from gitascii.json
FONT = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    following { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            color
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      nodes {
        name
        isPrivate
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""


def fetch_github_stats(token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    return body


def compute_metrics(data: dict) -> dict:
    user = data["data"]["user"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    max_day = max(days, key=lambda d: d["contributionCount"]) if days else {"date": "", "contributionCount": 0}

    longest = cur = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            if cur > longest:
                longest = cur
        else:
            cur = 0

    current_streak = 0
    for d in reversed(days):
        if d["contributionCount"] > 0:
            current_streak += 1
        elif current_streak == 0:
            continue
        else:
            break

    repos = user.get("repositories", {}).get("nodes", [])
    total_repos = len(repos)
    public_repos = sum(1 for r in repos if not r.get("isPrivate"))
    total_stars = sum(r.get("stargazerCount", 0) for r in repos)

    # Count repos per language (avoids base64 plot inflation inside .ipynb files)
    lang_repos: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    for r in repos:
        seen = set()
        for edge in r.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            color = edge["node"].get("color") or "#888888"
            lang_colors[name] = color
            seen.add(name)
        for name in seen:
            lang_repos[name] = lang_repos.get(name, 0) + 1

    # Display order: top languages by repo count
    top_langs = sorted(lang_repos.items(), key=lambda x: (-x[1], x[0]))[:6]

    return {
        "total_contributions": cal["totalContributions"],
        "restricted": cc.get("restrictedContributionsCount", 0),
        "public_commits": cc.get("totalCommitContributions", 0),
        "prs": cc.get("totalPullRequestContributions", 0),
        "active_days": active_days,
        "total_days": len(days),
        "max_day_count": max_day["contributionCount"],
        "max_day_date": max_day["date"],
        "longest_streak": longest,
        "current_streak": current_streak,
        "weeks": weeks,
        "total_repos": total_repos,
        "public_repos": public_repos,
        "total_stars": total_stars,
        "top_langs": [(name, count, lang_colors.get(name, "#888888")) for name, count in top_langs],
    }


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def svg_header(updated_str: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="114" viewBox="0 0 800 114" role="img" aria-label="Divyanshu Kumar — AI/ML Engineer Header">
  <defs>
    <style>
      .mono {{ font-family: {FONT}; }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
      .cursor {{ animation: blink 1.1s step-end infinite; }}
    </style>
  </defs>
  <rect width="800" height="114" fill="{BG}"/>
  <rect x="0.5" y="0.5" width="799" height="113" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <!-- Top terminal chrome bar -->
  <line x1="0" y1="26" x2="800" y2="26" stroke="{BORDER}" stroke-width="1"/>
  <rect x="12" y="9" width="8" height="8" fill="{ACCENT}"/>
  <rect x="26" y="9" width="8" height="8" fill="#ffa657"/>
  <rect x="40" y="9" width="8" height="8" fill="#3a3a3a"/>
  <text x="60" y="17" class="mono" font-size="11" fill="{MUTED}">divyanshu@github:~$ whoami --profile</text>
  <text x="786" y="17" text-anchor="end" class="mono" font-size="10" fill="{DIM}">SYNCED {esc(updated_str)}</text>

  <!-- Main identity -->
  <text x="20" y="68" class="mono" font-size="31" font-weight="700" letter-spacing="2" fill="{TEXT}">DIVYANSHU KUMAR</text>
  <rect x="342" y="45" width="12" height="25" fill="{ACCENT}" class="cursor"/>

  <!-- Status box (sharp 0px corners) -->
  <rect x="576" y="41" width="204" height="26" fill="#0e1406" stroke="{ACCENT}" stroke-width="1"/>
  <rect x="586" y="51" width="6" height="6" fill="{ACCENT}"/>
  <text x="600" y="58" class="mono" font-size="10.5" font-weight="600" letter-spacing="0.6" fill="{ACCENT}">OPEN TO AI/ML ROLES</text>

  <!-- Subtitle -->
  <text x="20" y="94" class="mono" font-size="11.5" fill="{MUTED}">AI/ML Engineer  ·  <tspan fill="#ffa657">LLMs, RAG &amp; Agentic AI</tspan>  ·  <tspan fill="{TEXT}">Python &amp; C++</tspan></text>
</svg>
"""


def build_ascii_tspans(portrait: dict, x_start: float, y_start: float, char_w: float, line_h: float) -> str:
    """Group consecutive chars with same color into compact <tspan> runs."""
    lines_svg = []
    for r_idx, row in enumerate(portrait["data"]):
        text = row["t"]
        colors = row["c"]
        y = y_start + r_idx * line_h
        runs = []
        i = 0
        n = len(text)
        while i < n:
            col = colors[i]
            if not col or text[i] == " ":
                i += 1
                continue
            start = i
            while i < n and colors[i] == col and text[i] != " ":
                i += 1
            seg = esc(text[start:i])
            x = x_start + start * char_w
            runs.append(f'<tspan x="{x:.1f}" fill="{col}">{seg}</tspan>')
        if runs:
            lines_svg.append(f'    <text y="{y:.1f}" xml:space="preserve">{"".join(runs)}</text>')
    return "\n".join(lines_svg)


def svg_profile_card(metrics: dict, portrait: dict) -> str:
    # Layout matching gitascii.json: left ascii-art (292px) + 16px gap + right terminal-info (492px) = 800px
    # Portrait is 58 cols x 34 rows -> inside 292x304 box (below 24px title bar -> 280px height)
    char_w = 4.65
    line_h = 7.65
    ascii_w = portrait["cols"] * char_w
    ascii_h = portrait["rows"] * line_h
    x_pad = (292 - ascii_w) / 2
    y_pad = 24 + (280 - ascii_h) / 2 + 6.5

    ascii_body = build_ascii_tspans(portrait, x_pad, y_pad, char_w, line_h)

    contrib_fmt = f"{metrics['total_contributions']:,}"
    max_date_short = ""
    if metrics["max_day_date"]:
        try:
            d = dt.date.fromisoformat(metrics["max_day_date"])
            max_date_short = d.strftime("%b %d").upper()
        except ValueError:
            max_date_short = metrics["max_day_date"]

    # Right panel rows
    info_rows = [
        ("focus", "LLM Systems · RAG · Agentic AI · Deep Learning", TEXT),
        ("stack", "Python · C++ · PyTorch · FastAPI · LangGraph", TEXT),
        ("infra", "AWS Bedrock · Transcribe · SQS · Redis · Docker", TEXT),
        ("arch", "Async AI Pipelines · Tool-Calling Agents · Eval", TEXT),
        ("edu", "B.Tech CSE '27 · KIET Group of Institutions", TEXT),
        ("awards", "1st Runner-up · INNOVICON 3.0 (BVCOE Delhi)", TEXT),
        ("", "1st Place · INNOTECH 2024 (Dept. Level)", MUTED),
    ]

    rows_svg = []
    ry = 86
    for key, val, vcol in info_rows:
        if key:
            rows_svg.append(
                f'  <text x="328" y="{ry}" class="mono" font-size="11.5" fill="{ACCENT}">{esc(key):<7}</text>'
                f'<text x="386" y="{ry}" class="mono" font-size="11.5" fill="{DIM}">::</text>'
                f'<text x="408" y="{ry}" class="mono" font-size="11.5" fill="{vcol}">{esc(val)}</text>'
            )
        else:
            rows_svg.append(
                f'  <text x="386" y="{ry}" class="mono" font-size="11.5" fill="{DIM}">::</text>'
                f'<text x="408" y="{ry}" class="mono" font-size="11.5" fill="{vcol}">{esc(val)}</text>'
            )
        ry += 22

    rows_block = "\n".join(rows_svg)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="304" viewBox="0 0 800 304" role="img" aria-label="ASCII Portrait and Terminal Info">
  <defs>
    <style>
      .mono {{ font-family: {FONT}; }}
    </style>
  </defs>
  <rect width="800" height="304" fill="{BG}"/>

  <!-- Left panel: ASCII Portrait -->
  <rect x="0.5" y="0.5" width="291" height="303" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="1" y="1" width="290" height="23" fill="{SURFACE}"/>
  <line x1="0" y1="24" x2="292" y2="24" stroke="{BORDER}" stroke-width="1"/>
  <text x="10" y="16" class="mono" font-size="10" fill="{MUTED}">[ASCII // PORTRAIT]</text>
  <text x="282" y="16" text-anchor="end" class="mono" font-size="9.5" fill="{DIM}">58x34</text>
  <g class="mono" font-size="7.8">
{ascii_body}
  </g>

  <!-- Right panel: Terminal Info -->
  <rect x="308.5" y="0.5" width="491" height="303" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <line x1="308" y1="24" x2="800" y2="24" stroke="{BORDER}" stroke-width="1"/>
  <text x="320" y="16" class="mono" font-size="10" fill="{MUTED}">[TERMINAL // INFO]</text>
  <text x="788" y="16" text-anchor="end" class="mono" font-size="9.5" fill="{DIM}">zsh · utf-8</text>

  <text x="328" y="52" class="mono" font-size="14" font-weight="700" fill="{ACCENT}">divyanshu<tspan fill="{DIM}">@</tspan><tspan fill="{TEXT}">iamdivyanshukumar</tspan></text>
  <line x1="328" y1="64" x2="780" y2="64" stroke="{BORDER_BRIGHT}" stroke-width="1" stroke-dasharray="3,3"/>

{rows_block}

  <!-- Bottom Live Stats Strip -->
  <line x1="328" y1="234" x2="780" y2="234" stroke="{BORDER}" stroke-width="1"/>

  <text x="328" y="258" class="mono" font-size="9.5" fill="{MUTED}">CONTRIB (12M)</text>
  <text x="328" y="282" class="mono" font-size="19" font-weight="700" fill="#ffa657">{esc(contrib_fmt)}</text>

  <line x1="450" y1="244" x2="450" y2="288" stroke="{BORDER}" stroke-width="1"/>
  <text x="466" y="258" class="mono" font-size="9.5" fill="{MUTED}">STREAK</text>
  <text x="466" y="282" class="mono" font-size="19" font-weight="700" fill="{ACCENT}">{metrics['current_streak']}d</text>

  <line x1="556" y1="244" x2="556" y2="288" stroke="{BORDER}" stroke-width="1"/>
  <text x="572" y="258" class="mono" font-size="9.5" fill="{MUTED}">ACTIVE DAYS</text>
  <text x="572" y="282" class="mono" font-size="19" font-weight="700" fill="{TEXT}">{metrics['active_days']}</text>

  <line x1="668" y1="244" x2="668" y2="288" stroke="{BORDER}" stroke-width="1"/>
  <text x="684" y="258" class="mono" font-size="9.5" fill="{MUTED}">PEAK ({esc(max_date_short)})</text>
  <text x="684" y="282" class="mono" font-size="19" font-weight="700" fill="{TEXT}">{metrics['max_day_count']}</text>
</svg>
"""


def svg_languages_stack(metrics: dict) -> str:
    # Left panel: 536px (matches gitascii.json languages widget width)
    # Gap: 16px
    # Right panel: 248px (matches gitascii.json tech-stack widget ~240px)
    langs = metrics["top_langs"]
    total_repos = max(1, metrics["total_repos"])

    # Override colors subtly to stay coherent on dark obsidian
    color_map = {
        "Python": "#c5ff4a",
        "Jupyter Notebook": "#ffa657",
        "HTML": "#e06c58",
        "CSS": "#8b7cf6",
        "JavaScript": "#f2d65b",
        "TypeScript": "#58a6ff",
        "Dockerfile": "#6cb6ff",
    }

    # Stacked proportional bar across top 5
    bar_x, bar_y, bar_w, bar_h = 20, 44, 496, 12
    total_lang_hits = sum(cnt for _, cnt, _ in langs) or 1
    segs = []
    cur_x = bar_x
    for idx, (name, cnt, raw_col) in enumerate(langs):
        col = color_map.get(name, raw_col)
        seg_w = (bar_x + bar_w - cur_x) if idx == len(langs) - 1 else round(bar_w * cnt / total_lang_hits, 2)
        if seg_w > 0:
            segs.append(f'  <rect x="{cur_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{col}"/>')
        cur_x += seg_w

    # 2-column grid of language rows
    lang_rows = []
    for idx, (name, cnt, raw_col) in enumerate(langs):
        col = color_map.get(name, raw_col)
        pct = cnt / total_repos * 100
        cx = 20 + (idx % 2) * 254
        cy = 82 + (idx // 2) * 32
        disp_name = "Jupyter NB" if name == "Jupyter Notebook" else name
        lang_rows.append(
            f'  <rect x="{cx}" y="{cy - 9}" width="8" height="8" fill="{col}"/>'
            f'  <text x="{cx + 16}" y="{cy - 1}" class="mono" font-size="11.5" fill="{TEXT}">{esc(disp_name)}</text>'
            f'  <text x="{cx + 238}" y="{cy - 1}" text-anchor="end" class="mono" font-size="10.5" fill="{MUTED}">{cnt}/{total_repos} ({pct:.0f}%)</text>'
            f'  <rect x="{cx}" y="{cy + 6}" width="238" height="3" fill="#1a1a1a"/>'
            f'  <rect x="{cx}" y="{cy + 6}" width="{max(2, round(238 * cnt / total_repos))}" height="3" fill="{col}"/>'
        )

    # Right panel: 4x2 Tech Matrix (matches gitascii.json perLine: 4)
    tiles = [
        ("PY", "Python", "#c5ff4a"),
        ("C++", "C++", "#7aa2f7"),
        ("PT", "PyTorch", "#ffa657"),
        ("TF", "Keras/TF", "#e06c58"),
        ("AWS", "Bedrock", "#ffa657"),
        ("RAG", "LangGraph", "#c5ff4a"),
        ("SQL", "Postgres", "#58a6ff"),
        ("DKR", "Docker", "#a5b4fc"),
    ]
    tiles_svg = []
    tw, th, gap = 50, 56, 8
    tx0, ty0 = 564, 44
    for i, (code, label, col) in enumerate(tiles):
        tx = tx0 + (i % 4) * (tw + gap)
        ty = ty0 + (i // 4) * (th + gap)
        tiles_svg.append(
            f'  <rect x="{tx}" y="{ty}" width="{tw}" height="{th}" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
            f'  <rect x="{tx}" y="{ty}" width="{tw}" height="2" fill="{col}"/>'
            f'  <text x="{tx + tw/2:.0f}" y="{ty + 28}" text-anchor="middle" class="mono" font-size="13" font-weight="700" fill="{col}">{esc(code)}</text>'
            f'  <text x="{tx + tw/2:.0f}" y="{ty + 46}" text-anchor="middle" class="mono" font-size="7.8" fill="{MUTED}">{esc(label)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="176" viewBox="0 0 800 176" role="img" aria-label="Languages and Tech Matrix">
  <defs>
    <style>
      .mono {{ font-family: {FONT}; }}
    </style>
  </defs>
  <rect width="800" height="176" fill="{BG}"/>

  <!-- Left panel: Languages -->
  <rect x="0.5" y="0.5" width="535" height="175" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <line x1="0" y1="24" x2="536" y2="24" stroke="{BORDER}" stroke-width="1"/>
  <text x="12" y="16" class="mono" font-size="10" fill="{MUTED}">[LANGUAGES // BY REPO PRESENCE]</text>
  <text x="524" y="16" text-anchor="end" class="mono" font-size="9.5" fill="{DIM}">{metrics['public_repos']} PUB · {total_repos} TOTAL · {metrics['total_stars']} ★</text>

{chr(10).join(segs)}
{chr(10).join(lang_rows)}

  <!-- Right panel: Tech Matrix -->
  <rect x="552.5" y="0.5" width="247" height="175" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <line x1="552" y1="24" x2="800" y2="24" stroke="{BORDER}" stroke-width="1"/>
  <text x="564" y="16" class="mono" font-size="10" fill="{MUTED}">[TECH // CORE]</text>
  <text x="788" y="16" text-anchor="end" class="mono" font-size="9.5" fill="{DIM}">8/8</text>
{chr(10).join(tiles_svg)}
</svg>
"""


def heat_level(count: int, max_nonzero: int) -> int:
    if count <= 0:
        return 0
    # Log-ish / percentile thresholds so normal days glow nicely without a 263-commit day washing out everything
    if count <= 2:
        return 1
    if count <= 8:
        return 2
    if count <= 25:
        return 3
    return 4


def svg_heatmap(metrics: dict) -> str:
    weeks = metrics["weeks"]
    n_weeks = len(weeks)
    cell = 11.2
    gap = 2.6
    grid_w = n_weeks * (cell + gap) - gap
    x0 = (800 - grid_w) / 2 + 12  # slight right shift for MON/WED/FRI labels
    y0 = 64

    all_nonzero = [
        d["contributionCount"]
        for w in weeks
        for d in w["contributionDays"]
        if d["contributionCount"] > 0
    ]
    max_nz = max(all_nonzero) if all_nonzero else 1

    # Month labels (placed on first week that starts a new month)
    month_labels = []
    last_month = None
    for wi, w in enumerate(weeks):
        if not w["contributionDays"]:
            continue
        first_date = w["contributionDays"][0]["date"]
        try:
            d = dt.date.fromisoformat(first_date)
        except ValueError:
            continue
        if d.month != last_month and wi < n_weeks - 1:
            if wi == 0 and n_weeks > 3:
                d2 = dt.date.fromisoformat(weeks[2]["contributionDays"][0]["date"])
                if d2.month != d.month:
                    last_month = d.month
                    continue
            mx = x0 + wi * (cell + gap)
            month_labels.append(
                f'  <text x="{mx:.1f}" y="{y0 - 9}" class="mono" font-size="9.5" fill="{MUTED}">{d.strftime("%b").upper()}</text>'
            )
            last_month = d.month

    # Day labels
    day_labels = []
    for row_idx, label in [(1, "MON"), (3, "WED"), (5, "FRI")]:
        dy = y0 + row_idx * (cell + gap) + cell - 1.5
        day_labels.append(
            f'  <text x="{x0 - 8:.1f}" y="{dy:.1f}" text-anchor="end" class="mono" font-size="8.5" fill="{DIM}">{label}</text>'
        )

    # Grid cells
    cells_svg = []
    for wi, w in enumerate(weeks):
        for day in w["contributionDays"]:
            try:
                dow = dt.date.fromisoformat(day["date"]).weekday()  # Mon=0..Sun=6
                # GitHub calendar starts on Sunday (row 0)
                row_idx = (dow + 1) % 7
            except ValueError:
                continue
            cnt = day["contributionCount"]
            lvl = heat_level(cnt, max_nz)
            cx = x0 + wi * (cell + gap)
            cy = y0 + row_idx * (cell + gap)
            fill = HEAT[lvl]
            stroke = f' stroke="#222222" stroke-width="0.5"' if lvl == 0 else ""
            cells_svg.append(
                f'  <rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" fill="{fill}"{stroke}>'
                f'<title>{esc(day["date"])}: {cnt} contributions</title></rect>'
            )

    # Legend (sharp squares)
    lx = 668
    ly = 181
    legend = [f'  <text x="{lx - 8}" y="{ly + 9}" text-anchor="end" class="mono" font-size="9" fill="{DIM}">LESS</text>']
    for i, col in enumerate(HEAT):
        legend.append(f'  <rect x="{lx + i * 14}" y="{ly}" width="10" height="10" fill="{col}" stroke="#222222" stroke-width="0.5"/>')
    legend.append(f'  <text x="{lx + 5 * 14 + 4}" y="{ly + 9}" class="mono" font-size="9" fill="{DIM}">MORE</text>')

    contrib_fmt = f"{metrics['total_contributions']:,}"
    date_start = weeks[0]["contributionDays"][0]["date"] if weeks and weeks[0]["contributionDays"] else ""
    date_end = weeks[-1]["contributionDays"][-1]["date"] if weeks and weeks[-1]["contributionDays"] else ""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="214" viewBox="0 0 800 214" role="img" aria-label="GitHub Contribution Heatmap">
  <defs>
    <style>
      .mono {{ font-family: {FONT}; }}
    </style>
  </defs>
  <rect width="800" height="214" fill="{BG}"/>
  <rect x="0.5" y="0.5" width="799" height="213" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <line x1="0" y1="24" x2="800" y2="24" stroke="{BORDER}" stroke-width="1"/>
  <text x="12" y="16" class="mono" font-size="10" fill="{MUTED}">[HEATMAP // CONTRIBUTIONS]</text>
  <text x="788" y="16" text-anchor="end" class="mono" font-size="9.5" fill="{DIM}">{esc(date_start)} → {esc(date_end)}</text>

  <text x="20" y="42" class="mono" font-size="11" fill="{TEXT}"><tspan fill="#ffa657" font-weight="700">{esc(contrib_fmt)}</tspan> contributions in the last year</text>
  <text x="780" y="42" text-anchor="end" class="mono" font-size="10" fill="{MUTED}">LONGEST STREAK <tspan fill="{ACCENT}" font-weight="700">{metrics['longest_streak']}D</tspan>  ·  CURRENT <tspan fill="{ACCENT}" font-weight="700">{metrics['current_streak']}D</tspan>  ·  PEAK <tspan fill="#ffa657" font-weight="700">{metrics['max_day_count']}/DAY</tspan></text>

{chr(10).join(month_labels)}
{chr(10).join(day_labels)}
{chr(10).join(cells_svg)}

  <line x1="20" y1="168" x2="780" y2="168" stroke="{BORDER}" stroke-width="1"/>
  <text x="20" y="190" class="mono" font-size="9.5" fill="{MUTED}">ACTIVE: <tspan fill="{TEXT}">{metrics['active_days']}/{metrics['total_days']} DAYS</tspan>  ·  REPOS: <tspan fill="{TEXT}">{metrics['public_repos']} PUB</tspan>  ·  STARS: <tspan fill="{TEXT}">{metrics['total_stars']}</tspan></text>
{chr(10).join(legend)}
</svg>
"""


def svg_footer() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="40" viewBox="0 0 800 40" role="img" aria-label="Footer">
  <defs>
    <style>
      .mono {{ font-family: {FONT}; }}
    </style>
  </defs>
  <rect width="800" height="40" fill="{BG}"/>
  <rect x="0.5" y="0.5" width="799" height="39" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <text x="16" y="24" class="mono" font-size="10.5" fill="{ACCENT}">EOF</text>
  <text x="44" y="24" class="mono" font-size="10.5" fill="{DIM}">//</text>
  <text x="64" y="24" class="mono" font-size="10.5" fill="{MUTED}">github.com/{esc(USERNAME)}  ·  obsidian #060606  ·  lime #c5ff4a  ·  amber #ffa657</text>
  <text x="784" y="24" text-anchor="end" class="mono" font-size="10" fill="{DIM}">EXIT 0</text>
</svg>
"""


def read_existing_total() -> int:
    """Safeguard: prevent a token without private-repo scope from downgrading the heatmap."""
    p = ASSETS / "metrics_cache.json"
    if p.exists():
        try:
            return int(json.loads(p.read_text(encoding="utf-8")).get("total_contributions", 0))
        except Exception:
            return 0
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="Path to saved GitHub GraphQL JSON response")
    parser.add_argument("--fetch", action="store_true", help="Fetch live data from GitHub GraphQL API")
    parser.add_argument("--force", action="store_true", help="Allow overwriting even if contribution count dropped")
    args = parser.parse_args()

    if args.input:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    elif args.fetch:
        token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            print("ERROR: Set PROFILE_TOKEN or GITHUB_TOKEN to use --fetch", file=sys.stderr)
            return 1
        data = fetch_github_stats(token)
    else:
        print("ERROR: Provide --input <file> or --fetch", file=sys.stderr)
        return 1

    metrics = compute_metrics(data)
    prev_total = read_existing_total()
    has_profile_token = bool(os.environ.get("PROFILE_TOKEN"))

    if args.fetch and not args.force and not has_profile_token and metrics["total_contributions"] < prev_total:
        print(
            f"SKIP: fetched total ({metrics['total_contributions']}) < cached ({prev_total}) "
            f"without PROFILE_TOKEN. Add a PROFILE_TOKEN secret (read:user) to include private contributions."
        )
        return 0

    ASSETS.mkdir(parents=True, exist_ok=True)
    portrait_path = ASSETS / "ascii_portrait.json"
    portrait = json.loads(portrait_path.read_text(encoding="utf-8"))
    updated_str = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    (ASSETS / "header.svg").write_text(svg_header(updated_str), encoding="utf-8")
    (ASSETS / "profile-card.svg").write_text(svg_profile_card(metrics, portrait), encoding="utf-8")
    (ASSETS / "languages-stack.svg").write_text(svg_languages_stack(metrics), encoding="utf-8")
    (ASSETS / "heatmap.svg").write_text(svg_heatmap(metrics), encoding="utf-8")
    (ASSETS / "footer.svg").write_text(svg_footer(), encoding="utf-8")

    (ASSETS / "metrics_cache.json").write_text(
        json.dumps(
            {
                "updated": updated_str,
                "total_contributions": metrics["total_contributions"],
                "restricted": metrics["restricted"],
                "current_streak": metrics["current_streak"],
                "longest_streak": metrics["longest_streak"],
                "active_days": metrics["active_days"],
                "total_repos": metrics["total_repos"],
                "public_repos": metrics["public_repos"],
                "total_stars": metrics["total_stars"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # Bump cache-buster query string in README.md so GitHub renders fresh SVGs immediately
    readme_path = ROOT / "README.md"
    if readme_path.exists():
        readme_txt = readme_path.read_text(encoding="utf-8")
        bust = str(int(time.time()))
        new_readme = re.sub(r"(\.\/assets\/[a-z-]+\.svg)(?:\?v=\d+)?", rf"?v={bust}", readme_txt)
        if new_readme != readme_txt:
            readme_path.write_text(new_readme, encoding="utf-8")

    print(
        f"Generated 5 SVGs for @{USERNAME}: "
        f"{metrics['total_contributions']} contribs, "
        f"{metrics['current_streak']}d streak, "
        f"{metrics['total_repos']} repos ({metrics['public_repos']} public)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
