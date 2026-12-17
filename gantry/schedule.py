"""Builds each half hour out of whatever is really happening. The shape of the hour bends to the news: a big final gets more room than a quiet Tuesday, and when the facts run dry the evergreen programs carry the channel.

    00:00 opening   00:20 welcome   01:00 around the world   04:00 live   07:00 top story   10:00 scoreboard   13:00 scoreboard, elsewhere   16:00 numbers
    18:00 live again   20:00 Mick's Take   23:00 fixtures   25:00 weird sports   27:00 latest   29:00 final scoreboard   29:40 bumper"""
import random, time
from . import lines as B, script
from .sources import Slow
FEATURES = ("take", "tactics", "weird", "kidding", "legend", "backinmyday", "nineteenth", "middle", "knee", "trivia", "crossover")


def length(seg, dur):
    """Seconds on screen. dur gives each line's recorded length, or None."""
    k = seg["kind"]
    if k == "bumper": return 11.
    t = {"opening": 9.5, "welcome": 1.2, "breaking": 2.6, "live": 2.2}.get(k, 4.2)
    for l in seg["lines"]: t += script.cue_len(l) if l["who"] == "do" else .34 + (dur(l) or len(l.get("say", "")) / 14.6)
    return t


def bumper(nxt, rng): return {"id": "bumper", "kind": "bumper", "title": "Bumper", "lines": [], "panels": {}, "tag": rng.choice(B.BUMP), "next": nxt, "facts": []}
def pilot(segs): return [r["body"] for r in sorted((r for r in segs if r["origin"] == "pilot"), key=lambda r: r["body"]["file"])]


def block(segs, minutes, dur, S, mem, desk, history=(), now=None, rng=None, calm=False):
    """segs: rows from memory, for the features. Returns the block as a list of segments. calm: evergreen programs only."""
    now, rng = now or time.time(), rng or random.Random(); target = minutes * 60.; used = set(); room, board = desk.room, desk.board; rest = S["rerun_rest_hours"] * 3600; lt = time.localtime(now)
    def feature(*kinds):
        """A recorded program from the shelf: the newest unseen one, or the one that's rested longest."""
        for k in kinds:
            c = [r for r in segs if r["kind"] == k and r["id"] not in used and (r["origin"] != "claude" or now - r["made"] < 5 * 86400)]; new = [r for r in c if not r["aired"]]
            if not S["comedy"]: c = new = [r for r in c if r["kind"] in ("tactics", "legend", "middle", "trivia")]
            r = min(new, key=lambda r: (r["origin"] != "claude", r["made"])) if new else min((r for r in c if now - r["last"] > rest), key=lambda r: r["last"], default=None)
            if r: used.add(r["id"]); return r["body"]
        c = [r for r in segs if r["kind"] in FEATURES and r["id"] not in used]
        if c: r = min(c, key=lambda r: (r["last"], rng.random())); used.add(r["id"]); return r["body"]
    plan = []; pool = [] if calm else room.stories(now); told = [dict(r) for r in mem.q("SELECT sport, region, '' AS comp FROM stories WHERE last>? ORDER BY last DESC LIMIT 14", now - 5400)]
    res = [p for p in pool if p["kind"] == "result"]; news = [p for p in pool if p["kind"] == "news"]; fresh = lambda L: [p for p in L if p["ok"] and p["id"] not in taken]; taken = set()
    def put(s, pri=1):
        if s: plan.append([s, length(s, dur), pri]); taken.update(s.get("tells", []))
        return s
    op = next((r["body"] for r in segs if r["kind"] == "opening"), None)
    if op: put(op, 9)
    if not calm: put(desk.welcome(now), 9)
    else: put(feature("backinmyday"), 3)
    for p in [p for p in res if p["state"] == "corrected"][:2]: put(desk.correction(p, None), 9)
    feats = list(rng.sample([k for k in FEATURES if k not in ("take", "weird")], 5)); k = len(pool)
    if k:
        if 5 <= lt.tm_hour < 9 and len(fresh(res)) > 4: put(desk.scoreboard(room.pick(6, fresh(res), told), "morning", intro=desk.say("morningin", B.MORNING_IN)), 4)
        else: put(desk.around(room.pick(6, fresh(res + news), told)), 4)
        lv = room.pick(5, [p for p in pool if p["kind"] == "live"]); E = desk.events(lv)
        if E: put(desk.live(E), 3)
        top = room.pick(1, fresh(res + news), floor=2.5); big = bool(top) and top[0]["score"] >= 8.5
        if top: put(desk.big(top[0]) if top[0]["kind"] == "result" else desk.news(top[0]), 8)
        if big: put(desk.table(now), 2)
        a = room.pick(8, [p for p in fresh(res) if p["sport"] == "football"], told)
        if len(a) > 2: put(desk.scoreboard(a, "scoreboard", "Football round-up"), 5)
        n1 = room.pick(1, fresh(news), told, floor=1.2)
        if n1: put(desk.news(n1[0]), 5)
        b = room.pick(9, [p for p in fresh(res) if p["sport"] != "football"], told)
        if b: put(desk.scoreboard(b, "scoreboard", "International round-up"), 5)
        put(desk.underdog(fresh(res)), 4); put(feature("take"), 3); put(desk.numbers(now), 3)
        put(desk.photo(fresh(res)), 2); put(desk.sport(fresh(pool), "racing", ("motorsport",)), 2); put(desk.sport(fresh(pool), "fightnight", ("combat",)), 2)
        n2 = room.pick(2, fresh(news), told, floor=1.0)
        for p in n2: put(desk.news(p), 4)
        co = board.coming(60 if lt.tm_wday >= 3 else 30, now); co = sorted(sorted(co, key=lambda e: -e["weight"] - .3 * rng.random())[:10], key=lambda e: e["start"]); put(desk.fixtures(co, "weekend" if lt.tm_wday in (3, 4) else "fixtures", "This weekend" if lt.tm_wday in (3, 4) else "", now), 4)
        put(desk.onthisday(list(history), time.strftime("%m%d", time.gmtime(now))), 2); put(feature("weird"), 3)
        w = room.pick(5, fresh(res), told, floor=.5)
        if len(w) > 1: put(desk.scoreboard(w, "whistle", intro=desk.say("whistlein", B.WHISTLE_IN)), 3)
    else:
        put(desk.onthisday(list(history), time.strftime("%m%d", time.gmtime(now))), 2)
        for f in ("take", "weird", "legend"): put(feature(f), 3)
    cl = desk.close(now) if not calm else None; room_left = lambda: target - 11 - (length(cl, dur) if cl else 0) - sum(p[1] for p in plan)
    while room_left() < -40:                                                                # too long: the least needed goes first
        i = min(range(len(plan)), key=lambda i: (plan[i][2], -plan[i][1]))
        if plan[i][2] >= 8: break
        s = plan.pop(i)[0]; used.discard(s["id"])
    if k:                                                                                   # too short: more sport first. Another table, a match to look forward to, results for people who've just sat down
        def one(): p = room.pick(1, [p for p in res if p["ok"] and p["id"] not in full], told, floor=.4); p and full.add(p[0]["id"]); return desk.big(p[0]) if p else None
        def some(kind, title, bank, lines): p = room.pick(5, fresh(res), told, floor=.2); return desk.scoreboard(p, kind, title, intro=desk.say(bank, lines)) if len(p) > 1 else None
        def again(): x = desk.live(desk.events(room.pick(5, [p for p in pool if p["kind"] == "live" and p["event"] not in {e["id"] for e in E[:2]}]))); x and x.update(title="Live scores"); return x
        full = {p["id"] for p in top}; more = [one, lambda: desk.preview(now), lambda: desk.table(now), one, lambda: some("scoreboard", "The results again", "backin", B.BACK_IN), lambda: desk.region(now), one, again, lambda: desk.table(now), one, lambda: desk.preview(now), one, lambda: some("whistle", "", "whistlein", B.WHISTLE_IN), lambda: desk.region(now), one, lambda: desk.table(now), one]; have = {p[0]["title"] for p in plan}
        for f in more:
            if room_left() < 240: break
            x = f()
            if not x or x["title"] in have or len(x["lines"]) < 4: continue
            have.add(x["title"]); z = length(x, dur); plan.insert(rng.randrange(min(5, len(plan)), len(plan) + 1), [x, z, 2]); taken.update(x.get("tells", []))
    n = 0
    while room_left() > 55 and n < 24:                                                      # then features, spread through the hour
        s = feature(*( [feats[n]] if n < len(feats) else [])); n += 1
        if not s: break
        x = length(s, dur)
        if x > room_left() + 45: continue
        gap = [i for i in range(2, len(plan) + 1) if plan[i - 1][0]["kind"] not in FEATURES and (i == len(plan) or plan[i][0]["kind"] not in FEATURES)]; plan.insert(rng.choice(gap) if gap else len(plan), [s, x, 1])
    for i in range(1, len(plan)):                                                           # a joke never follows a sad story
        if plan[i - 1][0].get("grave") and plan[i][0]["kind"] in ("knee", "weird", "kidding", "crossover", "backinmyday", "nineteenth", "trivia"):
            j = next((j for j in range(i + 1, len(plan)) if plan[j][0]["kind"] in ("scoreboard", "fixtures", "news", "whistle", "numbers", "tactics") and not plan[j][0].get("grave")), None)
            if j: plan[i], plan[j] = plan[j], plan[i]
    return [p[0] for p in plan] + ([cl] if cl else [])
