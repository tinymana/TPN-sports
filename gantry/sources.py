"""Where the facts come from. Each source turns its own format into the same plain event, so one can be swapped without touching the rest.

Terms, checked on 17 December 2026 (docs/DATA_SOURCES.md has the detail):
  TheSportsDB       the backbone, nearly every sport. Free key to try it. The $9 a month plan adds live scores and covers commercial use.
  OpenLigaDB        German football and ice hockey, with goal scorers. Open data (ODbL), credit needed, no key.
  football-data.org twelve big football competitions and their tables. Free key, scores arrive late, credit needed.
  API-Sports        live scores for football, American football, basketball, baseball, hockey, rugby, handball, volleyball, Aussie rules. Your key.
  Jolpica F1        Formula 1 results. Non-commercial use only, so it stays off unless you say the channel earns nothing.
  Wikipedia         sports news, each story with the report behind it, and On This Day. Free to reuse with credit (CC BY-SA 4.0).
  News feeds        headlines only, used to see what other newsrooms are running. Their words never go on air."""
import collections, datetime, html, json, os, re, threading, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from . import registry as R
UTC = datetime.timezone.utc; AGENT = "TPNSports/1.0 (https://github.com/tinymana/TPN-sports; a puppet sports channel)"
class Slow(Exception): pass


def ts(s):
    """A moment, from whatever way a source writes it. No time zone means UTC."""
    if s in (None, ""): return None
    if isinstance(s, (int, float)): return float(s)
    try: d = datetime.datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except ValueError: return None
    return (d if d.tzinfo else d.replace(tzinfo=UTC)).timestamp()


def whole(x):
    try: return int(str(x).strip())
    except (TypeError, ValueError): return None


LIVE = {"1H", "2H", "HT", "ET", "P", "BT", "LIVE", "INPLAY", "IN PLAY", "IN_PLAY", "PAUSED", "Q1", "Q2", "Q3", "Q4", "OT", "P1", "P2", "P3", "S1", "S2", "S3", "S4", "S5", "BREAK", "SO", "1Q", "2Q", "3Q", "4Q", "1P", "2P", "3P", "HALFTIME", "EXTRA_TIME", "PENALTY_SHOOTOUT", "1S", "2S", "3S", "4S", "5S", "PT"}
DONE = {"FT", "AET", "PEN", "AOT", "AP", "AW", "FINAL", "FINISHED", "MATCH FINISHED", "F", "FIN", "F/OT", "F/SO", "ENDED", "AFTER OVER TIME", "AFTER PENALTIES", "GAME FINISHED", "AWARDED", "WO", "AWD"}
OFF = {"PST": "postponed", "POSTP": "postponed", "POST": "postponed", "POSTPONED": "postponed", "CANC": "cancelled", "CANCELLED": "cancelled", "CANCELED": "cancelled", "ABD": "abandoned", "ABANDONED": "abandoned", "SUSP": "delayed", "SUSPENDED": "delayed", "INT": "delayed", "INTR": "delayed", "DELAYED": "delayed", "TBD": "scheduled", "NS": "scheduled", "NOT STARTED": "scheduled", "SCHEDULED": "scheduled", "TIMED": "scheduled", "": "scheduled"}
def status(s):
    x = re.sub(r"\s+", " ", str(s or "")).strip().upper()
    if x in DONE or x.startswith(("AFTER ", "FINAL")): return "final"
    if x in OFF: return OFF[x]
    if x in LIVE or re.fullmatch(r"IN\d+|\d{1,3}\+?\d*'?|(TOP|BOT|MID|END) ?\d+(ST|ND|RD|TH)?", x): return "live"
    return "unknown"


PERIOD = {"1H": "1st half", "2H": "2nd half", "HT": "Half-time", "ET": "Extra time", "BT": "Extra time", "P": "Penalties", "PEN": "Penalties", "AET": "After extra time", "AOT": "After overtime", "AP": "After penalties", "OT": "Overtime", "SO": "Shootout", "PAUSED": "Half-time", "Q1": "Q1", "Q2": "Q2", "Q3": "Q3", "Q4": "Q4", "P1": "1st period", "P2": "2nd period", "P3": "3rd period", "1Q": "Q1", "2Q": "Q2", "3Q": "Q3", "4Q": "Q4"}
def event(**k):
    """Every sport, every source, one shape."""
    sp = k["sport"]; c = R.comp(k.pop("league", ""), sp); e = dict(sport=sp, comp=c["id"], comp_name=c["name"], short=c.get("short") or c["name"], weight=c["weight"], women=bool(c.get("women")), country="", name="", home="", away="", hs=None, as_=None, status="scheduled", period="", clock="", start=None, venue="", city="", round="", season="", rows=[], goals=[], note="", ref="", url="")
    e.update({a: b for a, b in k.items() if b is not None or a in ("hs", "as_")}); e["region"] = R.region(e["country"], c); e["period"] = PERIOD.get(str(e["period"]).upper(), e["period"])
    if e["status"] in ("scheduled", "postponed", "cancelled"): e["hs"] = e["as_"] = None
    if e["status"] in ("final", "live") and not SPORT_FIELD(sp) and (e["hs"] is None or e["as_"] is None): e["status"] = "unknown"                    # a finished match with no score is not a result
    return e
SPORT_FIELD = lambda sp: bool(R.SPORTS[sp].get("field"))


class Source:
    """Looks after one supplier: how often it may be asked, what it costs, and how it's feeling."""
    name = ""; credit = ""; url = ""; key_name = ""; live = False; trust = 5; per_minute = 20; per_day = 50000
    def __init__(s, S): s.S = S; s.times = collections.deque(); s.day = ["", 0]; s.health = {"ok": 0, "tried": 0, "error": "", "fails": 0, "until": 0}; s.lock = threading.Lock()
    @property
    def key(s): return os.environ.get(s.key_name, "").strip() if s.key_name else ""
    def on(s): return bool(s.key) if s.key_name else True
    def jobs(s): return []
    def get(s, url, headers=None, raw=False, timeout=25):
        now = time.time()
        with s.lock:
            d = time.strftime("%Y-%m-%d", time.gmtime())
            if s.day[0] != d: s.day = [d, 0]
            if now < s.health["until"]: raise Slow(f"resting after a problem, {s.health['until'] - now:.0f} s to go")
            while s.times and now - s.times[0] > 60: s.times.popleft()
            if len(s.times) >= s.per_minute: raise Slow("at this minute's limit")
            if s.day[1] >= s.per_day: raise Slow("today's requests are used up")
            s.times.append(now); s.day[1] += 1; s.health["tried"] = now
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*", **(headers or {})}), timeout=timeout) as r: b = r.read(12_000_000)
            d = b if raw else json.loads(b or b"null"); s.health.update(ok=time.time(), error="", fails=0); return d
        except Exception as e:
            n = s.health["fails"] = s.health["fails"] + 1; code = getattr(e, "code", 0); wait = 65 if code == 429 else 3600 if code in (401, 403) else min(900, 15 * 2 ** n)
            ask = e.headers.get("Retry-After", "") if code and e.headers else ""; wait = max(wait, int(ask)) if ask.isdigit() else wait
            s.health.update(error=re.sub(r"https?://\S+", "", f"{type(e).__name__} {code or ''} {'' if code else e}").strip()[:140], until=time.time() + wait if code in (429, 401, 403) or n >= 3 else 0); raise


# ------------------------------------------------------------ TheSportsDB
class SportsDB(Source):
    name = "TheSportsDB"; credit = "Scores and fixtures: TheSportsDB"; url = "https://www.thesportsdb.com"; key_name = "SPORTSDB_KEY"; trust = 6
    ROUND = {"125": "Quarter-final", "150": "Semi-final", "160": "Play-off", "170": "Play-off semi-final", "180": "Play-off final", "200": "Final", "400": "Qualifier", "500": "Pre-season"}
    @property
    def per_minute(s): return 80 if s.paid else 24
    @per_minute.setter
    def per_minute(s, v): pass
    @property
    def key(s):
        """From this show's .env, or from the spot where the TPN Control Center keeps it on this PC. It's looked up as it's needed, so a new key works without a restart. It's never logged."""
        if k := os.environ.get(s.key_name, "").strip(): return k
        if time.time() - getattr(s, "looked", 0) > 45:
            s.looked = time.time(); s.shared = ""
            try:
                with open(os.path.join(os.environ.get("TPN_CONTROL_DIR") or os.path.join(os.path.expanduser("~"), "tpn-control"), "keys.json"), encoding="utf-8") as f: s.shared = str(json.load(f).get("sportsdb") or "").strip()
            except (OSError, ValueError, AttributeError): pass
        return s.shared
    @property
    def paid(s): return s.key not in ("", "123", "3")
    @property
    def live(s): return s.paid
    def on(s): return True
    def v1(s, path): return s.get(f"https://www.thesportsdb.com/api/v1/json/{s.key or '123'}/{path}")
    def one(s, x, asof=None):
        sp = R.DB.get(str(x.get("strSport") or "").lower())
        if not sp: return None
        raw = x.get("strStatus") or ""; st = status(raw); h, a, hs, as_ = x.get("strHomeTeam") or "", x.get("strAwayTeam") or "", whole(x.get("intHomeScore")), whole(x.get("intAwayScore")); start = ts(x.get("strTimestamp")) or (ts(f"{x['dateEvent']}T{x.get('strTime') or '00:00:00'}") if x.get("dateEvent") else None)
        if str(x.get("strPostponed", "")).lower() == "yes": st = "postponed"
        if st == "scheduled" and not raw and hs is not None and as_ is not None and start and time.time() - start > 60 * R.SPORTS[sp]["clock"] * 1.5: st = "final"       # older records carry the score and nothing else
        if st == "scheduled" and hs is not None and as_ is not None and start and time.time() > start + 600 and raw: st = "unknown"
        rows = s.field(x.get("strResult") or "") if SPORT_FIELD(sp) else []
        if SPORT_FIELD(sp) and st == "scheduled" and rows: st = "final"
        rd = str(x.get("intRound") or ""); p = str(x.get("strProgress") or ""); return event(sport=sp, league=x.get("strLeague") or "", name=x.get("strEvent") or "", home=h, away=a, hs=hs, as_=as_, status=st, start=start, country=x.get("strCountry") or "", venue=x.get("strVenue") or "", city=x.get("strCity") or "", season=x.get("strSeason") or "",
            round=s.ROUND.get(rd, f"Round {rd}" if rd.isdigit() and 0 < int(rd) < 100 else ""), period=raw if st in ("live", "final") else "", clock=p + "'" if p.isdigit() and sp in ("football", "rugby") else p, rows=rows, ref=f"sportsdb:{x.get('idLeague') or ''}", url=f"https://www.thesportsdb.com/event/{x.get('idEvent')}" if x.get("idEvent") else "")
    @staticmethod
    def field(t):
        """'1. Name, time' lines, when the record has them."""
        out = []
        for l in re.split(r"[\r\n]+", html.unescape(t)):
            m = re.match(r"\s*(\d{1,3})\s*(?:\.|\)|/|:|-|\t)\s*(.+)$", l)
            if m: n, _, v = re.sub(r"\s{2,}|\t|\s/\s", "|", m[2].strip()).partition("|"); out.append({"pos": int(m[1]), "name": n.strip(" ,")[:40], "value": v.split("|")[-1].strip()[:24]})
        return out[:20] if out and out[0]["pos"] == 1 else []
    def many(s, d, k="events"): return [e for e in (s.one(x) for x in (d or {}).get(k) or []) if e and e["start"]]
    def date(s, n): return (datetime.datetime.now(UTC) + datetime.timedelta(days=n)).strftime("%Y-%m-%d")
    def jobs(s):
        q = urllib.parse.quote; J = []
        if s.paid:
            J += [("live", 120, s.livescore)] + [(f"day {n:+d}", 600 if n == 0 else 3600, lambda n=n: s.many(s.v1(f"eventsday.php?d={s.date(n)}"))) for n in (0, -1, 1, 2)]
        else:                                                                               # the free key gives three events at a time, so it's asked sport by sport and league by league
            for n, every in ((0, 1500), (-1, 5400), (1, 7200)): J += [(f"{k} {n:+d}", every, lambda v=v, n=n: s.many(s.v1(f"eventsday.php?d={s.date(n)}&s={q(v['db'])}"))) for k, v in R.SPORTS.items()]
            for c in sorted((c for c in R.COMPS if c.get("db")), key=lambda c: -c["weight"])[:44]: J += [(f"{c['id']} {n:+d}", every, lambda c=c, n=n: s.many(s.v1(f"eventsday.php?d={s.date(n)}&l={c['db']}"))) for n, every in ((0, 2400), (-1, 7200), (1, 10800))]
        return J
    def livescore(s):
        out = []
        for x in (s.get("https://www.thesportsdb.com/api/v2/json/livescore/all", {"X-API-KEY": s.key, "X_API_KEY": s.key}) or {}).get("livescore") or []:      # their own instructions spell it both ways
            x = {**x, "strTimestamp": x.get("strTimestamp") or (f"{x['dateEvent']}T{x['strEventTime']}" if x.get("dateEvent") and x.get("strEventTime") else None)}; e = s.one(x)
            if e and e["start"]: out.append(e)
        return out
    def table(s, e):
        d = s.v1(f"lookuptable.php?l={e['ref'].split(':')[1]}&s={urllib.parse.quote(e['season'])}") or {}; n = lambda r, k: whole(r.get(k)) or 0
        return [{"pos": n(r, "intRank"), "team": r.get("strTeam", ""), "p": n(r, "intPlayed"), "w": n(r, "intWin"), "d": n(r, "intDraw"), "l": n(r, "intLoss"), "gd": n(r, "intGoalDifference"), "pts": n(r, "intPoints"), "form": r.get("strForm") or ""} for r in d.get("table") or [] if n(r, "intPlayed")]


# ------------------------------------------------------------ OpenLigaDB
class OpenLiga(Source):
    name = "OpenLigaDB"; credit = "German football and hockey: OpenLigaDB (ODbL)"; url = "https://www.openligadb.de"; live = True; trust = 6; per_minute = 12; LEAGUES = {"bl1": ("football", "Bundesliga"), "bl2": ("football", "2. Bundesliga"), "dfb": ("football", "DFB-Pokal"), "del": ("hockey", "DEL")}
    def one(s, m, sp, lg):
        res = {r.get("resultTypeID"): r for r in m.get("matchResults") or []}; start = ts(m.get("matchDateTimeUTC")); fin = bool(m.get("matchIsFinished")); G = sorted((g for g in m.get("goals") or [] if g.get("scoreTeam1") is not None), key=lambda g: (g.get("matchMinute") or 0, g.get("scoreTeam1", 0) + g.get("scoreTeam2", 0))); t1, t2 = (m.get("team1") or {}).get("teamName", ""), (m.get("team2") or {}).get("teamName", "")
        going = not fin and start and time.time() > start; hs = as_ = None
        if fin and res: r = res.get(2) or list(res.values())[-1]; hs, as_ = r.get("pointsTeam1"), r.get("pointsTeam2")
        elif going and G: hs, as_ = G[-1]["scoreTeam1"], G[-1]["scoreTeam2"]
        elif going and time.time() - start < 1500 and sp == "football": hs = as_ = None
        loc = m.get("location") or {}
        return event(sport=sp, league=lg, name=f"{t1} vs {t2}", home=t1, away=t2, hs=hs, as_=as_, status="final" if fin else ("live" if hs is not None and time.time() - start < 4 * 3600 else "unknown") if going else "scheduled", start=start, country="Germany", venue=loc.get("locationStadium") or "", city=loc.get("locationCity") or "", season=str(m.get("leagueSeason") or ""), round=(m.get("group") or {}).get("groupName") or "",
            goals=[{"min": g.get("matchMinute"), "name": g.get("goalGetterName") or "", "hs": g["scoreTeam1"], "as_": g["scoreTeam2"], "pen": bool(g.get("isPenalty")), "og": bool(g.get("isOwnGoal"))} for g in G], ref="openliga:" + lg, url=s.url)
    def jobs(s): return [(k, 180 if k != "del" else 420, lambda k=k, v=v: [e for e in (s.one(m, *v) for m in s.get(f"https://api.openligadb.de/getmatchdata/{k}") or []) if e["start"]]) for k, v in s.LEAGUES.items()]


# ------------------------------------------------------------ football-data.org
class FootballData(Source):
    name = "football-data.org"; credit = "Football data provided by the Football-Data.org API"; url = "https://www.football-data.org"; key_name = "FOOTBALL_DATA_KEY"; trust = 7; per_minute = 8
    def ask(s, p): return s.get("https://api.football-data.org/v4/" + p, {"X-Auth-Token": s.key})
    def one(s, m):
        sc = m.get("score") or {}; f = sc.get("fullTime") or {}; n = lambda t: (t or {}).get("shortName") or (t or {}).get("name") or ""
        area = (m.get("area") or {}).get("name", ""); lg = (m.get("competition") or {}).get("name", ""); lg = {"Primera Division": "La Liga", "Campeonato Brasileiro Série A": "Brazilian Serie A"}.get(lg, lg)
        return event(sport="football", league=lg, name=f"{n(m.get('homeTeam'))} vs {n(m.get('awayTeam'))}", home=n(m.get("homeTeam")), away=n(m.get("awayTeam")), hs=f.get("home"), as_=f.get("away"), status=status(m.get("status")), start=ts(m.get("utcDate")), country=area, round=f"Matchday {m['matchday']}" if m.get("matchday") else str(m.get("stage") or "").replace("_", " ").title(), ref="fd:" + str((m.get("competition") or {}).get("code")), url=s.url)
    def jobs(s):
        a, b = [(datetime.datetime.now(UTC) + datetime.timedelta(days=n)).strftime("%Y-%m-%d") for n in (-1, 2)]; return [("matches", 300, lambda: [s.one(m) for m in (s.ask(f"matches?dateFrom={a}&dateTo={b}") or {}).get("matches") or []])]
    def table(s, e):
        d = s.ask(f"competitions/{e['ref'].split(':')[1]}/standings"); T = next((x["table"] for x in d.get("standings") or [] if x.get("type") == "TOTAL"), [])
        return [{"pos": r["position"], "team": r["team"].get("shortName") or r["team"]["name"], "p": r["playedGames"], "w": r["won"], "d": r["draw"], "l": r["lost"], "gd": r["goalDifference"], "pts": r["points"], "form": r.get("form") or ""} for r in T]


# ------------------------------------------------------------ API-Sports
class ApiSports(Source):
    """One account, one key, a separate daily allowance for each sport. 100 a day each on the free plan."""
    name = "API-Sports"; credit = "Live scores: API-Sports"; url = "https://api-sports.io"; key_name = "API_SPORTS_KEY"; live = True; trust = 8; per_minute = 9
    HOST = {"football": ("v3.football", "fixtures"), "american_football": ("v1.american-football", "games"), "basketball": ("v1.basketball", "games"), "baseball": ("v1.baseball", "games"), "hockey": ("v1.hockey", "games"), "rugby": ("v1.rugby", "games"), "handball": ("v1.handball", "games"), "volleyball": ("v1.volleyball", "games"), "aussie_rules": ("v1.afl", "games")}
    def ask(s, sp, q):
        h, p = s.HOST[sp]; d = s.get(f"https://{h}.api-sports.io/{p}?{q}", {"x-apisports-key": s.key})
        if d.get("errors"): s.health["error"] = str(d["errors"])[:140]
        return d.get("response") or []
    def one(s, sp, x):
        g = x.get("fixture") or x.get("game") or x; st = g.get("status") or {}; lg, T = x.get("league") or {}, x.get("teams") or {}; sc = x.get("goals") or x.get("scores") or {}; v = lambda z: z.get("total", z.get("score")) if isinstance(z, dict) else z; d = g.get("date"); w = ts(g.get("timestamp")) or ts(d if isinstance(d, str) else (d or {}).get("timestamp"))
        h, a = T.get("home") or {}, T.get("away") or T.get("visitors") or {}; c = lg.get("country") or (x.get("country") or {}).get("name") or ""; nm = lg.get("name") or ""; c = c.get("name", "") if isinstance(c, dict) else c
        if sp == "football": nm = {("Serie A", "Brazil"): "Brazilian Serie A", ("Primera División", "Argentina"): "Argentine Primera Division", ("Pro League", "Saudi-Arabia"): "Saudi Pro League", ("Premier League", "England"): "Premier League", ("Bundesliga", "Germany"): "Bundesliga", ("Serie A", "Italy"): "Serie A"}.get((nm, c), nm if c in ("World", "England", "Spain", "France", "USA", "Mexico") or nm not in ("Premier League", "Bundesliga", "Serie A") else f"{c} {nm}")
        el = st.get("elapsed"); tm = st.get("timer"); return event(sport=sp, league=nm, name=f"{h.get('name')} vs {a.get('name')}", home=h.get("name") or "", away=a.get("name") or "", hs=whole(v(sc.get("home"))), as_=whole(v(sc.get("away") if "away" in sc else sc.get("visitors"))), status=status(st.get("short")), start=w, country="" if c == "World" else c.replace("-", " "), venue=((g.get("venue") or {}).get("name") or "") if isinstance(g.get("venue"), dict) else "", city=((g.get("venue") or {}).get("city") or "") if isinstance(g.get("venue"), dict) else "", period=str(st.get("short") or ""), clock=f"{el}'" if el and sp == "football" else str(tm or ""), round=str(lg.get("round") or x.get("week") or g.get("week") or ""), season=str(lg.get("season") or ""), ref=f"api:{lg.get('id')}", url=s.url)
    def jobs(s):
        day = datetime.datetime.now(UTC).strftime("%Y-%m-%d"); every = int(86400 / max(20, s.S["api_sports_per_day"] * .9))
        return [(k, every, lambda k=k: [e for e in (s.one(k, x) for x in s.ask(k, f"date={day}")) if e["start"]]) for k in s.HOST if k in s.S["api_sports"]]


class Jolpica(Source):
    name = "Jolpica F1"; credit = "Formula 1 results: Jolpica F1 (CC BY-NC-SA 4.0)"; url = "https://github.com/jolpica/jolpica-f1"; trust = 8; per_minute = 4
    def on(s): return bool(s.S["non_commercial"])
    def race(s, r, rows):
        return event(sport="motorsport", league="Formula 1", name=r["raceName"], status="final" if rows else "scheduled", start=ts(f"{r['date']}T{r.get('time', '00:00:00Z')}"), country=r["Circuit"]["Location"]["country"], venue=r["Circuit"]["circuitName"], city=r["Circuit"]["Location"]["locality"], round=f"Round {r['round']}", rows=rows, ref="f1", url=s.url)
    def jobs(s):
        B = "https://api.jolpi.ca/ergast/f1/current/"
        def last(): return [s.race(r, [{"pos": int(x["position"]), "name": f"{x['Driver']['givenName']} {x['Driver']['familyName']}", "value": (x.get("Time") or {}).get("time") or x.get("status", "")} for x in r["Results"][:20]]) for r in s.get(B + "last/results.json")["MRData"]["RaceTable"]["Races"]]
        return [("last race", 3600, last), ("next race", 21600, lambda: [s.race(r, []) for r in s.get(B + "next.json")["MRData"]["RaceTable"]["Races"]])]


def scores(S): return [c(S) for c in (SportsDB, OpenLiga, FootballData, ApiSports, Jolpica)]


# ------------------------------------------------------------ sports news
WIKI = "https://en.wikipedia.org/w/api.php?"
LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]"); OUT = re.compile(r"\[(https?://[^\s\]]+)\s*([^\]]*)\]"); NAMES = {"AP": "the Associated Press", "AP News": "the Associated Press", "Associated Press": "the Associated Press", "BBC": "the BBC"}
KEEP_OFF = re.compile(r"\b(?:rap(?:e|ed|es|ist)|sexual\w*|molest\w*|pa?edophil\w*|child abuse|suicide|self-harm|tortur\w*)\b", re.I)
GRAVE = re.compile(r"\b(?:kill\w*|dead|dies?|died|deaths?|bod(?:y|ies)|wounded|massacre\w*|bomb\w*|shoot(?:ing|ings)\b(?! guard)|stampede\w*|crush\b|crash\w*|collaps\w*|murder\w*|funeral|hospitali[sz]ed|abuse\w*|assault\w*|racis\w*|doping|arrest\w*|convicted|sentenced)\b", re.I)


def clean(t):
    t = re.sub(r"<!--.*?-->|<ref.*?</ref>|<[^>]+>", "", t, flags=re.S)
    while (n := re.sub(r"\{\{[^{}]*\}\}", "", t)) != t: t = n
    t = OUT.sub("", t); t = LINK.sub(lambda m: m[2] if m[2] is not None else m[1], t); t = re.sub(r"'{2,}", "", html.unescape(t)).replace("\xa0", " "); return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", t)).strip()


def named(t):
    out = []
    for u, n in OUT.findall(t):
        n = clean(n).strip("() "); n = re.sub(r"^.*\bvia\s+", "", n); n = NAMES.get(n, n)
        if n and n.lower() not in [s["name"].lower() for s in out]: out.append({"name": n, "url": u})
    return out


def parse_wiki(text, day):
    """The Sports section of a Current Events page: one entry for each report that names its source."""
    out, section, topics = [], "", {}
    for line in re.sub(r"<!--.*?-->", "", text, flags=re.S).splitlines():
        if m := re.match(r"^(?:'''|;\s*)(.+?)(?:''')?\s*$", line): section, topics = clean(m[1]), {}; continue
        m = re.match(r"^(\*+)\s*(.+)$", line)
        if not m or section.lower() not in ("sports", "sport"): continue
        deep, t, src = len(m[1]), clean(m[2]), named(m[2]); topics = {k: v for k, v in topics.items() if k < deep}
        if not src:
            if len(t) < 120: topics[deep] = t
            continue
        if len(t) >= 30 and not KEEP_OFF.search(t): out.append({"topics": [topics[k] for k in sorted(topics)], "text": t, "sources": src, "day": day, "grave": bool(GRAVE.search(t))})
    return out


class Wikipedia(Source):
    name = "Wikipedia"; credit = "Sports news: Wikipedia Current Events (CC BY-SA 4.0) and the reports it cites"; url = "https://en.wikipedia.org/wiki/Portal:Current_events"; per_minute = 10
    def page(s, day, back=0):
        q = {"action": "query", "format": "json", "formatversion": 2, "prop": "revisions", "rvprop": "content", "rvslots": "main", "rvlimit": 1, "titles": f"Portal:Current events/{day.year} {day.strftime('%B')} {day.day}"}
        if back: q.update(rvstart=(datetime.datetime.now(UTC) - datetime.timedelta(minutes=back)).strftime("%Y-%m-%dT%H:%M:%SZ"), rvdir="older")
        r = s.get(WIKI + urllib.parse.urlencode(q))["query"]["pages"][0].get("revisions") or []; return r[0]["slots"]["main"]["content"] if r else ""
    def news(s, days=4):
        """A report has to have stood for half an hour first, so a prank edit doesn't make the news."""
        out = []; key = lambda i: re.sub(r"\W+", " ", i["text"].lower()).strip()
        for n in range(days):
            d = (datetime.datetime.now(UTC) - datetime.timedelta(days=n)).date(); new = parse_wiki(s.page(d), d.isoformat()); ok = {key(i) for i in parse_wiki(s.page(d, s.S["settle_minutes"]), "")} if new and n < 2 else {key(i) for i in new}; out += [i for i in new if key(i) in ok]
        return out
    def this_day(s, day=None):
        day = day or datetime.datetime.now(UTC); d = s.get(f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/events/{day:%m}/{day:%d}"); good = re.compile(r"\b(?:cricket\w*|football\w*|soccer|basketball|baseball|hockey|rugby|tennis|golf\w*|boxing|boxer|olympi\w*|marathon|cycl(?:ing|ist)|grand prix|formula one|world cup|championships?|athlete\w*|sprinter|swimmer|chess|stanley cup|super bowl|nba|nfl|nhl|fifa|uefa|wimbledon|tour de france|horse rac\w*|race track|stadium|heavyweight|home run|innings)\b", re.I); bad = re.compile(GRAVE.pattern + r"|\b(?:war|attack\w*|protest\w*|riot\w*|boycott\w*|political|hostage\w*|terror\w*|disaster|championed)\b", re.I)
        return sorted(({"year": e["year"], "text": clean(e["text"])} for e in d.get("events") or [] if good.search(e["text"]) and not bad.search(e["text"])), key=lambda e: -e["year"])[:6]


class Feeds(Source):
    """Read for one thing: which stories other sports desks are running. The words stay where they are."""
    name = "News feeds"; credit = ""; per_minute = 12; FEEDS = [("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml"), ("The Guardian", "https://www.theguardian.com/uk/sport/rss"), ("ESPN", "https://www.espn.com/espn/rss/news"), ("ABC Australia", "https://www.abc.net.au/news/feed/45924/rss.xml"), ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml")]
    def read(s):
        out, local = [], lambda e: e.tag.rsplit("}", 1)[-1]
        for name, url in s.FEEDS:
            try: root = ET.fromstring(s.get(url, raw=True))
            except (Slow, OSError, ET.ParseError, ValueError): continue
            for it in (e for e in root.iter() if local(e) in ("item", "entry")):
                f = {}
                for c in it: f.setdefault(local(c), (c.text or "").strip())
                try: at = parsedate_to_datetime(f.get("pubDate") or "").timestamp()
                except (ValueError, TypeError, AttributeError): continue
                out.append({"source": name, "title": clean(f.get("title", "")), "at": at})
        return out
