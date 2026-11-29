#!/usr/bin/env python3
"""
Generates an original, copyright-free 8-bit pixel animated SVG display:
"ARCADE.SYS // PAC-COMMIT MAZE" — combining an animated 8-bit pixel
character mascot with an 8-bit Pac-Man that weaves through ALL 7 rows of
the user's REAL 53-week GitHub contribution grid and EATS every active green
commit square one-by-one, complete with 2 patrolling 8-bit pixel ghosts
(Red & Cyan), RPG HUD stats (LVL, XP, RANK, STREAK, Hearts), Peak-Week
Cherry Power-Up, floating +100/CHOMP! pop-ups, and retro CRT scanlines.

Data source priority:
1. --html <path> (local saved https://github.com/users/<user>/contributions HTML)
2. --grid-json <path> (pre-parsed grid JSON for offline preview/regeneration)
3. Live public fetch from https://github.com/users/<user>/contributions (no token required!)
4. GitHub GraphQL API if GITHUB_TOKEN is provided
"""

import argparse
import datetime as dt
import json
import os
import re
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "fhariyadi-dev")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

LEVEL_COLORS = {
    0: "#141A29",
    1: "#0E4429",
    2: "#006D32",
    3: "#26A641",
    4: "#39D353",
}

LEVEL_HIGHLIGHTS = {
    1: "#196127",
    2: "#15803D",
    3: "#4ADE80",
    4: "#86EFAC",
}


def parse_contributions_html(html: str) -> list[tuple[str, int]]:
    matches = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    if not matches:
        rev = re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', html)
        matches = [(d, l) for l, d in rev]
    dedup = {d: int(l) for d, l in matches}
    return sorted(dedup.items())


def fetch_public_contributions(username: str) -> list[tuple[str, int]]:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "yuna-pac-commit/6.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8")
    days = parse_contributions_html(html)
    if not days:
        raise RuntimeError("No contribution cells found in public HTML")
    return days


def fetch_graphql_contributions(username: str, token: str) -> list[tuple[str, int]]:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "yuna-pac-commit/6.0",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days: list[tuple[str, int]] = []
    for week in weeks:
        for day in week["contributionDays"]:
            c = day["contributionCount"]
            lvl = 0 if c == 0 else (1 if c <= 1 else (2 if c <= 3 else (3 if c <= 6 else 4)))
            days.append((day["date"], lvl))
    days.sort()
    return days


def arrange_calendar_columns(days: list[tuple[str, int]]) -> tuple[list[list[int | None]], list[tuple[int, str]], int]:
    parsed = [(dt.date.fromisoformat(d), lvl) for d, lvl in days]
    first_date = parsed[0][0]
    first_sun = first_date - dt.timedelta(days=(first_date.weekday() + 1) % 7)
    last_date = parsed[-1][0]
    num_weeks = ((last_date - first_sun).days // 7) + 1

    if num_weeks > 53:
        shift = num_weeks - 53
        first_sun += dt.timedelta(days=shift * 7)
        num_weeks = 53

    columns: list[list[int | None]] = [[None] * 7 for _ in range(num_weeks)]
    active_days = 0
    for date_obj, lvl in parsed:
        delta = (date_obj - first_sun).days
        if delta < 0:
            continue
        col = delta // 7
        row = delta % 7
        if col < num_weeks:
            columns[col][row] = lvl
            if lvl > 0:
                active_days += 1

    month_labels: list[tuple[int, str]] = []
    seen_ym: set[tuple[int, int]] = set()
    for col in range(num_weeks):
        week_date = first_sun + dt.timedelta(days=col * 7)
        ym = (week_date.year, week_date.month)
        if ym not in seen_ym:
            seen_ym.add(ym)
            if not month_labels or col - month_labels[-1][0] >= 3:
                month_labels.append((col, week_date.strftime("%b")))

    return columns, month_labels, active_days


def compute_real_stats(columns: list[list[int | None]], month_labels: list[tuple[int, str]]) -> dict:
    best_streak = 0
    cur_streak = 0
    peak_col = 0
    peak_score = -1

    for c, col_days in enumerate(columns):
        week_score = 0
        for lvl in col_days:
            if lvl is None:
                continue
            week_score += lvl
            if lvl > 0:
                cur_streak += 1
                if cur_streak > best_streak:
                    best_streak = cur_streak
            else:
                cur_streak = 0
        if week_score >= peak_score:
            peak_score = week_score
            peak_col = c

    peak_month = month_labels[0][1].upper() if month_labels else "YR"
    for mcol, mlabel in month_labels:
        if mcol <= peak_col:
            peak_month = mlabel.upper()

    return {
        "best_streak": best_streak,
        "peak_col": peak_col,
        "peak_score": peak_score,
        "peak_month": peak_month,
    }


def render_pixel_ghost(body_color: str, shine_color: str) -> str:
    """Render a crisp 12x12 8-bit Pac-Man Ghost at local (0, 0)."""
    return f"""        <rect x="3" y="0" width="6" height="2" fill="{body_color}"/>
        <rect x="1" y="2" width="10" height="2" fill="{body_color}"/>
        <rect x="0" y="4" width="12" height="5" fill="{body_color}"/>
        <rect x="2" y="2" width="2" height="2" fill="{shine_color}"/>
        <rect x="2" y="3" width="3" height="3" fill="#FFFFFF"/>
        <rect x="7" y="3" width="3" height="3" fill="#FFFFFF"/>
        <rect x="3" y="4" width="2" height="2" fill="#1D4ED8"/>
        <rect x="8" y="4" width="2" height="2" fill="#1D4ED8"/>
        <rect x="0" y="9" width="3" height="3" fill="{body_color}"/>
        <rect x="4" y="9" width="4" height="3" fill="{body_color}"/>
        <rect x="9" y="9" width="3" height="3" fill="{body_color}"/>"""


def render_sparkle_and_popup(cx: float, cy: float, label: str, delay_s: float, color: str) -> str:
    return f"""    <g class="hit-fx" style="animation-delay: {delay_s:.2f}s;" shape-rendering="crispEdges">
      <rect x="{cx - 7:.1f}" y="{cy - 7:.1f}" width="3" height="3" fill="#FACC15"/>
      <rect x="{cx + 4:.1f}" y="{cy - 7:.1f}" width="3" height="3" fill="#38BDF8"/>
      <rect x="{cx - 7:.1f}" y="{cy + 4:.1f}" width="3" height="3" fill="#22C55E"/>
      <rect x="{cx + 4:.1f}" y="{cy + 4:.1f}" width="3" height="3" fill="#FFFFFF"/>
      <text x="{cx:.1f}" y="{cy - 10:.1f}" text-anchor="middle" class="px" font-size="8.5" font-weight="800" fill="{color}">{label}</text>
    </g>"""


def build_svg(columns: list[list[int | None]], month_labels: list[tuple[int, str]], active_days: int) -> str:
    num_weeks = len(columns)
    tile = 9
    gap = 2
    step = tile + gap
    grid_w = num_weeks * step - gap
    start_x = int(252 + (626 - grid_w) / 2)
    start_y = 98

    stats = compute_real_stats(columns, month_labels)
    best_streak = stats["best_streak"]
    peak_col = stats["peak_col"]
    peak_month = stats["peak_month"]

    level = max(1, active_days // 5 + 1)
    xp_pct = ((active_days % 5) * 20) or 100
    xp_fill_w = int((140 * xp_pct) / 100)
    rank = "S" if active_days >= 60 else ("A" if active_days >= 30 else ("B" if active_days >= 15 else "C"))

    months_svg = []
    for col, label in month_labels:
        mx = start_x + col * step
        months_svg.append(
            f'    <text x="{mx}" y="89" class="px" font-size="8.5" font-weight="700" fill="#64748B">{label.upper()}</text>'
        )

    # Serpentine Pac-Man path across all 7 rows (16s cycle: 0%..91% eating, 91%..100% reset)
    # Row r spans t_start = r*13.0 to t_eat_end = r*13.0 + 12.2, then 0.8% step down.
    row_dur = 13.0
    row_run = 12.2
    end_dx = (num_weeks - 1) * step  # horizontal span from col 0 to col num_weeks-1

    pac_pos_frames = []
    pac_dir_frames = []
    ghost_chase_frames = []

    for r in range(7):
        t0 = round(r * row_dur, 1)
        t1 = round(t0 + row_run, 1)
        dy = r * step
        if r % 2 == 0:
            x0, x1 = 0, end_dx
            dir_val = "scaleX(1)"
        else:
            x0, x1 = end_dx, 0
            dir_val = "scaleX(-1)"

        pac_pos_frames.append(f"{t0}% {{ transform: translate({x0}px, {dy}px); }}")
        pac_pos_frames.append(f"{t1}% {{ transform: translate({x1}px, {dy}px); }}")
        pac_dir_frames.append(f"{t0}%, {t1}% {{ transform: {dir_val}; }}")

        # Red ghost follows ~3.5% behind Pac-Man through the maze rows
        gt0 = round(min(94.0, t0 + 3.5), 1)
        gt1 = round(min(95.0, t1 + 3.5), 1)
        if gt0 < gt1:
            ghost_chase_frames.append(f"{gt0}% {{ transform: translate({x0}px, {dy}px); }}")
            ghost_chase_frames.append(f"{gt1}% {{ transform: translate({x1}px, {dy}px); }}")

    pac_pos_frames.append("93.5% { opacity: 1; transform: translate(" + str(end_dx) + "px, " + str(6 * step) + "px); }")
    pac_pos_frames.append("95.5% { opacity: 0; transform: translate(" + str(end_dx) + "px, " + str(6 * step) + "px); }")
    pac_pos_frames.append("97% { opacity: 0; transform: translate(0px, 0px); }")
    pac_pos_frames.append("100% { opacity: 1; transform: translate(0px, 0px); }")
    pac_dir_frames.append("93.5%, 100% { transform: scaleX(1); }")

    ghost_chase_frames.insert(0, "0%, 3.4% { transform: translate(0px, 0px); opacity: 0; }")
    ghost_chase_frames.insert(1, "4.0% { transform: translate(0px, 0px); opacity: 1; }")
    ghost_chase_frames.append("96.5% { opacity: 0; transform: translate(" + str(end_dx) + "px, " + str(6 * step) + "px); }")
    ghost_chase_frames.append("100% { opacity: 0; transform: translate(0px, 0px); }")

    pac_pos_css = "\n      ".join(pac_pos_frames)
    pac_dir_css = "\n      ".join(pac_dir_frames)
    ghost_chase_css = "\n      ".join(ghost_chase_frames)

    # Render base empty grid + eatable green commit tiles synced to Pac-Man arrival
    base_tiles_svg = []
    eat_tiles_svg = []
    eat_buckets: set[str] = set()
    eaten_popups: list[tuple[float, float, float, str]] = []

    for c in range(num_weeks):
        for r in range(7):
            lvl = columns[c][r]
            if lvl is None:
                continue
            x = start_x + c * step
            y = start_y + r * step
            # Dark base tile always sits underneath so eaten cells leave dark empty squares
            base_tiles_svg.append(
                f'    <rect x="{x}" y="{y}" width="{tile}" height="{tile}" fill="#141A29"/>'
            )
            if lvl > 0:
                u = (c / max(1, num_weeks - 1)) if (r % 2 == 0) else ((num_weeks - 1 - c) / max(1, num_weeks - 1))
                p_eat = r * row_dur + u * row_run
                bucket_val = round(p_eat / 1.5) * 1.5
                bucket_val = max(1.0, min(91.5, bucket_val))
                b_id = f"{bucket_val:.1f}".replace(".", "_")
                eat_buckets.add(b_id)

                fill = LEVEL_COLORS.get(lvl, "#0E4429")
                hi = LEVEL_HIGHLIGHTS.get(lvl, "")
                hi_rect = f'<rect x="{x + 1}" y="{y + 1}" width="2" height="2" fill="{hi}"/>' if hi else ""
                eat_tiles_svg.append(
                    f'    <g class="eat-{b_id}"><rect x="{x}" y="{y}" width="{tile}" height="{tile}" fill="{fill}"/>{hi_rect}</g>'
                )
                if lvl >= 3:
                    eaten_popups.append((x + tile / 2, y + tile / 2, (p_eat / 100.0) * 16.0, "+100"))

    # Emit quantized eat keyframes (max ~60 rules)
    eat_css_rules = []
    for b_id in sorted(eat_buckets):
        b_num = float(b_id.replace("_", "."))
        pre = max(0.2, round(b_num - 0.5, 1))
        post = min(93.0, round(b_num + 0.5, 1))
        eat_css_rules.append(
            f"@keyframes eat_{b_id} {{ 0%, {pre}% {{ opacity: 1; }} {post}%, 95.5% {{ opacity: 0; }} 98.5%, 100% {{ opacity: 1; }} }}"
        )
        eat_css_rules.append(f".eat-{b_id} {{ animation: eat_{b_id} 16s linear infinite; }}")
    eat_css_str = "\n    ".join(eat_css_rules)

    # Pick up to 4 well-spaced popups so screen stays clean
    fx_svg = []
    if eaten_popups:
        eaten_popups.sort(key=lambda item: item[2])
        last_t = -10.0
        count = 0
        for cx, cy, delay_s, lbl in eaten_popups:
            if delay_s - last_t >= 2.8 and count < 4:
                fx_svg.append(render_sparkle_and_popup(cx, cy, "+100", delay_s, "#FACC15"))
                last_t = delay_s
                count += 1

    # Pac-Dots corridor track below the grid (y = 204)
    corridor_dots_svg = []
    for i in range(0, grid_w - 14, 18):
        dx = start_x + 8 + i
        corridor_dots_svg.append(
            f'    <rect x="{dx}" y="204" width="3" height="3" fill="#FDE047" opacity="0.7"/>'
        )

    red_ghost_svg = render_pixel_ghost("#EF4444", "#FCA5A5")
    cyan_ghost_svg = render_pixel_ghost("#38BDF8", "#BAE6FD")

    pac_origin_x = start_x + 4.5 - 6.5
    pac_origin_y = start_y + 4.5 - 6.5
    ghost_origin_x = start_x + 4.5 - 6.0
    ghost_origin_y = start_y + 4.5 - 6.0

    months_str = "\n".join(months_svg)
    base_tiles_str = "\n".join(base_tiles_svg)
    eat_tiles_str = "\n".join(eat_tiles_svg)
    dots_str = "\n".join(corridor_dots_svg)
    fx_str = "\n".join(fx_svg)
    score_val = f"{active_days * 150 + best_streak * 50:05d}"

    return f"""<svg width="900" height="296" viewBox="0 0 900 296" fill="none" xmlns="http://www.w3.org/2000/svg" shape-rendering="crispEdges">
  <defs>
    <pattern id="arcadePixelGrid" width="16" height="16" patternUnits="userSpaceOnUse">
      <path d="M 16 0 L 0 0 0 16" fill="none" stroke="#131B2E" stroke-width="1"/>
    </pattern>
    <pattern id="crtScanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="#000000" fill-opacity="0.22"/>
    </pattern>
    <clipPath id="arcadeClip">
      <rect x="4" y="4" width="888" height="284"/>
    </clipPath>
    <clipPath id="groundClip">
      <rect x="26" y="191" width="204" height="16"/>
    </clipPath>
  </defs>

  <style>
    .px {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, monospace; }}

    @keyframes pixelRunBounce {{
      0%, 100% {{ transform: translateY(0px); }}
      50% {{ transform: translateY(-4px); }}
    }}
    @keyframes legLeftStep {{
      0%, 49% {{ transform: translateY(0px); }}
      50%, 100% {{ transform: translateY(-5px); }}
    }}
    @keyframes legRightStep {{
      0%, 49% {{ transform: translateY(-5px); }}
      50%, 100% {{ transform: translateY(0px); }}
    }}
    @keyframes scarfFlutter {{
      0%, 49% {{ transform: translate(0px, 0px); }}
      50%, 100% {{ transform: translate(2px, -3px); }}
    }}
    @keyframes groundScroll {{
      0% {{ transform: translateX(0px); }}
      100% {{ transform: translateX(-24px); }}
    }}
    @keyframes pixelBlink {{
      0%, 82%, 100% {{ transform: scaleY(1); }}
      88%, 94% {{ transform: scaleY(0.2); }}
    }}
    @keyframes waveArm {{
      0%, 49% {{ transform: translateY(0px); }}
      50%, 100% {{ transform: translateY(-5px); }}
    }}
    @keyframes ledFlash {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0.3; }}
    }}
    @keyframes heartBeat {{
      0%, 49% {{ transform: scale(1); }}
      50%, 100% {{ transform: scale(1.12); }}
    }}
    @keyframes eqStep1 {{
      0%, 49% {{ height: 6px; y: 236px; }}
      50%, 100% {{ height: 13px; y: 229px; }}
    }}
    @keyframes eqStep2 {{
      0%, 49% {{ height: 13px; y: 229px; }}
      50%, 100% {{ height: 6px; y: 236px; }}
    }}
    @keyframes eqStep3 {{
      0%, 49% {{ height: 9px; y: 233px; }}
      50%, 100% {{ height: 14px; y: 228px; }}
    }}
    @keyframes pacGridPath {{
      {pac_pos_css}
    }}
    @keyframes pacFlipDir {{
      {pac_dir_css}
    }}
    @keyframes pacChompOpen {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    @keyframes pacChompClosed {{
      0%, 49% {{ opacity: 0; }}
      50%, 100% {{ opacity: 1; }}
    }}
    @keyframes ghostChaseGrid {{
      {ghost_chase_css}
    }}
    @keyframes ghostCyanCorridor {{
      0% {{ transform: translateX({end_dx}px) translateY(0px); }}
      25% {{ transform: translateX({end_dx // 2}px) translateY(-2px); }}
      50% {{ transform: translateX(0px) translateY(0px); }}
      75% {{ transform: translateX({end_dx // 2}px) translateY(-2px); }}
      100% {{ transform: translateX({end_dx}px) translateY(0px); }}
    }}
    @keyframes hitFxCycle {{
      0%, 100% {{ opacity: 0; transform: translateY(4px); }}
      3%, 10% {{ opacity: 1; transform: translateY(-4px); }}
      14%, 99% {{ opacity: 0; transform: translateY(-10px); }}
    }}
    @keyframes bubbleFloat {{
      0%, 49% {{ transform: translateY(0px); }}
      50%, 100% {{ transform: translateY(-3px); }}
    }}

    {eat_css_str}

    .px-char {{ animation: pixelRunBounce 0.55s steps(2) infinite; }}
    .px-leg-l {{ animation: legLeftStep 0.55s steps(2) infinite; }}
    .px-leg-r {{ animation: legRightStep 0.55s steps(2) infinite; }}
    .px-scarf {{ animation: scarfFlutter 0.55s steps(2) infinite; }}
    .px-ground {{ animation: groundScroll 0.8s steps(4) infinite; }}
    .px-eyes {{ transform-box: fill-box; transform-origin: center; animation: pixelBlink 3.6s steps(2) infinite; }}
    .px-arm {{ animation: waveArm 0.55s steps(2) infinite; }}
    .led-step {{ animation: ledFlash 1.2s steps(2) infinite; }}
    .heart-beat {{ transform-box: fill-box; transform-origin: center; animation: heartBeat 1.2s steps(2) infinite; }}
    .eq1 {{ animation: eqStep1 0.8s steps(2) infinite; }}
    .eq2 {{ animation: eqStep2 0.7s steps(2) infinite; }}
    .eq3 {{ animation: eqStep3 0.95s steps(2) infinite; }}
    .pac-grid {{ animation: pacGridPath 16s linear infinite; }}
    .pac-dir {{ transform-box: fill-box; transform-origin: center; animation: pacFlipDir 16s steps(1) infinite; }}
    .pac-open {{ animation: pacChompOpen 0.32s steps(2) infinite; }}
    .pac-closed {{ animation: pacChompClosed 0.32s steps(2) infinite; }}
    .ghost-chase {{ animation: ghostChaseGrid 16s linear infinite; }}
    .ghost-cyan {{ animation: ghostCyanCorridor 9s linear infinite; }}
    .hit-fx {{ animation: hitFxCycle 16s steps(3) infinite; }}
    .px-bubble {{ animation: bubbleFloat 1.1s steps(2) infinite; }}
  </style>

  <!-- Hard Pixel Shadow -->
  <rect x="8" y="8" width="888" height="284" fill="#000000"/>
  <rect x="4" y="4" width="888" height="284" fill="#0A0E1A"/>

  <g clip-path="url(#arcadeClip)">
    <rect x="4" y="4" width="888" height="284" fill="#0A0E1A"/>
    <rect x="4" y="4" width="888" height="284" fill="url(#arcadePixelGrid)"/>

    <!-- Top Arcade Bezel Header -->
    <rect x="4" y="4" width="888" height="34" fill="#111827"/>
    <rect x="4" y="38" width="888" height="3" fill="#2563EB"/>

    <rect x="18" y="16" width="10" height="10" fill="#22C55E" class="led-step"/>
    <text x="36" y="25" class="px" font-size="11" font-weight="700" fill="#F5F5F4" letter-spacing="0.4">ARCADE.SYS // PAC-COMMIT MAZE</text>

    <!-- RPG Rank & Streak Badges -->
    <rect x="434" y="10" width="76" height="22" fill="#3B0764" stroke="#A855F7" stroke-width="2"/>
    <text x="472" y="25" text-anchor="middle" class="px" font-size="10" font-weight="800" fill="#E9D5FF">RANK {rank}</text>

    <rect x="518" y="10" width="102" height="22" fill="#0A0E1A" stroke="#38BDF8" stroke-width="2"/>
    <text x="569" y="25" text-anchor="middle" class="px" font-size="10" font-weight="800" fill="#7DD3FC">STREAK {best_streak}D</text>

    <rect x="628" y="10" width="122" height="22" fill="#0A0E1A" stroke="#FACC15" stroke-width="2"/>
    <text x="689" y="25" text-anchor="middle" class="px" font-size="10" font-weight="800" fill="#FACC15">SCORE {score_val}</text>

    <rect x="758" y="10" width="118" height="22" fill="#14532D" stroke="#22C55E" stroke-width="2"/>
    <text x="817" y="25" text-anchor="middle" class="px" font-size="10" font-weight="800" fill="#86EFAC">53W REAL GRID</text>

    <!-- LEFT PANEL: ANIMATED 8-BIT PIXEL DEV CHARACTER + RPG XP -->
    <rect x="20" y="50" width="216" height="206" fill="#0F172A" stroke="#38BDF8" stroke-width="2.5"/>
    <rect x="22" y="52" width="212" height="22" fill="#1E3A8A"/>
    <text x="32" y="67" class="px" font-size="10" font-weight="800" fill="#E0F2FE">PLAYER // FATHUR.PX</text>
    <rect x="218" y="59" width="8" height="8" fill="#22C55E" class="led-step"/>

    <!-- Scrolling 8-bit Pixel Ground Platform -->
    <g clip-path="url(#groundClip)">
      <rect x="26" y="191" width="204" height="4" fill="#22C55E"/>
      <rect x="26" y="195" width="204" height="12" fill="#1E293B"/>
      <g class="px-ground">
        <rect x="26" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="50" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="74" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="98" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="122" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="146" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="170" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="194" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="218" y="191" width="12" height="4" fill="#4ADE80"/>
        <rect x="34" y="198" width="8" height="4" fill="#334155"/>
        <rect x="58" y="200" width="8" height="4" fill="#334155"/>
        <rect x="82" y="198" width="8" height="4" fill="#334155"/>
        <rect x="106" y="200" width="8" height="4" fill="#334155"/>
        <rect x="130" y="198" width="8" height="4" fill="#334155"/>
        <rect x="154" y="200" width="8" height="4" fill="#334155"/>
        <rect x="178" y="198" width="8" height="4" fill="#334155"/>
        <rect x="202" y="200" width="8" height="4" fill="#334155"/>
        <rect x="226" y="198" width="8" height="4" fill="#334155"/>
      </g>
    </g>

    <!-- Animated 8-bit Pixel Gamer/Dev Character -->
    <g transform="translate(0, -4)">
      <g class="px-char">
        <rect x="108" y="84" width="40" height="4" fill="#38BDF8"/>
        <rect x="104" y="88" width="4" height="12" fill="#38BDF8"/>
        <rect x="148" y="88" width="4" height="12" fill="#38BDF8"/>
        <rect x="112" y="88" width="32" height="5" fill="#1E293B"/>
        <rect x="116" y="85" width="8" height="3" fill="#334155"/>
        <rect x="128" y="86" width="10" height="3" fill="#334155"/>
        <rect x="108" y="93" width="40" height="8" fill="#1E293B"/>

        <rect x="98" y="100" width="8" height="16" fill="#2563EB"/>
        <rect x="100" y="104" width="4" height="8" fill="#FACC15"/>
        <rect x="150" y="100" width="8" height="16" fill="#2563EB"/>
        <rect x="152" y="104" width="4" height="8" fill="#FACC15"/>

        <rect x="108" y="101" width="40" height="23" fill="#FED7AA"/>
        <rect x="108" y="101" width="10" height="5" fill="#1E293B"/>
        <rect x="122" y="101" width="12" height="4" fill="#1E293B"/>
        <rect x="140" y="101" width="8" height="5" fill="#1E293B"/>
        <rect x="112" y="121" width="32" height="3" fill="#FDBA74"/>

        <g class="px-eyes">
          <rect x="114" y="108" width="7" height="8" fill="#0F172A"/>
          <rect x="135" y="108" width="7" height="8" fill="#0F172A"/>
          <rect x="115" y="109" width="3" height="3" fill="#FFFFFF"/>
          <rect x="136" y="109" width="3" height="3" fill="#FFFFFF"/>
          <rect x="115" y="113" width="5" height="3" fill="#38BDF8"/>
          <rect x="136" y="113" width="5" height="3" fill="#38BDF8"/>
        </g>
        <rect x="110" y="116" width="4" height="3" fill="#FB7185"/>
        <rect x="142" y="116" width="4" height="3" fill="#FB7185"/>
        <rect x="124" y="118" width="8" height="2" fill="#9A3412"/>

        <rect x="108" y="124" width="40" height="6" fill="#FACC15"/>
        <g class="px-scarf">
          <rect x="94" y="126" width="14" height="6" fill="#EAB308"/>
          <rect x="88" y="130" width="8" height="5" fill="#CA8A04"/>
        </g>

        <rect x="108" y="130" width="40" height="34" fill="#2563EB"/>
        <rect x="126" y="130" width="4" height="34" fill="#1D4ED8"/>
        <rect x="116" y="142" width="24" height="14" fill="#1E40AF"/>
        <rect x="120" y="136" width="4" height="4" fill="#FACC15"/>
        <rect x="132" y="136" width="4" height="4" fill="#FACC15"/>
        <rect x="124" y="140" width="8" height="4" fill="#FACC15"/>

        <rect x="98" y="132" width="10" height="22" fill="#38BDF8"/>
        <rect x="98" y="154" width="10" height="6" fill="#FED7AA"/>
        <g class="px-arm">
          <rect x="148" y="128" width="10" height="20" fill="#38BDF8"/>
          <rect x="148" y="122" width="10" height="6" fill="#FED7AA"/>
        </g>

        <g class="px-leg-l">
          <rect x="111" y="164" width="13" height="20" fill="#475569"/>
          <rect x="113" y="164" width="4" height="18" fill="#64748B"/>
          <rect x="108" y="184" width="16" height="7" fill="#EF4444"/>
          <rect x="108" y="191" width="16" height="4" fill="#F5F5F4"/>
        </g>
        <g class="px-leg-r">
          <rect x="132" y="164" width="13" height="20" fill="#475569"/>
          <rect x="134" y="164" width="4" height="18" fill="#64748B"/>
          <rect x="132" y="184" width="16" height="7" fill="#EF4444"/>
          <rect x="132" y="191" width="16" height="4" fill="#F5F5F4"/>
        </g>
      </g>
    </g>

    <!-- Floating Mini 8-bit Pixel Speech Bubble -->
    <g transform="translate(170, 88)">
      <g class="px-bubble">
        <rect x="0" y="0" width="44" height="20" fill="#1E293B" stroke="#FACC15" stroke-width="2"/>
        <rect x="6" y="20" width="6" height="4" fill="#FACC15"/>
        <text x="22" y="13.5" text-anchor="middle" class="px" font-size="8.5" font-weight="800" fill="#4ADE80">&lt;/&gt;</text>
      </g>
    </g>

    <!-- RPG Level & XP Bar inside Left Panel -->
    <text x="32" y="220" class="px" font-size="9" font-weight="800" fill="#FACC15">LVL {level:02d}</text>
    <rect x="78" y="212" width="144" height="9" fill="#090D16" stroke="#334155" stroke-width="1"/>
    <rect x="80" y="214" width="{xp_fill_w}" height="5" fill="#22C55E"/>

    <!-- Equalizer + Status -->
    <rect x="32" y="229" width="4" height="13" fill="#22C55E" class="eq1"/>
    <rect x="39" y="229" width="4" height="13" fill="#38BDF8" class="eq2"/>
    <rect x="46" y="229" width="4" height="13" fill="#FACC15" class="eq3"/>
    <text x="58" y="241" class="px" font-size="9" font-weight="700" fill="#94A3B8">XP {xp_pct}% · CHOMP MODE</text>

    <!-- RIGHT ARENA: PAC-MAN EATING REAL GREEN COMMIT TILES -->
    <rect x="252" y="50" width="624" height="206" fill="#0B1020" stroke="#2563EB" stroke-width="2.5"/>
    <rect x="254" y="52" width="620" height="22" fill="#172554"/>
    <text x="266" y="67" class="px" font-size="9.5" font-weight="800" fill="#DBEAFE">STAGE 01 // PAC-COMMIT MAZE ({USERNAME})</text>

    <!-- 3x Pulsing Pixel Hearts in Arena Header -->
    <g transform="translate(570, 57)">
      <g class="heart-beat">
        <rect x="2" y="0" width="3" height="2" fill="#EF4444"/><rect x="7" y="0" width="3" height="2" fill="#EF4444"/>
        <rect x="0" y="2" width="12" height="3" fill="#EF4444"/><rect x="2" y="5" width="8" height="2" fill="#EF4444"/><rect x="4" y="7" width="4" height="2" fill="#EF4444"/>
      </g>
    </g>
    <g transform="translate(586, 57)">
      <g class="heart-beat" style="animation-delay: 0.2s;">
        <rect x="2" y="0" width="3" height="2" fill="#EF4444"/><rect x="7" y="0" width="3" height="2" fill="#EF4444"/>
        <rect x="0" y="2" width="12" height="3" fill="#EF4444"/><rect x="2" y="5" width="8" height="2" fill="#EF4444"/><rect x="4" y="7" width="4" height="2" fill="#EF4444"/>
      </g>
    </g>
    <g transform="translate(602, 57)">
      <g class="heart-beat" style="animation-delay: 0.4s;">
        <rect x="2" y="0" width="3" height="2" fill="#EF4444"/><rect x="7" y="0" width="3" height="2" fill="#EF4444"/>
        <rect x="0" y="2" width="12" height="3" fill="#EF4444"/><rect x="2" y="5" width="8" height="2" fill="#EF4444"/><rect x="4" y="7" width="4" height="2" fill="#EF4444"/>
      </g>
    </g>

    <!-- Arena Legend -->
    <rect x="676" y="59" width="7" height="7" fill="#FACC15"/>
    <text x="687" y="66" class="px" font-size="8.5" font-weight="700" fill="#F5F5F4">PAC</text>
    <rect x="720" y="59" width="7" height="7" fill="#EF4444"/>
    <text x="731" y="66" class="px" font-size="8.5" font-weight="700" fill="#F5F5F4">GHOSTS</text>
    <rect x="786" y="59" width="7" height="7" fill="#39D353"/>
    <text x="797" y="66" class="px" font-size="8.5" font-weight="700" fill="#F5F5F4">COMMITS</text>

    <!-- Month Labels -->
{months_str}

    <!-- Neon Blue Pac-Maze Walls Framing Grid & Lower Corridor -->
    <rect x="266" y="93" width="596" height="2" fill="#2563EB"/>
    <rect x="266" y="182" width="596" height="2" fill="#2563EB"/>
    <rect x="266" y="186" width="596" height="1" fill="#38BDF8" opacity="0.55"/>
    <rect x="266" y="222" width="596" height="2" fill="#2563EB"/>
    <rect x="266" y="226" width="596" height="1" fill="#38BDF8" opacity="0.55"/>

    <!-- Base Dark Empty Grid Cells -->
{base_tiles_str}

    <!-- Real Green Commit Tiles (Eaten sequentially as Pac-Man passes each cell!) -->
{eat_tiles_str}

    <!-- Maze Lower Corridor Pac-Dots -->
{dots_str}

    <!-- Animated 8-Bit Pac-Man Eating Through Every Row of the Contribution Grid -->
    <g transform="translate({pac_origin_x:.1f}, {pac_origin_y:.1f})">
      <g class="pac-grid">
        <g class="pac-dir" shape-rendering="crispEdges">
          <!-- Frame A: Mouth Open (13x13) -->
          <g class="pac-open">
            <rect x="3" y="0" width="7" height="2" fill="#FACC15"/>
            <rect x="1" y="2" width="10" height="2" fill="#FACC15"/>
            <rect x="0" y="4" width="8" height="2" fill="#FACC15"/>
            <rect x="0" y="6" width="6" height="2" fill="#FACC15"/>
            <rect x="0" y="8" width="9" height="2" fill="#FACC15"/>
            <rect x="1" y="10" width="10" height="2" fill="#FACC15"/>
            <rect x="3" y="11" width="7" height="2" fill="#FACC15"/>
            <rect x="7" y="2" width="2" height="2" fill="#0A0E1A"/>
          </g>
          <!-- Frame B: Mouth Closed (13x13) -->
          <g class="pac-closed">
            <rect x="3" y="0" width="7" height="2" fill="#FACC15"/>
            <rect x="1" y="2" width="11" height="2" fill="#FACC15"/>
            <rect x="0" y="4" width="13" height="6" fill="#FACC15"/>
            <rect x="1" y="10" width="11" height="2" fill="#FACC15"/>
            <rect x="3" y="11" width="7" height="2" fill="#FACC15"/>
            <rect x="7" y="2" width="2" height="2" fill="#0A0E1A"/>
          </g>
        </g>
      </g>
    </g>

    <!-- Red Ghost (Blinky) Chasing Pac-Man Through the Contribution Grid -->
    <g transform="translate({ghost_origin_x:.1f}, {ghost_origin_y:.1f})">
      <g class="ghost-chase" shape-rendering="crispEdges">
{red_ghost_svg}
      </g>
    </g>

    <!-- Cyan Ghost (Inky) Guarding the Lower Maze Corridor -->
    <g transform="translate({ghost_origin_x:.1f}, 200)">
      <g class="ghost-cyan" shape-rendering="crispEdges">
{cyan_ghost_svg}
      </g>
    </g>

    <!-- Hit Sparkles & Floating +100 / PEAK! Pop-ups -->
{fx_str}

    <!-- Bottom Legend inside Arena -->
    <text x="268" y="242" class="px" font-size="8.5" font-weight="700" fill="#FACC15">PEAK WEEK: {peak_month}</text>
    <text x="742" y="242" class="px" font-size="8.5" fill="#64748B">LESS</text>
    <rect x="772" y="234" width="8" height="8" fill="#141A29"/>
    <rect x="783" y="234" width="8" height="8" fill="#0E4429"/>
    <rect x="794" y="234" width="8" height="8" fill="#006D32"/>
    <rect x="805" y="234" width="8" height="8" fill="#26A641"/>
    <rect x="816" y="234" width="8" height="8" fill="#39D353"/>
    <text x="830" y="242" class="px" font-size="8.5" fill="#64748B">MORE</text>

    <!-- Subtle Retro CRT Scanlines Overlay over Arena -->
    <rect x="254" y="74" width="620" height="180" fill="url(#crtScanlines)"/>

    <!-- Bottom Status Ticker -->
    <text x="24" y="276" class="px" font-size="10" font-weight="700" fill="#94A3B8">&gt; GITHUB.COM/{USERNAME.upper()} · {active_days} ACTIVE DAYS · BEST STREAK {best_streak}D · PEAK {peak_month}</text>
    <text x="874" y="276" text-anchor="end" class="px" font-size="10" font-weight="800" fill="#4ADE80">SHIELD [████████] 100%</text>

    <!-- Bottom Pixel Accent Stripe -->
    <rect x="4" y="283" width="222" height="5" fill="#2563EB"/>
    <rect x="226" y="283" width="222" height="5" fill="#22C55E"/>
    <rect x="448" y="283" width="222" height="5" fill="#FACC15"/>
    <rect x="670" y="283" width="222" height="5" fill="#7C3AED"/>
  </g>

  <!-- Crisp Pixel Border + Corner Accents -->
  <rect x="4" y="4" width="888" height="284" stroke="#F5F5F4" stroke-width="3"/>
  <rect x="4" y="4" width="8" height="8" fill="#FACC15"/>
  <rect x="884" y="4" width="8" height="8" fill="#FACC15"/>
  <rect x="4" y="280" width="8" height="8" fill="#FACC15"/>
  <rect x="884" y="280" width="8" height="8" fill="#FACC15"/>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", type=str, default="", help="Optional path to saved GitHub contributions HTML")
    parser.add_argument("--grid-json", type=str, default="", help="Optional path to pre-parsed grid JSON")
    args = parser.parse_args()

    if args.grid_json:
        data = json.loads(Path(args.grid_json).read_text(encoding="utf-8"))
        columns = data["columns"]
        month_labels = [(int(c), str(lbl)) for c, lbl in data["month_labels"]]
        active_days = int(data["active_days"])
    else:
        days: list[tuple[str, int]]
        if args.html:
            days = parse_contributions_html(Path(args.html).read_text(encoding="utf-8"))
        else:
            try:
                days = fetch_public_contributions(USERNAME)
            except Exception:
                if GITHUB_TOKEN:
                    days = fetch_graphql_contributions(USERNAME, GITHUB_TOKEN)
                else:
                    raise

        columns, month_labels, active_days = arrange_calendar_columns(days)

    svg = build_svg(columns, month_labels, active_days)

    repo_root = Path(__file__).resolve().parent.parent
    out_path = repo_root / "assets" / "pixel-arcade.svg"
    out_path.write_text(svg, encoding="utf-8")
    print(f"Generated {out_path} ({len(svg)} bytes, {len(columns)} weeks, {active_days} active days)")


if __name__ == "__main__":
    main()
