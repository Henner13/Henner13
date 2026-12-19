#!/usr/bin/env python3
"""Genera una tarjeta de perfil (SVG) estilo cyberpunk con datos de GitHub.

Uso (en la Action):
    GITHUB_TOKEN=... USERNAME=Henner13 python scripts/generate_card.py

Uso en local para ver el diseño sin token ni red:
    python generate_card.py --demo --out card-demo.svg
"""
import argparse
import datetime as dt
import json
import os
import random
import urllib.request
from html import escape

API = "https://api.github.com"

# --- Paleta -----------------------------------------------------------------
BG = "#0d0221"
PANEL = "#150535"
TRACK = "#261447"
CYAN = "#00f0ff"
PINK = "#ff2a6d"
TEXT = "#c9d1d9"
HEAT = ["#1a1033", "#2b1b63", "#00a8b5", "#00d4e0", "#00f0ff"]  # 0..4


# --- Datos de GitHub ---------------------------------------------------------
def _request(path, token, payload=None):
    url = path if path.startswith("http") else API + path
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-card"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_calendar(user, token):
    """Devuelve una lista [(fecha 'AAAA-MM-DD', n_contribuciones), ...] ordenada."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    res = _request("/graphql", token, {"query": query, "variables": {"login": user}})
    if "errors" in res:
        raise RuntimeError(res["errors"])
    weeks = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    return sorted(days)


def fetch_languages(user, token, top=5):
    """Suma los bytes por lenguaje de tus repos propios (sin forks)."""
    totals = {}
    repos = _request(f"/users/{user}/repos?per_page=100&type=owner", token)
    for repo in repos:
        if repo.get("fork"):
            continue
        for lang, size in _request(repo["languages_url"], token).items():
            totals[lang] = totals.get(lang, 0) + size
    grand = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:top]
    return [(lang, size / grand * 100) for lang, size in ranked]


# --- Cálculos ----------------------------------------------------------------
def compute_streaks(days):
    counts = [c for _, c in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    # Racha actual: si hoy aún no hay contribución, la racha sigue viva (hasta que acabe el día)
    idx = len(counts) - 1
    if idx >= 0 and counts[idx] == 0:
        idx -= 1
    current = 0
    while idx >= 0 and counts[idx] > 0:
        current += 1
        idx -= 1
    return current, longest, sum(counts)


def demo_data():
    random.seed(13)
    start = dt.date(2025, 12, 8)
    days = []
    for i in range(365):
        d = start + dt.timedelta(days=i)
        days.append((d.isoformat(), random.choice([0, 0, 0, 1, 2, 3, 5, 8])))
    days[-1] = (days[-1][0], 0)
    langs = [("Python", 41.0), ("Shell", 23.5), ("CSS", 14.2), ("HTML", 11.0), ("Java", 6.3)]
    return days, langs


# --- Render SVG --------------------------------------------------------------
def heat_level(count, peak):
    if count <= 0 or peak <= 0:
        return 0
    return min(4, 1 + int(count / peak * 3.999))


def render(user, days, langs, today):
    current, longest, total = compute_streaks(days)
    W, H = 800, 300
    out = []
    add = out.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="Perfil de GitHub de {escape(user)}">')
    add(f'''<defs>
  <linearGradient id="bar" x1="0" x2="1"><stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
  <filter id="glow" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<style>
  text {{ font-family: 'Courier New', Courier, monospace; }}
  .lbl {{ font-size: 11px; fill: {CYAN}; letter-spacing: 1.5px; }}
  .num {{ font-size: 40px; font-weight: bold; fill: #ffffff; }}
  .unit {{ font-size: 11px; fill: {TEXT}; opacity: .7; }}
  .small {{ font-size: 12px; fill: {TEXT}; }}
</style>''')
    # Marco con esquinas cortadas
    add(f'<polygon points="14,2 {W-2},2 {W-2},{H-16} {W-14},{H-2} 2,{H-2} 2,14" fill="{BG}" '
        f'stroke="{CYAN}" stroke-width="1.5" filter="url(#glow)"/>')
    add(f'<line x1="2" y1="14" x2="14" y2="2" stroke="{PINK}" stroke-width="3"/>')
    add(f'<line x1="{W-14}" y1="{H-2}" x2="{W-2}" y2="{H-16}" stroke="{PINK}" stroke-width="3"/>')
    # Cabecera
    add(f'<text x="30" y="36" font-size="14" fill="{PINK}">&gt; {escape(user.lower())}@github:~$ status</text>')
    add(f'<rect x="258" y="25" width="8" height="14" fill="{CYAN}"><animate attributeName="opacity" '
        f'values="1;0;1" dur="1.1s" repeatCount="indefinite"/></rect>')
    add(f'<text x="{W-30}" y="36" text-anchor="end" font-size="11" fill="{TEXT}" opacity=".7">'
        f'SYNC {today.isoformat()} UTC</text>')
    add(f'<line x1="30" y1="50" x2="{W-30}" y2="50" stroke="{TRACK}" stroke-width="1"/>')
    # Estadísticas
    stats = [("RACHA ACTUAL", current, "días"), ("RACHA MÁXIMA", longest, "días (1 año)"),
             ("CONTRIBUCIONES", total, "último año")]
    for i, (label, value, unit) in enumerate(stats):
        x = 30 + i * 128
        add(f'<text x="{x}" y="82" class="lbl">{label}</text>')
        add(f'<text x="{x}" y="124" class="num">{value}</text>')
        add(f'<text x="{x}" y="142" class="unit">{unit}</text>')
    # Mapa de calor: últimas 20 semanas
    recent = days[-140:]
    peak = max((c for _, c in recent), default=0)
    add(f'<text x="30" y="178" class="lbl">ACTIVIDAD // 20 SEMANAS</text>')
    for i, (date, count) in enumerate(recent):
        col, row = divmod(i, 7)
        lvl = heat_level(count, peak)
        add(f'<rect x="{30 + col * 16}" y="{190 + row * 14}" width="12" height="11" rx="2" '
            f'fill="{HEAT[lvl]}"><title>{date}: {count}</title></rect>')
    # Lenguajes
    add(f'<line x1="410" y1="64" x2="410" y2="{H-30}" stroke="{TRACK}" stroke-width="1"/>')
    add(f'<text x="440" y="82" class="lbl">LENGUAJES // TOP {len(langs)}</text>')
    bar_x, bar_w = 440, 250
    for i, (lang, pct) in enumerate(langs):
        y = 104 + i * 36
        add(f'<text x="{bar_x}" y="{y}" class="small">{escape(lang)}</text>')
        add(f'<text x="{bar_x + bar_w + 40}" y="{y}" class="small" text-anchor="end">{pct:.1f}%</text>')
        add(f'<rect x="{bar_x}" y="{y + 7}" width="{bar_w + 40}" height="8" rx="2" fill="{TRACK}"/>')
        add(f'<rect x="{bar_x}" y="{y + 7}" width="{max(3, (bar_w + 40) * pct / 100):.1f}" height="8" '
            f'rx="2" fill="url(#bar)"/>')
    add('</svg>')
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="assets/card.svg")
    ap.add_argument("--demo", action="store_true", help="datos de ejemplo, sin red")
    args = ap.parse_args()

    user = os.environ.get("USERNAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "Henner13"
    token = os.environ.get("GITHUB_TOKEN")
    if args.demo:
        days, langs = demo_data()
    else:
        days = fetch_calendar(user, token)
        langs = fetch_languages(user, token)

    svg = render(user, days, langs, dt.datetime.now(dt.timezone.utc).date())
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Tarjeta escrita en {args.out}")


if __name__ == "__main__":
    main()
