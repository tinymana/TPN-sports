"""Makes the sample half hour that plays when the studio page is opened without the show running, such as on the website. Every team and score in it is made up, and the page says so.
   python tools/demo.py"""
import json, os, random, shutil, sys, tempfile, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, ROOT); H = tempfile.mkdtemp(); os.environ.update(SPORTS_DEMO="1", SPORTS_SILENT="1", SPORTS_HOME=H); random.seed(11)
from gantry import compose, server as V
V.setup(); src = V.SRC[0]; V.board.take(src.events(), src); V.room.take_news(src.news(), []); src.health["ok"] = time.time()
for e in V.board.results(60):
    if V.room.want_table(e): V.room.take_table(e, src.table(e), src)
V.desk.rng = random.Random(4); V.room.day, V.room.day_at = None, 0; V.deal(); L = []
for q in V.QUEUE:
    s = V.honest(q["seg"])
    if s: g = V.give({"air": "", "seg": s}); g.pop("air"); L.append(g)
with open(os.path.join(ROOT, "studio", "demo", "show.json"), "w", encoding="utf-8") as f: json.dump({"segments": L, "ticker": V.ticker()}, f, ensure_ascii=False, separators=(",", ":"))
print(len(L), "parts,", round(sum(V.schedule.length(s, lambda l: None) for s in L) / 60, 1), "minutes"); V.mem.db.close(); shutil.rmtree(H, ignore_errors=True)
