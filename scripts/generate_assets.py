#!/usr/bin/env python3
"""
VEDA LAB // Bespoke Motion-Graphics SVG Generator for @vibhansh0406

Generates 9 cohesive, pure-CSS + SMIL animated SVGs that render natively
inside GitHub Profile READMEs (no JS, no flaky external APIs).

Usage:
  python3 scripts/generate_assets.py                     # Uses GH_TOKEN/GITHUB_TOKEN if set, else snapshot
  python3 scripts/generate_assets.py --data path.json    # Uses a specific GraphQL JSON snapshot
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

FONT_SANS = "'Inter', 'SF Pro Display', 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif"
FONT_MONO = "'JetBrains Mono', 'SF Mono', 'Fira Code', 'Cascadia Code', ui-monospace, monospace"

# Refined Obsidian Studio palette
BG = "#06070C"
SURFACE = "#0B0E18"
SURFACE_ALT = "#0F1424"
BORDER = "#1C243B"
TEXT = "#F4F6FB"
MUTED = "#8A96B2"
DIM = "#4D5875"
VIOLET = "#A78BFA"
VIOLET_DEEP = "#6D28D9"
CYAN = "#22D3EE"
SKY = "#38BDF8"
ROSE = "#FB7185"
EMERALD = "#34D399"
AMBER = "#FBBF24"

LANG_COLOR_OVERRIDES = {
    "Kotlin": "#A78BFA",
    "TypeScript": "#38BDF8",
    "JavaScript": "#FBBF24",
    "Python": "#60A5FA",
    "PLpgSQL": "#22D3EE",
    "HTML": "#FB7185",
    "CSS": "#C084FC",
    "Shell": "#34D399",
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
            "User-Agent": "vibhansh0406-profile-generator",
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

    # Longest streak
    longest = 0
    run = 0
    for d in days:
        if d["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    # Current streak (allowing today to be 0 if day just started)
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

    # Language bytes across owned public repos
    lang_totals: dict[str, dict[str, Any]] = {}
    total_stars = 0
    repos_by_name: dict[str, dict[str, Any]] = {}
    for repo in user["repositories"]["nodes"]:
        total_stars += repo.get("stargazerCount", 0)
        repos_by_name[repo["name"]] = repo
        for edge in repo.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            color = LANG_COLOR_OVERRIDES.get(name, edge["node"].get("color") or VIOLET)
            size = int(edge["size"])
            if name not in lang_totals:
                lang_totals[name] = {"name": name, "color": color, "bytes": 0}
            lang_totals[name]["bytes"] += size

    total_bytes = sum(v["bytes"] for v in lang_totals.values()) or 1
    top_langs = sorted(lang_totals.values(), key=lambda x: x["bytes"], reverse=True)
    for item in top_langs:
        item["pct"] = item["bytes"] / total_bytes * 100.0

    # Friendly updated timestamp (IST)
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    now_ist = dt.datetime.now(ist)
    updated_label = now_ist.strftime("%d %b %Y")

    # Format peak date nicely
    try:
        peak_dt = dt.date.fromisoformat(best_day["date"])
        peak_date_str = peak_dt.strftime("%b %d")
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
    """Build a crisp Catmull-Rom-like cubic Bezier SVG path through points."""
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
        # Clamp control Y lightly so curves never shoot outside canvas
        parts.append(f"C {cp1x:.2f} {cp1y:.2f}, {cp2x:.2f} {cp2y:.2f}, {p2[0]:.2f} {p2[1]:.2f}")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# 1. HERO BANNER (1200 x 390)
# ---------------------------------------------------------------------------
def build_hero(m: dict[str, Any]) -> str:
    W, H = 1200, 390

    # Perspective grid lines (receding floor)
    horizon_y = 268
    vp_x = 600
    grid_lines = []
    # Radiating perspective verticals
    for i in range(-12, 13):
        bx = vp_x + i * 115
        grid_lines.append(
            f'<line x1="{vp_x + i * 16}" y1="{horizon_y}" x2="{bx}" y2="{H}" '
            f'stroke="url(#gridFade)" stroke-width="1"/>'
        )
    # Animated horizontal depth bars marching toward viewer
    horiz_bars = []
    for k in range(6):
        delay = -k * 0.9
        horiz_bars.append(
            f'<line x1="0" y1="{horizon_y}" x2="{W}" y2="{horizon_y}" '
            f'stroke="{CYAN}" stroke-opacity="0.28" stroke-width="1" class="grid-row" '
            f'style="animation-delay:{delay:.2f}s"/>'
        )

    # Floating geometric dust particles
    particles_data = [
        (92, 310, 2.2, CYAN, 0.0, 9.5),
        (178, 220, 1.8, VIOLET, -2.1, 11.0),
        (264, 340, 2.5, "#FFFFFF", -4.4, 13.0),
        (356, 275, 1.6, CYAN, -1.3, 10.2),
        (445, 330, 2.0, ROSE, -5.0, 12.4),
        (535, 250, 1.5, VIOLET, -3.2, 8.8),
        (640, 315, 2.1, CYAN, -6.1, 11.8),
        (730, 260, 1.7, "#FFFFFF", -0.8, 10.5),
        (825, 340, 2.4, VIOLET, -3.9, 12.0),
        (955, 300, 1.6, EMERALD, -2.7, 9.7),
        (1060, 330, 2.0, CYAN, -4.8, 11.2),
        (1130, 240, 1.8, ROSE, -1.9, 10.0),
    ]
    particles_svg = []
    for x, y, r, color, delay, dur in particles_data:
        particles_svg.append(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" class="dust" '
            f'style="animation-duration:{dur}s;animation-delay:{delay}s"/>'
        )

    # Degree tick marks around right-side gyroscopic emblem (cx=955, cy=182)
    gx, gy = 955, 178
    ticks = []
    for deg in range(0, 360, 10):
        rad = math.radians(deg)
        r_in = 112 if deg % 30 == 0 else 118
        r_out = 126
        x1 = gx + r_in * math.cos(rad)
        y1 = gy + r_in * math.sin(rad)
        x2 = gx + r_out * math.cos(rad)
        y2 = gy + r_out * math.sin(rad)
        op = "0.55" if deg % 30 == 0 else "0.2"
        sw = "1.6" if deg % 30 == 0 else "1"
        color = CYAN if deg % 90 == 0 else VIOLET
        ticks.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-opacity="{op}" stroke-width="{sw}"/>'
        )

    # Equalizer bars in HUD bottom-right
    eq_bars = []
    for i, (h_base, dur, delay, color) in enumerate([
        (14, 0.9, 0.0, CYAN),
        (22, 0.72, -0.2, VIOLET),
        (12, 1.05, -0.45, ROSE),
        (24, 0.8, -0.15, CYAN),
        (16, 0.95, -0.6, VIOLET),
        (10, 1.15, -0.35, EMERALD),
    ]):
        bx = 1094 + i * 7
        eq_bars.append(
            f'<rect x="{bx}" y="{349 - h_base}" width="3.5" height="{h_base}" rx="1.75" '
            f'fill="{color}" class="eq" style="transform-origin:{bx + 1.75}px 349px;'
            f'animation-duration:{dur}s;animation-delay:{delay}s"/>'
        )

    # Geometric background micro-dots
    bg_dots = []
    for r_i in range(7):
        for c_i in range(18):
            dx = 48 + c_i * 64
            dy = 34 + r_i * 38
            if dy < horizon_y - 12:
                bg_dots.append(f'<circle cx="{dx}" cy="{dy}" r="0.9" fill="#94A3B8" fill-opacity="0.11"/>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="heroClip">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="20"/>
    </clipPath>

    <linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#070912"/>
      <stop offset="52%" stop-color="#05060B"/>
      <stop offset="100%" stop-color="#0A0818"/>
    </linearGradient>

    <radialGradient id="orbViolet" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{VIOLET_DEEP}" stop-opacity="0.52"/>
      <stop offset="55%" stop-color="{VIOLET}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="orbCyan" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.38"/>
      <stop offset="55%" stop-color="{SKY}" stop-opacity="0.1"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="orbRose" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{ROSE}" stop-opacity="0.28"/>
      <stop offset="60%" stop-color="{ROSE}" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="{ROSE}" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="horizonGlow" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0"/>
      <stop offset="28%" stop-color="{VIOLET}" stop-opacity="0.55"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="0.85"/>
      <stop offset="72%" stop-color="{ROSE}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="gridFade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.0"/>
      <stop offset="25%" stop-color="{CYAN}" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0.04"/>
    </linearGradient>

    <linearGradient id="floorFade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#090D1F" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#05060B" stop-opacity="0.98"/>
    </linearGradient>

    <linearGradient id="titleGrad" x1="0" y1="0" x2="1" y2="0.15">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="45%" stop-color="#EDE9FE"/>
      <stop offset="78%" stop-color="#A5F3FC"/>
      <stop offset="100%" stop-color="#C4B5FD"/>
    </linearGradient>

    <linearGradient id="sweepGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="45%" stop-color="#FFFFFF" stop-opacity="0.92"/>
      <stop offset="55%" stop-color="#67E8F9" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="frameBorder" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.55"/>
      <stop offset="45%" stop-color="#FFFFFF" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0.45"/>
    </linearGradient>

    <linearGradient id="scanGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="emblemStroke" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{CYAN}"/>
      <stop offset="50%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="{VIOLET}"/>
    </linearGradient>

    <mask id="titleMask">
      <text x="64" y="182" font-family="{FONT_SANS}" font-size="94" font-weight="900" letter-spacing="4" fill="#FFFFFF">VIBHANSH</text>
    </mask>
  </defs>

  <style>
    .orb-a {{
      animation: driftA 14s ease-in-out infinite alternate;
      transform-origin: 280px 150px;
    }}
    .orb-b {{
      animation: driftB 17s ease-in-out infinite alternate;
      transform-origin: 930px 170px;
    }}
    .orb-c {{
      animation: driftC 19s ease-in-out infinite alternate;
      transform-origin: 620px 300px;
    }}
    @keyframes driftA {{
      0%   {{ transform: translate(-24px, -18px) scale(1); }}
      100% {{ transform: translate(58px, 34px) scale(1.16); }}
    }}
    @keyframes driftB {{
      0%   {{ transform: translate(20px, 22px) scale(1.08); }}
      100% {{ transform: translate(-48px, -28px) scale(0.95); }}
    }}
    @keyframes driftC {{
      0%   {{ transform: translate(-40px, 0px) scale(0.95); }}
      100% {{ transform: translate(45px, -22px) scale(1.15); }}
    }}

    .grid-row {{
      animation: gridMove 5.4s cubic-bezier(0.35, 0.05, 0.9, 0.55) infinite;
      transform-origin: 600px {horizon_y}px;
    }}
    @keyframes gridMove {{
      0%   {{ transform: translateY(0px); opacity: 0; }}
      15%  {{ opacity: 0.7; }}
      100% {{ transform: translateY({H - horizon_y}px); opacity: 0.08; }}
    }}

    .sheen {{
      animation: sheenSweep 6.2s ease-in-out infinite;
    }}
    @keyframes sheenSweep {{
      0%   {{ transform: translateX(-280px) skewX(-22deg); opacity: 0; }}
      18%  {{ opacity: 1; }}
      48%  {{ transform: translateX(760px) skewX(-22deg); opacity: 1; }}
      52%  {{ opacity: 0; }}
      100% {{ transform: translateX(760px) skewX(-22deg); opacity: 0; }}
    }}

    .scanline {{
      animation: scan 8.5s linear infinite;
    }}
    @keyframes scan {{
      0%   {{ transform: translateY(-20px); opacity: 0; }}
      8%   {{ opacity: 0.55; }}
      85%  {{ opacity: 0.35; }}
      100% {{ transform: translateY(400px); opacity: 0; }}
    }}

    .dust {{
      animation: floatUp 11s linear infinite;
    }}
    @keyframes floatUp {{
      0%   {{ transform: translateY(0px); opacity: 0; }}
      20%  {{ opacity: 0.7; }}
      80%  {{ opacity: 0.45; }}
      100% {{ transform: translateY(-135px); opacity: 0; }}
    }}

    .pulse-dot {{
      animation: livePulse 2s ease-in-out infinite;
      transform-origin: center;
    }}
    @keyframes livePulse {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.35; }}
    }}

    .ring-cw {{
      animation: spinCW 28s linear infinite;
      transform-origin: {gx}px {gy}px;
    }}
    .ring-ccw {{
      animation: spinCCW 20s linear infinite;
      transform-origin: {gx}px {gy}px;
    }}
    .ring-slow {{
      animation: spinCW 46s linear infinite;
      transform-origin: {gx}px {gy}px;
    }}
    @keyframes spinCW  {{ to {{ transform: rotate(360deg); }} }}
    @keyframes spinCCW {{ to {{ transform: rotate(-360deg); }} }}

    .core-breathe {{
      animation: breathe 4.2s ease-in-out infinite;
      transform-origin: {gx}px {gy}px;
    }}
    @keyframes breathe {{
      0%, 100% {{ transform: scale(1); opacity: 0.9; }}
      50%      {{ transform: scale(1.06); opacity: 1; }}
    }}

    .role {{
      opacity: 0;
      animation: roleCycle 12s cubic-bezier(0.22, 1, 0.36, 1) infinite;
    }}
    .role-1 {{ animation-delay: 0s; }}
    .role-2 {{ animation-delay: -9s; }}
    .role-3 {{ animation-delay: -6s; }}
    .role-4 {{ animation-delay: -3s; }}
    @keyframes roleCycle {{
      0%   {{ opacity: 0; transform: translateY(8px); }}
      4%   {{ opacity: 1; transform: translateY(0px); }}
      24%  {{ opacity: 1; transform: translateY(0px); }}
      28%  {{ opacity: 0; transform: translateY(-8px); }}
      100% {{ opacity: 0; transform: translateY(-8px); }}
    }}

    .eq {{
      animation: eqBounce 0.9s ease-in-out infinite alternate;
    }}
    @keyframes eqBounce {{
      0%   {{ transform: scaleY(0.28); }}
      100% {{ transform: scaleY(1); }}
    }}

    .title-echo {{
      animation: echoFloat 5.5s ease-in-out infinite alternate;
    }}
    @keyframes echoFloat {{
      0%   {{ transform: translate(3px, 3px); opacity: 0.22; }}
      100% {{ transform: translate(7px, 5px); opacity: 0.1; }}
    }}

    .dash-trace {{
      stroke-dasharray: 28 18;
      animation: dashRun 6s linear infinite;
    }}
    @keyframes dashRun {{
      to {{ stroke-dashoffset: -184; }}
    }}
  </style>

  <g clip-path="url(#heroClip)">
    <!-- Base Obsidian Canvas -->
    <rect width="{W}" height="{H}" fill="url(#bgGrad)"/>

    <!-- Ambient Aurora Orbs -->
    <ellipse cx="260" cy="145" rx="340" ry="230" fill="url(#orbViolet)" class="orb-a"/>
    <ellipse cx="940" cy="175" rx="300" ry="210" fill="url(#orbCyan)" class="orb-b"/>
    <ellipse cx="610" cy="295" rx="380" ry="120" fill="url(#orbRose)" class="orb-c"/>

    <!-- Subtle Dot Field -->
    {"".join(bg_dots)}

    <!-- 3D Perspective Floor -->
    <rect x="0" y="{horizon_y}" width="{W}" height="{H - horizon_y}" fill="url(#floorFade)"/>
    {"".join(grid_lines)}
    {"".join(horiz_bars)}
    <rect x="0" y="{horizon_y - 1}" width="{W}" height="2" fill="url(#horizonGlow)"/>

    <!-- Floating Particles -->
    {"".join(particles_svg)}

    <!-- Viewfinder Corner Brackets -->
    <g stroke="{CYAN}" stroke-opacity="0.45" stroke-width="1.5" fill="none">
      <path d="M 28 42 L 28 28 L 42 28"/>
      <path d="M {W - 42} 28 L {W - 28} 28 L {W - 28} 42"/>
      <path d="M 28 {H - 42} L 28 {H - 28} L 42 {H - 28}"/>
      <path d="M {W - 42} {H - 28} L {W - 28} {H - 28} L {W - 28} {H - 42}"/>
    </g>

    <!-- Top HUD Bar -->
    <g font-family="{FONT_MONO}" font-size="11" letter-spacing="1.6">
      <rect x="64" y="38" width="132" height="26" rx="13" fill="#0E1526" stroke="{EMERALD}" stroke-opacity="0.42" stroke-width="1"/>
      <circle cx="80" cy="51" r="3.6" fill="{EMERALD}" class="pulse-dot"/>
      <text x="92" y="55" fill="#D1FAE5" font-weight="600">SHIPPING</text>

      <text x="216" y="55" fill="{MUTED}">VEDA LAB  //  IN · UTC+5:30</text>
      <text x="720" y="55" fill="{DIM}" text-anchor="end">EST. 2026  ·  BUILD v2.0</text>
    </g>

    <!-- Hero Title: Wireframe Echo + Gradient Fill + Specular Light Sweep -->
    <g class="title-echo">
      <text x="64" y="182" font-family="{FONT_SANS}" font-size="94" font-weight="900" letter-spacing="4" fill="none" stroke="{CYAN}" stroke-width="1.2">VIBHANSH</text>
    </g>
    <text x="64" y="182" font-family="{FONT_SANS}" font-size="94" font-weight="900" letter-spacing="4" fill="url(#titleGrad)">VIBHANSH</text>
    <g mask="url(#titleMask)">
      <rect x="0" y="75" width="170" height="140" fill="url(#sweepGrad)" class="sheen"/>
    </g>

    <!-- Animated Signal Underline -->
    <line x1="66" y1="201" x2="540" y2="201" stroke="{BORDER}" stroke-width="2"/>
    <line x1="66" y1="201" x2="290" y2="201" stroke="url(#emblemStroke)" stroke-width="2.2" class="dash-trace"/>

    <!-- Animated Role Crossfade Ticker -->
    <g font-family="{FONT_MONO}" font-size="18.5" font-weight="600" letter-spacing="0.4">
      <text x="66" y="238" fill="{CYAN}" class="role role-1">&gt;_ Full-Stack &amp; Android Engineer</text>
      <text x="66" y="238" fill="{VIOLET}" class="role role-2">&gt;_ Creator of CampusOne · HNBGU</text>
      <text x="66" y="238" fill="{EMERALD}" class="role role-3">&gt;_ Kotlin · TypeScript · Modern Web</text>
      <text x="66" y="238" fill="{ROSE}" class="role role-4">&gt;_ Turning campus problems into apps</text>
    </g>

    <!-- Quick Stat Pills Under Ticker -->
    <g font-family="{FONT_MONO}" font-size="11.5">
      <rect x="66" y="294" width="154" height="30" rx="8" fill="#0D1222" fill-opacity="0.9" stroke="{BORDER}" stroke-width="1"/>
      <circle cx="82" cy="309" r="3" fill="{VIOLET}"/>
      <text x="93" y="313" fill="{TEXT}" font-weight="700">{m["total_contributions"]:,}</text>
      <text x="139" y="313" fill="{MUTED}">contribs</text>

      <rect x="232" y="294" width="144" height="30" rx="8" fill="#0D1222" fill-opacity="0.9" stroke="{BORDER}" stroke-width="1"/>
      <circle cx="248" cy="309" r="3" fill="{CYAN}"/>
      <text x="259" y="313" fill="{TEXT}" font-weight="700">{m["total_commits"]:,}</text>
      <text x="304" y="313" fill="{MUTED}">commits</text>

      <rect x="388" y="294" width="106" height="30" rx="8" fill="#0D1222" fill-opacity="0.9" stroke="{BORDER}" stroke-width="1"/>
      <circle cx="404" cy="309" r="3" fill="{ROSE}"/>
      <text x="415" y="313" fill="{TEXT}" font-weight="700">{m["total_prs"]}</text>
      <text x="448" y="313" fill="{MUTED}">PRs</text>

      <rect x="506" y="294" width="110" height="30" rx="8" fill="#0D1222" fill-opacity="0.9" stroke="{BORDER}" stroke-width="1"/>
      <circle cx="522" cy="309" r="3" fill="{EMERALD}"/>
      <text x="533" y="313" fill="{TEXT}" font-weight="700">{m["repo_count"]}</text>
      <text x="556" y="313" fill="{MUTED}">repos</text>
    </g>

    <!-- Right-side Kinetic Gyroscopic VEDA Emblem -->
    <g>
      <!-- Ambient Core Glow -->
      <circle cx="{gx}" cy="{gy}" r="118" fill="url(#orbViolet)" opacity="0.55"/>

      <!-- Outer Tick Dial (slow spin) -->
      <g class="ring-slow">
        {"".join(ticks)}
      </g>

      <!-- Outer Segmented Arc Ring -->
      <g class="ring-cw">
        <circle cx="{gx}" cy="{gy}" r="102" fill="none" stroke="{CYAN}" stroke-width="1.8" stroke-opacity="0.7"
                stroke-dasharray="95 55 30 65"/>
        <circle cx="{gx + 102}" cy="{gy}" r="4" fill="{CYAN}"/>
        <circle cx="{gx - 102}" cy="{gy}" r="3" fill="{VIOLET}"/>
      </g>

      <!-- Middle Counter-Rotating Hex/Arc Ring -->
      <g class="ring-ccw">
        <circle cx="{gx}" cy="{gy}" r="80" fill="none" stroke="{VIOLET}" stroke-width="2" stroke-opacity="0.8"
                stroke-dasharray="60 32 120 40"/>
        <polygon points="{gx},{gy - 80} {gx + 69},{gy - 40} {gx + 69},{gy + 40} {gx},{gy + 80} {gx - 69},{gy + 40} {gx - 69},{gy - 40}"
                 fill="none" stroke="#FFFFFF" stroke-opacity="0.12" stroke-width="1"/>
        <circle cx="{gx}" cy="{gy - 80}" r="3.6" fill="{ROSE}"/>
      </g>

      <!-- Inner Dashed Orbit -->
      <g class="ring-cw">
        <circle cx="{gx}" cy="{gy}" r="58" fill="none" stroke="{SKY}" stroke-opacity="0.38" stroke-width="1.2"
                stroke-dasharray="6 7"/>
      </g>

      <!-- Core Shield + Geometric "V" Monogram -->
      <g class="core-breathe">
        <circle cx="{gx}" cy="{gy}" r="44" fill="#0B1020" stroke="url(#emblemStroke)" stroke-width="2"/>
        <path d="M {gx - 19} {gy - 16} L {gx} {gy + 20} L {gx + 19} {gy - 16}" fill="none" stroke="url(#emblemStroke)" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M {gx - 10} {gy - 16} L {gx} {gy + 4} L {gx + 10} {gy - 16}" fill="none" stroke="{CYAN}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>
      </g>

      <!-- Micro Telemetry Labels around Gyro -->
      <g font-family="{FONT_MONO}" font-size="9.5" fill="{MUTED}" letter-spacing="1.4">
        <text x="{gx}" y="38" text-anchor="middle" fill="{CYAN}">NODE // 01</text>
        <rect x="{gx - 70}" y="{gy + 132}" width="140" height="20" rx="10" fill="#090D1A" fill-opacity="0.9" stroke="{VIOLET}" stroke-opacity="0.3" stroke-width="0.9"/>
        <text x="{gx}" y="{gy + 145}" text-anchor="middle" fill="{VIOLET}">KOTLIN · TS · WEB</text>
      </g>
    </g>

    <!-- Bottom Right Audio/Signal Equalizer -->
    <g>
      <text x="1084" y="346" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{DIM}" letter-spacing="1.4">LIVE TELEMETRY</text>
      {"".join(eq_bars)}
    </g>

    <!-- Subtle Vertical Scanline -->
    <rect x="0" y="0" width="{W}" height="14" fill="url(#scanGrad)" class="scanline"/>
  </g>

  <!-- Outer Crisp Frame Border -->
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="20" fill="none" stroke="url(#frameBorder)" stroke-width="1.2"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 2. LIVE TELEMETRY & VELOCITY WAVE (1200 x 300)
# ---------------------------------------------------------------------------
def build_telemetry(m: dict[str, Any]) -> str:
    W, H = 1200, 300

    # Last 40 weeks (looks crisp & lush across full width)
    weekly = m["weekly_totals"][-40:] if len(m["weekly_totals"]) >= 40 else m["weekly_totals"]
    if not weekly:
        weekly = [0]

    # Soft sqrt compression so the massive 530-commit week doesn't flatten every other active week
    max_raw = max(weekly) or 1
    scaled = [math.sqrt(v / max_raw) for v in weekly]

    cx0, cx1 = 56, W - 56
    cy_top, cy_bot = 200, 262
    step_x = (cx1 - cx0) / max(len(weekly) - 1, 1)
    pts = [(cx0 + i * step_x, cy_bot - s * (cy_bot - cy_top)) for i, s in enumerate(scaled)]
    line_d = smooth_path(pts)
    area_d = f"{line_d} L {cx1:.2f} {cy_bot:.2f} L {cx0:.2f} {cy_bot:.2f} Z"

    # Peak marker on curve
    peak_idx = max(range(len(weekly)), key=lambda i: weekly[i])
    px, py = pts[peak_idx]

    # Horizontal subtle guides
    guides = []
    for gy in (cy_top, (cy_top + cy_bot) / 2, cy_bot):
        guides.append(f'<line x1="{cx0}" y1="{gy:.1f}" x2="{cx1}" y2="{gy:.1f}" stroke="{BORDER}" stroke-dasharray="3 6" stroke-width="1"/>')

    # Honest ratios (0..1) for each KPI ring gauge
    total = max(m["total_contributions"], 1)
    commit_ratio = min(1.0, m["total_commits"] / total)
    pr_ratio = min(1.0, m["total_prs"] / total)
    active_ratio = min(1.0, m["active_days"] / 365.0)
    contrib_goal_ratio = min(1.0, m["total_contributions"] / 2500.0)

    ring_r = 25
    ring_c = 2 * math.pi * ring_r

    kpis = [
        (36,  "TOTAL CONTRIBUTIONS", f"{m['total_contributions']:,}", f"Peak: {m['best_day_count']} on {m['best_day_date']}", VIOLET, contrib_goal_ratio, f"{int(contrib_goal_ratio * 100)}%", "0s"),
        (321, "COMMITS SHIPPED",     f"{m['total_commits']:,}",       f"{commit_ratio * 100:.0f}% of total activity",        CYAN,   commit_ratio,       f"{int(commit_ratio * 100)}%",       "-0.8s"),
        (606, "PULL REQUESTS",       f"{m['total_prs']:,}",           f"{m['total_issues']} issues opened",                ROSE,   max(0.09, pr_ratio), f"{round(pr_ratio * 100)}%",        "-1.6s"),
        (891, "LONGEST STREAK",      f"{m['longest_streak']}d",       f"{m['active_days']} active days · {m['current_streak']}d now", EMERALD, max(0.14, active_ratio), f"{m['active_days']}d", "-2.4s"),
    ]

    cards_svg = []
    for idx, (x, label, val, sub, accent, ratio, ring_text, delay) in enumerate(kpis):
        dash_offset = ring_c * (1.0 - max(0.08, min(1.0, ratio)))
        rx_c, ry_c = x + 225, 108
        cards_svg.append(f'''
    <g>
      <rect x="{x}" y="58" width="273" height="102" rx="14" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
      <rect x="{x + 1}" y="59" width="271" height="2" rx="1" fill="{accent}" fill-opacity="0.65"/>
      <circle cx="{x + 225}" cy="108" r="{ring_r}" fill="none" stroke="{accent}" stroke-opacity="0.14" stroke-width="5"/>
      <circle cx="{rx_c}" cy="{ry_c}" r="{ring_r}" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round"
              stroke-dasharray="{ring_c:.2f}" stroke-dashoffset="{dash_offset:.2f}"
              transform="rotate(-90 {rx_c} {ry_c})" class="ring-pulse" style="animation-delay:{delay}"/>
      <text x="{rx_c}" y="{ry_c + 4}" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{TEXT}">{esc(ring_text)}</text>
      <text x="{x + 20}" y="86" font-family="{FONT_MONO}" font-size="10.2" letter-spacing="1.2" fill="{MUTED}">{esc(label)}</text>
      <text x="{x + 20}" y="124" font-family="{FONT_SANS}" font-size="34" font-weight="800" fill="{TEXT}">{esc(val)}</text>
      <text x="{x + 20}" y="146" font-family="{FONT_MONO}" font-size="10.5" fill="{accent}">{esc(sub)}</text>
    </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="telClip">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18"/>
    </clipPath>
    <linearGradient id="telBg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#090C16"/>
      <stop offset="100%" stop-color="#06070C"/>
    </linearGradient>
    <linearGradient id="waveStroke" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{VIOLET}"/>
      <stop offset="50%" stop-color="{CYAN}"/>
      <stop offset="100%" stop-color="{ROSE}"/>
    </linearGradient>
    <linearGradient id="waveArea" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="{VIOLET}" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="cometGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="35%" stop-color="{CYAN}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <style>
    .ring-pulse {{
      animation: rPulse 3.6s ease-in-out infinite;
    }}
    @keyframes rPulse {{
      0%, 100% {{ stroke-opacity: 0.95; }}
      50%      {{ stroke-opacity: 0.55; }}
    }}
    .wave-draw {{
      stroke-dasharray: 1600;
      stroke-dashoffset: 0;
      animation: wShimmer 8s ease-in-out infinite;
    }}
    @keyframes wShimmer {{
      0%   {{ stroke-opacity: 0.85; }}
      50%  {{ stroke-opacity: 1; }}
      100% {{ stroke-opacity: 0.85; }}
    }}
    .beacon {{
      animation: beaconPing 2.4s ease-out infinite;
      transform-origin: {px:.2f}px {py:.2f}px;
    }}
    @keyframes beaconPing {{
      0%   {{ transform: scale(1); opacity: 0.9; }}
      100% {{ transform: scale(3.2); opacity: 0; }}
    }}
    .live-dot {{
      animation: blink 2s ease-in-out infinite;
    }}
    @keyframes blink {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.3; }}
    }}
  </style>

  <g clip-path="url(#telClip)">
    <rect width="{W}" height="{H}" fill="url(#telBg)"/>

    <!-- Header Row -->
    <g font-family="{FONT_MONO}" font-size="11.5">
      <circle cx="42" cy="31" r="4" fill="{CYAN}" class="live-dot"/>
      <text x="55" y="35" fill="{TEXT}" font-weight="700" letter-spacing="1.6">MISSION TELEMETRY</text>
      <text x="234" y="35" fill="{DIM}">//  {m["year"]} REAL-TIME GITHUB METRICS</text>
      <text x="{W - 36}" y="35" text-anchor="end" fill="{MUTED}">SYNCED {esc(m["updated_label"].upper())}</text>
    </g>

    <!-- 4 KPI Cards -->
    {"".join(cards_svg)}

    <!-- Velocity Chart Header -->
    <text x="56" y="178" font-family="{FONT_MONO}" font-size="10.2" letter-spacing="1.4" fill="{MUTED}">WEEKLY VELOCITY CURVE  ·  LAST {len(weekly)} WEEKS (SQRT-SCALED)</text>
    <text x="{W - 56}" y="178" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{CYAN}">PEAK WEEK: {max_raw:,} contribs</text>

    <!-- Area + Guides + Smooth Spline -->
    {"".join(guides)}
    <path d="{area_d}" fill="url(#waveArea)"/>
    <path id="velocityPath" d="{line_d}" fill="none" stroke="url(#waveStroke)" stroke-width="2.6" stroke-linecap="round" class="wave-draw"/>

    <!-- Peak Week Pulsing Beacon -->
    <circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="none" stroke="{ROSE}" stroke-width="1.6" class="beacon"/>
    <circle cx="{px:.2f}" cy="{py:.2f}" r="4.2" fill="{ROSE}" stroke="#06070C" stroke-width="1.5"/>

    <!-- Traveling Luminous Comet Dot Along Curve (Pure SMIL animateMotion) -->
    <circle r="11" fill="url(#cometGlow)">
      <animateMotion dur="7.5s" repeatCount="indefinite" rotate="auto">
        <mpath href="#velocityPath"/>
      </animateMotion>
    </circle>
    <circle r="3.2" fill="#FFFFFF">
      <animateMotion dur="7.5s" repeatCount="indefinite" rotate="auto">
        <mpath href="#velocityPath"/>
      </animateMotion>
    </circle>

    <!-- Subtle Bottom Axis Caption -->
    <text x="56" y="280" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}">{len(weekly)}W AGO</text>
    <text x="{W / 2:.0f}" y="280" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}">{m["repo_count"]} PUBLIC REPOS  ·  {m["total_stars"]} STAR(S)  ·  AUTO-UPDATED DAILY</text>
    <text x="{W - 56}" y="280" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}">TODAY</text>
  </g>

  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 3. ORBITAL TECH CONSTELLATION + LIVE LANGUAGE BREAKDOWN (1200 x 300)
# ---------------------------------------------------------------------------
def build_stack_orbit(m: dict[str, Any]) -> str:
    W, H = 1200, 300
    ox, oy = 290, 162

    # 3 tilted elliptical orbital paths with nodes smoothly riding <animateMotion>
    orbits = [
        ("orbit1", 108, 42, -14, CYAN,   [("Kotlin", 14.0, 0.0, "#A78BFA"), ("Android", 14.0, -7.0, "#34D399")]),
        ("orbit2", 162, 66, 12,  VIOLET, [("TypeScript", 20.0, 0.0, "#38BDF8"), ("React", 20.0, -6.7, "#22D3EE"), ("Python", 20.0, -13.3, "#60A5FA")]),
        ("orbit3", 214, 90, -6,  ROSE,   [("Next.js", 27.0, 0.0, "#F4F6FB"), ("Node.js", 27.0, -6.75, "#34D399"), ("SQL", 27.0, -13.5, "#22D3EE"), ("Firebase", 27.0, -20.25, "#FBBF24")]),
    ]

    orbit_defs = []
    orbit_rings = []
    orbit_nodes = []
    for oid, rx, ry, angle, color, nodes in orbits:
        # Elliptical path centered at (0,0) then group-translated & rotated
        d = f"M {-rx},0 A {rx},{ry} 0 1,0 {rx},0 A {rx},{ry} 0 1,0 {-rx},0"
        orbit_defs.append(f'<path id="{oid}" d="{d}"/>')
        orbit_rings.append(
            f'<g transform="translate({ox},{oy}) rotate({angle})">'
            f'<ellipse rx="{rx}" ry="{ry}" fill="none" stroke="{color}" stroke-opacity="0.28" stroke-width="1.2" stroke-dasharray="5 5"/>'
            f'</g>'
        )
        for label, dur, begin, ncolor in nodes:
            pill_w = max(62, len(label) * 7.0 + 24)
            orbit_nodes.append(
                f'<g transform="translate({ox},{oy}) rotate({angle})">'
                f'<g>'
                f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite">'
                f'<mpath href="#{oid}"/>'
                f'</animateMotion>'
                f'<g transform="rotate({-angle})">'
                f'<rect x="{-pill_w / 2:.1f}" y="-11" width="{pill_w:.1f}" height="22" rx="11" fill="#0D1221" stroke="{ncolor}" stroke-opacity="0.72" stroke-width="1.1"/>'
                f'<circle cx="{-pill_w / 2 + 11:.1f}" cy="0" r="2.7" fill="{ncolor}"/>'
                f'<text x="6" y="3.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.6" font-weight="600" fill="{TEXT}">{esc(label)}</text>'
                f'</g>'
                f'</g>'
                f'</g>'
            )

    # Right side: Live Language Breakdown (top 6)
    langs = m["top_langs"][:6]
    bar_x = 610
    bar_w = 534
    stacked_segs = []
    cur_x = bar_x
    for i, lg in enumerate(langs):
        seg_w = max(6.0, bar_w * (lg["pct"] / 100.0))
        if i == len(langs) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cur_x)
        stacked_segs.append(
            f'<rect x="{cur_x:.2f}" y="100" width="{seg_w:.2f}" height="12" fill="{lg["color"]}"/>'
        )
        cur_x += seg_w

    # Individual animated horizontal progress rows (2 columns x 3 rows)
    lang_rows = []
    for i, lg in enumerate(langs):
        col = i % 2
        row = i // 2
        lx = bar_x + col * 276
        ly = 144 + row * 44
        rw = 248
        fill_w = max(8.0, rw * min(1.0, lg["pct"] / 100.0))
        lang_rows.append(f'''
      <g>
        <circle cx="{lx + 6}" cy="{ly}" r="4.2" fill="{lg["color"]}"/>
        <text x="{lx + 18}" y="{ly + 4}" font-family="{FONT_SANS}" font-size="13" font-weight="600" fill="{TEXT}">{esc(lg["name"])}</text>
        <text x="{lx + rw}" y="{ly + 4}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{lg["color"]}">{lg["pct"]:.1f}%</text>
        <rect x="{lx}" y="{ly + 14}" width="{rw}" height="5" rx="2.5" fill="#141B2E"/>
        <rect x="{lx}" y="{ly + 14}" width="{fill_w:.2f}" height="5" rx="2.5" fill="{lg["color"]}" class="bar-glow" style="animation-delay:{-i * 0.6:.1f}s"/>
      </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="stClip">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18"/>
    </clipPath>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="100" width="{bar_w}" height="12" rx="6"/>
    </clipPath>
    <linearGradient id="stBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#090C16"/>
      <stop offset="100%" stop-color="#070811"/>
    </linearGradient>
    <radialGradient id="coreHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.5"/>
      <stop offset="55%" stop-color="{CYAN}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="barShimmer" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    {"".join(orbit_defs)}
  </defs>

  <style>
    .core-pulse {{
      animation: cPulse 3.6s ease-in-out infinite;
      transform-origin: {ox}px {oy}px;
    }}
    @keyframes cPulse {{
      0%, 100% {{ transform: scale(1); }}
      50%      {{ transform: scale(1.08); }}
    }}
    .bar-sheen {{
      animation: bSheen 4.8s ease-in-out infinite;
    }}
    @keyframes bSheen {{
      0%   {{ transform: translateX({bar_x - 140}px); opacity: 0; }}
      15%  {{ opacity: 1; }}
      65%  {{ transform: translateX({bar_x + bar_w + 20}px); opacity: 1; }}
      70%  {{ opacity: 0; }}
      100% {{ transform: translateX({bar_x + bar_w + 20}px); opacity: 0; }}
    }}
    .bar-glow {{
      animation: bglow 3.6s ease-in-out infinite;
    }}
    @keyframes bglow {{
      0%, 100% {{ opacity: 0.92; }}
      50%      {{ opacity: 1; }}
    }}
  </style>

  <g clip-path="url(#stClip)">
    <rect width="{W}" height="{H}" fill="url(#stBg)"/>

    <!-- Header -->
    <g font-family="{FONT_MONO}" font-size="11.5">
      <circle cx="42" cy="31" r="4" fill="{VIOLET}"/>
      <text x="55" y="35" fill="{TEXT}" font-weight="700" letter-spacing="1.6">ORBITAL STACK</text>
      <text x="195" y="35" fill="{DIM}">//  TOOLS &amp; LANGUAGE DNA</text>
    </g>

    <!-- Subtle Vertical Divider -->
    <line x1="572" y1="54" x2="572" y2="{H - 30}" stroke="{BORDER}" stroke-width="1" stroke-dasharray="3 5"/>

    <!-- Left Orbital Solar System -->
    <circle cx="{ox}" cy="{oy}" r="130" fill="url(#coreHalo)"/>
    {"".join(orbit_rings)}

    <!-- Core Star -->
    <g class="core-pulse">
      <circle cx="{ox}" cy="{oy}" r="28" fill="#0D1325" stroke="{VIOLET}" stroke-width="1.8"/>
      <path d="M {ox - 10} {oy - 8} L {ox} {oy + 10} L {ox + 10} {oy - 8}" fill="none" stroke="{CYAN}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
    </g>

    <!-- Orbiting Technology Nodes -->
    {"".join(orbit_nodes)}

    <!-- Right Side Language Composition -->
    <text x="{bar_x}" y="78" font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.3" fill="{MUTED}">LIVE CODEBASE COMPOSITION (PUBLIC REPOS)</text>
    <text x="{bar_x + bar_w}" y="78" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{CYAN}">{len(m["top_langs"])} languages</text>

    <!-- Stacked Bar with Animated Shimmer -->
    <g clip-path="url(#barClip)">
      <rect x="{bar_x}" y="100" width="{bar_w}" height="12" fill="#141B2E"/>
      {"".join(stacked_segs)}
      <rect x="0" y="96" width="120" height="20" fill="url(#barShimmer)" class="bar-sheen"/>
    </g>

    <!-- Language Breakdown Grid -->
    {"".join(lang_rows)}
  </g>

  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 4. FOUR BESPOKE ANIMATED PROJECT CARDS (585 x 190 each, clickable via <a>)
# ---------------------------------------------------------------------------
def card_shell(
    card_id: str,
    accent: str,
    accent2: str,
    badge: str,
    title: str,
    repo_label: str,
    desc1: str,
    desc2: str,
    footer_left: str,
    footer_right: str,
    motif_svg: str,
    sheen_delay: str,
) -> str:
    W, H = 585, 190
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="cClip_{card_id}">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16"/>
    </clipPath>
    <linearGradient id="cBg_{card_id}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0C101C"/>
      <stop offset="100%" stop-color="#070911"/>
    </linearGradient>
    <radialGradient id="cGlow_{card_id}" cx="85%" cy="35%" r="55%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="cSheen_{card_id}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="cTop_{card_id}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.9"/>
      <stop offset="55%" stop-color="{accent2}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <style>
    .c-sheen {{
      animation: cSheenMove 8.5s ease-in-out infinite;
      animation-delay: {sheen_delay};
    }}
    @keyframes cSheenMove {{
      0%   {{ transform: translateX(-180px) skewX(-20deg); opacity: 0; }}
      14%  {{ opacity: 1; }}
      38%  {{ transform: translateX(720px) skewX(-20deg); opacity: 1; }}
      42%  {{ opacity: 0; }}
      100% {{ transform: translateX(720px) skewX(-20deg); opacity: 0; }}
    }}
    .c-pulse {{
      animation: cDot 2.2s ease-in-out infinite;
    }}
    @keyframes cDot {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.35; }}
    }}
    .spin-slow {{
      animation: spSlow 16s linear infinite;
    }}
    @keyframes spSlow {{
      to {{ transform: rotate(360deg); }}
    }}
    .spin-rev {{
      animation: spRev 22s linear infinite;
    }}
    @keyframes spRev {{
      to {{ transform: rotate(-360deg); }}
    }}
    .radar-ring {{
      animation: rExpand 3.2s ease-out infinite;
    }}
    @keyframes rExpand {{
      0%   {{ transform: scale(0.45); opacity: 0.85; }}
      100% {{ transform: scale(1.65); opacity: 0; }}
    }}
    .eq-b {{
      animation: eqB 0.85s ease-in-out infinite alternate;
    }}
    @keyframes eqB {{
      0%   {{ transform: scaleY(0.22); }}
      100% {{ transform: scaleY(1); }}
    }}
    .node-ping {{
      animation: nPing 2.8s ease-in-out infinite;
    }}
    @keyframes nPing {{
      0%, 100% {{ opacity: 0.45; }}
      50%      {{ opacity: 1; }}
    }}
  </style>

  <g clip-path="url(#cClip_{card_id})">
    <rect width="{W}" height="{H}" fill="url(#cBg_{card_id})"/>
    <rect width="{W}" height="{H}" fill="url(#cGlow_{card_id})"/>
    <rect x="0" y="0" width="{W}" height="2.4" fill="url(#cTop_{card_id})"/>

    <!-- Custom Animated Motif on Right -->
    {motif_svg}

    <!-- Badge -->
    <g font-family="{FONT_MONO}" font-size="10">
      <circle cx="30" cy="30" r="3.2" fill="{accent}" class="c-pulse"/>
      <text x="41" y="33.5" fill="{accent}" font-weight="700" letter-spacing="1.2">{esc(badge)}</text>
      <text x="41" y="54" fill="{DIM}" font-size="10.2">{esc(repo_label)}</text>
    </g>

    <!-- Title & Description -->
    <text x="26" y="88" font-family="{FONT_SANS}" font-size="25" font-weight="800" fill="{TEXT}" letter-spacing="-0.3">{esc(title)}</text>
    <text x="26" y="114" font-family="{FONT_SANS}" font-size="12.5" fill="{MUTED}">{esc(desc1)}</text>
    <text x="26" y="132" font-family="{FONT_SANS}" font-size="12.5" fill="{MUTED}">{esc(desc2)}</text>

    <!-- Footer Bar -->
    <line x1="26" y1="150" x2="{W - 26}" y2="150" stroke="{BORDER}" stroke-width="1"/>
    <text x="26" y="172" font-family="{FONT_MONO}" font-size="10.8" fill="{TEXT}" font-weight="600">{esc(footer_left)}</text>
    <text x="{W - 26}" y="172" text-anchor="end" font-family="{FONT_MONO}" font-size="10.8" fill="{accent}">{esc(footer_right)} ↗</text>

    <!-- Staggered Diagonal Glass Sheen -->
    <rect x="0" y="0" width="130" height="{H}" fill="url(#cSheen_{card_id})" class="c-sheen"/>
  </g>

  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
'''


def build_project_cards(m: dict[str, Any]) -> dict[str, str]:
    hnbgu = m["repos_by_name"].get("HNBGU_app", {})
    stars_h = hnbgu.get("stargazerCount", 1)

    # Motif 1: CampusOne Radar + Orbit Signal
    motif_campus = f'''
    <g transform="translate(495, 86)">
      <circle cx="0" cy="0" r="32" fill="none" stroke="{VIOLET}" stroke-opacity="0.22" stroke-width="1.2"/>
      <circle cx="0" cy="0" r="52" fill="none" stroke="{CYAN}" stroke-opacity="0.16" stroke-width="1" stroke-dasharray="4 5"/>
      <circle cx="0" cy="0" r="34" fill="none" stroke="{VIOLET}" stroke-width="1.6" class="radar-ring"/>
      <circle cx="0" cy="0" r="34" fill="none" stroke="{CYAN}" stroke-width="1.4" class="radar-ring" style="animation-delay:-1.6s"/>
      <g class="spin-slow">
        <line x1="0" y1="0" x2="48" y2="0" stroke="{CYAN}" stroke-width="2" stroke-linecap="round" opacity="0.8"/>
        <circle cx="48" cy="0" r="3.2" fill="{CYAN}"/>
      </g>
      <circle cx="0" cy="0" r="14" fill="#13192D" stroke="{VIOLET}" stroke-width="1.8"/>
      <text x="0" y="4.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" font-weight="800" fill="{TEXT}">C1</text>
    </g>'''

    # Motif 2: LastWave Spinning Disc + 7-bar Audio Equalizer
    bars = []
    for i, (bh, dur, delay, col) in enumerate([
        (26, 0.78, 0.0, CYAN),
        (44, 0.62, -0.2, ROSE),
        (32, 0.90, -0.45, VIOLET),
        (52, 0.68, -0.1, CYAN),
        (36, 0.84, -0.35, ROSE),
        (24, 0.96, -0.5, VIOLET),
        (40, 0.72, -0.25, CYAN),
    ]):
        bx = 442 + i * 11
        bars.append(
            f'<rect x="{bx}" y="{118 - bh}" width="6" height="{bh}" rx="3" fill="{col}" fill-opacity="0.85" '
            f'class="eq-b" style="transform-origin:{bx + 3}px 118px;animation-duration:{dur}s;animation-delay:{delay}s"/>'
        )
    motif_lastwave = f'''
    <g>
      <g transform="translate(526, 56)" class="spin-slow">
        <circle cx="0" cy="0" r="24" fill="#0E1324" stroke="{ROSE}" stroke-opacity="0.55" stroke-width="1.2"/>
        <circle cx="0" cy="0" r="15" fill="none" stroke="{CYAN}" stroke-opacity="0.35" stroke-dasharray="14 8" stroke-width="1.2"/>
        <circle cx="0" cy="0" r="5" fill="{ROSE}"/>
      </g>
      {"".join(bars)}
    </g>'''

    # Motif 3: Social Mesh Network with Signal Packets
    motif_social = f'''
    <g>
      <path id="sEdge1" d="M 455 58 L 512 42 L 542 94 L 478 118 Z" fill="none" stroke="{SKY}" stroke-opacity="0.3" stroke-width="1.2"/>
      <line x1="455" y1="58" x2="542" y2="94" stroke="{VIOLET}" stroke-opacity="0.25" stroke-width="1"/>
      <line x1="512" y1="42" x2="478" y2="118" stroke="{CYAN}" stroke-opacity="0.25" stroke-width="1"/>
      <circle cx="455" cy="58" r="6" fill="#0F172A" stroke="{SKY}" stroke-width="1.8" class="node-ping"/>
      <circle cx="512" cy="42" r="5" fill="#0F172A" stroke="{CYAN}" stroke-width="1.8" class="node-ping" style="animation-delay:-0.8s"/>
      <circle cx="542" cy="94" r="6.5" fill="#0F172A" stroke="{VIOLET}" stroke-width="1.8" class="node-ping" style="animation-delay:-1.5s"/>
      <circle cx="478" cy="118" r="5.5" fill="#0F172A" stroke="{EMERALD}" stroke-width="1.8" class="node-ping" style="animation-delay:-2.1s"/>
      <circle r="3" fill="#FFFFFF">
        <animateMotion dur="4.4s" repeatCount="indefinite"><mpath href="#sEdge1"/></animateMotion>
      </circle>
    </g>'''

    # Motif 4: Baghbaan Rotating Geometric Lotus Bloom
    petals = []
    for deg in range(0, 360, 45):
        petals.append(
            f'<ellipse cx="0" cy="-22" rx="10" ry="22" fill="{EMERALD}" fill-opacity="0.14" '
            f'stroke="{AMBER}" stroke-opacity="0.52" stroke-width="1" transform="rotate({deg})"/>'
        )
    motif_baghbaan = f'''
    <g transform="translate(502, 82)">
      <g class="spin-slow">{"".join(petals)}</g>
      <g class="spin-rev">
        <circle cx="0" cy="0" r="30" fill="none" stroke="{EMERALD}" stroke-opacity="0.35" stroke-dasharray="4 6" stroke-width="1.2"/>
      </g>
      <circle cx="0" cy="0" r="8" fill="{AMBER}"/>
    </g>'''

    return {
        "card-campusone.svg": card_shell(
            "campus", VIOLET, CYAN,
            "FLAGSHIP · VEDA LAB", "CampusOne", "vibhansh0406 / HNBGU_app",
            "Offline-first Android companion for HNBGU students —",
            "attendance, timetable, PYQs, notices & Lost + Found.",
            "Kotlin · PLpgSQL · EN + HI", f"★ {stars_h} · View repo",
            motif_campus, "0s",
        ),
        "card-lastwave.svg": card_shell(
            "lastwave", ROSE, CYAN,
            "FORK · AUDIOPHILE", "LastWave Native", "vibhansh0406 / LastWave-Native",
            "Material YouTube Music client with Liquid Glass UI,",
            "Bit-Perfect playback, Automix & Lossless addons.",
            "Kotlin · Android Audio", "Explore fork",
            motif_lastwave, "-2.1s",
        ),
        "card-social.svg": card_shell(
            "social", SKY, VIOLET,
            "WEB APP · FULL-STACK", "Social-", "vibhansh0406 / Social-",
            "TypeScript-powered social experience built for fast",
            "interactions, clean UI motion & responsive flows.",
            "TypeScript · CSS · JS", "View repo",
            motif_social, "-4.2s",
        ),
        "card-baghbaan.svg": card_shell(
            "baghbaan", EMERALD, AMBER,
            "CREATIVE WEB", "Baghbaan", "vibhansh0406 / Baghbaan",
            "Interactive JavaScript web build crafted with expressive",
            "visuals, lightweight architecture & smooth animations.",
            "JavaScript · HTML · CSS", "View repo",
            motif_baghbaan, "-6.3s",
        ),
    }


# ---------------------------------------------------------------------------
# 5. NEON OBSIDIAN CONTRIBUTION MATRIX (1200 x 232)
# ---------------------------------------------------------------------------
def build_heatmap(m: dict[str, Any]) -> str:
    W, H = 1200, 232
    weeks = m["weeks"][-52:]
    cell = 15
    gap = 6
    step = cell + gap
    start_x = 58
    start_y = 70

    def tile_color(count: int) -> tuple[str, float]:
        if count == 0:
            return "#111626", 0.9
        if count <= 4:
            return "#2D1E5B", 1.0
        if count <= 14:
            return "#5B3CC4", 1.0
        if count <= 40:
            return "#A78BFA", 1.0
        return "#22D3EE", 1.0

    # Month labels along top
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
            mx = start_x + wi * step
            months_svg.append(f'<text x="{mx}" y="{start_y - 12}" font-family="{FONT_MONO}" font-size="10" fill="{MUTED}">{mon}</text>')
            last_month = mon

    # Day labels
    day_labels = [(1, "Mon"), (3, "Wed"), (5, "Fri")]
    day_svg = [
        f'<text x="{start_x - 12}" y="{start_y + r * step + 11}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{DIM}">{lbl}</text>'
        for r, lbl in day_labels
    ]

    tiles = []
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            r = day.get("weekday", 0)
            c = day["contributionCount"]
            x = start_x + wi * step
            y = start_y + r * step
            fill, op = tile_color(c)
            if c > 40:
                delay = -((wi * 7 + r) % 13) * 0.25
                tiles.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="{fill}" '
                    f'class="peak-tile" style="animation-delay:{delay:.2f}s"/>'
                )
            else:
                tiles.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="{fill}" fill-opacity="{op}"/>'
                )

    grid_w = len(weeks) * step
    grid_h = 7 * step

    # Legend
    legend_x = W - 210
    legend_swatches = [("#111626", "0"), ("#2D1E5B", ""), ("#5B3CC4", ""), ("#A78BFA", ""), ("#22D3EE", "")]
    legend_svg = [f'<text x="{legend_x - 8}" y="35" text-anchor="end" font-family="{FONT_MONO}" font-size="9.8" fill="{DIM}">LESS</text>']
    for i, (lc, _) in enumerate(legend_swatches):
        legend_svg.append(f'<rect x="{legend_x + i * 16}" y="25" width="12" height="12" rx="3" fill="{lc}"/>')
    legend_svg.append(f'<text x="{legend_x + 88}" y="35" font-family="{FONT_MONO}" font-size="9.8" fill="{DIM}">MORE</text>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="hmClip">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18"/>
    </clipPath>
    <clipPath id="gridClip">
      <rect x="{start_x}" y="{start_y}" width="{grid_w}" height="{grid_h}" rx="6"/>
    </clipPath>
    <linearGradient id="hmBg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#090C16"/>
      <stop offset="100%" stop-color="#06070C"/>
    </linearGradient>
    <linearGradient id="waveScan" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <style>
    .peak-tile {{
      animation: peakGlow 2.8s ease-in-out infinite;
    }}
    @keyframes peakGlow {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.55; }}
    }}
    .matrix-wave {{
      animation: mWave 7.5s linear infinite;
    }}
    @keyframes mWave {{
      0%   {{ transform: translateX({start_x - 160}px) skewX(-18deg); opacity: 0; }}
      10%  {{ opacity: 1; }}
      82%  {{ opacity: 1; }}
      100% {{ transform: translateX({start_x + grid_w + 40}px) skewX(-18deg); opacity: 0; }}
    }}
  </style>

  <g clip-path="url(#hmClip)">
    <rect width="{W}" height="{H}" fill="url(#hmBg)"/>

    <!-- Header -->
    <g font-family="{FONT_MONO}" font-size="11.5">
      <circle cx="42" cy="31" r="4" fill="{EMERALD}"/>
      <text x="55" y="35" fill="{TEXT}" font-weight="700" letter-spacing="1.6">CONTRIBUTION PULSE MATRIX</text>
      <text x="292" y="35" fill="{DIM}">//  {m["total_contributions"]:,} TOTAL · {m["active_days"]} ACTIVE DAYS</text>
    </g>

    {"".join(legend_svg)}
    {"".join(months_svg)}
    {"".join(day_svg)}
    {"".join(tiles)}

    <!-- Diagonal Scanning Energy Wave -->
    <g clip-path="url(#gridClip)">
      <rect x="0" y="{start_y - 10}" width="130" height="{grid_h + 20}" fill="url(#waveScan)" class="matrix-wave"/>
    </g>
  </g>

  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
'''


# ---------------------------------------------------------------------------
# 6. KINETIC HORIZON FOOTER (1200 x 126)
# ---------------------------------------------------------------------------
def build_footer(m: dict[str, Any]) -> str:
    W, H = 1200, 126
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  <defs>
    <clipPath id="ftClip">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18"/>
    </clipPath>
    <linearGradient id="ftBg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#06070C"/>
      <stop offset="100%" stop-color="#0B0F1E"/>
    </linearGradient>
    <linearGradient id="rib1" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.35"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="{ROSE}" stop-opacity="0.35"/>
    </linearGradient>
    <linearGradient id="rib2" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.18"/>
      <stop offset="50%" stop-color="{VIOLET}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{EMERALD}" stop-opacity="0.22"/>
    </linearGradient>
    <linearGradient id="starTail" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0.95"/>
    </linearGradient>
  </defs>

  <style>
    .wave-a {{
      animation: slideWaveA 12s linear infinite;
    }}
    .wave-b {{
      animation: slideWaveB 16s linear infinite;
    }}
    @keyframes slideWaveA {{
      0%   {{ transform: translateX(0px); }}
      100% {{ transform: translateX(-600px); }}
    }}
    @keyframes slideWaveB {{
      0%   {{ transform: translateX(-600px); }}
      100% {{ transform: translateX(0px); }}
    }}
    .comet {{
      animation: shoot 7s ease-in infinite;
    }}
    @keyframes shoot {{
      0%   {{ transform: translate(-180px, 0px); opacity: 0; }}
      10%  {{ opacity: 1; }}
      35%  {{ transform: translate(1280px, 16px); opacity: 0; }}
      100% {{ transform: translate(1280px, 16px); opacity: 0; }}
    }}
  </style>

  <g clip-path="url(#ftClip)">
    <rect width="{W}" height="{H}" fill="url(#ftBg)"/>

    <!-- Multi-Layer Seamless Scrolling Waves -->
    <g class="wave-a">
      <path d="M 0 92 Q 150 68 300 92 T 600 92 T 900 92 T 1200 92 T 1500 92 T 1800 92 L 1800 132 L 0 132 Z"
            fill="url(#rib1)" fill-opacity="0.24"/>
      <path d="M 0 92 Q 150 68 300 92 T 600 92 T 900 92 T 1200 92 T 1500 92 T 1800 92"
            fill="none" stroke="url(#rib1)" stroke-width="1.6"/>
    </g>

    <g class="wave-b">
      <path d="M 0 102 Q 150 120 300 102 T 600 102 T 900 102 T 1200 102 T 1500 102 T 1800 102 L 1800 132 L 0 132 Z"
            fill="url(#rib2)" fill-opacity="0.32"/>
      <path d="M 0 102 Q 150 120 300 102 T 600 102 T 900 102 T 1200 102 T 1500 102 T 1800 102"
            fill="none" stroke="url(#rib2)" stroke-width="1.4"/>
    </g>

    <!-- Shooting Star Across Horizon -->
    <g class="comet">
      <line x1="0" y1="20" x2="115" y2="20" stroke="url(#starTail)" stroke-width="2" stroke-linecap="round"/>
      <circle cx="115" cy="20" r="2.6" fill="#FFFFFF"/>
    </g>

    <!-- Sign-Off Typography -->
    <text x="{W / 2:.0f}" y="44" text-anchor="middle" font-family="{FONT_MONO}" font-size="13" font-weight="700" letter-spacing="4.2" fill="{TEXT}">BUILD  ·  SHIP  ·  REPEAT</text>
    <text x="{W / 2:.0f}" y="66" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.8" fill="{MUTED}">CRAFTED BY VIBHANSH  //  VEDA LAB  ·  {m["year"]}</text>
  </g>

  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate animated GitHub profile SVGs")
    parser.add_argument("--data", type=Path, default=None, help="Path to GraphQL JSON snapshot")
    args = parser.parse_args()

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    raw = load_data(args.data)
    metrics = compute_metrics(raw)

    outputs: dict[str, str] = {
        "hero.svg": build_hero(metrics),
        "telemetry.svg": build_telemetry(metrics),
        "stack-orbit.svg": build_stack_orbit(metrics),
        "heatmap-matrix.svg": build_heatmap(metrics),
        "footer.svg": build_footer(metrics),
    }
    outputs.update(build_project_cards(metrics))

    for filename, content in outputs.items():
        target = ASSETS_DIR / filename
        target.write_text(content, encoding="utf-8")
        print(f"Generated {target.relative_to(ROOT)} ({len(content):,} bytes)")

    print("Done! All 9 motion-graphics SVGs generated successfully.")


if __name__ == "__main__":
    main()
