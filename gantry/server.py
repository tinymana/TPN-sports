"""TPN Sports on the streaming PC. Start it with START_SPORTS, then point OBS at http://127.0.0.1:8013/studio/?obs
The producer's control room is at http://127.0.0.1:8013/ . It answers only to this PC, and asks for a password if you set one."""
import base64, collections, concurrent.futures, hmac, http.server, json, mimetypes, os, random, re, sys, threading, time, traceback, urllib.parse
from . import board as BD, compose, demo, memory as M, newsroom as NR, registry as R, schedule, script, settings, sources as X, voice, writer
S = settings.load(); PORT = int(os.environ.get("SPORTS_PORT", "8013")); ROOT = settings.ROOT; SILENT = os.environ.get("SPORTS_SILENT") == "1" or "--silent" in sys.argv
if "--demo" in sys.argv: S["demo"] = True
mem = booth = board = room = desk = wiki = feeds = None; SRC = []; LOCK = threading.RLock(); BORN = time.time(); QUEUE, DONE = [], collections.deque(maxlen=40); NOW = {"air": None, "at": 0, "seg": None, "block": 0}; PULSE = {"at": 0}; ERRORS = collections.deque(maxlen=30)
DESK = {"cam": None, "captions": bool(S["captions"]), "volume": 1.0, "cmd": 1, "act": "", "writing": True, "graphics": True}; FLASH = {"text": "", "until": 0}; CUSTOM = []; ALERT = {"at": 0}
KEYS = ("id", "kind", "title", "sport", "panels", "tag", "next", "grave", "live")


def oops(e): ERRORS.appendleft({"at": time.time(), "text": re.sub(r"https?://\S+", "", str(e))[:200]})
def spoken(l): return l["who"] != "do" and bool(l.get("say"))
def dur(l): return None if SILENT or not spoken(l) else voice.length(voice.name(l))
def ready(seg): return SILENT or all(voice.length(voice.name(l)) or (booth and booth.gave_up(l)) for l in seg["lines"] if spoken(l))
def on_air(): return time.time() - PULSE["at"] < 25
def calm(): return S["mode"] == "emergency" or not board.all() and not room.news


def show_files():
    """Reads the episodes folder. A script with a mistake in it is reported and skipped; the rest carry on."""
    n = 0
    for origin in ("pilot", "shelf", "mine"):
        d = os.path.join(ROOT, "episodes", origin)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not f.endswith(".txt"): continue
            try: mem.add(script.load(os.path.join(d, f)), origin); n += 1
            except (script.Bad, OSError, UnicodeDecodeError) as e: mem.say(f"Skipped a script. {e}")
    return n


# ------------------------------------------------------------ the running order
def shelf(): return [r for r in mem.segments() if SILENT or ready(r["body"]) or not r["aired"]]
def deal():
    """Adds the next half hour. It's built from the board as it stands now, so nothing is planned too far ahead."""
    with LOCK:
        NOW["block"] += 1; k = f"{int(time.time())}-{NOW['block']}"; hist, at = room.day, room.day_at; c = calm()
        B = schedule.block([r for r in shelf() if r["origin"] != "pilot" or r["kind"] != "welcome"], S["block_minutes"], dur, S, mem, desk, hist if hist and time.time() - at < 86400 else (), calm=c)
        if not B: return False
        names = [script.KINDS[s["kind"]] for s in B if s["kind"] in ("take", "weird", "numbers", "tactics", "fixtures", "underdog", "legend", "weekend", "around")]; B = B + [schedule.bumper(list(dict.fromkeys(names))[:5], random.Random())]
        QUEUE.extend({"air": f"{k}-{i}", "seg": s} for i, s in enumerate(B)); mem.say(f"{'Emergency programming' if c else 'A new half hour'}: {len(B)} parts, about {sum(schedule.length(s, dur) for s in B) / 60:.0f} minutes"); want(); return True


def want():
    """What to record, in the order it's needed."""
    if SILENT: return
    segs = [q["seg"] for q in QUEUE] + [r["body"] for r in sorted(mem.segments(), key=lambda r: (r["aired"], r["made"]))]; seen, L = set(), []
    for s in segs:
        for l in s["lines"]:
            if spoken(l) and (n := voice.name(l)) not in seen: seen.add(n); L.append(l)
    kept = {r["id"] for r in mem.segments()}; booth.want(L, {voice.name(l) for q in QUEUE if q["seg"].get("id") not in kept for l in q["seg"]["lines"] if spoken(l)})


def honest(seg):
    """The last check before air. A line whose match has changed since it was written doesn't go out, and a part that has lost its point goes with it."""
    if not seg.get("facts"): return seg
    bad = {f["ev"] for f in seg["facts"] if not board.still(f["ev"], f["sig"])}
    if not bad: return seg
    if seg["kind"] in ("news", "breaking", "correction", "underdog", "live") and len(seg["facts"]) == 1: return None
    L = [l for l in seg["lines"] if not (l.get("ev") in bad)]; out = []
    if not sum(1 for l in L if l.get("ev")) and any(l.get("ev") for l in seg["lines"]): return None
    for i, l in enumerate(L):                                                               # a competition nobody is going to talk about any more doesn't get announced
        nxt = L[i + 1] if i + 1 < len(L) else {}
        if l["who"] == "mick" and re.match(r"(?:In|Now,|Over in) the .{3,40}\.$", l["text"]) and not nxt.get("ev"): continue
        out.append(l)
    return {**seg, "lines": out}


def up_to_date(p):
    """Scores on a panel always come from the board at the moment it airs."""
    if p["type"] in ("board", "fixtures"): return {**p, "rows": [({**r, **compose.rowof(e)} if (e := board.get(r["id"])) else r) for r in p["rows"]], "until": min([e["checked"] + S["live_stale_seconds"] for r in p["rows"] if (e := board.get(r["id"])) and e["status"] == "live"], default=0)}
    if p["type"] == "result" and (e := board.get(p["id"])): return {**p, **compose.result_panel(e)}
    return p


def give(item):
    s = item["seg"]; out = {k: s[k] for k in KEYS if k in s} | {"air": item["air"], "lines": [], "name": script.KINDS[s["kind"]]}; out["panels"] = {k: up_to_date(p) for k, p in (s.get("panels") or {}).items()}
    for l in s["lines"]:
        x = {k: v for k, v in l.items() if k not in ("sig", "ev")}
        if spoken(l) and not SILENT and voice.length(voice.name(l)): x["voice"], x["dur"] = voice.name(l), voice.length(voice.name(l))
        out["lines"].append(x)
    return out


def after(air):
    """The next thing to play. Never waits: if the next part isn't recorded yet, something that is goes out instead."""
    with LOCK:
        if air and (k := next((i for i, q in enumerate(QUEUE) if q["air"] == air), None)) is not None: QUEUE[:k + 1] = [q for q in QUEUE[:k] if q["air"].startswith("cue-")]
        if not air and NOW["air"]:
            if PULSE["at"] and time.time() - PULSE["at"] > 600: QUEUE.clear()                 # back on the air after another show: start fresh, with today's scores
            elif QUEUE and QUEUE[0]["air"] == NOW["air"] and time.time() - NOW["at"] > 20: del QUEUE[0]
        for _ in range(30):
            if len(QUEUE) < 3: deal()
            if not QUEUE: return None
            s = honest(QUEUE[0]["seg"])
            if s is None: mem.say(f"Dropped '{QUEUE[0]['seg']['title']}' because the score changed"); del QUEUE[0]; continue
            QUEUE[0]["seg"] = s
            if ready(s): return QUEUE[0]
            recent = {d["id"] for d in list(DONE)[-12:]} | {q["seg"]["id"] for q in QUEUE[:5]}; spare = [r for r in mem.segments() if r["kind"] in schedule.FEATURES and ready(r["body"]) and r["id"] not in recent]
            j = next((i for i, q in enumerate(QUEUE[:8]) if ready(q["seg"]) and q["seg"]["kind"] not in ("bumper", "final")), None)
            if j: QUEUE.insert(0, QUEUE.pop(j)); continue
            if spare: r = min(spare, key=lambda r: r["last"]); QUEUE.insert(0, {"air": f"sub-{int(time.time() * 10)}", "seg": r["body"]}); return QUEUE[0]
            # Everything recorded has been on lately. Go round again, longest ago first, rather than sit on a title card. A new part goes in as soon as it's recorded
            again = [r for r in mem.segments() if r["kind"] in schedule.FEATURES and ready(r["body"]) and honest(r["body"])]; again = [r for r in again if r["id"] != (NOW["seg"] or {}).get("id")] or again
            if again: r = min(again, key=lambda r: r["last"]); QUEUE.insert(0, {"air": f"again-{int(time.time() * 10)}", "seg": honest(r["body"])}); return QUEUE[0]
            if DONE: return {"air": f"wait-{int(time.time() * 10)}", "seg": schedule.bumper([], random.Random())}      # never an empty studio
            return None


def aired(air):
    with LOCK:
        q = next((q for q in QUEUE if q["air"] == air), None)
        if not q or NOW["air"] == air: return
        s = q["seg"]; NOW.update(air=air, at=time.time(), seg=s); DONE.append({"id": s["id"], "title": s["title"], "kind": s["kind"], "at": time.time()})
        if s["kind"] != "bumper": mem.aired(s)
        f = {x["ev"]: x["sig"] for x in s.get("facts", [])}
        for i in s.get("tells", []): room.told(i, f.get(i[2:], "1"))


def insert(seg, cut=False):
    """Puts a part right after the one that's on. cut: at the end of the line he's on, not the end of the part."""
    with LOCK:
        k = next((i + 1 for i, q in enumerate(QUEUE) if q["air"] == NOW["air"]), 0); QUEUE.insert(k, {"air": f"cue-{int(time.time() * 100)}", "seg": seg})
        if not SILENT: booth.now([l for l in seg["lines"] if spoken(l)])
        command("break" if cut and ready(seg) else "replan")
        if cut and not ready(seg): threading.Thread(target=cut_in, args=(seg,), daemon=True).start()


def cut_in(seg):
    for _ in range(60):
        time.sleep(1)
        if ready(seg): command("replan"); time.sleep(3); command("break"); return


def command(a): DESK["cmd"] += 1; DESK["act"] = a


# ------------------------------------------------------------ the newsroom's engine
def changed(C):
    """Something moved on the board. Decides whether the viewers need to know this minute."""
    for c in C:
        e = board.get(c["event"])
        if not e or not on_air() or S["mode"] == "emergency" or e["dispute"]: continue
        gap = time.time() - ALERT["at"]; big = e["weight"] + (4 if NR.is_final(e) else 0)
        if c["what"] == "final" and time.time() - e["start"] < 8 * 3600 and (big >= 9.5 and gap > 120): ALERT["at"] = time.time(); insert(desk.alert(c), cut=True); mem.say(f"Breaking: {NR.headline(e)}")
        elif c["what"] == "score" and e["sport"] in ("football", "hockey") and big >= 6.5 and gap > 240: ALERT["at"] = time.time(); insert(desk.alert(c)); mem.say(f"Alert: {NR.headline(e)}")
        elif c["what"] == "corrected" and mem.q("SELECT 1 FROM stories WHERE id=? AND told<>''", "r:" + e["id"]): p = next((p for p in room.stories() if p["id"] == "r:" + e["id"]), None); p and insert(desk.correction(p, c["was"])); mem.say(f"Correction: {NR.headline(e)}")


def data_loop():
    """Asks each source only as often as it allows. One slow or broken source never holds up the rest."""
    mk = lambda s: [{"src": s, "name": n, "every": every, "fn": fn, "due": time.time() + i * .02, "busy": False} for i, (n, every, fn) in enumerate(s.jobs())]; J = [j for s in SRC if s.on() for j in mk(s)]; pool = concurrent.futures.ThreadPoolExecutor(6); last = 0; paid = getattr(SRC[0], "paid", None)
    if S["demo"]: room.take_news(SRC[0].news(), []); J.append({"src": SRC[0], "name": "news", "every": 600, "fn": lambda: room.take_news(SRC[0].news(), []) or [], "due": time.time() + 600, "busy": False})
    else:
        def news(): room.take_news(wiki.news()); return []
        def day(): room.day, room.day_at = wiki.this_day(), time.time(); mem.keep("day", room.day); return []
        J += [{"src": wiki, "name": "news", "every": 900, "fn": news, "due": 0, "busy": False}, {"src": wiki, "name": "on this day", "every": 43200, "fn": day, "due": 0, "busy": False}, {"src": feeds, "name": "headlines", "every": 1200, "fn": lambda: room.take_news(room.news, feeds.read()) or [], "due": time.time() + 20, "busy": False}]
    def run(j):
        try:
            got = j["fn"]() or []
            if got: changed(board.take(got, j["src"]))
            j["due"] = time.time() + j["every"]
        except X.Slow: j["due"] = time.time() + random.uniform(4, 20)
        except Exception as e:
            j["due"] = time.time() + max(60, j["every"] / 3); oops(f"{j['src'].name}, {j['name']}: {j['src'].health['error'] or e}")
            if not isinstance(e, (OSError, ValueError)): traceback.print_exc()
        finally: j["busy"] = False
    while True:
        try:
            now = time.time(); running = collections.Counter(j["src"].name for j in J if j["busy"])
            for j in sorted(J, key=lambda j: j["due"]):
                if j["due"] <= now and not j["busy"] and running[j["src"].name] < 2: j["busy"] = True; running[j["src"].name] += 1; pool.submit(run, j)
            if now - last > 8:
                last = now; board.tidy(now); tables()
                if getattr(SRC[0], "paid", None) != paid: paid = SRC[0].paid; SRC[0].health.update(until=0, fails=0); J = [j for j in J if j["src"] is not SRC[0]] + mk(SRC[0]); mem.say("Found the sports scores key. Live scores are on." if paid else "The sports scores key is gone, so it's back to the free one.")
        except Exception as e: oops(e); traceback.print_exc()
        time.sleep(1)


def tables():
    for e in sorted(board.results(60), key=lambda e: -e["weight"]):
        if not room.want_table(e): continue
        src = next((s for s in SRC if s.on() and hasattr(s, "table") and (e["ref"].startswith({"TheSportsDB": "sportsdb:", "football-data.org": "fd:", "Sample data": "sample:"}.get(s.name, "-")))), None)
        if not src: continue
        try: room.take_table(e, src.table(e), src)
        except X.Slow: return
        except Exception as x: oops(f"{src.name}, table: {src.health['error'] or x}")
        if e["comp"] not in room.tables: room.tables[e["comp"]] = {"name": e["comp_name"], "rows": [], "at": time.time() - 2 * 3600, "by": ""}      # nothing there: don't keep asking
        return


def unseen(): return sum(schedule.length(r["body"], dur) for r in mem.segments() if not r["aired"] and r["kind"] in schedule.FEATURES and ready(r["body"])) / 60
def write_one(kind, topic="", p=None):
    writer.STATE["doing"] = f"Writing {script.KINDS[kind]}"
    for n in range(2):
        try: seg = writer.write(S, mem, kind, desk, p, topic); mem.spent(0, 1); mem.say(f"New script: {script.KINDS[kind]}, {seg['title']}"); return seg
        except (script.Bad, ValueError, KeyError, StopIteration) as e: mem.say(f"Threw out a script for {script.KINDS[kind]}. {e}")


def writing_loop():
    """Claude's hours. First anything you asked for, then real commentary on the next big story, then new features for the shelf."""
    wait, done = 5, set()
    while True:
        time.sleep(wait); wait = 15
        try:
            on = S["writer"] != "off" and writer.have_key() and DESK["writing"]; writer.STATE.update(on=on, doing="")
            if not on: continue
            req = mem.q("SELECT * FROM requests WHERE status='waiting' ORDER BY at LIMIT 1")
            if req: r = dict(req[0]); seg = write_one(r["kind"], r["topic"]); mem.do("UPDATE requests SET status=? WHERE n=?", "made" if seg else "failed", r["n"]); seg and (mem.add(seg, "claude"), insert(seg))
            elif mem.spent()[1] < S["new_segments_per_day"]:
                i = next((i for i, q in enumerate(QUEUE) if i > 1 and q["seg"]["kind"] == "news" and len(q["seg"].get("tells", [])) == 1 and q["seg"]["id"] not in done and not q["seg"].get("mine")), None)
                if i is not None:                                                           # the plain version is already in the running order, so there's nothing to wait for
                    old = QUEUE[i]["seg"]; done.add(old["id"]); p = next((p for p in room.stories() if p["id"] == old["tells"][0]), None); seg = p and write_one("news", "", p)
                    if seg:
                        with LOCK: q = next((q for q in QUEUE if q["seg"]["id"] == old["id"] and q["air"] != NOW["air"]), None); q and q.update(seg=seg)
                        want()
                elif (SILENT or len(booth.q) < 60) and unseen() + (0 if SILENT or not booth.q else 8) < S["buffer_minutes"] and S["comedy"]: seg = write_one(writer.choose(mem, random.Random())); seg and (mem.add(seg, "claude"), want())
            writer.STATE["note"] = ""
        except writer.Broke as e: writer.STATE["note"] = str(e); wait = 600
        except Exception as e: writer.STATE["note"] = str(e)[:200]; oops(e); mem.say(f"The writers' room stopped for a minute. {str(e)[:160]}"); wait = 120
        finally: writer.STATE["doing"] = ""


# ------------------------------------------------------------ the ticker
def ticker(now=None):
    """Runs on its own, straight from the board, whatever Mick is saying. Every live score carries the time it goes stale, and the page takes it down by itself."""
    now = now or time.time(); g = collections.OrderedDict(); L = sorted(board.live(), key=lambda e: -e["weight"]); F = sorted(board.results(20, now), key=lambda e: (-e["weight"], -e["start"])); C = sorted(board.coming(20, now), key=lambda e: (-e["weight"], e["start"]))
    def one(e, k): return {"k": k, "a": R.abbr(e["home"]) if R.abbr(e["home"]) and R.abbr(e["away"]) else R.short(e["home"]) or e["name"], "b": R.abbr(e["away"]) if R.abbr(e["home"]) and R.abbr(e["away"]) else R.short(e["away"]), "x": e["hs"], "y": e["as_"], "p": (e["clock"] or e["period"] or "LIVE") if k == "live" else compose.rowof(e)["st"], "at": e["start"], **({"w": f"1. {e['rows'][0]['name']} {e['rows'][0]['value']}"} if e["rows"] and not e["home"] else {}), **({"until": e["checked"] + S["live_stale_seconds"]} if k == "live" else {})}
    for e, k in [(e, "live") for e in L[:24]] + [(e, "final") for e in F[:44]] + [(e, "next") for e in C[:20]]:
        c = g.setdefault((e["short"], e["sport"]), []); len(c) < 8 and c.append(one(e, k))
    out = [{"cat": k[0], "sport": k[1], "items": v} for k, v in g.items()]; N = [p for p in room.stories(now) if p["kind"] == "news" and not p.get("grave")][:5]
    if CUSTOM: out.insert(0, {"cat": "TPN Sports", "sport": "", "items": [{"k": "text", "t": t} for t in CUSTOM]})
    if N: out.insert(min(2, len(out)), {"cat": "Headlines", "sport": "", "items": [{"k": "text", "t": NR.sources_line(p, room)} for p in N]})
    T = [(t["name"], t["rows"][:3]) for t in room.tables.values() if t["rows"] and now - t["at"] < 12 * 3600][:4]; out += [{"cat": n + " table", "sport": "football", "items": [{"k": "text", "t": f"{r['pos']}. {R.short(r['team'])} {r['pts']}"} for r in rs]} for n, rs in T]
    return {"at": now, "groups": out, "sample": bool(S["demo"]), "credit": " · ".join(s.credit for s in SRC if s.on() and s.health["ok"] and s.credit), "flash": FLASH["text"] if FLASH["until"] > now else "", "counts": {"live": len(L), "final": len(F), "next": len(C)}}


# ------------------------------------------------------------ the control room
def memory_use():
    try:
        if os.name == "nt":
            import ctypes, ctypes.wintypes as w
            class P(ctypes.Structure): _fields_ = [("cb", w.DWORD), ("f", w.DWORD)] + [(x, ctypes.c_size_t) for x in "abcdefgh"]
            p = P(); p.cb = ctypes.sizeof(p); ctypes.windll.kernel32.GetCurrentProcess.restype = w.HANDLE; ctypes.windll.psapi.GetProcessMemoryInfo(w.HANDLE(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(p), p.cb); return round(p.b / 1e6)
        with open("/proc/self/statm") as f: return round(int(f.read().split()[1]) * 4096 / 1e6)
    except Exception: return None


def health():
    age = time.time() - PULSE["at"]; on = age < 8; p = PULSE if on else {}; warn = []
    if S["demo"]: warn.append("Demo mode: every team and score is made up, and the screen says so. Turn off demo in settings.json for the real thing.")
    if not on: warn.append("The studio page isn't open. Open it in OBS or a browser.")
    else:
        if p.get("fps", 30) < 20: warn.append(f"The picture is running at {p['fps']:.0f} frames a second. It should be near 30.")
        if p.get("audio") != "running": warn.append("The page has no sound yet. In OBS, turn on Control audio via OBS. In a browser, press Turn sound on.")
        elif time.time() - PULSE.get("heard", time.time()) > 25: warn.append("No sound for 25 seconds.")
        if p.get("err"): warn.append("The studio page reported a problem: " + p["err"][:160])
    if booth and "stopped" in booth.state: warn.append(booth.state)
    ok = [s for s in SRC if s.on() and time.time() - s.health["ok"] < 5400]
    if not S["demo"] and time.time() - BORN > 120 and not ok: warn.append("No score source has answered in the last hour and a half. The channel is on evergreen programs, and no scores are shown as live.")
    if not S["demo"] and not SRC[0].paid: warn.append("Running on TheSportsDB's free key: a few games from each league and no live scores. Paste your own key in the TPN Control Center, or below, and it picks it up by itself.")
    if writer.STATE["note"]: warn.append(writer.STATE["note"])
    return on, warn


def state():
    on, warn = health(); now = time.time(); P = room.stories(now); usd, made = mem.spent(); E = board.all(); nw = NOW["seg"]
    return {"live": on, "warn": warn, "pulse": PULSE if on else None, "uptime": now - BORN, "memory": memory_use(), "silent": SILENT, "demo": S["demo"], "mode": S["mode"], "desk": DESK, "comedy": S["comedy"], "speed": S["speed"], "approve": S["approve_stories"],
            "now": {"title": nw["title"], "kind": script.KINDS[nw["kind"]], "at": NOW["at"], "script": [{"who": l["who"], "text": l.get("text") or f"{l['do']} {l.get('arg', '')}"} for l in nw["lines"]]} if nw else None,
            "queue": [{"air": q["air"], "kind": script.KINDS[q["seg"]["kind"]], "title": q["seg"]["title"], "len": round(schedule.length(q["seg"], dur)), "ready": ready(q["seg"])} for q in QUEUE if q["air"] != NOW["air"]][:24],
            "stories": [{k: p[k] for k in ("id", "kind", "state", "sport", "region", "score", "what", "why", "told", "times", "verdict")} | {"sport": R.SPORTS[p["sport"]]["name"], "region": R.REGIONS.get(p["region"], {"name": "World"})["name"]} for p in P[:40]],
            "sources": [{"name": s.name, "on": s.on(), "live": bool(s.live), "ok": s.health["ok"], "error": s.health["error"], "resting": max(0, round(s.health["until"] - now)), "today": s.day[1], "needs": s.key_name if not s.on() else "", "url": s.url} for s in [*SRC, *([wiki, feeds] if wiki else [])]],
            "board": {"events": len(E), "live": len(board.live()), "results": len(board.results(30)), "coming": len(board.coming(36)), "sports": len({e["sport"] for e in E}), "disputed": sum(1 for e in board.E.values() if e.get("dispute")), "rows": [compose.rowof(e) | {"checked": e["checked"], "by": ", ".join(e.get("by", []))} for e in sorted(board.live(), key=lambda e: -e["weight"])[:20] + sorted(board.results(24), key=lambda e: (-e["weight"], -e["start"]))[:25]]},
            "shelf": sorted(({"id": r["id"], "kind": script.KINDS[r["kind"]], "title": r["title"], "origin": r["origin"], "aired": r["aired"], "ready": ready(r["body"])} for r in mem.segments()), key=lambda r: (r["kind"], r["title"])),
            "voice": "no voices in this mode" if SILENT else booth.state, "waiting": len(booth.q) if booth else 0, "unseen": round(unseen(), 1), "writer": {**writer.STATE, "key": writer.have_key(), "spent": round(usd, 3), "made": made, "daily_usd": S["daily_usd"], "max": S["new_segments_per_day"]}, "kinds": {k: script.KINDS[k] for k in writer.FREE},
            "sports": {k: v["name"] for k, v in R.SPORTS.items()}, "regions": {k: v["name"] for k, v in R.REGIONS.items()}, "sport_priority": S["sport_priority"], "region_priority": S["region_priority"], "custom": CUSTOM, "paid": bool(getattr(SRC[0], "paid", False)), "memory_notes": [{"n": r["n"], "text": r["text"]} for r in mem.q("SELECT n, text FROM facts ORDER BY at DESC LIMIT 30")], "errors": list(ERRORS)[:12], "log": [dict(r) for r in mem.q("SELECT at, text FROM log ORDER BY n DESC LIMIT 25")]}


def save_setting(k, v):
    """Remembered through a restart."""
    S[k] = v; p = os.path.join(ROOT, "settings.json")
    try:
        with open(p, encoding="utf-8") as f: d = json.load(f)
    except (OSError, ValueError): d = {}
    d[k] = v
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, indent=2)
    os.replace(p + ".tmp", p)


def rebuild():
    with LOCK: QUEUE[:] = [q for q in QUEUE if q["air"] == NOW["air"]]
    command("replan")


def do(d):
    """The control room's buttons. Returns a message when something can't be done."""
    w = d.get("what")
    if w == "cam": DESK["cam"] = d.get("cam") if d.get("cam") in range(1, 11) else None
    elif w == "captions": DESK["captions"] = bool(d.get("on"))
    elif w == "graphics": DESK["graphics"] = bool(d.get("on"))
    elif w == "volume": DESK["volume"] = min(1.5, max(0., float(d.get("to", 1))))
    elif w in ("skip", "reload"): command(w)
    elif w == "pause": DESK["paused"] = bool(d.get("on"))
    elif w == "writing": DESK["writing"] = bool(d.get("on"))
    elif w == "comedy": save_setting("comedy", bool(d.get("on"))); rebuild()
    elif w == "approve": save_setting("approve_stories", bool(d.get("on")))
    elif w == "speed": save_setting("speed", round(min(1.15, max(.85, float(d.get("to", 1)))), 2)); voice.SPEED[0] = S["speed"]; want()
    elif w == "mode": save_setting("mode", "emergency" if d.get("to") == "emergency" else "auto"); rebuild(); command("break")
    elif w == "bumper": insert(schedule.bumper([], random.Random()), cut=True)
    elif w == "play":
        r = next((r for r in mem.segments() if r["id"] == d.get("id")), None)
        if not r: return "That segment isn't there any more."
        insert(r["body"])
    elif w == "drop":
        with LOCK: QUEUE[:] = [q for q in QUEUE if q["air"] != d.get("air") or q["air"] == NOW["air"]]
        command("replan")
    elif w == "retire": mem.do("UPDATE segments SET off=1 WHERE id=?", d.get("id")); QUEUE[:] = [q for q in QUEUE if q["seg"]["id"] != d.get("id") or q["air"] == NOW["air"]]
    elif w == "story":
        p = next((p for p in room.stories() if p["id"] == d.get("id")), None)
        if d.get("to") in ("yes", "no"): room.judge(d.get("id"), d["to"]); QUEUE[:] = [q for q in QUEUE if d["to"] == "yes" or d.get("id") not in q["seg"].get("tells", []) or q["air"] == NOW["air"]]; return ""
        if not p: return "That story isn't on the desk any more."
        if p["kind"] == "live": seg = desk.live([board.get(p["event"])])
        elif p["kind"] == "result": seg = desk.big(p)
        elif p["kind"] == "news": seg = desk.news(p)
        else: return "That one doesn't make a segment."
        if not seg: return "That one isn't live any more."
        insert(seg, cut=d.get("to") == "break")
    elif w == "headline":                                                                   # the producer's own words, so the producer stands behind them
        t = re.sub(r"\s+", " ", str(d.get("text", ""))).strip()[:220]; src = re.sub(r"\s+", " ", str(d.get("source", ""))).strip()[:60]
        if len(t) < 12: return "Write the headline as a full sentence."
        if not src: return "Say where the news comes from. Nothing airs without a source."
        t = t if t[-1] in ".?!" else t + "."; FLASH.update(text=t, until=time.time() + 600); insert(script.finish({"kind": "breaking", "title": t[:60], "panels": {"h": {"type": "headline", "kicker": "Breaking", "text": t.rstrip("."), "source": src}}, "lines": [script.cue("sfx", "alert"), script.mick(desk.say("breakin", compose.B.BREAK_IN), "stern", "cam", "lean"), script.cue("show", "h full"), script.mick(t, "plain"), script.mick(f"That's from {src}.", "plain"), script.cue("hide"), script.mick(desk.say("breakout", compose.B.BREAK_OUT), "plain")]}), cut=True)
    elif w == "ticker": CUSTOM[:] = [re.sub(r"\s+", " ", x).strip()[:140] for x in str(d.get("text", "")).split("\n") if x.strip()][:6]; mem.keep("custom", CUSTOM)
    elif w == "priority":
        k = "region_priority" if d.get("region") else "sport_priority"; n = d.get("region") or d.get("sport"); v = round(min(3., max(0., float(d.get("to", 1)))), 1)
        if n not in (R.REGIONS if d.get("region") else R.SPORTS): return "Pick one from the list."
        save_setting(k, {a: b for a, b in {**S[k], n: v}.items() if b != 1})
    elif w == "topic":
        t = re.sub(r"\s+", " ", str(d.get("topic", ""))).strip()[:120]
        if d.get("kind") not in writer.SIZE: return "Pick a segment."
        if not writer.have_key(): return "Writing a new one needs a Claude key in the .env file."
        mem.do("INSERT INTO requests(kind, topic, status, at) VALUES(?,?,'waiting',?)", d["kind"], t, time.time())
    elif w == "key":
        k, v = d.get("name"), str(d.get("key", "")).strip()
        if k not in ("SPORTSDB_KEY", "FOOTBALL_DATA_KEY", "API_SPORTS_KEY") or not re.fullmatch(r"[\w-]{3,80}", v): return "That doesn't look like a key."
        settings.keep(k, v); return "Saved on this PC." if k == "SPORTSDB_KEY" else "Saved on this PC. Restart TPN Sports to use it."
    elif w == "forget": mem.do("DELETE FROM facts WHERE n=?", int(d.get("n", 0)))
    else: return "Unknown button."
    return ""


def pulse(d):
    keep = {k: d.get(k) for k in ("air", "id", "t", "dur", "fps", "level", "audio", "cam", "ready", "obs", "err", "heap")}; now = time.time()
    if (keep["level"] or 0) > .004 or "heard" not in PULSE: PULSE["heard"] = now
    if keep["err"] and keep["err"] != PULSE.get("err"): oops("Studio page: " + keep["err"])
    PULSE.update(keep, at=now); return {"cam": DESK["cam"], "captions": DESK["captions"] or SILENT, "volume": DESK["volume"], "cmd": DESK["cmd"], "act": DESK["act"], "graphics": DESK["graphics"], "paused": bool(DESK.get("paused")), "sample": S["demo"]}


TYPES = {".js": "text/javascript", ".glb": "model/gltf-binary", ".woff2": "font/woff2", ".webp": "image/webp", ".hdr": "application/octet-stream", ".mp3": "audio/mpeg", ".css": "text/css"}
class Page(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass

    def send(s, code, body, kind="application/json; charset=utf-8", keep=False, extra=()):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode()
        s.send_response(code); s.send_header("Content-Type", kind); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", "max-age=86400" if keep else "no-cache"); [s.send_header(*x) for x in extra]; s.end_headers()
        try: s.wfile.write(body)
        except OSError: s.close_connection = True

    def ours(s): return (s.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")
    def boss(s):
        """The control room wants the password, when there is one. The studio page never needs it."""
        pw = os.environ.get("PRODUCER_PASSWORD", "")
        if not pw: return True
        try: got = base64.b64decode((s.headers.get("Authorization") or "")[6:]).decode().partition(":")[2]
        except ValueError: got = ""
        if hmac.compare_digest(got.encode(), pw.encode()): return True
        s.send(401, {"error": "password"}, extra=[("WWW-Authenticate", 'Basic realm="TPN Sports control room"')]); return False

    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); p = urllib.parse.unquote(u.path)
        if not s.ours(): return s.send(403, {"error": "this page only answers on this computer"})
        try:
            if p == "/health": return s.send(200, {"ok": True, "show": "sports", "ready": sum(ready(r["body"]) for r in mem.segments()), "now": NOW["seg"]["title"] if NOW["seg"] else "", "voice": booth.state if booth else "", "waiting": len(booth.q) if booth else 0, "writer": writer.STATE["on"], "live": len(board.live())})
            if p == "/api/ticker": return s.send(200, ticker())
            if p == "/api/state": return s.send(200, state()) if s.boss() else None
            if p == "/api/next":
                if DESK.get("paused"): return s.send(200, {"segment": give({"air": f"wait-{int(time.time() * 10)}", "seg": schedule.bumper([], random.Random())})})
                q = after(urllib.parse.parse_qs(u.query).get("after", [""])[0]); left = len(booth.q) if booth else 0; return s.send(200, {"segment": give(q)} if q else {"segment": None, "why": f"Recording the first lines ({left} to go)" if left else "Getting the desk ready"})
        except Exception as e: oops(e); traceback.print_exc(); return s.send(500, {"error": str(e)[:200]})
        if m := re.fullmatch(r"/voice/([0-9a-f]{20})\.wav", p):
            try:
                with open(voice.path(m[1]), "rb") as f: return s.send(200, f.read(), "audio/wav", True)
            except OSError: return s.send(404, {"error": "not recorded"})
        if p == "/":
            if not s.boss(): return
            f = os.path.join(ROOT, "gantry", "dashboard.html")
        else:
            f = os.path.realpath(os.path.join(ROOT, p.lstrip("/") + ("index.html" if p.endswith("/") else "")))
            if not f.startswith(os.path.realpath(os.path.join(ROOT, "studio")) + os.sep) or not os.path.isfile(f): return s.send(404, {"error": "not found"})
        with open(f, "rb") as h: s.send(200, h.read(), TYPES.get(os.path.splitext(f)[1]) or mimetypes.guess_type(f)[0] or "application/octet-stream")

    def do_POST(s):
        o = s.headers.get("Origin"); n = int(s.headers.get("Content-Length") or 0)
        if not s.ours() or (o and urllib.parse.urlsplit(o).hostname not in ("127.0.0.1", "localhost")) or "json" not in (s.headers.get("Content-Type") or "") or n > 20000: s.close_connection = True; return s.send(403, {"error": "no"})
        try:
            d = json.loads(s.rfile.read(n) or b"{}")
            if s.path == "/api/pulse": return s.send(200, pulse(d))
            if s.path == "/api/aired": aired(str(d.get("air", ""))); return s.send(200, {"ok": True})
            if s.path == "/api/do":
                if s.boss(): m = do(d); s.send(200, {"ok": not m, "message": m})
                return
            s.send(404, {"error": "not found"})
        except Exception as e: oops(e); traceback.print_exc(); s.send(500, {"error": str(e)[:200]})


class Server(http.server.ThreadingHTTPServer): daemon_threads = True; allow_reuse_address = os.name != "nt"


def setup():
    """Everything but the web server and the loops. The tests use it too."""
    global mem, booth, board, room, desk, wiki, feeds
    mem = M.Memory() if not S["demo"] else M.Memory(os.path.join(settings.HOME, "demo.db")); board = BD.Board(mem, S); room = NR.Newsroom(mem, board, S); desk = compose.Desk(mem, board, room, S); voice.SPEED[0] = S["speed"]; CUSTOM[:] = mem.kept("custom")[0] or []
    if S["demo"]: SRC[:] = [demo.Sample(S)]; wiki = feeds = None
    else: SRC[:] = X.scores(S); wiki, feeds = X.Wikipedia(S), X.Feeds(S)
    booth = None if SILENT else voice.Booth(); n = show_files(); want(); return n


def main():
    try: srv = Server(("127.0.0.1", PORT), Page)
    except OSError: print(f"TPN Sports is already running at http://127.0.0.1:{PORT}/"); return
    n = setup(); mem.say(f"TPN Sports is open with {n} scripts and {len(R.COMPS)} competitions on the list." + (" Demo mode: made-up scores, labelled on screen." if S["demo"] else "") + (" Silent: captions, no voices." if SILENT else ""))
    for f in (data_loop, writing_loop): threading.Thread(target=f, daemon=True).start()
    def sweep():
        while True:
            time.sleep(6 * 3600); now = time.time(); mem.do("DELETE FROM events WHERE start<?", now - 6 * 86400); mem.do("DELETE FROM changes WHERE at<?", now - 6 * 86400); mem.do("DELETE FROM stories WHERE first<?", now - 8 * 86400); mem.do("DELETE FROM airings WHERE at<?", now - 30 * 86400); voice.tidy({voice.name(l) for r in mem.segments() for l in r["body"]["lines"] if spoken(l)}, 2)
    threading.Thread(target=sweep, daemon=True).start()
    print(f"Control room: http://127.0.0.1:{PORT}/\nFor OBS, a Browser source, 1920 x 1080: http://127.0.0.1:{PORT}/studio/?obs", flush=True); srv.serve_forever()


if __name__ == "__main__": main()
