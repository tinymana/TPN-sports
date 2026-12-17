"""The board: one honest list of what's on, what's finished and what's next, put together from every source.

House rules, and they're enforced here so nothing further along can break them:
  a score is only live if a live source said so in the last few minutes. Otherwise the match is 'under way' and no score is shown
  two sources that disagree about a result mean no result, until they agree
  a result that changes after it's been read out produces a correction"""
import collections, json, re, threading, time, unicodedata
from . import registry as R, sources as X
LOCK = threading.RLock(); ALIAS = {"munchen": "munich", "koln": "cologne", "utd": "united", "man": "manchester", "spurs": "tottenham", "psg": "paris", "internazionale": "inter", "st": "saint", "wolves": "wolverhampton", "nottm": "nottingham", "mgladbach": "monchengladbach", "sg": ""}
DROP = {"fc", "afc", "cf", "sc", "ac", "cd", "sv", "fk", "sk", "if", "bk", "the", "club", "de", "and", "of", "1", "04", "05", "09", "tsg", "vfb", "vfl", "rb", "fsv", "germain", "hotspur", "wanderers", "albion", "city", "town", "real", "women", "ladies", "w", "men"}


def tokens(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower().replace("'", ""); t = [ALIAS.get(w, w) for w in re.findall(r"[a-z0-9]+", t)]; return {w for w in t if w}
def same_team(a, b):
    """Bayern Munich and FC Bayern München are. Manchester United and Manchester City aren't."""
    x, y = tokens(a), tokens(b)
    if x == y: return True
    if not (x & y) - DROP or bool({"women", "ladies", "w"} & x) != bool({"women", "ladies", "w"} & y): return False
    p, q = x - y, y - x
    if (p - DROP and q & {"real", "ac"}) or (q - DROP and p & {"real", "ac"}): return False
    return not p or not q or not (p - DROP or q - DROP) or not ((p - DROP) and (q - DROP)) and not ({"united", "city"} & (p | q))


def sig(e):
    """What you'd have to say again if it changed."""
    return f"{e['status']}|{e['hs']}|{e['as_']}|" + ",".join(f"{r['pos']}{r['name']}" for r in e["rows"][:3])


class Board:
    def __init__(s, mem, S):
        s.mem, s.S, s.E, s.obs, s.day = mem, S, {}, collections.defaultdict(dict), collections.defaultdict(list)
        for r in mem.q("SELECT id, body FROM events WHERE start>?", time.time() - 5 * 86400):
            e = json.loads(r["body"]); s.E[r["id"]] = e; s.obs[r["id"]] = {k: v for k, v in (e.get("obs") or {}).items()}; s.index(e)

    def index(s, e): s.day[(e["sport"], int(e["start"] // 86400))].append(e["id"])

    def find(s, e):
        d = int(e["start"] // 86400)
        for k in (d, d - 1, d + 1):
            for i in s.day.get((e["sport"], k), ()):
                o = s.E.get(i)
                if not o: continue
                near = abs(o["start"] - e["start"]) < (3 * 3600 if e["sport"] == "baseball" else 11 * 3600)
                if e["home"] and o["home"] and near and same_team(e["home"], o["home"]) and same_team(e["away"], o["away"]): return o
                if not e["home"] and not o["home"] and o["comp"] == e["comp"] and abs(o["start"] - e["start"]) < 40 * 3600 and tokens(o["name"]) == tokens(e["name"]): return o

    def take(s, found, src, now=None):
        """Puts one source's answers on the board. Returns what changed."""
        now = now or time.time(); out = []
        with LOCK:
            for e in found:
                if not e.get("start"): continue
                o = s.find(e); v = {"src": src.name, "live": bool(src.live), "trust": src.trust, "at": now, **{k: e[k] for k in ("status", "hs", "as_", "period", "clock", "rows", "goals")}}
                if o is None:
                    slug = lambda t: "-".join(sorted(tokens(t))); e = {**e, "id": re.sub(r"[^a-z0-9-]", "", f"{e['sport']}-{int(e['start'] // 3600)}-{slug(e['home'] or e['name'])[:28]}-{slug(e['away'])[:24]}".lower()), "first": now}; s.E[e["id"]] = o = e; s.index(e); new = True
                else:
                    new = False
                    for k in ("venue", "city", "country", "round", "season", "url"): o[k] = o.get(k) or e[k]
                    if e["status"] in ("scheduled", "postponed") and abs(o["start"] - e["start"]) > 60 and src.trust >= o.get("trust", 0): o["start"] = e["start"]
                    if o["weight"] == 2.2 and e["weight"] > 2.2: o.update({k: e[k] for k in ("comp", "comp_name", "short", "weight", "region", "women")})
                if not new and o.get("trust", 0) < src.trust or new: o["trust"] = src.trust; o["ref"] = e["ref"]; o["season"] = e["season"] or o.get("season", "")
                s.obs[o["id"]][src.name] = v; was = None if new else sig(o); old = (o["status"], o["hs"], o["as_"]) if not new else None; s.settle(o, now)
                if not new and sig(o) != was: out += s.note(o, old, now)
                s.save(o, now)
        return out

    def settle(s, o, now=None):
        """What we're prepared to say about this one, given everything we've been told."""
        now = now or time.time(); V = sorted(s.obs[o["id"]].values(), key=lambda v: (-v["trust"], -v["at"])); fin = [v for v in V if v["status"] == "final"]; live = [v for v in V if v["status"] == "live" and v["live"] and now - v["at"] < s.S["live_stale_seconds"]]; dead = [v for v in V if v["status"] in ("postponed", "cancelled", "abandoned")]; o["dispute"] = False
        if dead and not fin and not live: v = dead[0]; o.update(status=v["status"], hs=None, as_=None, period="", clock="")
        elif fin:
            o["dispute"] = len({(v["hs"], v["as_"]) for v in fin}) > 1; v = fin[0]; o.update(status="final", hs=v["hs"], as_=v["as_"], period=v["period"], clock=""); r = next((v for v in fin if v["rows"]), None); g = next((v for v in fin if v["goals"]), None)
            if r: o["rows"] = r["rows"]
            if g and len(g["goals"]) == (o["hs"] or 0) + (o["as_"] or 0): o["goals"] = g["goals"]
        elif live: v = max(live, key=lambda v: v["at"]); o.update(status="live", hs=v["hs"], as_=v["as_"], period=v["period"], clock=v["clock"], goals=v["goals"] or o.get("goals", []), rows=v["rows"] or o["rows"])
        elif any(v["status"] in ("live", "unknown") for v in V) or (V and now > o["start"] + 300): o.update(status="underway" if now < o["start"] + R.SPORTS[o["sport"]]["clock"] * 60 * 1.35 else "waiting", hs=None, as_=None, period="", clock="")
        else: o.update(status="delayed" if any(v["status"] == "delayed" for v in V) else "scheduled", hs=None, as_=None, period="", clock="")
        o["by"] = [v["src"] for v in V]; o["checked"] = max((v["at"] for v in V), default=0)

    def note(s, o, old, now):
        what = None; a = old[1:]
        if old[0] == "final" and o["status"] == "final" and a != (o["hs"], o["as_"]): what = "corrected"
        elif o["status"] == "final" and old[0] != "final": what = "final"
        elif o["status"] == "live" and None not in a and a != (o["hs"], o["as_"]): what = "score"
        elif o["status"] == "live" and old[0] != "live": what = "started"
        elif o["status"] in ("postponed", "cancelled", "abandoned", "delayed") and old[0] != o["status"]: what = o["status"]
        if not what: return []
        c = {"event": o["id"], "what": what, "was": list(a), "now": [o["hs"], o["as_"]], "at": now}; s.mem.do("INSERT INTO changes(event, what, was, now, at) VALUES(?,?,?,?,?)", o["id"], what, json.dumps(list(a)), json.dumps([o["hs"], o["as_"]]), now); return [c]

    def save(s, o, now): s.mem.do("INSERT INTO events(id, sport, start, body, seen) VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body, start=excluded.start, seen=excluded.seen", o["id"], o["sport"], o["start"], json.dumps({**o, "obs": s.obs[o["id"]]}, ensure_ascii=False), now)

    def tidy(s, now=None):
        """Runs every few seconds. Old live scores come off by themselves."""
        now = now or time.time()
        with LOCK:
            for o in s.E.values():
                if o["status"] in ("live", "scheduled", "underway", "delayed") and now > o["start"] - 60: s.settle(o, now)
            for i in [i for i, o in s.E.items() if o["start"] < now - 5 * 86400]: o = s.E.pop(i); s.obs.pop(i, None); s.day.pop((o["sport"], int(o["start"] // 86400)), None)

    def all(s):
        with LOCK: return [o for o in s.E.values() if not (o["status"] == "final" and o["dispute"])]
    def get(s, i): return s.E.get(i)
    def results(s, hours=30, now=None): now = now or time.time(); return [o for o in s.all() if o["status"] == "final" and (o["hs"] is not None or o["rows"]) and now - o["start"] < hours * 3600]
    def live(s): return [o for o in s.all() if o["status"] == "live"]
    def coming(s, hours=36, now=None): now = now or time.time(); return sorted((o for o in s.all() if o["status"] == "scheduled" and now < o["start"] < now + hours * 3600), key=lambda o: o["start"])
    def still(s, i, was): e = s.get(i); return bool(e) and not e["dispute"] and sig(e) == was
