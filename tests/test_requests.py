"""Runs every request of every source against answers in the suppliers' own shapes, with no internet."""
import os, sys, tempfile, time, unittest
os.environ.setdefault("SPORTS_HOME", tempfile.mkdtemp()); os.environ["TPN_CONTROL_DIR"] = tempfile.mkdtemp(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gantry import registry as R, settings, sources as X
NOW = time.time(); DAY = time.strftime("%Y-%m-%d", time.gmtime()); SEEN = []
E = {"idEvent": "1", "strTimestamp": f"{DAY}T00:05:00", "strEvent": "Leeds vs Everton", "strSport": "Soccer", "idLeague": "4328", "strLeague": "English Premier League", "strSeason": "2026-2027", "strHomeTeam": "Leeds", "strAwayTeam": "Everton", "intHomeScore": "2", "intAwayScore": "1", "strStatus": "FT", "strPostponed": "no"}
RACE = {"raceName": "Test Grand Prix", "round": "1", "date": DAY, "time": "00:05:00Z", "Circuit": {"circuitName": "C", "Location": {"locality": "L", "country": "Italy"}}, "Results": [{"position": "1", "Driver": {"givenName": "A", "familyName": "B"}, "Time": {"time": "1:30:00"}}]}
WIKI = "'''Sports'''\n* Leeds win the 2026 Test Cup by beating Everton in the final. [https://x.org (Reuters)]"


def fake(url, headers=None, raw=False, timeout=25):
    SEEN.append(url)
    if "livescore" in url: return {"livescore": [{**E, "strStatus": "2H", "strProgress": "67", "strTimestamp": None, "dateEvent": DAY, "strEventTime": "00:05:00"}]}
    if "eventsday" in url: return {"events": None} if "&s=Golf" in url else {"events": [E]}
    if "lookuptable" in url: return {"table": [{"intRank": "1", "strTeam": "Leeds", "intPlayed": "3", "intWin": "3", "intPoints": "9", "intGoalDifference": "4"}]}
    if "openligadb" in url: return [{"matchDateTimeUTC": f"{DAY}T00:05:00Z", "matchIsFinished": True, "team1": {"teamName": "A"}, "team2": {"teamName": "B"}, "matchResults": [{"resultTypeID": 2, "pointsTeam1": 1, "pointsTeam2": 0}], "goals": None}]
    if "football-data" in url: return {"matches": [{"utcDate": f"{DAY}T00:05:00Z", "status": "FINISHED", "homeTeam": {"name": "Leeds"}, "awayTeam": {"name": "Everton"}, "score": {"fullTime": {"home": 2, "away": 1}}, "competition": {"name": "Premier League", "code": "PL"}, "area": {"name": "England"}}]}
    if "v3.football.api-sports" in url: return {"errors": [], "response": [{"fixture": {"id": 1, "timestamp": NOW, "date": DAY, "venue": {"name": "X", "city": "Y"}, "status": {"short": "1H", "elapsed": 9}}, "league": {"name": "Premier League", "country": "England", "season": 2026}, "teams": {"home": {"name": "Leeds"}, "away": {"name": "Everton"}}, "goals": {"home": 0, "away": 0}}]}
    if "api-sports" in url: return {"errors": [], "response": [{"game": {"id": 1, "date": {"timestamp": NOW}, "status": {"short": "Q1"}}, "league": {"name": "NFL"}, "teams": {"home": {"name": "A"}, "away": {"name": "B"}}, "scores": {"home": {"total": 7}, "away": {"total": 0}}}]}
    if "jolpi" in url: return {"MRData": {"RaceTable": {"Races": [RACE]}}}
    if "onthisday" in url: return {"events": [{"year": 1951, "text": "The first All-Star basketball game is played."}, {"year": 1900, "text": "A war begins at a football stadium."}]}
    if "w/api.php" in url: return {"query": {"pages": [{"revisions": [{"slots": {"main": {"content": WIKI}}}]}]}}
    if raw: return b"<rss><channel><item><title>Leeds win Test Cup</title><pubDate>Thu, 17 Dec 2026 08:00:00 GMT</pubDate></item></channel></rss>"
    raise AssertionError(url)


class Requests(unittest.TestCase):
    def sources(s, key):
        os.environ["SPORTSDB_KEY"] = key
        try:
            for src in X.scores({**settings.DEFAULT, "non_commercial": True}):
                src.get = fake; J = src.jobs(); s.assertTrue(J, src.name); n = 0
                for name, every, fn in J: G = fn(); s.assertIsInstance(G, list, name); s.assertGreaterEqual(every, 120); n += len(G); [s.assertIn(e["sport"], R.SPORTS) for e in G]
                s.assertGreater(n, 0, src.name)
                if src.name == "TheSportsDB": s.assertEqual(src.table({"ref": "sportsdb:4328", "season": "2026-2027"})[0]["pts"], 9)
        finally: del os.environ["SPORTSDB_KEY"]
    def test_free(s): s.sources("")
    def test_paid(s): SEEN.clear(); s.sources("key1"); s.assertFalse(any("key1" in u and "/v2/" in u for u in SEEN)); s.assertTrue(any("/v1/json/key1/" in u for u in SEEN))
    def test_news(s):
        w = X.Wikipedia(settings.DEFAULT); w.get = fake; s.assertEqual(len(w.this_day()), 1); N = w.news(); s.assertTrue(N and N[0]["sources"][0]["name"] == "Reuters"); f = X.Feeds(settings.DEFAULT); f.get = fake; s.assertEqual(len(f.read()), 5)
    def test_polite(s):
        """The free key allows 30 requests a minute. A whole day's plan has to fit well inside that."""
        x = X.SportsDB(settings.DEFAULT); s.assertLess(sum(86400 / every for _, every, _ in x.jobs()) / 1440, 12); s.assertLessEqual(x.per_minute, 24)


if __name__ == "__main__": unittest.main()
