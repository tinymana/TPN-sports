"""The producer who never sleeps. Looks at everything on the board and everything in the news, gives each story a score and a state, and hands over the best of it without letting one sport or one part of the world take the whole show."""
import collections, datetime, hashlib, json, os, random, re, time
from . import registry as R, sources as X
from .board import sig, tokens
from .sources import Slow
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "countries.json"), encoding="utf-8") as f: PLACES = json.load(f)
STATES = ("scheduled", "developing", "live", "breaking", "confirmed", "final", "corrected", "archived")
WORDS = [(r"\b(?:grand prix|formula (?:one|1)|motogp|nascar|indycar|rally|le mans)\b", "motorsport"), (r"\b(?:super bowl|NFL|touchdown|quarterback|college football|american football)\b", "american_football"), (r"\b(?:NBA|WNBA|basketball|euroleague)\b", "basketball"), (r"\b(?:MLB|baseball|world series|innings pitched)\b", "baseball"), (r"\b(?:NHL|ice hockey|stanley cup)\b", "hockey"), (r"\b(?:cricket|test match|wickets?|T20|ashes|one.day international)\b", "cricket"), (r"\b(?:tennis|ATP|WTA|wimbledon|davis cup|australian open|roland garros)\b", "tennis"), (r"\b(?:golf\w*|PGA|LPGA|ryder cup|masters tournament)\b", "golf"), (r"\b(?:box(?:er|ing)|UFC|mixed martial|heavyweight|MMA)\b", "combat"), (r"\b(?:rugby|six nations|NRL)\b", "rugby"), (r"\b(?:AFL|australian rules)\b", "aussie_rules"), (r"\b(?:cycl\w+|tour de france|giro|vuelta)\b", "cycling"), (r"\b(?:marathon|athletics|sprinter|100 met\w+|pole vault)\b", "athletics"), (r"\b(?:swimm\w+)\b", "swimming"), (r"\b(?:darts)\b", "darts"), (r"\b(?:snooker)\b", "snooker"), (r"\b(?:ski\w*|biathlon|bobsle\w+|luge|curling|figure skat\w+|winter olympics)\b", "winter"), (r"\b(?:olympi\w+|paralympi\w+)\b", "multi"), (r"\b(?:horse|jockey|derby stakes|thoroughbred)\b", "horse_racing"), (r"\b(?:handball)\b", "handball"), (r"\b(?:volleyball)\b", "volleyball"), (r"\b(?:esports?)\b", "esports"), (r"\b(?:football|soccer|FIFA|UEFA|premier league|world cup|la liga|bundesliga|serie a|goal(?:s|keeper)?)\b", "football")]
BEATS = {"transfer": r"\b(?:transfers?|signs?|signed|signing|joins?|joined|loan|contract|move to)\b", "injury": r"\b(?:injur\w+|ruled out|surgery|fractur\w+|hamstring|ligament|concussion)\b", "hotseat": r"\b(?:manager|head coach|coach)\b.*\b(?:sack\w*|dismiss\w*|fired|resign\w*|appoint\w*|steps? down|replac\w+|named)\b|\b(?:sack\w*|dismiss\w*|fired|appoint\w*)\b.*\b(?:manager|head coach|coach)\b"}
STOP = set("the a an of in on at to for and or as by with from after over into is are be been was were has have had it its their his her he she they this that will new first win wins won beat beats defeat defeats final game match season team".split())
bag = lambda t: {w for w in re.findall(r"[a-z0-9']{3,}", t.lower()) if w not in STOP}


def sport_of(t):
    for p, s in WORDS:
        if re.search(p, t, re.I): return s
    return ""
def country_of(t): return next((c for c in sorted(PLACES, key=len, reverse=True) if re.search(rf"\b{re.escape(c)}\b", t)), "")
def same(a, b):
    caps = lambda t: {w.lower() for w in re.findall(r"\b[A-Z][\w']{2,}", t)} - {"the", "final", "world", "cup", "league"}; return len(bag(a) & bag(b)) >= 3 and len(caps(a) & caps(b)) >= 2


def margin(e): return abs(e["hs"] - e["as_"]) if e["hs"] is not None and e["as_"] is not None else None
BIG = {"football": 4, "hockey": 5, "american_football": 28, "basketball": 30, "baseball": 8, "rugby": 35, "aussie_rules": 60, "handball": 12}; TIGHT = {"football": 0, "american_football": 3, "basketball": 2, "baseball": 1, "hockey": 1, "rugby": 2, "aussie_rules": 5, "handball": 1}
def is_final(e): return bool(re.search(r"^final$|\bgrand final\b|championship game", e.get("round") or "", re.I) or re.search(r"\b(?:Grand )?Final\b(?! Four|s)", e["name"]) and not re.search(r"semi|quarter", e["name"], re.I))


class Newsroom:
    def __init__(s, mem, board, S): s.mem, s.board, s.S = mem, board, S; s.news = mem.kept("news")[0] or []; s.tables = mem.kept("tables")[0] or {}; s.day, s.day_at = mem.kept("day"); s.heads = []

    # ---- what came in
    def take_news(s, items, heads=None):
        if heads is not None: s.heads = [h for h in heads if time.time() - h["at"] < 40 * 3600]
        out = []
        for i in items:
            sp = sport_of(" ".join(i["topics"]) + " " + i["text"]); c = country_of(i["text"]); k = hashlib.sha1(re.sub(r"\W+", " ", i["text"].lower()).encode()).hexdigest()[:12]; old = next((n for n in s.news if n["id"] == k), None)
            if any(len(bag(i["text"]) & bag(o["text"])) > .6 * min(len(bag(i["text"])), len(bag(o["text"]))) for o in out): continue
            out.append({**i, "id": k, "sport": sp or "multi", "known_sport": bool(sp), "country": c, "region": R.region(c), "first": old["first"] if old else time.time(), "also": sorted({h["source"] for h in s.heads if same(i["text"], h["title"])}), "beat": next((b for b, p in BEATS.items() if re.search(p, i["text"], re.I)), "")})
        s.news = out; s.mem.keep("news", out)

    def rank(s, comp, team):
        t = s.tables.get(comp); r = t and next((r for r in t["rows"] if tokens(r["team"]) == tokens(team) or tokens(r["team"]) and tokens(r["team"]) <= tokens(team)), None); return (r["pos"], len(t["rows"]), r) if r else None

    def upset(s, e):
        """Only when the league table says so."""
        if margin(e) in (None, 0): return None
        w, l = (e["home"], e["away"]) if e["hs"] > e["as_"] else (e["away"], e["home"]); a, b = s.rank(e["comp"], w), s.rank(e["comp"], l)
        return {"winner": w, "loser": l, "w": a[0], "l": b[0], "of": a[1]} if a and b and a[0] - b[0] >= max(6, a[1] * .4) and (a[2]["p"] >= 6) else None

    # ---- every story, scored
    def stories(s, now=None):
        now = now or time.time(); T = {r["id"]: dict(r) for r in s.mem.q("SELECT id, told, times, last, verdict, first FROM stories")}; out = []
        def add(i, kind, state, sport, region, base, what, why, **k):
            t = T.get(i, {}); told = t.get("told", ""); fresh = told != k.get("sig", ""); sc = base * s.S["sport_priority"].get(sport, 1) * s.S["region_priority"].get(region, 1)
            rest = now - (t.get("last") or 0) > 2100                    # people tune in all day, so a good result comes round again, in other words, a while later
            if told and not fresh: sc *= max(.35, .84 ** t.get("times", 1)) if rest else .1
            if t.get("verdict") == "no": return
            if i not in T: s.mem.do("INSERT OR IGNORE INTO stories(id, kind, sport, region, body, state, first) VALUES(?,?,?,?,?,?,?)", i, kind, sport, region, json.dumps({"what": what[:200]}, ensure_ascii=False), state, now)
            out.append({"id": i, "kind": kind, "state": state, "sport": sport, "region": region, "score": round(sc, 2), "what": what, "why": why, "told": bool(told), "fresh": fresh, "ok": fresh or rest, "verdict": t.get("verdict", ""), "times": t.get("times", 0), **k})
        for e in s.board.all():
            if e["status"] == "final" and now - e["start"] < s.S["story_hours"] * 3600 and (e["hs"] is not None or e["rows"]):
                m, why, b = margin(e), [], e["weight"]; age = max(0, now - e["start"] - R.SPORTS[e["sport"]]["clock"] * 60) / 3600; up = s.upset(e)
                if is_final(e): b += 4.5; why.append("a final")
                elif re.search(r"semi", e["round"] or "", re.I): b += 2; why.append("a semi-final")
                if up: b += 3; why.append(f"upset: {up['w']} beat {up['l']} in the table")
                if m is not None and m >= BIG.get(e["sport"], 1e9): b += 1.4; why.append("a thrashing")
                if m is not None and e["sport"] in TIGHT and e["sport"] != "football" and m <= TIGHT[e["sport"]]: b += 1; why.append("close")
                if e["home"] and R.derby(e["home"], e["away"]): b += 1.8; why.append("a rivalry")
                b *= .5 ** (age / 14); tl = T.get("r:" + e["id"], {}).get("told"); fixed = bool(tl) and tl != sig(e); add("r:" + e["id"], "result", "corrected" if fixed else "final", e["sport"], e["region"], b + (6 if fixed else 0), headline(e), why, event=e["id"], sig=sig(e), comp=e["comp"])
            elif e["status"] == "live":
                b = e["weight"] + 1.5 + (4 if is_final(e) else 0); add("l:" + e["id"], "live", "live", e["sport"], e["region"], b, headline(e), ["live now"], event=e["id"], sig=sig(e), comp=e["comp"])
            elif e["status"] in ("postponed", "cancelled", "abandoned") and abs(now - e["start"]) < 30 * 3600 and e["weight"] >= 5: add("p:" + e["id"], "off", "confirmed", e["sport"], e["region"], e["weight"] * .8, f"{e['name']}: {e['status']}", [e["status"]], event=e["id"], sig=e["status"], comp=e["comp"])
        for n in s.news:
            age = (now - datetime.datetime.fromisoformat(n["day"] + "T12:00:00+00:00").timestamp()) / 3600; hot = now - n["first"] < 3 * 3600 and len(n["also"]) >= 2
            add("n:" + n["id"], "news", "breaking" if hot else "confirmed", n["sport"], n["region"], (5.2 + 1.5 * len(n["also"]) + .5 * (len(n["sources"]) - 1)) * .5 ** (max(0, age - 12) / 24), n["text"], (["also running at " + ", ".join(n["also"])] if n["also"] else []) + (["somber"] if n["grave"] else []), news=n["id"], sig="1", beat=n["beat"], grave=n["grave"], comp="")
        return sorted(out, key=lambda x: -x["score"])

    def told(s, i, sg, now=None): s.mem.do("UPDATE stories SET told=?, times=times+1, last=? WHERE id=?", sg, now or time.time(), i)
    def judge(s, i, v): s.mem.do("UPDATE stories SET verdict=? WHERE id=?", v, i)

    def pick(s, n, pool, recent=(), floor=.6):
        """The best n, spread around. Each story already chosen makes the next one from the same sport, place or competition worth less."""
        out, left = [], [p for p in pool if p["score"] >= floor and (p["verdict"] == "yes" or not s.S["approve_stories"] or p["kind"] != "news")]; cs, cr, cc = collections.Counter(x["sport"] for x in recent), collections.Counter(x["region"] for x in recent), collections.Counter()
        while left and len(out) < n:
            b = max(left, key=lambda p: p["score"] * .58 ** cs[p["sport"]] * .80 ** cr[p["region"]] * .6 ** cc[p["comp"] or p["id"]]); left.remove(b); out.append(b); cs[b["sport"]] += 1; cr[b["region"]] += 1; cc[b["comp"] or b["id"]] += 1
        return out

    def awake(s, now=None):
        """The parts of the world where it's afternoon or evening right now: that's where sport is."""
        from zoneinfo import ZoneInfo
        now = now or time.time(); h = {k: datetime.datetime.fromtimestamp(now, ZoneInfo(v["tz"])).hour for k, v in R.REGIONS.items()}; return sorted((k for k in h if 12 <= h[k] <= 23), key=lambda k: abs(h[k] - 19))

    # ---- league tables
    def want_table(s, e): t = s.tables.get(e["comp"]); return e["sport"] == "football" and e["weight"] >= 4.8 and e.get("ref") and e.get("season") and (not t or time.time() - t["at"] > 4 * 3600)
    def take_table(s, e, rows, src):
        if rows: s.tables[e["comp"]] = {"name": e["comp_name"], "rows": rows[:24], "at": time.time(), "by": src.name}; s.mem.keep("tables", s.tables)


def headline(e):
    if e["rows"] and not e["home"]: return f"{e['name']}: {e['rows'][0]['name']} first"
    return f"{R.short(e['home'])} {e['hs']}–{e['as_']} {R.short(e['away'])}" if e["hs"] is not None else e["name"]


def numbers(res):
    """The Numbers Game, worked out from the results on the board. Arithmetic, not opinion."""
    out = []; G = [e for e in res if e["hs"] is not None]; by = collections.defaultdict(list)
    for e in G: by[e["sport"]].append(e)
    for sp, L in by.items():
        if len(L) < 4 or sp not in ("football", "hockey", "basketball", "american_football", "baseball", "handball", "rugby"): continue
        u = R.SPORTS[sp]["unit"]; nm = R.SPORTS[sp]["name"].lower(); tot = sum(e["hs"] + e["as_"] for e in L); top = max(L, key=lambda e: e["hs"] + e["as_"]); wide = max(L, key=margin); home = sum(e["hs"] > e["as_"] for e in L)
        out.append({"value": f"{tot:,}", "n": tot, "label": f"{u}s in {len(L)} {nm} matches", "say": ("total", nm, u, len(L)), "events": L}); out.append({"value": str(top["hs"] + top["as_"]), "n": top["hs"] + top["as_"], "label": f"{u}s in one match: {headline(top)}", "say": ("most", nm, u, top), "events": [top]})
        if margin(wide) >= BIG.get(sp, 99) * .7: out.append({"value": str(margin(wide)), "n": margin(wide), "label": f"The widest margin: {headline(wide)}", "say": ("wide", nm, u, wide), "events": [wide]})
        out.append({"value": f"{home} of {len(L)}", "n": home, "label": f"{nm} matches won by the home side", "say": ("home", nm, u, len(L)), "events": L})
        if sp in ("football", "hockey"):
            z = [e for e in L if min(e["hs"], e["as_"]) == 0]; out.append({"value": f"{len(z)} of {len(L)}", "n": len(z), "label": "matches where somebody didn't score at all", "say": ("blank", nm, u, len(L)), "events": L})
    return out


def sources_line(p, room):
    """A news line short enough for the ticker, with its source."""
    n = next((n for n in room.news if n["id"] == p["news"]), None); from .compose import tidy, sentences
    if not n: return p["what"][:120]
    t = sentences(tidy(n["text"]))[0]; t = t if len(t) < 150 else (n["topics"] or [t[:120].rsplit(" ", 1)[0]])[-1]; return f"{t.rstrip('.')} ({n['sources'][0]['name'].replace('the ', '')})"
