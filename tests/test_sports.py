"""python -m unittest discover -s tests"""
import base64, http.client, json, os, random, re, sys, tempfile, threading, time, unittest
os.environ.update(SPORTS_SILENT="1", SPORTS_HOME=tempfile.mkdtemp()); os.environ.pop("ANTHROPIC_API_KEY", None); os.environ["TPN_CONTROL_DIR"] = tempfile.mkdtemp(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gantry import board as BD, compose, demo, memory as M, newsroom as NR, registry as R, schedule, script, server as V, settings, sources as X, writer as W
NOW = time.time()
class Src:
    def __init__(s, name="A", live=False, trust=5): s.name, s.live, s.trust = name, live, trust
def ev(h="Arsenal", a="Chelsea", hs=2, as_=1, st="final", start=NOW - 3 * 3600, sp="football", lg="English Premier League", **k): return X.event(sport=sp, league=lg, name=f"{h} vs {a}", home=h, away=a, hs=hs, as_=as_, status=st, start=start, country="England", season="2026-2027", ref="sportsdb:4328", **k)
def desk(**o):
    S = {**settings.DEFAULT, **o}; m = M.Memory(":memory:"); b = BD.Board(m, S); r = NR.Newsroom(m, b, S); return S, m, b, r, compose.Desk(m, b, r, S, random.Random(1))
def full():
    S, m, b, r, d = desk(demo=True); s = demo.Sample(S); b.take(s.events(), s); r.take_news(s.news(), []); [r.take_table(e, s.table(e), s) for e in b.results(60) if r.want_table(e)]; return S, m, b, r, d
SHELF = script.folder(os.path.join(settings.ROOT, "episodes", "shelf"))


class Facts(unittest.TestCase):
    def test_a_real_record(s):
        """A record in the shape TheSportsDB really sends."""
        e = X.SportsDB(settings.DEFAULT).one({"idEvent": "2483946", "strTimestamp": "2026-12-16T12:00:00", "strEvent": "Borneo Samarinda vs Ratchaburi", "strSport": "Soccer", "idLeague": "5674", "strLeague": "ASEAN Club Championship", "strSeason": "2026-2027", "strHomeTeam": "Borneo Samarinda", "strAwayTeam": "Ratchaburi", "intHomeScore": "1", "intAwayScore": "2", "intRound": "0", "strCountry": "Indonesia", "strStatus": "FT", "strPostponed": "no"})
        s.assertEqual((e["status"], e["hs"], e["as_"], e["region"], e["start"]), ("final", 1, 2, "asia", 1797422400.0))
    def test_no_score_no_result(s): s.assertEqual(ev(hs=None, as_=None)["status"], "unknown"); s.assertIsNone(ev(st="scheduled", hs=0, as_=0)["hs"])
    def test_other_sources(s):
        S = {**settings.DEFAULT}; m = {"matchDateTimeUTC": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3000)), "matchIsFinished": False, "team1": {"teamName": "FC Bayern München"}, "team2": {"teamName": "1. FC Köln"}, "matchResults": [], "goals": [{"scoreTeam1": 1, "scoreTeam2": 0, "matchMinute": 12, "goalGetterName": "A"}, {"scoreTeam1": 1, "scoreTeam2": 1, "matchMinute": 30, "goalGetterName": "B"}]}
        e = X.OpenLiga(S).one(m, "football", "Bundesliga"); s.assertEqual((e["status"], e["hs"], e["as_"], e["comp"]), ("live", 1, 1, "bundesliga"))
        f = X.FootballData(S).one({"utcDate": "2026-12-16T20:00:00Z", "status": "FINISHED", "homeTeam": {"shortName": "Arsenal"}, "awayTeam": {"shortName": "Everton"}, "score": {"fullTime": {"home": 3, "away": 0}}, "competition": {"name": "Premier League", "code": "PL"}, "area": {"name": "England"}}); s.assertEqual((f["status"], f["hs"], f["comp"]), ("final", 3, "premier-league"))
        g = X.ApiSports(S).one("basketball", {"timestamp": NOW, "status": {"short": "Q3", "timer": "5"}, "league": {"name": "NBA", "id": 12}, "country": {"name": "USA"}, "teams": {"home": {"name": "Boston Celtics"}, "away": {"name": "New York Knicks"}}, "scores": {"home": {"total": 70}, "away": {"total": 66}}}); s.assertEqual((g["status"], g["hs"], g["period"], g["weight"]), ("live", 70, "Q3", 7.8))
    def test_two_sources_one_match(s):
        _, _, b, _, _ = desk(); b.take([ev("Bayern Munich", "Cologne", lg="German Bundesliga")], Src()); b.take([ev("FC Bayern München", "1. FC Köln", lg="Bundesliga", start=NOW - 3 * 3600 + 600)], Src("B")); s.assertEqual(len(b.E), 1)
    def test_neighbours_stay_apart(s):
        for a, c in (("Manchester United", "Manchester City"), ("Arsenal", "Arsenal Women"), ("New York Giants", "New York Jets"), ("Real Madrid", "Atletico Madrid"), ("Inter Milan", "AC Milan")): s.assertFalse(BD.same_team(a, c), a)
    def test_disagreement_means_no_result(s):
        _, _, b, _, _ = desk(); b.take([ev()], Src()); b.take([ev(as_=2)], Src("B")); s.assertEqual(b.results(), []); b.take([ev()], Src("B")); s.assertEqual(len(b.results()), 1)
    def test_old_live_scores_come_off(s):
        S, _, b, _, _ = desk(); x = Src(live=True); b.take([ev(st="live", start=NOW - 1800)], x, NOW); s.assertEqual(len(b.live()), 1); b.tidy(NOW + S["live_stale_seconds"] + 5); s.assertEqual(b.live(), []); e = b.all()[0]; s.assertEqual((e["status"], e["hs"]), ("underway", None))
    def test_slow_source_is_never_live(s): _, _, b, _, _ = desk(); b.take([ev(st="live", start=NOW - 1800)], Src(live=False)); s.assertEqual(b.live(), []); s.assertIsNone(b.all()[0]["hs"])
    def test_late_start_shows_no_score(s): _, _, b, _, _ = desk(); b.take([ev(st="scheduled", hs=None, as_=None, start=NOW - 900)], Src()); s.assertEqual(b.all()[0]["status"], "underway")
    def test_changes(s):
        _, _, b, _, _ = desk(); x = Src(live=True); b.take([ev(st="live", hs=0, as_=0, start=NOW - 1800)], x); s.assertEqual(b.take([ev(st="live", hs=1, as_=0, start=NOW - 1800)], x)[0]["what"], "score"); s.assertEqual(b.take([ev(hs=1, as_=0, start=NOW - 1800)], x)[0]["what"], "final"); s.assertEqual(b.take([ev(hs=1, as_=1, start=NOW - 1800)], x)[0]["what"], "corrected")
    def test_limits(s):
        x = X.Source(settings.DEFAULT); x.per_minute = 0; s.assertRaises(X.Slow, x.get, "http://127.0.0.1:1/"); x.per_minute = 5; s.assertRaises(OSError, x.get, "http://127.0.0.1:1/")
        for _ in range(2): s.assertRaises(OSError, x.get, "http://127.0.0.1:1/")
        s.assertRaises(X.Slow, x.get, "http://127.0.0.1:1/"); s.assertTrue(x.health["error"])
    def test_licence_gate(s): s.assertFalse(X.Jolpica(settings.DEFAULT).on()); s.assertFalse(X.SportsDB(settings.DEFAULT).live)
    def test_shared_key(s):
        d = tempfile.mkdtemp(); os.environ["TPN_CONTROL_DIR"] = d; x = X.SportsDB(settings.DEFAULT)
        try:
            s.assertFalse(x.paid); s.assertGreater(len(x.jobs()), 100); open(os.path.join(d, "keys.json"), "w").write('{"sportsdb": "secret-1"}'); x.looked = 0; s.assertTrue(x.paid); s.assertTrue(x.live); s.assertEqual([j[0] for j in x.jobs()][0], "live")
            try: x.v1("x")
            except Exception: pass
            s.assertNotIn("secret", json.dumps(x.health))
        finally: os.environ["TPN_CONTROL_DIR"] = tempfile.mkdtemp()
    def test_registry(s):
        s.assertGreater(len(R.COMPS), 120); s.assertEqual(len({c["id"] for c in R.COMPS}), len(R.COMPS)); s.assertTrue({c["region"] for c in R.COMPS} >= set(R.REGIONS)); s.assertEqual(R.comp("Some Brand New Cup", "football")["weight"], 2.2)
    def test_news(s):
        t = "'''Sports'''\n* [[2026 Test Cup]]\n** [[Finland]] win the Test Cup, beating [[Norway]] in the final in [[Oslo]]. [https://x.org (Reuters)]\n** No source on this one at all so it can't be used.\n'''Armed conflicts'''\n* Something terrible happened in a place far away. [https://x.org (AP)]"; N = X.parse_wiki(t, "2026-12-17"); s.assertEqual(len(N), 1); s.assertEqual(N[0]["sources"][0]["name"], "Reuters"); s.assertEqual(N[0]["topics"], ["2026 Test Cup"])


class Newsroom(unittest.TestCase):
    def test_told_once(s):
        _, m, b, r, _ = desk(); b.take([ev()], Src()); p = r.stories()[0]; r.told(p["id"], p["sig"]); q = r.stories()[0]; s.assertFalse(q["fresh"]); s.assertLess(q["score"], p["score"] * .2); b.take([ev(hs=3)], Src()); s.assertEqual(r.stories()[0]["state"], "corrected")
    def test_balance(s):
        _, _, b, r, _ = desk(); b.take([ev(f"Club {c}", f"Side {c}", start=NOW - 3 * 3600 - i * 60) for i, c in enumerate("ABCDEFGH")], Src()); b.take([ev("Perth Scorchers", "Sydney Sixers", 160, 150, sp="cricket", lg="Big Bash League"), ev("Boston Celtics", "New York Knicks", 101, 99, sp="basketball", lg="NBA")], Src()); s.assertEqual(len({p["sport"] for p in r.pick(5, r.stories())}), 3)
    def test_upset_needs_a_table(s):
        _, _, b, r, _ = desk(); b.take([ev("Burnley", "Arsenal", 1, 0)], Src()); e = b.results()[0]; s.assertIsNone(r.upset(e)); r.take_table(e, [{"pos": i + 1, "team": t, "p": 15, "w": 5, "d": 5, "l": 5, "gd": 0, "pts": 40 - i, "form": ""} for i, t in enumerate(["Arsenal"] + [f"T{i}" for i in range(17)] + ["Burnley"])], Src()); s.assertEqual(r.upset(e)["winner"], "Burnley")
    def test_approval(s): S, _, _, r, _ = desk(approve_stories=True); r.take_news([{"topics": [], "text": "Finland win the hockey championship in Oslo.", "sources": [{"name": "Reuters", "url": ""}], "day": time.strftime("%Y-%m-%d"), "grave": False}]); P = r.stories(); s.assertEqual(r.pick(3, P), []); r.judge(P[0]["id"], "yes"); s.assertEqual(len(r.pick(3, r.stories())), 1)


class Show(unittest.TestCase):
    def test_shelf(s):
        s.assertGreater(len(SHELF), 35); s.assertGreater(sum(schedule.length(x, lambda l: None) for x in SHELF), 28 * 60); s.assertEqual({x["kind"] for x in SHELF} - {"opening"}, set(script.EVERGREEN))
        for x in SHELF: s.assertFalse(x["facts"], x["title"])
    def test_every_number_comes_from_the_board(s):
        _, _, b, r, d = full(); ok = {n for e in b.results(60) for n in (e["hs"], e["as_"], abs(e["hs"] - e["as_"]))}
        for e in b.results(60):
            for l in d.result(e): s.assertTrue({int(n) for n in re.findall(r"\d+", l["text"])} <= {e["hs"], e["as_"]}, l["text"])
        s.assertTrue(ok)
    def test_half_hour(s):
        S, m, b, r, d = full(); [m.add(x, "shelf") for x in SHELF]
        for seed in range(4):
            B = schedule.block(m.segments(), 30, lambda l: None, S, m, d, rng=random.Random(seed)); t = sum(schedule.length(x, lambda l: None) for x in B) / 60; s.assertTrue(25 < t < 33, t); s.assertEqual(B[0]["kind"], "opening"); s.assertEqual(B[-1]["kind"], "final"); s.assertGreater(len({x["kind"] for x in B}), 9)
            ids = [x["id"] for x in B]; s.assertEqual(len(ids), len(set(ids)))
    def test_with_nothing_coming_in(s):
        S, m, b, r, d = desk(); [m.add(x, "shelf") for x in SHELF]; B = schedule.block(m.segments(), 30, lambda l: None, S, m, d, calm=True); s.assertGreater(sum(schedule.length(x, lambda l: None) for x in B), 15 * 60); s.assertFalse(any(x["facts"] for x in B))
    def test_sad_news_is_read_plainly(s):
        _, _, _, r, d = desk(); r.take_news([{"topics": ["Football"], "text": "A former goalkeeper has died at the age of 90 in France.", "sources": [{"name": "Reuters", "url": ""}], "day": time.strftime("%Y-%m-%d"), "grave": True}]); x = d.news(r.stories()[0]); s.assertTrue(x["grave"]); s.assertTrue(all(l["mood"] == "grave" for l in x["lines"] if l["who"] == "mick")); s.assertTrue(any("Reuters" in l.get("text", "") for l in x["lines"]))
    def test_spoken(s): s.assertEqual(script.say("It finished 2–0 on TPN"), "It finished two nil on T P N"); s.assertEqual(compose.ordinal(12), "12th")


class Writer(unittest.TestCase):
    F = "Result: Arsenal 2, Chelsea 1 (final)\nArsenal were at home."
    def test_made_up_facts(s): s.assertEqual(W.unsourced("Arsenal beat Chelsea two one. Big Dave would have cried.", s.F), []); s.assertTrue(W.unsourced("Saka scored in the 88th minute.", s.F)); s.assertTrue(W.unsourced("A record 74,000 were there.", s.F))
    def run_one(s, text, verdict=False):
        S, m, b, r, d = desk(daily_usd=2); b.take([ev()], Src()); p = r.stories()[0]; N = []
        def send(body):
            N.append(body); check = "invented" in json.dumps(body["output_config"]); out = {**{k: False for k in ("witnessed", "unkind", "betting", "off_show")}, "invented": verdict, "reason": "because"} if check else {"title": "Arsenal beat Chelsea", "lines": [{"who": "mick", "text": t, "mood": "plain", "look": "cam", "act": "", "do": "", "arg": ""} for t in text], "card": [], "remember": "", "gags": []}; return {"stop_reason": "end_turn", "usage": {"input_tokens": 1000, "output_tokens": 500}, "content": [{"type": "text", "text": json.dumps(out)}]}
        return W.write(S, m, "news", d, p, send=send), m, N
    GOOD = ["Arsenal beat Chelsea, two one, at home.", "That is a proper result, and I will tell you why I like it.", "It is never easy, that one, and it never was when I played, mostly because I was slow.", "One goal in it. That is a long evening for somebody's fingernails, and a longer bus home for somebody else.", "Well done, Arsenal. Chelsea, go and have a lie down."]
    def test_good_script(s): x, m, N = s.run_one(s.GOOD); s.assertEqual(x["kind"], "news"); s.assertEqual(len(N), 2); s.assertGreater(m.spent()[0], 0); s.assertEqual(x["facts"][0]["sig"], "final|2|1|")
    def test_invented_is_thrown_out(s): s.assertRaises(script.Bad, s.run_one, s.GOOD + ["Saka got both of them, on 14 minutes and 60 minutes."]); s.assertRaises(script.Bad, s.run_one, s.GOOD, True)
    def test_budget(s): S, m, *_ = desk(daily_usd=.0001); s.assertRaises(W.Broke, W.ask, S, m, "claude-sonnet-5-5", "a", "b", {}, 6000, lambda b: {})


class OnAir(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        V.S.update({**settings.DEFAULT, "demo": True}); V.setup(); V.save_setting = lambda k, v: V.S.__setitem__(k, v); x = V.SRC[0]; V.board.take(x.events(), x); V.room.take_news(x.news(), []); c.srv = V.Server(("127.0.0.1", 0), V.Page); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
    def call(s, p, d=None, host=None, auth=None):
        h = http.client.HTTPConnection("127.0.0.1", s.srv.server_port, timeout=20); H = {"Host": host or "127.0.0.1", "Content-Type": "application/json"}; H.update({"Authorization": "Basic " + base64.b64encode(("p:" + auth).encode()).decode()} if auth else {}); h.request("POST" if d is not None else "GET", p, json.dumps(d) if d is not None else None, H); r = h.getresponse(); b = r.read(); return r.status, json.loads(b) if b[:1] in b"{[" else b
    def test_runs_on(s):
        air, kinds = "", []
        for _ in range(60): n = s.call("/api/next?after=" + air)[1]["segment"]; s.assertTrue(n); s.assertNotEqual(n["air"], air); air = n["air"]; kinds.append(n["kind"]); s.call("/api/aired", {"air": air}); s.assertNotIn('"sig"', json.dumps(n["lines"]))
        s.assertGreaterEqual(kinds.count("bumper"), 1); s.assertFalse(any(a == b == "weird" for a, b in zip(kinds, kinds[1:])))
    def test_changed_score_never_airs(s):
        e = V.board.results(60)[0]; seg = V.desk.big({"id": "r:" + e["id"], "event": e["id"], "what": "x"}); s.assertIsNotNone(V.honest(seg)); was = dict(e); e["hs"] += 1; s.assertIsNone(V.honest(seg)); E = V.board.results(60)[:6]; b = V.desk.scoreboard([{"id": "r:" + x["id"], "event": x["id"]} for x in E]); E[1]["hs"] += 5; h = V.honest(b); s.assertFalse(any(l.get("ev") == E[1]["id"] for l in h["lines"])); e.update(was); E[1]["hs"] -= 5
    def test_ticker(s): t = s.call("/api/ticker")[1]; s.assertTrue(t["sample"]); L = [i for g in t["groups"] for i in g["items"] if i["k"] == "live"]; s.assertTrue(L and all(i["until"] > NOW for i in L)); s.assertFalse(any(i.get("x") is not None for g in t["groups"] for i in g["items"] if i["k"] == "next"))
    def test_private(s):
        s.assertEqual(s.call("/", host="evil.example")[0], 403); s.assertEqual(s.call("/../gantry/server.py")[0], 404); s.assertEqual(s.call("/.env")[0], 404); os.environ["PRODUCER_PASSWORD"] = "felt"
        try: s.assertEqual(s.call("/api/state")[0], 401); s.assertEqual(s.call("/api/do", {"what": "skip"})[0], 401); s.assertEqual(s.call("/api/state", auth="felt")[0], 200); s.assertEqual(s.call("/api/ticker")[0], 200)
        finally: del os.environ["PRODUCER_PASSWORD"]
    def test_buttons(s):
        s.assertTrue(s.call("/api/do", {"what": "headline", "text": "No source on this one", "source": ""})[1]["message"]); s.assertTrue(s.call("/api/do", {"what": "headline", "text": "Something happened today", "source": "The club"})[1]["ok"]); s.assertEqual(V.QUEUE[0 if V.QUEUE[0]["air"].startswith("cue") else 1]["seg"]["kind"], "breaking")
        for d in ({"what": "cam", "cam": 5}, {"what": "cam", "cam": None}, {"what": "comedy", "on": False}, {"what": "comedy", "on": True}, {"what": "priority", "sport": "cricket", "to": 2}, {"what": "priority", "sport": "cricket", "to": 1}, {"what": "mode", "to": "emergency"}, {"what": "mode", "to": "auto"}, {"what": "bumper"}, {"what": "ticker", "text": "a\nb"}, {"what": "ticker", "text": ""}): s.assertTrue(s.call("/api/do", d)[1]["ok"], d)
        st = s.call("/api/state")[1]; s.assertTrue(st["stories"] and st["sources"] and st["board"]["rows"])


if __name__ == "__main__": unittest.main()
