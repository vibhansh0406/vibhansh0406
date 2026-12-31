#!/usr/bin/env python3
"""
VEDA LAB // Editorial Motion-Graphics Profile SVG Generator

Visual system extracted directly from https://vedalab.pages.dev/:
  - Warm drafting paper:   #f7f6f1  (20px dot-matrix #4a453c40, hairline rules #c8c7bf)
  - Dark drafting board:   #171f24  (24px blueprint grid #accade0b, dots #a5c4d255)
  - Ink black footer:      #141412  (rules #4e4e4b, paper ink #f7f6f1)
  - Signal orange accent:  #f44610 / #eb5521  (warm dark tint #ffb478 / #ffd098)
  - CampusOne cobalt blue: #354ee4  (warm dark tint #8da6ff / #a3ccff)
  - Archive print cards:   #e2e0d9 (stone) & #e0e5f0 (slate tint)

Generates 9 pure-CSS + SMIL animated SVGs that render natively inside GitHub READMEs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
SNAPSHOT_PATH = ROOT / "data" / "profile_snapshot.json"

USERNAME = "vibhansh0406"
GRAPHQL_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    createdAt
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            weekday
          }
        }
      }
    }
    repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
        description
        pushedAt
        primaryLanguage { name color }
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

# VEDA LAB Typography (mirrors Geist / Swiss neo-grotesque)
FONT_SANS = "'Geist', 'Inter', 'Helvetica Neue', Arial, -apple-system, BlinkMacSystemFont, sans-serif"
FONT_MONO = "'Geist Mono', 'JetBrains Mono', 'SF Mono', ui-monospace, 'Cascadia Code', monospace"

# Exact Tokens from vedalab.pages.dev
PAPER = "#f7f6f1"
PAPER_ALT = "#f2f0e8"
STONE = "#e2e0d9"
SLATE_PRINT = "#e0e5f0"
RULE_LIGHT = "#c8c7bf"
INK = "#141412"
INK_SOFT = "#1c1d19"
DIM = "#514f49"
DIM_LIGHT = "#78756d"

GRAPHITE = "#171f24"
GRAPHITE_DEEP = "#131b20"
RULE_DARK = "#4e4e4b"
CREAM = "#fff6e8"
CREAM_SOFT = "#dad9df"
FOOTER_MUTED = "#c5c3bd"

ORANGE = "#f44610"
ORANGE_ALT = "#eb5521"
ORANGE_DEEP = "#c43508"
ORANGE_DARK = "#962805"
ORANGE_LIT = "#ff7338"
ORANGE_SOFT = "#ffb478"
ORANGE_CTA = "#ffbc84"
PEACH = "#ffcaad"
CART_CREAM_A = "#f5f2df"
CART_CREAM_B = "#ddd7bf"

COBALT = "#354ee4"
COBALT_DEEP = "#1737b5"
COBALT_DARK = "#112887"
COBALT_LIGHT = "#8da6ff"
COBALT_EYE = "#a3ccff"
COBALT_CTA = "#b1d7ff"

LANG_PALETTE = {
    "Kotlin": "#f44610",
    "PLpgSQL": "#8da6ff",
    "Python": "#ffb478",
    "HTML": "#e0e5f0",
    "JavaScript": "#ffd098",
    "TypeScript": "#5f84ff",
    "CSS": "#c5c3bd",
    "Shell": "#d97745",
}


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def fetch_graphql(token: str) -> dict[str, Any]:
    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "veda-lab-profile-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data


def load_data(data_path: Path | None) -> dict[str, Any]:
    if data_path is not None:
        return json.loads(data_path.read_text(encoding="utf-8"))

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        try:
            fresh = fetch_graphql(token)
            SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
            SNAPSHOT_PATH.write_text(json.dumps(fresh, indent=2), encoding="utf-8")
            print("Fetched live GitHub GraphQL data and updated snapshot.")
            return fresh
        except Exception as exc:
            print(f"Warning: live GraphQL fetch failed ({exc}); falling back to snapshot.")

    if SNAPSHOT_PATH.exists():
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    raise FileNotFoundError("No profile data available. Set GH_TOKEN or pass --data.")


def compute_metrics(raw: dict[str, Any]) -> dict[str, Any]:
    user = raw["data"]["user"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    best_day = max(days, key=lambda d: d["contributionCount"]) if days else {"contributionCount": 0, "date": "—"}

    longest = 0
    run = 0
    for d in days:
        if d["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    current = 0
    started = False
    for d in reversed(days):
        if d["contributionCount"] > 0:
            current += 1
            started = True
        elif not started:
            continue
        else:
            break

    weekly_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]

    lang_totals: dict[str, dict[str, Any]] = {}
    total_stars = 0
    repos_by_name: dict[str, dict[str, Any]] = {}
    for repo in user["repositories"]["nodes"]:
        total_stars += repo.get("stargazerCount", 0)
        repos_by_name[repo["name"]] = repo
        for edge in repo.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            color = LANG_PALETTE.get(name, "#c5c3bd")
            size = int(edge["size"])
            if name not in lang_totals:
                lang_totals[name] = {"name": name, "color": color, "bytes": 0}
            lang_totals[name]["bytes"] += size

    total_bytes = sum(v["bytes"] for v in lang_totals.values()) or 1
    top_langs = sorted(lang_totals.values(), key=lambda x: x["bytes"], reverse=True)
    for item in top_langs:
        item["pct"] = item["bytes"] / total_bytes * 100.0

    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    now_ist = dt.datetime.now(ist)
    updated_label = now_ist.strftime("%d %b %Y").upper()

    try:
        peak_date_str = dt.date.fromisoformat(best_day["date"]).strftime("%b %d")
    except Exception:
        peak_date_str = best_day["date"]

    return {
        "login": user["login"],
        "followers": user["followers"]["totalCount"],
        "total_contributions": cal["totalContributions"],
        "total_commits": cc["totalCommitContributions"],
        "total_prs": cc["totalPullRequestContributions"],
        "total_issues": cc["totalIssueContributions"],
        "restricted": cc.get("restrictedContributionsCount", 0),
        "repo_count": user["repositories"]["totalCount"],
        "total_stars": total_stars,
        "active_days": active_days,
        "longest_streak": longest,
        "current_streak": current,
        "best_day_count": best_day["contributionCount"],
        "best_day_date": peak_date_str,
        "weeks": weeks,
        "weekly_totals": weekly_totals,
        "top_langs": top_langs,
        "repos_by_name": repos_by_name,
        "updated_label": updated_label,
        "year": now_ist.year,
    }


def smooth_path(points: list[tuple[float, float]]) -> str:
    if not points:
        return ""
    if len(points) == 1:
        return f"M {points[0][0]:.2f} {points[0][1]:.2f}"
    parts = [f"M {points[0][0]:.2f} {points[0][1]:.2f}"]
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else p2
        t = 0.22
        cp1x = p1[0] + (p2[0] - p0[0]) * t
        cp1y = p1[1] + (p2[1] - p0[1]) * t
        cp2x = p2[0] - (p3[0] - p1[0]) * t
        cp2y = p2[1] - (p3[1] - p1[1]) * t
        parts.append(f"C {cp1x:.2f} {cp1y:.2f}, {cp2x:.2f} {cp2y:.2f}, {p2[0]:.2f} {p2[1]:.2f}")
    return " ".join(parts)


def paper_pattern(pid: str = "paperDots") -> str:
    return f'''<pattern id="{pid}" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="10" cy="10" r="0.85" fill="#4a453c" fill-opacity="0.25"/>
    </pattern>'''


def draft_grid_pattern(pid: str = "draftGrid") -> str:
    return f'''<pattern id="{pid}_minor" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#accade" stroke-opacity="0.065" stroke-width="1"/>
    </pattern>
    <pattern id="{pid}" width="96" height="96" patternUnits="userSpaceOnUse">
      <rect width="96" height="96" fill="url(#{pid}_minor)"/>
      <circle cx="0" cy="0" r="1.4" fill="#a5c4d2" fill-opacity="0.34"/>
      <circle cx="96" cy="0" r="1.4" fill="#a5c4d2" fill-opacity="0.34"/>
      <circle cx="0" cy="96" r="1.4" fill="#a5c4d2" fill-opacity="0.34"/>
      <circle cx="96" cy="96" r="1.4" fill="#a5c4d2" fill-opacity="0.34"/>
    </pattern>'''


def crosshair(x: float, y: float, color: str = "#8f8b81", opacity: float = 0.55) -> str:
    return (
        f'<g stroke="{color}" stroke-opacity="{opacity}" stroke-width="1.2">'
        f'<line x1="{x - 6}" y1="{y}" x2="{x + 6}" y2="{y}"/>'
        f'<line x1="{x}" y1="{y - 6}" x2="{x}" y2="{y + 6}"/>'
        f'</g>'
    )


def build_keycaps() -> str:
    """Isometric mechanical keycaps on the orange workstation keyboard tray."""
    keys_svg = []
    rows = [
        # (count, row_t, color_map)
        (11, 0.14, {0: ORANGE_ALT, 10: INK_SOFT}),
        (11, 0.37, {9: ORANGE_ALT, 10: INK_SOFT}),
        (10, 0.60, {0: INK_SOFT, 8: ORANGE_ALT, 9: INK_SOFT}),
        (8,  0.83, {0: INK_SOFT, 1: INK_SOFT, 2: "#eceae1", 3: "#eceae1", 4: "#eceae1", 5: "#eceae1", 6: INK_SOFT, 7: ORANGE_ALT}),
    ]
    # Parallelogram corners of keyboard deck (in workstation local coords)
    # Top-left, Top-right, Bottom-left, Bottom-right
    tl = (-104.0, 48.0)
    tr = (34.0, 74.0)
    bl = (-142.0, 82.0)
    br = (-2.0, 110.0)

    def bilerp(u: float, v: float) -> tuple[float, float]:
        tx = tl[0] + (tr[0] - tl[0]) * u
        ty = tl[1] + (tr[1] - tl[1]) * u
        bx = bl[0] + (br[0] - bl[0]) * u
        by = bl[1] + (br[1] - bl[1]) * u
        return tx + (bx - tx) * v, ty + (by - ty) * v

    for count, v0, cmap in rows:
        v1 = v0 + 0.17
        for i in range(count):
            # Wider spacebar feel on bottom row
            if count == 8 and i == 2:
                u0, u1 = 0.24, 0.68
            elif count == 8 and i in (3, 4, 5):
                continue
            elif count == 8 and i > 5:
                u0 = 0.70 + (i - 6) * 0.145
                u1 = u0 + 0.125
            elif count == 8:
                u0 = 0.01 + i * 0.11
                u1 = u0 + 0.095
            else:
                step = 0.98 / count
                u0 = 0.01 + i * step
                u1 = u0 + step * 0.84

            fill = cmap.get(i, "#f7f5ee")
            side = "#b5b2a8" if fill.startswith("#f") or fill.startswith("#e") else ("#0d0d0c" if fill == INK_SOFT else "#a82d06")
            p0 = bilerp(u0, v0)
            p1 = bilerp(u1, v0)
            p2 = bilerp(u1, v1)
            p3 = bilerp(u0, v1)
            # Subtle raised cap skirt
            h = 4.2
            skirt = (
                f"{p3[0]:.1f},{p3[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} "
                f"{p2[0]:.1f},{p2[1] + h:.1f} {p3[0]:.1f},{p3[1] + h:.1f}"
            )
            rside = (
                f"{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} "
                f"{p2[0]:.1f},{p2[1] + h:.1f} {p1[0]:.1f},{p1[1] + h:.1f}"
            )
            top = f"{p0[0]:.1f},{p0[1] - 1:.1f} {p1[0]:.1f},{p1[1] - 1:.1f} {p2[0]:.1f},{p2[1] - 1:.1f} {p3[0]:.1f},{p3[1] - 1:.1f}"
            keys_svg.append(
                f'<polygon points="{skirt}" fill="{side}"/>'
                f'<polygon points="{rside}" fill="{side}" opacity="0.82"/>'
                f'<polygon points="{top}" fill="{fill}" stroke="#141412" stroke-opacity="0.22" stroke-width="0.6"/>'
            )
    return "".join(keys_svg)


def pixel_folder_svg(cx: float, cy: float, scale: float = 1.0) -> str:
    """Exact crispEdges pixel-art orange folder icon from vedalab.pages.dev."""
    return f'''<g transform="translate({cx - 16 * scale:.1f}, {cy - 14 * scale:.1f}) scale({scale})" shape-rendering="crispEdges">
      <rect x="2" y="2" width="11" height="4" fill="#d54c16"/>
      <rect x="0" y="5" width="32" height="21" fill="#d54c16"/>
      <rect x="4" y="8" width="24" height="6" fill="#ffe7bf"/>
      <rect x="7" y="10" width="10" height="1.5" fill="#cd5419"/>
      <rect x="7" y="12.5" width="16" height="1.2" fill="#cd5419"/>
      <rect x="0" y="12" width="32" height="16" fill="#ff872f"/>
      <rect x="0" y="12" width="32" height="2.2" fill="#ffd39c"/>
      <rect x="0" y="26" width="32" height="2" fill="#a83308"/>
    </g>'''


def pixel_calendar_svg(cx: float, cy: float, scale: float = 1.0) -> str:
    """Tilted CampusOne cobalt pixel calendar icon with single orange accent square."""
    cells = []
    for r in range(3):
        for c in range(4):
            col = ORANGE if (r == 1 and c == 2) else "#e8efff"
            cells.append(f'<rect x="{5 + c * 5.8}" y="{11 + r * 5.2}" width="4" height="3.6" fill="{col}"/>')
    return f'''<g transform="translate({cx:.1f}, {cy:.1f}) rotate(-7) translate({-16 * scale:.1f}, {-14 * scale:.1f}) scale({scale})" shape-rendering="crispEdges">
      <rect x="0" y="3" width="32" height="25" rx="2" fill="{COBALT_DEEP}"/>
      <rect x="0" y="3" width="32" height="6" fill="#5e7cff"/>
      <rect x="7" y="0" width="4" height="5" fill="#b1d7ff"/>
      <rect x="21" y="0" width="4" height="5" fill="#b1d7ff"/>
      {"".join(cells)}
    </g>'''


# ---------------------------------------------------------------------------
# 1. HERO BANNER — LIGHT WARM PAPER (#f7f6f1) · 1200 x 520
# ---------------------------------------------------------------------------
def build_hero(m: dict[str, Any]) -> str:
    W, H = 1200, 520

    # Orthogonal PCB traces radiating around the orange workstation (centered ~x=845, y=250)
    traces = [
        ("t1", "M 676 198 L 626 198 L 598 226 L 516 226", "#b6b3a8", False, 0.0),
        ("t2", "M 676 214 L 634 214 L 606 242 L 494 242", ORANGE, True, 0.0),
        ("t3", "M 676 232 L 642 232 L 614 260 L 538 260", "#b6b3a8", False, 0.0),
        ("t4", "M 676 248 L 650 248 L 622 276 L 502 276", "#b6b3a8", False, 0.0),
        ("t5", "M 862 104 L 862 66 L 842 48 L 842 36", ORANGE, True, -1.8),
        ("t6", "M 878 108 L 878 72 L 862 56 L 862 42", "#b6b3a8", False, 0.0),
        ("t7", "M 846 112 L 846 76 L 826 56 L 826 42", "#b6b3a8", False, 0.0),
        ("t8", "M 1018 286 L 1068 286 L 1094 260 L 1164 260", "#b6b3a8", False, 0.0),
        ("t9", "M 1018 302 L 1076 302 L 1102 276 L 1178 276", "#b6b3a8", False, 0.0),
        ("t10", "M 946 376 L 946 424 L 972 450 L 1068 450", ORANGE, True, -3.1),
        ("t11", "M 930 380 L 930 434 L 952 456 L 1020 456", "#b6b3a8", False, 0.0),
        ("t12", "M 702 396 L 664 434 L 580 434", "#b6b3a8", False, 0.0),
        ("t13", "M 718 402 L 682 448 L 610 448", "#b6b3a8", False, 0.0),
    ]
    trace_defs = []
    trace_svg = []
    for tid, d, col, has_pulse, delay in traces:
        trace_defs.append(f'<path id="{tid}" d="{d}"/>')
        pts = d.split()
        ex, ey = float(pts[-2]), float(pts[-1])
        stroke_w = "1.5" if col == ORANGE else "1.1"
        node = (
            f'<circle cx="{ex:.0f}" cy="{ey:.0f}" r="3.8" fill="{ORANGE}"/>'
            if col == ORANGE
            else f'<circle cx="{ex:.0f}" cy="{ey:.0f}" r="3.2" fill="{PAPER}" stroke="#9b988e" stroke-width="1.2"/>'
        )
        pulse = ""
        if has_pulse:
            pulse = (
                f'<circle r="3.4" fill="{ORANGE}">'
                f'<animateMotion dur="3.8s" begin="{delay}s" repeatCount="indefinite"><mpath href="#{tid}"/></animateMotion>'
                f'</circle>'
                f'<circle r="6.5" fill="{ORANGE}" fill-opacity="0.24">'
                f'<animateMotion dur="3.8s" begin="{delay}s" repeatCount="indefinite"><mpath href="#{tid}"/></animateMotion>'
                f'</circle>'
            )
        trace_svg.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{stroke_w}" stroke-opacity="0.85"/>{node}{pulse}')

    # Vent slots on top and right side of orange retro CRT
    top_vents = []
    for i in range(13):
        t = i / 12.0
        x0 = 786 + t * 116
        y0 = 116 + t * 21
        top_vents.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x0 + 48:.1f}" y2="{y0 - 27:.1f}" stroke="#7d2204" stroke-width="3.2" stroke-linecap="round"/>')

    side_vents = []
    for i in range(10):
        x0 = 964 + i * 7.2
        y0 = 188 - i * 4.1
        side_vents.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x0:.1f}" y2="{y0 + 82:.1f}" stroke="#7d2204" stroke-width="2.6" stroke-linecap="round"/>')

    # Front grille vents under CRT screen
    front_vents = []
    for i in range(11):
        vx = 738 + i * 5.8
        vy = 297 + i * 1.1
        front_vents.append(f'<line x1="{vx:.1f}" y1="{vy:.1f}" x2="{vx:.1f}" y2="{vy + 14:.1f}" stroke="#7d2204" stroke-width="2.3" stroke-linecap="round"/>')

    # Corner screws around CRT bezel
    screws = [(724, 155), (924, 193), (724, 286), (924, 323)]
    screw_svg = "".join(
        f'<circle cx="{sx}" cy="{sy}" r="3.4" fill="#b8b4a8" stroke="#6c2005" stroke-width="1"/>'
        f'<line x1="{sx - 2}" y1="{sy - 1}" x2="{sx + 2}" y2="{sy + 1}" stroke="#514f49" stroke-width="0.9"/>'
        for sx, sy in screws
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="hClip">
      <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/>
    </clipPath>
    {paper_pattern("hPaper")}
    <radialGradient id="hWarmGlow" cx="72%" cy="54%" r="36%">
      <stop offset="0%" stop-color="#c1bbad" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#c1bbad" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="deskShadow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#141412" stop-opacity="0.22"/>
      <stop offset="65%" stop-color="#141412" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#141412" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="crtTop" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ff6a2b"/>
      <stop offset="100%" stop-color="{ORANGE}"/>
    </linearGradient>
    <linearGradient id="crtFront" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{ORANGE_LIT}"/>
      <stop offset="35%" stop-color="{ORANGE}"/>
      <stop offset="100%" stop-color="{ORANGE_DEEP}"/>
    </linearGradient>
    <linearGradient id="crtSide" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#dd3d0b"/>
      <stop offset="100%" stop-color="{ORANGE_DARK}"/>
    </linearGradient>
    <linearGradient id="crtScreen" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1b2226"/>
      <stop offset="65%" stop-color="#0f1315"/>
      <stop offset="100%" stop-color="#0a0c0d"/>
    </linearGradient>
    <linearGradient id="crtGlare" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.14"/>
      <stop offset="38%" stop-color="#ffffff" stop-opacity="0.02"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="kbTop" x1="0" y1="0" x2="1" y2="0.4">
      <stop offset="0%" stop-color="#ff6526"/>
      <stop offset="100%" stop-color="{ORANGE_ALT}"/>
    </linearGradient>
    <linearGradient id="scanLine" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffd098" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffd098" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#ffd098" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="screenClip">
      <polygon points="736,166 912,200 912,310 736,276"/>
    </clipPath>
    {"".join(trace_defs)}
  </defs>

  <style>
    .ws-float {{
      animation: wsFloat 6.2s ease-in-out infinite alternate;
    }}
    @keyframes wsFloat {{
      0%   {{ transform: translateY(0px); }}
      100% {{ transform: translateY(-7px); }}
    }}
    .screen-veda {{
      animation: svCycle 9s ease-in-out infinite;
    }}
    .screen-campus {{
      animation: scCycle 9s ease-in-out infinite;
    }}
    @keyframes svCycle {{
      0%, 44%  {{ opacity: 1; }}
      50%, 94% {{ opacity: 0; }}
      100%     {{ opacity: 1; }}
    }}
    @keyframes scCycle {{
      0%, 44%  {{ opacity: 0; }}
      50%, 94% {{ opacity: 1; }}
      100%     {{ opacity: 0; }}
    }}
    .blink-cur {{
      animation: bCur 1.05s step-end infinite;
    }}
    @keyframes bCur {{
      0%, 50%  {{ opacity: 1; }}
      51%, 100% {{ opacity: 0; }}
    }}
    .crt-scan {{
      animation: cScan 4.8s linear infinite;
    }}
    @keyframes cScan {{
      0%   {{ transform: translateY(145px); }}
      100% {{ transform: translateY(330px); }}
    }}
    .tab-veda {{
      animation: tabV 9s step-end infinite;
    }}
    .tab-campus {{
      animation: tabC 9s step-end infinite;
    }}
    .ul-slide {{
      animation: ulS 9s cubic-bezier(0.22, 1, 0.36, 1) infinite;
    }}
    @keyframes tabV {{
      0%, 47%  {{ fill: {INK}; }}
      48%, 100% {{ fill: {DIM_LIGHT}; }}
    }}
    @keyframes tabC {{
      0%, 47%  {{ fill: {DIM_LIGHT}; }}
      48%, 100% {{ fill: {INK}; }}
    }}
    @keyframes ulS {{
      0%, 45%  {{ transform: translateX(0px); width: 64px; fill: {ORANGE}; }}
      50%, 95% {{ transform: translateX(88px); width: 82px; fill: {COBALT}; }}
      100%     {{ transform: translateX(0px); width: 64px; fill: {ORANGE}; }}
    }}
    .led-pulse {{
      animation: ledP 2.2s ease-in-out infinite;
    }}
    @keyframes ledP {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.45; }}
    }}
    .ptr-float {{
      animation: ptrF 5.4s ease-in-out infinite alternate;
    }}
    @keyframes ptrF {{
      0%   {{ transform: translate(0px, 0px); }}
      100% {{ transform: translate(12px, -9px); }}
    }}
  </style>

  <g clip-path="url(#hClip)">
    <!-- Warm Paper Base + Dot Matrix -->
    <rect width="{W}" height="{H}" fill="{PAPER}"/>
    <rect width="{W}" height="{H}" fill="url(#hPaper)"/>
    <rect width="{W}" height="{H}" fill="url(#hWarmGlow)"/>

    <!-- PCB Routing Traces & Animated Signal Pulses -->
    {"".join(trace_svg)}

    <!-- Registration Crosshairs -->
    {crosshair(626, 98)}
    {crosshair(1110, 98)}
    {crosshair(626, 424)}
    {crosshair(1110, 424)}

    <!-- Top Navigation Masthead (exact vedalab.pages.dev rhythm) -->
    <g font-family="{FONT_SANS}" font-size="14" font-weight="550" letter-spacing="-0.2">
      <text x="56" y="48" fill="{INK}">Vibhansh Bamnia</text>
      <circle cx="202" cy="43.5" r="3" fill="{ORANGE}" class="led-pulse"/>
      <text x="212" y="48" font-family="{FONT_MONO}" font-size="10.5" fill="{DIM}" letter-spacing="0.5">vedalab.pages.dev</text>

      <text x="954" y="48" fill="{INK}" text-anchor="end">Work</text>
      <text x="1032" y="48" fill="{INK}" text-anchor="end">About</text>
      <text x="1116" y="48" fill="{INK}" text-anchor="end">Contact</text>
    </g>

    <!-- Left Editorial Stacked Wordmark -->
    <g font-family="{FONT_SANS}" font-weight="560" fill="{INK}" letter-spacing="-6.5">
      <text x="52" y="218" font-size="136">VEDA</text>
      <text x="52" y="336" font-size="136">LAB</text>
    </g>

    <!-- Tagline -->
    <g font-family="{FONT_SANS}" font-size="25" font-weight="460" fill="{INK_SOFT}" letter-spacing="-0.7">
      <text x="56" y="388">Independent AI research</text>
      <text x="56" y="419">and Android development.</text>
    </g>

    <!-- Subtle Signature Pointer Cursor (nod to .arrival cursors on vedalab.pages.dev) -->
    <g class="ptr-float" opacity="0.92">
      <path d="M 468 188 L 487 202 L 478 203 L 474 211 Z" fill="{ORANGE}" stroke="{PAPER}" stroke-width="1.4" stroke-linejoin="round"/>
    </g>

    <!-- Ground Contact Shadow -->
    <ellipse cx="836" cy="412" rx="196" ry="26" fill="url(#deskShadow)"/>

    <!-- 3D ISOMETRIC ORANGE RETRO WORKSTATION -->
    <g class="ws-float">
      <!-- Side Chassis Face (Right) -->
      <polygon points="944,180 1034,128 1034,296 944,352" fill="url(#crtSide)"/>
      <!-- Right Side Bottom Recess -->
      <polygon points="966,274 1020,242 1020,282 966,314" fill="#6b1d04" fill-opacity="0.45"/>

      <!-- Top Chassis Face -->
      <polygon points="708,136 804,84 1034,128 944,180" fill="url(#crtTop)"/>
      <!-- Subtle Chamfer Ridge -->
      <line x1="708" y1="136" x2="944" y2="180" stroke="#ffb085" stroke-width="1.4" stroke-opacity="0.7"/>
      <line x1="944" y1="180" x2="1034" y2="128" stroke="#ff9666" stroke-width="1" stroke-opacity="0.45"/>

      <!-- Vent Slots (Top + Right) -->
      {"".join(top_vents)}
      {"".join(side_vents)}

      <!-- Front CRT Housing Face -->
      <polygon points="708,136 944,180 944,352 708,306" fill="url(#crtFront)"/>
      <!-- Inner Bezel Inset -->
      <polygon points="722,150 930,189 930,328 722,289" fill="#c93809" stroke="#ff8f5c" stroke-opacity="0.4" stroke-width="1"/>
      <!-- Dark Recessed Screen Cavity -->
      <polygon points="731,161 919,197 919,317 731,281" fill="#0d0e0f"/>
      <!-- Screen Glass -->
      <polygon points="736,166 912,200 912,310 736,276" fill="url(#crtScreen)"/>

      <!-- Animated CRT Content (Cycles between Veda-8B & CampusOne) -->
      <g clip-path="url(#screenClip)">
        <!-- Screen 1: Veda-8B -->
        <g class="screen-veda" transform="matrix(1, 0.193, 0, 1, 824, 240)">
          {pixel_folder_svg(0, -34, 1.32)}
          <text x="0" y="6" text-anchor="middle" font-family="{FONT_SANS}" font-size="25" font-weight="600" fill="{CREAM}" letter-spacing="-0.8">Veda-8B</text>
          <text x="-6" y="29" text-anchor="middle" font-family="{FONT_SANS}" font-size="11.5" font-weight="500" fill="#ffd098">Choose a build</text>
          <rect x="38" y="20.5" width="5.5" height="10" fill="#ffb478" class="blink-cur"/>
        </g>

        <!-- Screen 2: CampusOne -->
        <g class="screen-campus" transform="matrix(1, 0.193, 0, 1, 824, 240)">
          {pixel_calendar_svg(0, -34, 1.25)}
          <text x="0" y="6" text-anchor="middle" font-family="{FONT_SANS}" font-size="23" font-weight="600" fill="{CREAM}" letter-spacing="-0.7">CampusOne</text>
          <text x="-6" y="29" text-anchor="middle" font-family="{FONT_SANS}" font-size="11.5" font-weight="500" fill="{COBALT_CTA}">Attendance planner</text>
          <rect x="49" y="20.5" width="5.5" height="10" fill="{COBALT_LIGHT}" class="blink-cur"/>
        </g>

        <!-- CRT Scanline Sweep & Diagonal Glare -->
        <rect x="730" y="0" width="190" height="26" fill="url(#scanLine)" class="crt-scan"/>
        <polygon points="736,166 912,200 912,310 736,276" fill="url(#crtGlare)"/>
      </g>

      <!-- Corner Screws -->
      {screw_svg}

      <!-- Front Speaker Vents, Floppy Drive Slot, Power LED & Rotary Knob -->
      {"".join(front_vents)}
      <polygon points="810,316 876,328.5 876,334.5 810,322" fill="#2b0b02" stroke="#ff8f5c" stroke-opacity="0.28" stroke-width="0.7"/>
      <circle cx="892" cy="331" r="3.4" fill="#d9f99d" stroke="#4d1403" stroke-width="1" class="led-pulse"/>
      <!-- Rotary Dial Knob -->
      <ellipse cx="916" cy="335" rx="10.5" ry="12" fill="#181a1c" stroke="#6c2005" stroke-width="1.2"/>
      <ellipse cx="914" cy="334" rx="7.5" ry="8.5" fill="#2d3033"/>
      <line x1="914" y1="334" x2="919" y2="328" stroke="{CREAM}" stroke-width="1.4" stroke-linecap="round"/>

      <!-- Short Braided Connecting Cord Under Chassis -->
      <path d="M 800 324 Q 796 346 782 350" fill="none" stroke="#1c1d19" stroke-width="3.2" stroke-linecap="round"/>

      <!-- Detached Mechanical Keyboard Base (grounded right beneath CRT) -->
      <g transform="translate(822, 274)">
        <!-- Keyboard Front Wall -->
        <polygon points="-152,85 -4,115 -4,129 -152,99" fill="{ORANGE_DEEP}"/>
        <!-- Keyboard Right Wall -->
        <polygon points="-4,115 44,77 44,91 -4,129" fill="{ORANGE_DARK}"/>
        <!-- Keyboard Top Deck -->
        <polygon points="-108,42 44,77 -4,115 -152,85" fill="url(#kbTop)" stroke="#ff9666" stroke-opacity="0.6" stroke-width="1"/>
        <!-- Recessed Key Well -->
        <polygon points="-104,48 34,74 -2,110 -142,82" fill="#1a1a18"/>
        <!-- Isometric Keycaps -->
        {build_keycaps()}
      </g>
    </g>

    <!-- Bottom Editorial Strip -->
    <g font-family="{FONT_SANS}" font-size="13.5" font-weight="500">
      <!-- Scroll / Live Indicator Icon -->
      <rect x="56" y="468" width="14" height="22" rx="7" fill="none" stroke="{INK}" stroke-width="1.3"/>
      <circle cx="63" cy="475" r="1.6" fill="{ORANGE}" class="led-pulse"/>
      <text x="80" y="484" fill="{DIM}">Live GitHub profile · {m["total_contributions"]:,} contribs · {m["updated_label"]}</text>

      <!-- Animated Switcher Tabs Matching vedalab.pages.dev -->
      <text x="974" y="484" class="tab-veda" font-weight="600">Veda-8B</text>
      <text x="1062" y="484" class="tab-campus" font-weight="600">CampusOne</text>
      <rect x="974" y="491" width="64" height="2.4" fill="{ORANGE}" class="ul-slide"/>
    </g>
  </g>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_LIGHT}" stroke-width="1"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 2. VEDA-8B DARK DRAFTING BOARD CARD (592 x 284)
# ---------------------------------------------------------------------------
def build_card_veda8b(m: dict[str, Any]) -> str:
    W, H = 592, 284
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="v8Clip"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    {draft_grid_pattern("v8Grid")}
    <radialGradient id="v8Flare" cx="76%" cy="52%" r="44%">
      <stop offset="0%" stop-color="#ff9244" stop-opacity="0.58"/>
      <stop offset="48%" stop-color="#31414c" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="{GRAPHITE}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="cartBody" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2a2d30"/>
      <stop offset="100%" stop-color="#111315"/>
    </linearGradient>
    <linearGradient id="cartLabel" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{CART_CREAM_A}"/>
      <stop offset="100%" stop-color="{CART_CREAM_B}"/>
    </linearGradient>
    <linearGradient id="cartScan" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{ORANGE_SOFT}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="{ORANGE}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <style>
    .cart-float {{
      animation: cf 5.8s ease-in-out infinite alternate;
      transform-origin: 454px 146px;
    }}
    @keyframes cf {{
      0%   {{ transform: rotate(-6deg) translateY(0px); }}
      100% {{ transform: rotate(-4deg) translateY(-7px); }}
    }}
    .c-led {{
      animation: cLed 1.8s ease-in-out infinite;
    }}
    @keyframes cLed {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.3; }}
    }}
    .v8-scan {{
      animation: vScan 4.5s linear infinite;
    }}
    @keyframes vScan {{
      0%   {{ transform: translateY(-30px); }}
      100% {{ transform: translateY(210px); }}
    }}
  </style>

  <g clip-path="url(#v8Clip)">
    <rect width="{W}" height="{H}" fill="{GRAPHITE}"/>
    <rect width="{W}" height="{H}" fill="url(#v8Grid)"/>
    <rect width="{W}" height="{H}" fill="url(#v8Flare)"/>
    <rect x="0" y="0" width="380" height="{H}" fill="{GRAPHITE_DEEP}" fill-opacity="0.45"/>

    <!-- Top-Right Index -->
    <text x="{W - 26}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="#a5c4d2" fill-opacity="0.6" letter-spacing="1.4">01 / WORK</text>
    {crosshair(342, 42, "#a5c4d2", 0.35)}

    <!-- Left Editorial Copy -->
    <text x="34" y="68" font-family="{FONT_SANS}" font-size="13.5" font-weight="550" fill="{ORANGE_SOFT}" letter-spacing="-0.1">Language model</text>
    <text x="32" y="120" font-family="{FONT_SANS}" font-size="52" font-weight="560" fill="{CREAM}" letter-spacing="-2.8">Veda-8B</text>
    <text x="34" y="156" font-family="{FONT_SANS}" font-size="15.5" fill="{CREAM_SOFT}" letter-spacing="-0.2">An open-weight language model for</text>
    <text x="34" y="178" font-family="{FONT_SANS}" font-size="15.5" fill="{CREAM_SOFT}" letter-spacing="-0.2">logic, reasoning and code.</text>

    <!-- Bottom Underlined CTA (vedalab.pages.dev style) -->
    <text x="34" y="242" font-family="{FONT_SANS}" font-size="14.5" font-weight="560" fill="{ORANGE_CTA}">Choose a build ↗</text>
    <line x1="34" y1="248" x2="152" y2="248" stroke="{ORANGE_CTA}" stroke-width="1.4"/>
    <text x="174" y="242" font-family="{FONT_SANS}" font-size="14" fill="{CREAM_SOFT}" opacity="0.72">GGUF · Q4_K_M</text>

    <!-- 3D GGUF Model Cartridge -->
    <g class="cart-float">
      <!-- Side thickness -->
      <rect x="380" y="56" width="154" height="186" rx="12" fill="#0b0c0d"/>
      <!-- Main cartridge casing -->
      <rect x="372" y="48" width="154" height="186" rx="12" fill="url(#cartBody)" stroke="#4c5258" stroke-width="1.2"/>
      <!-- Grip ribs top -->
      <g fill="#383c40">
        <rect x="404" y="58" width="88" height="4" rx="2"/>
        <rect x="404" y="66" width="88" height="4" rx="2"/>
      </g>
      <!-- Status LED -->
      <circle cx="508" cy="64" r="3.4" fill="{ORANGE}" class="c-led"/>
      <!-- Iconic Cream Paper Cartridge Label -->
      <rect x="388" y="84" width="122" height="114" rx="5" fill="url(#cartLabel)"/>
      <rect x="388" y="84" width="122" height="18" rx="5" fill="{ORANGE}"/>
      <rect x="388" y="96" width="122" height="6" fill="{ORANGE}"/>
      <text x="398" y="97" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{CREAM}" letter-spacing="1.2">GGUF</text>
      <text x="500" y="97" text-anchor="end" font-family="{FONT_MONO}" font-size="8.5" font-weight="600" fill="#ffe7bf">8B</text>

      {pixel_folder_svg(449, 128, 0.92)}
      <text x="449" y="160" text-anchor="middle" font-family="{FONT_SANS}" font-size="18.5" font-weight="700" fill="{INK}" letter-spacing="-0.6">Veda-8B</text>
      <line x1="404" y1="170" x2="494" y2="170" stroke="#9e9988" stroke-width="0.9"/>
      <text x="449" y="185" text-anchor="middle" font-family="{FONT_MONO}" font-size="9" font-weight="600" fill="{DIM}">Q4_K_M · 4.92 GB</text>

      <!-- Bottom gold contact pins -->
      <g fill="#d4a759">
        <rect x="396" y="216" width="6" height="10" rx="1"/>
        <rect x="406" y="216" width="6" height="10" rx="1"/>
        <rect x="416" y="216" width="6" height="10" rx="1"/>
        <rect x="426" y="216" width="6" height="10" rx="1"/>
        <rect x="436" y="216" width="6" height="10" rx="1"/>
        <rect x="446" y="216" width="6" height="10" rx="1"/>
        <rect x="456" y="216" width="6" height="10" rx="1"/>
        <rect x="466" y="216" width="6" height="10" rx="1"/>
        <rect x="476" y="216" width="6" height="10" rx="1"/>
        <rect x="486" y="216" width="6" height="10" rx="1"/>
      </g>

      <!-- Subtle moving light sweep clipped to cartridge casing -->
      <clipPath id="cartFaceClip">
        <rect x="372" y="48" width="154" height="186" rx="12"/>
      </clipPath>
      <g clip-path="url(#cartFaceClip)">
        <rect x="372" y="48" width="154" height="22" fill="url(#cartScan)" class="v8-scan"/>
      </g>
    </g>
  </g>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_DARK}" stroke-width="1"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 3. CAMPUSONE DARK DRAFTING BOARD CARD (592 x 284)
# ---------------------------------------------------------------------------
def build_card_campusone(m: dict[str, Any]) -> str:
    W, H = 592, 284
    hnbgu = m["repos_by_name"].get("HNBGU_app", {})
    stars = hnbgu.get("stargazerCount", 1)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="c1Clip"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    {draft_grid_pattern("c1Grid")}
    <radialGradient id="c1Flare" cx="78%" cy="52%" r="44%">
      <stop offset="0%" stop-color="#719fff" stop-opacity="0.56"/>
      <stop offset="50%" stop-color="#31414c" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="{GRAPHITE}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="phoneShell" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2e52ea"/>
      <stop offset="100%" stop-color="{COBALT_DARK}"/>
    </linearGradient>
    <linearGradient id="phoneScreen" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#f9faff"/>
      <stop offset="58%" stop-color="#e3ebff"/>
      <stop offset="100%" stop-color="#adbefb"/>
    </linearGradient>
    <linearGradient id="pillBtn" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{COBALT_DEEP}"/>
      <stop offset="100%" stop-color="{COBALT_DARK}"/>
    </linearGradient>
  </defs>

  <style>
    .ph-float {{
      animation: phF 6.4s ease-in-out infinite alternate;
      transform-origin: 458px 146px;
    }}
    @keyframes phF {{
      0%   {{ transform: rotate(7deg) translateY(0px); }}
      100% {{ transform: rotate(5deg) translateY(-8px); }}
    }}
    .att-bar {{
      animation: attP 3.2s ease-in-out infinite alternate;
    }}
    @keyframes attP {{
      0%   {{ width: 66px; }}
      100% {{ width: 82px; }}
    }}
  </style>

  <g clip-path="url(#c1Clip)">
    <rect width="{W}" height="{H}" fill="{GRAPHITE}"/>
    <rect width="{W}" height="{H}" fill="url(#c1Grid)"/>
    <rect width="{W}" height="{H}" fill="url(#c1Flare)"/>
    <rect x="0" y="0" width="380" height="{H}" fill="{GRAPHITE_DEEP}" fill-opacity="0.45"/>

    <!-- Top-Right Index -->
    <text x="{W - 26}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="#a5c4d2" fill-opacity="0.6" letter-spacing="1.4">02 / WORK</text>
    {crosshair(348, 42, "#a5c4d2", 0.35)}

    <!-- Left Editorial Copy -->
    <text x="34" y="68" font-family="{FONT_SANS}" font-size="13.5" font-weight="550" fill="{COBALT_EYE}" letter-spacing="-0.1">Android app</text>
    <text x="32" y="120" font-family="{FONT_SANS}" font-size="48" font-weight="560" fill="{CREAM}" letter-spacing="-2.4">CampusOne</text>
    <text x="34" y="156" font-family="{FONT_SANS}" font-size="15.5" fill="{CREAM_SOFT}" letter-spacing="-0.2">Timetables, attendance and notices</text>
    <text x="34" y="178" font-family="{FONT_SANS}" font-size="15.5" fill="{CREAM_SOFT}" letter-spacing="-0.2">for HNB Garhwal University students.</text>

    <!-- Bottom Underlined CTA -->
    <text x="34" y="242" font-family="{FONT_SANS}" font-size="14.5" font-weight="560" fill="{COBALT_CTA}">View project ↗</text>
    <line x1="34" y1="248" x2="128" y2="248" stroke="{COBALT_CTA}" stroke-width="1.4"/>
    <text x="150" y="242" font-family="{FONT_SANS}" font-size="14" fill="{CREAM_SOFT}" opacity="0.72">Kotlin · EN + HI · ★ {stars}</text>

    <!-- Tilted 3D Cobalt Android Smartphone -->
    <g class="ph-float">
      <!-- Extrusion edge -->
      <rect x="406" y="42" width="114" height="214" rx="22" fill="#09164d"/>
      <!-- Cobalt anodized body -->
      <rect x="398" y="36" width="114" height="214" rx="22" fill="url(#phoneShell)" stroke="#7ea0ff" stroke-opacity="0.55" stroke-width="1.1"/>
      <!-- Screen glass -->
      <rect x="405" y="44" width="100" height="198" rx="17" fill="url(#phoneScreen)"/>
      <!-- Punch-hole camera -->
      <circle cx="455" cy="54" r="3" fill="{INK}"/>
      <!-- Tiny status bar -->
      <text x="415" y="57" font-family="{FONT_MONO}" font-size="7.5" font-weight="700" fill="{INK}">9:41</text>
      <rect x="484" y="52" width="10" height="5" rx="1" fill="{COBALT_DEEP}"/>

      <!-- App UI inside Phone -->
      {pixel_calendar_svg(455, 92, 0.95)}
      <text x="455" y="128" text-anchor="middle" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{INK}" letter-spacing="-0.4">CampusOne</text>
      <text x="455" y="143" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.8" fill="#445280">Attendance planner</text>

      <!-- Mini Attendance Gauge Bar Card -->
      <rect x="415" y="155" width="80" height="29" rx="7" fill="#ffffff" fill-opacity="0.88" stroke="#c3d2fc" stroke-width="0.8"/>
      <text x="423" y="166" font-family="{FONT_MONO}" font-size="7" font-weight="700" fill="{COBALT_DEEP}">SAFE ZONE</text>
      <text x="488" y="166" text-anchor="end" font-family="{FONT_MONO}" font-size="7" font-weight="700" fill="{ORANGE}">82%</text>
      <rect x="423" y="172" width="64" height="5" rx="2.5" fill="#d9e2ff"/>
      <rect x="423" y="172" width="52" height="5" rx="2.5" fill="{COBALT}" class="att-bar"/>

      <!-- Pill Button -->
      <rect x="421" y="198" width="68" height="23" rx="11.5" fill="url(#pillBtn)"/>
      <text x="455" y="213" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="600" fill="#f9faff">Try planner</text>

      <!-- Home Gesture Bar -->
      <rect x="441" y="233" width="28" height="2.6" rx="1.3" fill="{COBALT_DEEP}" fill-opacity="0.4"/>
    </g>
  </g>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_DARK}" stroke-width="1"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 4. EDITORIAL LAB LEDGER & VELOCITY WAVE — LIGHT PAPER (#f7f6f1) · 1200 x 300
# ---------------------------------------------------------------------------
def build_telemetry(m: dict[str, Any]) -> str:
    W, H = 1200, 300

    weekly = m["weekly_totals"][-40:] if len(m["weekly_totals"]) >= 40 else m["weekly_totals"]
    if not weekly:
        weekly = [0]

    max_raw = max(weekly) or 1
    scaled = [math.sqrt(v / max_raw) for v in weekly]

    cx0, cx1 = 56, W - 56
    cy_top, cy_bot = 205, 260
    step_x = (cx1 - cx0) / max(len(weekly) - 1, 1)
    pts = [(cx0 + i * step_x, cy_bot - s * (cy_bot - cy_top)) for i, s in enumerate(scaled)]
    line_d = smooth_path(pts)
    area_d = f"{line_d} L {cx1:.2f} {cy_bot:.2f} L {cx0:.2f} {cy_bot:.2f} Z"

    peak_idx = max(range(len(weekly)), key=lambda i: weekly[i])
    px, py = pts[peak_idx]

    total = max(m["total_contributions"], 1)
    commit_pct = m["total_commits"] / total * 100.0

    # Editorial hairline columns (no rounded box spam!)
    cols = [
        (56,  "01 · CONTRIBUTIONS", f"{m['total_contributions']:,}", f"Peak day: {m['best_day_count']} on {m['best_day_date']}", ORANGE),
        (348, "02 · COMMITS",       f"{m['total_commits']:,}",       f"{commit_pct:.0f}% of total activity",                     INK),
        (640, "03 · PULL REQUESTS", f"{m['total_prs']:,}",           f"{m['total_issues']} issues opened",                       COBALT),
        (932, "04 · STREAK",        f"{m['longest_streak']}d",       f"{m['active_days']} active days · {m['current_streak']}d now", INK),
    ]
    col_svg = []
    for i, (x, label, val, sub, col) in enumerate(cols):
        if i > 0:
            col_svg.append(f'<line x1="{x - 24}" y1="68" x2="{x - 24}" y2="152" stroke="{RULE_LIGHT}" stroke-width="1"/>')
        col_svg.append(f'''
      <g>
        <text x="{x}" y="82" font-family="{FONT_MONO}" font-size="10.2" fill="{DIM}" letter-spacing="1.1">{esc(label)}</text>
        <text x="{x}" y="128" font-family="{FONT_SANS}" font-size="44" font-weight="560" fill="{col}" letter-spacing="-2">{esc(val)}</text>
        <text x="{x}" y="149" font-family="{FONT_SANS}" font-size="12" fill="{DIM}">{esc(sub)}</text>
      </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="telClip"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    {paper_pattern("tPaper")}
    <linearGradient id="tArea" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{ORANGE}" stop-opacity="0.01"/>
    </linearGradient>
  </defs>

  <style>
    .t-beacon {{
      animation: tBeacon 2.4s ease-out infinite;
      transform-origin: {px:.2f}px {py:.2f}px;
    }}
    @keyframes tBeacon {{
      0%   {{ transform: scale(1); opacity: 0.9; }}
      100% {{ transform: scale(3.2); opacity: 0; }}
    }}
    .t-live {{
      animation: tLive 2s ease-in-out infinite;
    }}
    @keyframes tLive {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.35; }}
    }}
  </style>

  <g clip-path="url(#telClip)">
    <rect width="{W}" height="{H}" fill="{PAPER}"/>
    <rect width="{W}" height="{H}" fill="url(#tPaper)"/>

    <!-- Header Rule -->
    <g font-family="{FONT_SANS}" font-size="13.5" font-weight="550">
      <circle cx="62" cy="34" r="3.5" fill="{ORANGE}" class="t-live"/>
      <text x="74" y="39" fill="{INK}">Lab Telemetry</text>
      <text x="176" y="39" font-family="{FONT_MONO}" font-size="10.5" fill="{DIM}" letter-spacing="0.8">  //  {m["repo_count"]} PUBLIC REPOS · {m["total_stars"]} STAR(S)</text>
      <text x="{W - 56}" y="39" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{DIM}" letter-spacing="0.8">SYNCED {esc(m["updated_label"])}</text>
    </g>
    <line x1="56" y1="54" x2="{W - 56}" y2="54" stroke="{RULE_LIGHT}" stroke-width="1"/>

    <!-- Editorial Columns -->
    {"".join(col_svg)}

    <line x1="56" y1="168" x2="{W - 56}" y2="168" stroke="{RULE_LIGHT}" stroke-width="1"/>

    <!-- Velocity Wave Header -->
    <text x="56" y="186" font-family="{FONT_MONO}" font-size="10" fill="{DIM}" letter-spacing="1.2">WEEKLY SHIPPING VELOCITY  ·  LAST {len(weekly)} WEEKS</text>
    <text x="{W - 56}" y="186" text-anchor="end" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{COBALT}">PEAK WEEK: {max_raw:,} contribs</text>

    <!-- Baseline -->
    <line x1="{cx0}" y1="{cy_bot}" x2="{cx1}" y2="{cy_bot}" stroke="{RULE_LIGHT}" stroke-width="1"/>

    <!-- Area + Orange Crisp Spline -->
    <path d="{area_d}" fill="url(#tArea)"/>
    <path id="vLine" d="{line_d}" fill="none" stroke="{ORANGE}" stroke-width="2.2" stroke-linecap="round"/>

    <!-- Cobalt Peak Marker -->
    <circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="none" stroke="{COBALT}" stroke-width="1.6" class="t-beacon"/>
    <circle cx="{px:.2f}" cy="{py:.2f}" r="4.2" fill="{COBALT}" stroke="{PAPER}" stroke-width="1.5"/>

    <!-- Traveling Orange Signal Pulse Dot -->
    <circle r="7.5" fill="{ORANGE}" fill-opacity="0.22">
      <animateMotion dur="7.2s" repeatCount="indefinite"><mpath href="#vLine"/></animateMotion>
    </circle>
    <circle r="3.2" fill="{INK}" stroke="{PAPER}" stroke-width="1.2">
      <animateMotion dur="7.2s" repeatCount="indefinite"><mpath href="#vLine"/></animateMotion>
    </circle>

    <!-- Axis Captions -->
    <text x="56" y="280" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM_LIGHT}">{len(weekly)}W AGO</text>
    <text x="{W / 2:.0f}" y="280" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM_LIGHT}">AUTO-UPDATED DAILY VIA GITHUB ACTIONS</text>
    <text x="{W - 56}" y="280" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM_LIGHT}">TODAY</text>
  </g>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_LIGHT}" stroke-width="1"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 5. PCB ARCHITECTURE & CODEBASE DNA — DARK DRAFTING BOARD (#171f24) · 1200 x 288
# ---------------------------------------------------------------------------
def build_stack_blueprint(m: dict[str, Any]) -> str:
    W, H = 1200, 288

    # Left side: VEDA LAB Dual-Bus PCB Schematic (AI Research orange bus + Android/Web cobalt bus)
    ai_nodes = [
        (56, 86, "Veda-8B", ORANGE_SOFT),
        (56, 128, "GGUF / llama", ORANGE_SOFT),
        (56, 170, "Python", ORANGE_SOFT),
        (56, 212, "Reasoning", ORANGE_SOFT),
    ]
    app_nodes = [
        (454, 86, "Kotlin", COBALT_EYE),
        (454, 128, "Android", COBALT_EYE),
        (454, 170, "TypeScript", COBALT_EYE),
        (454, 212, "PLpgSQL", COBALT_EYE),
    ]

    trace_defs = []
    bus_svg = []
    for i, (nx, ny, label, col) in enumerate(ai_nodes):
        mid_x = 200 + (i % 2) * 14
        d = f"M {nx + 104} {ny + 13} L {mid_x} {ny + 13} L {mid_x} 162 L 246 162"
        tid = f"aiBus{i}"
        trace_defs.append(f'<path id="{tid}" d="{d}"/>')
        bus_svg.append(
            f'<path d="{d}" fill="none" stroke="{ORANGE}" stroke-opacity="0.52" stroke-width="1.3"/>'
            f'<circle r="2.8" fill="{ORANGE_SOFT}"><animateMotion dur="{3.4 + i * 0.4:.1f}s" begin="{-i * 0.9:.1f}s" repeatCount="indefinite"><mpath href="#{tid}"/></animateMotion></circle>'
            f'<rect x="{nx}" y="{ny}" width="104" height="26" rx="4" fill="#1d272e" stroke="{ORANGE}" stroke-opacity="0.55" stroke-width="1"/>'
            f'<circle cx="{nx + 12}" cy="{ny + 13}" r="2.8" fill="{ORANGE}"/>'
            f'<text x="{nx + 23}" y="{ny + 17}" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{CREAM}">{esc(label)}</text>'
        )

    for i, (nx, ny, label, col) in enumerate(app_nodes):
        mid_x = 414 - (i % 2) * 14
        d = f"M {nx} {ny + 13} L {mid_x} {ny + 13} L {mid_x} 162 L 368 162"
        tid = f"appBus{i}"
        trace_defs.append(f'<path id="{tid}" d="{d}"/>')
        bus_svg.append(
            f'<path d="{d}" fill="none" stroke="{COBALT_LIGHT}" stroke-opacity="0.5" stroke-width="1.3"/>'
            f'<circle r="2.8" fill="{COBALT_CTA}"><animateMotion dur="{3.6 + i * 0.4:.1f}s" begin="{-i * 0.8:.1f}s" repeatCount="indefinite"><mpath href="#{tid}"/></animateMotion></circle>'
            f'<rect x="{nx}" y="{ny}" width="104" height="26" rx="4" fill="#1d272e" stroke="{COBALT_LIGHT}" stroke-opacity="0.52" stroke-width="1"/>'
            f'<circle cx="{nx + 12}" cy="{ny + 13}" r="2.8" fill="{COBALT_LIGHT}"/>'
            f'<text x="{nx + 23}" y="{ny + 17}" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{CREAM}">{esc(label)}</text>'
        )

    # Right side: Live Codebase Composition Bars
    langs = m["top_langs"][:6]
    bx = 636
    bw = 508
    cur_x = bx
    segs = []
    for i, lg in enumerate(langs):
        sw = max(6.0, bw * (lg["pct"] / 100.0))
        if i == len(langs) - 1:
            sw = max(0.0, (bx + bw) - cur_x)
        segs.append(f'<rect x="{cur_x:.2f}" y="102" width="{sw:.2f}" height="10" fill="{lg["color"]}"/>')
        cur_x += sw

    lang_rows = []
    for i, lg in enumerate(langs):
        col_i = i % 2
        row_i = i // 2
        lx = bx + col_i * 264
        ly = 144 + row_i * 42
        rw = 240
        fw = max(8.0, rw * min(1.0, lg["pct"] / 100.0))
        lang_rows.append(f'''
      <g>
        <rect x="{lx}" y="{ly - 4}" width="8" height="8" rx="1.5" fill="{lg["color"]}"/>
        <text x="{lx + 15}" y="{ly + 4}" font-family="{FONT_SANS}" font-size="13" font-weight="550" fill="{CREAM}">{esc(lg["name"])}</text>
        <text x="{lx + rw}" y="{ly + 4}" text-anchor="end" font-family="{FONT_MONO}" font-size="11" font-weight="600" fill="{lg["color"]}">{lg["pct"]:.1f}%</text>
        <rect x="{lx}" y="{ly + 14}" width="{rw}" height="4" rx="2" fill="#29353d"/>
        <rect x="{lx}" y="{ly + 14}" width="{fw:.2f}" height="4" rx="2" fill="{lg["color"]}"/>
      </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="sbClip"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    <clipPath id="sbBarClip"><rect x="{bx}" y="102" width="{bw}" height="10" rx="2"/></clipPath>
    {draft_grid_pattern("sbGrid")}
    <linearGradient id="sbSheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#fff6e8" stop-opacity="0"/>
      <stop offset="50%" stop-color="#fff6e8" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#fff6e8" stop-opacity="0"/>
    </linearGradient>
    {"".join(trace_defs)}
  </defs>

  <style>
    .chip-pulse {{
      animation: chipP 3.2s ease-in-out infinite alternate;
    }}
    @keyframes chipP {{
      0%   {{ stroke-opacity: 0.65; }}
      100% {{ stroke-opacity: 1; }}
    }}
    .sb-sheen {{
      animation: sbs 5.2s ease-in-out infinite;
    }}
    @keyframes sbs {{
      0%   {{ transform: translateX({bx - 120}px); opacity: 0; }}
      18%  {{ opacity: 1; }}
      66%  {{ transform: translateX({bx + bw + 20}px); opacity: 1; }}
      72%  {{ opacity: 0; }}
      100% {{ transform: translateX({bx + bw + 20}px); opacity: 0; }}
    }}
  </style>

  <g clip-path="url(#sbClip)">
    <rect width="{W}" height="{H}" fill="{GRAPHITE}"/>
    <rect width="{W}" height="{H}" fill="url(#sbGrid)"/>

    <!-- Header -->
    <g font-family="{FONT_SANS}" font-size="13.5" font-weight="550">
      <text x="56" y="38" fill="{CREAM}">Lab Architecture</text>
      <text x="178" y="38" font-family="{FONT_MONO}" font-size="10.2" fill="#a5c4d2" fill-opacity="0.72" letter-spacing="1">//  AI RESEARCH + ANDROID / WEB STACK</text>
      <text x="{W - 56}" y="38" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="#a5c4d2" fill-opacity="0.6" letter-spacing="1.4">03 / SYSTEM</text>
    </g>
    <line x1="56" y1="52" x2="{W - 56}" y2="52" stroke="{RULE_DARK}" stroke-width="1"/>

    <!-- Center Divider -->
    <line x1="598" y1="68" x2="598" y2="262" stroke="{RULE_DARK}" stroke-width="1" stroke-dasharray="3 5"/>

    <!-- Bus Labels -->
    <text x="56" y="75" font-family="{FONT_MONO}" font-size="9.2" fill="{ORANGE_SOFT}" letter-spacing="1.2">AI &amp; LOCAL MODELS</text>
    <text x="558" y="75" text-anchor="end" font-family="{FONT_MONO}" font-size="9.2" fill="{COBALT_EYE}" letter-spacing="1.2">APPS &amp; WEB SYSTEMS</text>

    <!-- PCB Bus Traces + Signal Packets -->
    {"".join(bus_svg)}

    <!-- Central VEDA LAB IC Chip -->
    <g>
      <rect x="246" y="114" width="122" height="96" rx="6" fill="#101518" stroke="{CREAM}" stroke-opacity="0.45" stroke-width="1.3" class="chip-pulse"/>
      <!-- IC Corner Pin Markers -->
      <rect x="255" y="108" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="281" y="108" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="307" y="108" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="333" y="108" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="255" y="210" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="281" y="210" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="307" y="210" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>
      <rect x="333" y="210" width="12" height="6" rx="1" fill="#a5c4d2" fill-opacity="0.45"/>

      <circle cx="258" cy="126" r="3" fill="{ORANGE}"/>
      <text x="307" y="158" text-anchor="middle" font-family="{FONT_SANS}" font-size="22" font-weight="600" fill="{CREAM}" letter-spacing="-0.8">VEDA</text>
      <text x="307" y="180" text-anchor="middle" font-family="{FONT_SANS}" font-size="22" font-weight="600" fill="{ORANGE_SOFT}" letter-spacing="-0.8">LAB</text>
      <text x="307" y="198" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.8" fill="#a5c4d2" letter-spacing="1.2">REV 2026</text>
    </g>

    <!-- Right Side Codebase Composition -->
    <text x="{bx}" y="82" font-family="{FONT_MONO}" font-size="10" fill="#a5c4d2" fill-opacity="0.82" letter-spacing="1.2">LIVE CODEBASE COMPOSITION (PUBLIC REPOS)</text>
    <text x="{bx + bw}" y="82" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{ORANGE_SOFT}">{len(m["top_langs"])} languages</text>

    <g clip-path="url(#sbBarClip)">
      <rect x="{bx}" y="102" width="{bw}" height="10" fill="#29353d"/>
      {"".join(segs)}
      <rect x="0" y="98" width="100" height="18" fill="url(#sbSheen)" class="sb-sheen"/>
    </g>

    {"".join(lang_rows)}
  </g>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_DARK}" stroke-width="1"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 6. ARCHIVE PRINT CARDS — STONE (#e2e0d9) & SLATE (#e0e5f0) · 592 x 162
# ---------------------------------------------------------------------------
def build_archive_card(
    cid: str,
    bg: str,
    accent: str,
    idx_label: str,
    eyebrow: str,
    title: str,
    desc: str,
    stack: str,
    motif_svg: str,
) -> str:
    W, H = 592, 162
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="ac_{cid}"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    <pattern id="ad_{cid}" width="16" height="16" patternUnits="userSpaceOnUse">
      <circle cx="8" cy="8" r="0.7" fill="{INK}" fill-opacity="0.14"/>
    </pattern>
  </defs>
  <style>
    .ar-spin {{
      animation: arSp 18s linear infinite;
    }}
    @keyframes arSp {{ to {{ transform: rotate(360deg); }} }}
    .ar-ping {{
      animation: arPg 2.6s ease-in-out infinite;
    }}
    @keyframes arPg {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.35; }}
    }}
  </style>
  <g clip-path="url(#ac_{cid})">
    <rect width="{W}" height="{H}" fill="{bg}"/>
    <rect width="{W}" height="{H}" fill="url(#ad_{cid})"/>
    <rect x="0" y="0" width="4" height="{H}" fill="{accent}"/>

    {motif_svg}

    <text x="30" y="34" font-family="{FONT_MONO}" font-size="9.8" font-weight="600" fill="{accent}" letter-spacing="1.2">{esc(eyebrow)}</text>
    <text x="{W - 24}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}" letter-spacing="1">{esc(idx_label)}</text>

    <text x="30" y="72" font-family="{FONT_SANS}" font-size="30" font-weight="560" fill="{INK}" letter-spacing="-1.2">{esc(title)}</text>
    <text x="30" y="98" font-family="{FONT_SANS}" font-size="13.5" fill="{DIM}">{esc(desc)}</text>

    <line x1="30" y1="118" x2="{W - 24}" y2="118" stroke="{INK}" stroke-opacity="0.14" stroke-width="1"/>
    <text x="30" y="140" font-family="{FONT_MONO}" font-size="10.2" fill="{INK}">{esc(stack)}</text>
    <text x="{W - 24}" y="140" text-anchor="end" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{accent}">View repo ↗</text>
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_LIGHT}" stroke-width="1"/>
</svg>
'''


def build_archive_cards() -> dict[str, str]:
    motif_social = f'''
    <g transform="translate(494, 70)">
      <path id="mSoc" d="M -30 -14 L 10 -26 L 34 10 L -14 26 Z" fill="none" stroke="{COBALT}" stroke-opacity="0.45" stroke-width="1.3"/>
      <line x1="-30" y1="-14" x2="34" y2="10" stroke="{INK}" stroke-opacity="0.16" stroke-width="1"/>
      <circle cx="-30" cy="-14" r="4.5" fill="{SLATE_PRINT}" stroke="{COBALT}" stroke-width="1.8" class="ar-ping"/>
      <circle cx="10" cy="-26" r="4" fill="{SLATE_PRINT}" stroke="{INK}" stroke-width="1.5"/>
      <circle cx="34" cy="10" r="5" fill="{ORANGE}" class="ar-ping" style="animation-delay:-1s"/>
      <circle cx="-14" cy="26" r="4" fill="{SLATE_PRINT}" stroke="{COBALT}" stroke-width="1.8"/>
      <circle r="2.8" fill="{INK}"><animateMotion dur="4.2s" repeatCount="indefinite"><mpath href="#mSoc"/></animateMotion></circle>
    </g>'''

    motif_baghbaan = f'''
    <g transform="translate(498, 68)">
      <g class="ar-spin">
        <rect x="-18" y="-18" width="36" height="36" rx="4" fill="none" stroke="{ORANGE}" stroke-opacity="0.55" stroke-width="1.3"/>
        <rect x="-18" y="-18" width="36" height="36" rx="4" fill="none" stroke="{INK}" stroke-opacity="0.28" stroke-width="1.1" transform="rotate(45)"/>
      </g>
      <circle cx="0" cy="0" r="6" fill="{ORANGE}"/>
      {crosshair(0, 0, INK, 0.35)}
    </g>'''

    return {
        "veda-archive-social.svg": build_archive_card(
            "soc", SLATE_PRINT, COBALT, "ARCHIVE · 01", "WEB APPLICATION", "Social-",
            "TypeScript-powered social experience with responsive UI flows.",
            "TypeScript · CSS · JavaScript", motif_social,
        ),
        "veda-archive-baghbaan.svg": build_archive_card(
            "bag", STONE, ORANGE, "ARCHIVE · 02", "CREATIVE BUILD", "Baghbaan",
            "Expressive JavaScript web build with lightweight motion craft.",
            "JavaScript · HTML · CSS", motif_baghbaan,
        ),
    }


# ---------------------------------------------------------------------------
# 7. CONTRIBUTION MATRIX — LIGHT PAPER (#f7f6f1) · 1200 x 226
# ---------------------------------------------------------------------------
def build_heatmap(m: dict[str, Any]) -> str:
    W, H = 1200, 226
    weeks = m["weeks"][-52:]
    cell = 15
    gap = 6
    step = cell + gap
    start_x = 58
    start_y = 70

    def tile_fill(c: int) -> str:
        if c == 0:
            return "#e9e7df"
        if c <= 4:
            return "#ffd8bf"
        if c <= 14:
            return "#ff9e66"
        if c <= 40:
            return ORANGE
        return COBALT

    months_svg = []
    last_month = ""
    for wi, week in enumerate(weeks):
        days = week["contributionDays"]
        if not days:
            continue
        try:
            mon = dt.date.fromisoformat(days[0]["date"]).strftime("%b")
        except Exception:
            mon = ""
        if mon and mon != last_month and wi < len(weeks) - 1:
            months_svg.append(f'<text x="{start_x + wi * step}" y="{start_y - 12}" font-family="{FONT_MONO}" font-size="9.8" fill="{DIM}">{mon}</text>')
            last_month = mon

    day_svg = [
        f'<text x="{start_x - 10}" y="{start_y + r * step + 11}" text-anchor="end" font-family="{FONT_MONO}" font-size="9" fill="{DIM_LIGHT}">{lbl}</text>'
        for r, lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]
    ]

    tiles = []
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            r = day.get("weekday", 0)
            c = day["contributionCount"]
            x = start_x + wi * step
            y = start_y + r * step
            fill = tile_fill(c)
            if c > 40:
                delay = -((wi * 7 + r) % 11) * 0.28
                tiles.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fill}" class="pk" style="animation-delay:{delay:.2f}s"/>')
            else:
                tiles.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fill}"/>')

    grid_w = len(weeks) * step
    grid_h = 7 * step

    lx = W - 208
    swatches = ["#e9e7df", "#ffd8bf", "#ff9e66", ORANGE, COBALT]
    legend = [f'<text x="{lx - 8}" y="38" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}">LESS</text>']
    for i, sc in enumerate(swatches):
        legend.append(f'<rect x="{lx + i * 16}" y="28" width="12" height="12" rx="2" fill="{sc}"/>')
    legend.append(f'<text x="{lx + 88}" y="38" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}">MORE</text>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="hmClip"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    <clipPath id="hmGrid"><rect x="{start_x}" y="{start_y}" width="{grid_w}" height="{grid_h}" rx="2"/></clipPath>
    {paper_pattern("hmPaper")}
    <linearGradient id="hmScan" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{ORANGE}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{ORANGE}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .pk {{
      animation: pkPulse 2.8s ease-in-out infinite;
    }}
    @keyframes pkPulse {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.62; }}
    }}
    .hm-wave {{
      animation: hmMv 7.8s linear infinite;
    }}
    @keyframes hmMv {{
      0%   {{ transform: translateX({start_x - 140}px) skewX(-16deg); opacity: 0; }}
      12%  {{ opacity: 1; }}
      84%  {{ opacity: 1; }}
      100% {{ transform: translateX({start_x + grid_w + 40}px) skewX(-16deg); opacity: 0; }}
    }}
  </style>

  <g clip-path="url(#hmClip)">
    <rect width="{W}" height="{H}" fill="{PAPER}"/>
    <rect width="{W}" height="{H}" fill="url(#hmPaper)"/>

    <g font-family="{FONT_SANS}" font-size="13.5" font-weight="550">
      <rect x="56" y="29" width="9" height="9" rx="1.5" fill="{ORANGE}"/>
      <text x="73" y="38" fill="{INK}">Contribution Activity</text>
      <text x="220" y="38" font-family="{FONT_MONO}" font-size="10.2" fill="{DIM}">  //  {m["total_contributions"]:,} TOTAL · {m["active_days"]} ACTIVE DAYS</text>
    </g>

    {"".join(legend)}
    {"".join(months_svg)}
    {"".join(day_svg)}
    {"".join(tiles)}

    <g clip-path="url(#hmGrid)">
      <rect x="0" y="{start_y - 6}" width="110" height="{grid_h + 12}" fill="url(#hmScan)" class="hm-wave"/>
    </g>
  </g>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" fill="none" stroke="{RULE_LIGHT}" stroke-width="1"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 8. INK BLACK FOOTER — EXACT vedalab.pages.dev SIGNATURE (#141412) · 1200 x 154
# ---------------------------------------------------------------------------
def build_footer(m: dict[str, Any]) -> str:
    W, H = 1200, 180
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="ftClip"><rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4"/></clipPath>
    <linearGradient id="sigRun" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{ORANGE}" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="{ORANGE}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .sig-line {{
      animation: sRun 5.8s linear infinite;
    }}
    @keyframes sRun {{
      0%   {{ transform: translateX(-220px); opacity: 0; }}
      12%  {{ opacity: 1; }}
      88%  {{ opacity: 1; }}
      100% {{ transform: translateX(1240px); opacity: 0; }}
    }}
  </style>

  <g clip-path="url(#ftClip)">
    <rect width="{W}" height="{H}" fill="{INK}"/>

    <!-- Top Animated Orange Signal Hairline -->
    <line x1="0" y1="1" x2="{W}" y2="1" stroke="{RULE_DARK}" stroke-width="1"/>
    <rect x="0" y="0" width="180" height="2.4" fill="url(#sigRun)" class="sig-line"/>

    <!-- Left Contact Column -->
    <text x="56" y="46" font-family="{FONT_SANS}" font-size="12.5" font-weight="500" fill="{FOOTER_MUTED}">Contact</text>
    <text x="56" y="82" font-family="{FONT_SANS}" font-size="28" font-weight="520" fill="{PAPER}" letter-spacing="-0.8">vvibhansh@gmail.com</text>

    <!-- Right Directory Column (matching vedalab.pages.dev 1px dark rules) -->
    <g font-family="{FONT_SANS}" font-size="12.5">
      <line x1="760" y1="22" x2="1144" y2="22" stroke="{RULE_DARK}" stroke-width="1"/>
      <text x="760" y="41" fill="{PAPER}" font-weight="520">Website</text>
      <text x="1144" y="41" text-anchor="end" fill="{FOOTER_MUTED}">vedalab.pages.dev ↗</text>

      <line x1="760" y1="50" x2="1144" y2="50" stroke="{RULE_DARK}" stroke-width="1"/>
      <text x="760" y="69" fill="{PAPER}" font-weight="520">Hugging Face</text>
      <text x="1144" y="69" text-anchor="end" fill="{FOOTER_MUTED}">vibhansh ↗</text>

      <line x1="760" y1="78" x2="1144" y2="78" stroke="{RULE_DARK}" stroke-width="1"/>
      <text x="760" y="97" fill="{PAPER}" font-weight="520">X</text>
      <text x="1144" y="97" text-anchor="end" fill="{FOOTER_MUTED}">@vibhansh_x ↗</text>

      <line x1="760" y1="106" x2="1144" y2="106" stroke="{RULE_DARK}" stroke-width="1"/>
      <text x="760" y="125" fill="{PAPER}" font-weight="520">Instagram</text>
      <text x="1144" y="125" text-anchor="end" fill="{FOOTER_MUTED}">@vibhansh.x ↗</text>
    </g>

    <!-- Bottom Rule & Legal Sign-Off -->
    <line x1="56" y1="140" x2="{W - 56}" y2="140" stroke="{RULE_DARK}" stroke-width="1"/>
    <text x="56" y="162" font-family="{FONT_SANS}" font-size="12.5" font-weight="520" fill="{PAPER}">© Veda Lab · {m["year"]}</text>
    <text x="{W - 56}" y="162" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{FOOTER_MUTED}">BUILT BY VIBHANSH BAMNIA  ·  AJMER → SRINAGAR GARHWAL</text>
  </g>
</svg>
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate VEDA LAB animated GitHub profile SVGs")
    parser.add_argument("--data", type=Path, default=None, help="Path to GraphQL JSON snapshot")
    args = parser.parse_args()

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    raw = load_data(args.data)
    metrics = compute_metrics(raw)

    outputs: dict[str, str] = {
        "veda-hero.svg": build_hero(metrics),
        "veda-work-model.svg": build_card_veda8b(metrics),
        "veda-work-campus.svg": build_card_campusone(metrics),
        "veda-telemetry.svg": build_telemetry(metrics),
        "veda-architecture.svg": build_stack_blueprint(metrics),
        "veda-activity.svg": build_heatmap(metrics),
        "veda-footer.svg": build_footer(metrics),
    }
    outputs.update(build_archive_cards())

    for filename, content in outputs.items():
        target = ASSETS_DIR / filename
        target.write_text(content, encoding="utf-8")
        print(f"Generated {target.relative_to(ROOT)} ({len(content):,} bytes)")

    print("Done! All 9 VEDA LAB motion-graphics SVGs generated successfully.")


if __name__ == "__main__":
    main()
