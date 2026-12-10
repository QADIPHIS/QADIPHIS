"""Render GitHub stats and top-language cards as SVGs in the profile's drawing-sheet style.

Run by .github/workflows/stats.yml. Needs GITHUB_TOKEN and GH_USER in the environment.
With a personal access token (classic, scopes: repo, read:user, read:org) the cards
include private repositories and private contributions; with the default Actions token
they show public activity only.
Pass --mock to render with sample numbers (no network).
"""
import json, os, sys, urllib.request
from html import escape

INK = "#1E1E1E"; PAPER = "#F5F2EB"; GRID = "#E8E3D8"; ACC = "#C0582F"; SOFT = "#8A8478"
SHADES = ["#C0582F", "#1E1E1E", "#5F5A52", "#8A8478", "#B3AC9F", "#D9D1C0"]
F = "'Helvetica Neue',Helvetica,Arial,sans-serif"
M = "'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"

QUERY = """
query($login:String!){ user(login:$login){
  contributionsCollection{ totalCommitContributions totalPullRequestContributions
    totalIssueContributions restrictedContributionsCount contributionCalendar{ totalContributions } }
  followers{ totalCount }
  repositories(first:100, ownerAffiliations:[OWNER, COLLABORATOR, ORGANIZATION_MEMBER], isFork:false){ totalCount
    nodes{ stargazerCount languages(first:10, orderBy:{field:SIZE, direction:DESC}){
      edges{ size node{ name } } } } } } }
"""

def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(f"GitHub API error: {data['errors']}")
    u = data["data"]["user"]; c = u["contributionsCollection"]; repos = u["repositories"]
    langs = {}
    for n in repos["nodes"]:
        for e in n["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {
        "contributions": c["contributionCalendar"]["totalContributions"],
        "commits": c["totalCommitContributions"] + c["restrictedContributionsCount"],
        "prs": c["totalPullRequestContributions"],
        "issues": c["totalIssueContributions"],
        "repos": repos["totalCount"],
        "stars": sum(n["stargazerCount"] for n in repos["nodes"]),
        "followers": u["followers"]["totalCount"],
        "langs": langs,
    }

def frame(w, h, sheet, title):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
         f'<rect width="{w}" height="{h}" fill="{PAPER}"/>']
    for x in range(0, w, 20):
        o.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{h}" stroke="{GRID}" stroke-width="0.5"/>')
    for y in range(0, h, 20):
        o.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{GRID}" stroke-width="0.5"/>')
    o.append(f'<rect x="6" y="6" width="{w-12}" height="{h-12}" fill="none" stroke="{INK}" stroke-width="1.5"/>')
    o.append(f'<text x="24" y="36" font-family="{M}" font-size="10" letter-spacing="2" fill="{SOFT}">{sheet}</text>')
    o.append(f'<text x="24" y="60" font-family="{F}" font-size="18" font-weight="700" letter-spacing="1" fill="{INK}">{escape(title)}</text>')
    o.append(f'<line x1="24" y1="70" x2="84" y2="70" stroke="{ACC}" stroke-width="2"/>')
    return o

def stats_card(s):
    w, h = 440, 200
    o = frame(w, h, "SHEET S-01 · SITE SURVEY", "Activity, past 12 months")
    rows = [("CONTRIBUTIONS", s["contributions"]), ("COMMITS", s["commits"]), ("PULL REQUESTS", s["prs"]),
            ("ISSUES", s["issues"]), ("REPOSITORIES", s["repos"]), ("STARS EARNED", s["stars"])]
    for i, (k, v) in enumerate(rows):
        col, row = i % 2, i // 2
        x = 24 + col * 205; y = 102 + row * 32
        o.append(f'<text x="{x}" y="{y}" font-family="{M}" font-size="10" letter-spacing="1" fill="{SOFT}">{k}</text>')
        o.append(f'<line x1="{x}" y1="{y+6}" x2="{x+180}" y2="{y+6}" stroke="{SOFT}" stroke-width="0.5" stroke-dasharray="2 3"/>')
        o.append(f'<text x="{x+180}" y="{y}" font-family="{M}" font-size="14" font-weight="700" text-anchor="end" fill="{ACC if i == 0 else INK}">{v:,}</text>')
    o.append("</svg>")
    return "\n".join(o)

def langs_card(langs, top=6):
    w, h = 340, 200
    o = frame(w, h, "SHEET S-02 · MATERIALS", "Top languages")
    total = sum(langs.values()) or 1
    items = sorted(langs.items(), key=lambda kv: -kv[1])[:top]
    x = 24; bw = w - 48
    for i, (name, size) in enumerate(items):
        seg = bw * size / total
        o.append(f'<rect x="{x:.1f}" y="84" width="{max(seg,1):.1f}" height="10" fill="{SHADES[i % len(SHADES)]}"/>')
        x += seg
    o.append(f'<rect x="24" y="84" width="{bw}" height="10" fill="none" stroke="{INK}" stroke-width="0.8"/>')
    for i, (name, size) in enumerate(items):
        col, row = i % 2, i // 2
        lx = 24 + col * 150; ly = 122 + row * 24
        o.append(f'<rect x="{lx}" y="{ly-9}" width="9" height="9" fill="{SHADES[i % len(SHADES)]}"/>')
        label = {"Jupyter Notebook": "Jupyter"}.get(name, name)
        label = label if len(label) <= 12 else label[:11] + "…"
        o.append(f'<text x="{lx+16}" y="{ly}" font-family="{M}" font-size="11" fill="{INK}">{escape(label)}</text>')
        o.append(f'<text x="{lx+130}" y="{ly}" font-family="{M}" font-size="11" text-anchor="end" fill="{SOFT}">{100*size/total:.1f}%</text>')
    if not items:
        o.append(f'<text x="24" y="130" font-family="{M}" font-size="11" fill="{SOFT}">No public code yet</text>')
    o.append("</svg>")
    return "\n".join(o)

if __name__ == "__main__":
    if "--mock" in sys.argv:
        s = {"contributions": 412, "commits": 356, "prs": 18, "issues": 9, "repos": 14, "stars": 23, "followers": 12,
             "langs": {"Python": 52000, "Jupyter Notebook": 30000, "R": 12000, "C#": 9000, "HTML": 5000, "CSS": 2000}}
    else:
        s = fetch(os.environ.get("GH_USER", "QADIPHIS"), os.environ["GITHUB_TOKEN"])
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "assets"
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "stats.svg"), "w").write(stats_card(s))
    open(os.path.join(out, "languages.svg"), "w").write(langs_card(s["langs"]))
    print("Wrote stats.svg and languages.svg")
