"""Every sport and competition the channel knows. To add one, add a line to sports.json. Nothing else has to change."""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "sports.json"), encoding="utf-8") as f: _R = json.load(f)
SPORTS, REGIONS, COUNTRY = _R["sports"], _R["regions"], {c.lower(): r for r, v in _R["regions"].items() for c in v["countries"]}
COMPS = [{"id": re.sub(r"\W+", "-", c["name"].lower()).strip("-"), **c, "re": re.compile(c.get("match") or rf"^{re.escape(c['name'])}$", re.I)} for c in _R["competitions"]]
BY = {c["id"]: c for c in COMPS}; DB = {v["db"].lower(): k for k, v in SPORTS.items() if v.get("db")}
DERBIES = [tuple(x.lower() for x in d) for d in _R["derbies"]]; ABBR = _R["abbr"]


def comp(name, sport):
    """The competition this name belongs to. One we've never heard of still goes on the board, with a modest weight."""
    n = re.sub(r"\s+", " ", name or "").strip()
    for c in COMPS:
        if c["sport"] == sport and c["re"].search(n): return c
    return {"id": sport + "-" + re.sub(r"\W+", "-", n.lower()).strip("-"), "name": n or SPORTS[sport]["name"], "short": n, "sport": sport, "region": "", "weight": 2.2, "women": bool(re.search(r"\bwom[ae]n|ladies|\bWNBA|\(W\)", n, re.I))}


def region(country, c=None): return COUNTRY.get((country or "").lower()) or (c or {}).get("region") or "world"
def derby(a, b): a, b = a.lower(), b.lower(); return any((x in a and y in b) or (y in a and x in b) for x, y in DERBIES)


TRIM = re.compile(r"\b(?:F\.?C|A\.?F\.?C|C\.?F|S\.?C|A\.?C|CD|SV|FK|SK|IF|BK)\b\.?")
def short(team):
    t = re.sub(r"\s+", " ", TRIM.sub("", team)).strip(" .-"); return t if len(t) > 2 else team
def abbr(team): return ABBR.get(team) or ABBR.get(short(team)) or ""
