"""Makes segments out of the board with no AI at all: results, live scores, fixtures, tables, numbers, the news read straight. Every figure is copied from the board by code, and each line carries the match it came from, so it can be dropped if the score moves before it airs."""
import datetime, random, time
from . import lines as B, newsroom as N, registry as R, script
from .board import sig
mick, cue = script.mick, script.cue; UTC = datetime.timezone.utc
def fill(t, /, **k):
    for a, b in k.items(): t = t.replace("{" + a + "}", str(b))
    return t
def clock(at): return datetime.datetime.fromtimestamp(at, UTC).strftime("%H:%M")
def day(at, now=None):
    d, n = datetime.datetime.fromtimestamp(at, UTC).date(), datetime.datetime.fromtimestamp(now or time.time(), UTC).date(); k = (d - n).days; return "today" if k == 0 else "tomorrow" if k == 1 else "yesterday" if k == -1 else d.strftime("%A")
def spoken(at): d = datetime.datetime.fromtimestamp(at, UTC); h = d.hour % 12 or 12; return f"{h}{'' if not d.minute else ' ' + (f'{d.minute:02d}' if d.minute > 9 else 'oh ' + str(d.minute))} {'in the morning' if d.hour < 12 else 'in the afternoon' if d.hour < 18 else 'in the evening'}"
def when(e, now=None): return f"{day(e['start'], now)}, {clock(e['start'])}"
def rowof(e): return {"id": e["id"], "h": R.short(e["home"]) or e["name"], "a": R.short(e["away"]), "hs": e["hs"], "as_": e["as_"], "st": {"live": "LIVE", "final": "FT" if e["sport"] in ("football", "rugby", "handball") else "Final", "scheduled": clock(e["start"]), "underway": "In play", "waiting": "Awaiting result"}.get(e["status"], e["status"].title()), "clock": e["clock"] or e["period"] if e["status"] == "live" else "", "comp": e["short"], "sport": e["sport"], "field": f"{e['rows'][0]['name']}" if e["rows"] and not e["home"] else ""}
def result_panel(e): return {"type": "result", "comp": e["comp_name"], "sport": e["sport"], "round": e["round"], "venue": ", ".join(x for x in (e["venue"], e["city"]) if x) or e["country"], "by": ", ".join(e.get("by", [])[:2]), **rowof(e), "goals": [{"min": g["min"], "name": g["name"], "side": "h" if i == 0 and g["hs"] or i and g["hs"] > e["goals"][i - 1]["hs"] else "a", "pen": g["pen"], "og": g["og"]} for i, g in enumerate(e["goals"])]} if e["home"] else {"type": "leaders", "title": e["name"], "sub": e["comp_name"], "rows": e["rows"][:10], "id": e["id"]}
def pin(e): p = N.PLACES.get(e.get("country") or ""); r = R.REGIONS.get(e.get("region") or ""); return {"lat": p[0], "lon": p[1], "label": e["country"], "hot": True} if p else {"lat": r["lat"], "lon": r["lon"], "label": r["name"], "hot": True} if r else None


class Desk:
    def __init__(s, mem, board, room, S, rng=None): s.mem, s.board, s.room, s.S, s.rng = mem, board, room, S, rng or random.Random()
    def say(s, bank, items, /, **k): return fill(s.mem.pick(bank, items, s.rng), **k)
    def seg(s, kind, lines, panels=None, **k): return script.finish({"kind": kind, "lines": [l for l in lines if l], "panels": panels or {}, **k}, kind)
    def joke(s, sport, always=False):
        if not s.S["comedy"] or not always and s.rng.random() > .5: return None
        b = sport if sport in B.ASIDE and s.rng.random() < .7 else ""; return mick(s.say("aside" + b, B.ASIDE[b]), "dry", "cam", s.rng.choice(("shrug", "glance", "shake", "")))

    # ---- one result, said out loud
    def result(s, e, short=False, look="screen"):
        f = {"ev": e["id"], "sig": sig(e)}; c = e["comp_name"]
        if not e["home"]:
            if not e["rows"]: return []
            w = e["rows"]; t = f"In the {c}, {e['name']}: {w[0]['name']} came out on top" + (f", from {w[1]['name']} and {w[2]['name']}." if len(w) > 2 else "."); return [mick(t, "plain", look, **f)]
        h, a, x, y = R.short(e["home"]), R.short(e["away"]), e["hs"], e["as_"]; k = dict(h=h, a=a, c=c); sp = e["sport"]; m = abs(x - y)
        if x == y: t = s.say("blank", B.BLANK, **k) if x == 0 and sp in ("football", "hockey") else s.say("draw", B.DRAW, **k, x=x, y=y)
        else:
            w, l = (h, a) if x > y else (a, h); k.update(w=w, l=l, x=max(x, y), y=min(x, y)); bank = ("big", B.BIGWIN) if m >= N.BIG.get(sp, 1e9) else ("one", B.ONE) if m == 1 and sp in ("football", "hockey") else ("close", B.CLOSE) if m <= N.TIGHT.get(sp, 0) and sp not in ("football", "hockey") else ("away", B.AWAYWIN) if x < y and not N.is_final(e) and s.rng.random() < .6 else ("win", B.WIN); t = s.say(*bank, **k)
        if sp == "cricket" or (sp == "tennis" and max(x, y) > 7): t = f"{h} against {a}: that one's finished, and the scores are on your screen."
        z = t if sp in ("football", "hockey", "field_hockey", "handball") else t.replace("–", " to "); z = z if sp in ("football", "hockey", "field_hockey") else z.replace(" 0.", " nothing.").replace(" 0,", " nothing,")
        L = [mick(t, "excited" if m >= N.BIG.get(sp, 1e9) or N.is_final(e) else "plain", look, s.rng.choice(("", "", "gesture", "nod", "chop")), say=z, **f)]
        if short: return L
        if e["goals"] and sp == "football":
            side = [g for g in e["goals"] if g["name"] and not g["og"]]; nm = [f"{g['name']} on {g['min']}" for g in side if g["min"]][:4]
            if nm: L.append(mick(("The goals: " if len(nm) > 1 else "The goal: ") + ", ".join(nm[:-1]) + (" and " if len(nm) > 1 else "") + nm[-1] + (" minutes." if len(nm) == 1 else "."), "plain", "screen", **f))
        if N.is_final(e): L.append(mick(s.say("final", B.FINAL), "grand", "cam", "nod"))
        elif R.derby(e["home"], e["away"]): L.append(mick(s.say("derby", B.DERBY), "dry", "cam"))
        return L

    def lead(s, e, first=True): return f"{'In' if first else s.rng.choice(('In', 'Now,', 'Over in'))} the {e['comp_name']}." if not e["comp_name"].startswith(("The ", "Test", "One-day", "Twenty20", "College", "International", "World Cup q", "Boxing", "Esports")) else f"{e['comp_name']}."

    def facts(s, E): return [{"ev": e["id"], "sig": sig(e)} for e in E]
    def events(s, P): return [e for e in (s.board.get(p["event"]) for p in P if p.get("event")) if e]

    # ---- the segments
    def welcome(s, now=None):
        now = now or time.time(); h = time.localtime(now).tm_hour; part = "morning" if 5 <= h < 12 else "afternoon" if h < 18 and h >= 12 else "evening" if h >= 18 and h < 23 else "night"; L = [mick(s.say("hello" + part, HELLO := B.HELLO[part]), "warm", "cam", "nod")]; a = s.room.awake(now)
        if len(a) > 1: L.append(mick(s.say("awake", B.AWAKE, a=place(a[0]), b=place(a[1])), "plain", "screen", "gesture"))
        res = s.board.results(24, now); n, sp = len(res), len({e["sport"] for e in res}); pins = list({p["label"]: p for p in (pin(e) for e in sorted(s.board.results(48, now) + s.board.live(), key=lambda e: -e["weight"])) if p}.values())[:14]; top = [p for p in s.room.stories(now) if p["kind"] in ("result", "news") and p["score"] > 2 and not p.get("grave")][:2]
        for p in top[:1]:
            if p.get("event"): e = s.board.get(p["event"]); L.append(mick(f"Coming up: {R.short(e['home'])} and {R.short(e['away'])} in the {e['comp_name']}." if e["home"] else f"Coming up: {e['name']}.", "plain", "cam", "lean"))
        L.append(mick(s.say("count", B.COUNT, n=n, s=sp) if n > 5 and sp > 2 else s.say("quiet", B.QUIET), "warm", "cam", "papers")); P = {"map": {"type": "map", "title": "Around the world right now", "pins": pins}}; return s.seg("welcome", [L[0], cue("show", "map"), *L[1:-1], cue("hide"), L[-1]], P)

    def scoreboard(s, pick, kind="scoreboard", title="", intro=None, per=5, talk=5):
        """A run of results: the board on screen, and the pick of them read out."""
        E = s.events(pick)
        if not E: return None
        groups = {}; [groups.setdefault(e["sport"], []).append(e) for e in E]; P, L, n = {}, [mick(intro or s.say("boardin", B.BOARD_IN), "warm", "cam", "papers")], 0
        for i, (sp, G) in enumerate(groups.items()):
            if n >= talk + 3: break
            G = sorted(G, key=lambda e: (-e["weight"], e["comp"])); P[f"b{i}"] = {"type": "board", "title": R.SPORTS[sp]["name"], "sport": sp, "rows": [rowof(e) for e in G[:per]]} if len(G) > 1 else result_panel(G[0]); L.append(cue("show", f"b{i}")); was = ""
            for e in G[:per]:
                if n >= talk + 3: break
                if e["comp"] != was: L.append(mick(s.lead(e, not n), "plain", "cam" if n % 3 == 0 else "screen")); was = e["comp"]
                L += s.result(e, short=len(E) > 4); n += 1
            L.append(s.joke(sp, i == 0))
        L.append(cue("hide")); return s.seg(kind, L, P, title=title or script.KINDS[kind], sport=E[0]["sport"], facts=s.facts(E), tells=[p["id"] for p in pick if p.get("event")])

    def region(s, now=None):
        """What's on in one part of the world, wherever it's awake."""
        A = s.room.awake(now); C = s.board.coming(30, now); R_ = [k for k in R.REGIONS if sum(e["region"] == k for e in C) >= 3]
        if not R_: return None
        k = s.mem.pick("region", sorted(R_, key=lambda k: A.index(k) if k in A else 9)[:5], s.rng); E = sorted(sorted((e for e in C if e["region"] == k), key=lambda e: -e["weight"])[:5], key=lambda e: e["start"]); x = s.fixtures(E, "fixtures", "Next in " + place(k), now)
        if x: r = R.REGIONS[k]; x["panels"]["m"] = {"type": "map", "title": r["name"], "pins": [{"lat": r["lat"], "lon": r["lon"], "label": r["name"], "hot": True}]}; x["lines"][0] = script.mick(f"What's coming up in {place(k)}.", "warm", "cam", "papers"); x["lines"][1:1] = [cue("show", "m"), cue("beat", .8)]; x["id"] = ""; x = script.finish({k_: v for k_, v in x.items() if k_ != "id"}, "region")
        return x

    def big(s, p, kind="news"):
        """One result given the full treatment."""
        e = s.board.get(p["event"]); P = {"r": result_panel(e)}; L = [cue("sfx", "sting"), mick(s.lead(e), "grand", "cam", "lean"), cue("show", "r full"), *s.result(e, look="cam"), cue("hide")]; up = s.room.upset(e); t = s.room.tables.get(e["comp"])
        if up: L += [mick(f"And here's the thing. {up['winner']} were {ordinal(up['w'])} in the table. {up['loser']} were {ordinal(up['l'])}.", "excited", "cam", "lean"), mick(s.say("upout", B.UP_OUT), "tender")]
        elif t and e["home"]:
            a, b = s.room.rank(e["comp"], e["home"]), s.room.rank(e["comp"], e["away"])
            if a and b: P["t"] = table_panel(t, (e["home"], e["away"])); L += [cue("show", "t"), mick(f"In the table, {R.short(e['home'])} are {ordinal(a[0])} and {R.short(e['away'])} are {ordinal(b[0])}.", "plain", "screen"), cue("hide")]
        L.append(s.joke(e["sport"], True)); return s.seg(kind, L, P, title=p["what"][:60], sport=e["sport"], facts=s.facts([e]), tells=[p["id"]])

    def news(s, p, kind=""):
        """A report, read as it was written, with its source named. The plain way, and always available."""
        n = next(n for n in s.room.news if n["id"] == p["news"]); g = n["grave"]; kind = kind or (n["beat"] if n["beat"] in script.KINDS else "news"); src = [x["name"] for x in n["sources"]][:2]; nm = " and ".join(src); T = sentences(tidy(n["text"])); P = {"h": {"type": "headline", "kicker": R.SPORTS[n["sport"]]["name"] if n.get("known_sport") else "Sports news", "text": (T[0] if len(T[0]) < 120 else (n["topics"] or [T[0][:100].rsplit(" ", 1)[0]])[-1]).rstrip("."), "source": nm}}; w = N.PLACES.get(n["country"])
        if w: P["m"] = {"type": "map", "title": n["country"], "pins": [{"lat": w[0], "lon": w[1], "label": n["country"], "hot": True}]}
        L = [mick(s.say("newsin", B.NEWS_IN) if not g else "Some serious news now.", "grave" if g else "warm", "cam", "" if g else "papers"), cue("show", "h")] + [mick(t, "grave" if g else "plain", "cam" if i % 2 == 0 else "screen", "" if g else ("gesture" if i == 1 else "")) for i, t in enumerate(T[:4])] + ([cue("show", "m")] if w and not g else []) + [mick(s.say("credit", B.CREDIT, n=nm, N=nm[0].upper() + nm[1:]), "grave" if g else "plain"), cue("hide")]
        return s.seg(kind, L, P, title=P["h"]["text"][:60], sport=n["sport"], grave=g, tells=[p["id"]])

    def around(s, pick):
        E = s.events(pick); L, P = [mick(s.say("aroundin", B.AROUND_IN), "excited", "cam", "lean"), cue("sfx", "whistle")], {}; seen = []
        for i, p in enumerate(pick):
            if p.get("event"): e = s.board.get(p["event"]); q = pin(e); nm = (q or {}).get("label") or "And"; body = s.result(e, short=True)
            else:
                n = next(n for n in s.room.news if n["id"] == p["news"]); e = None
                if n["grave"]: continue
                w = N.PLACES.get(n["country"]); q = {"lat": w[0], "lon": w[1], "label": n["country"], "hot": True} if w else None; nm = n["country"] or "Next"; t = sentences(tidy(n["text"]))[0]; body = [mick(t, "plain", "cam")] if len(t) < 190 else []
            if not body: continue
            if q: seen.append(q); P[f"m{i}"] = {"type": "map", "title": "Around the world", "pins": [{**x, "hot": x is q} for x in seen]}; L.append(cue("show", f"m{i}"))
            L += [mick(nm + ".", "excited", "screen", "point"), *body]
        if len(P) < 2: return None
        L += [cue("hide"), cue("sfx", "buzzer"), mick(s.rng.choice(("And that's time.", "Time. I'm out of puff.", "Done. The world's smaller than it looks and my knee's bigger.")), "dry", "cam", "sigh")]; return s.seg("around", L, P, facts=s.facts(E), tells=[p["id"] for p in pick])

    def live(s, E):
        E = [e for e in E if e["status"] == "live"][:5]
        if not E: return None
        k = lambda e: dict(h=R.short(e["home"]), a=R.short(e["away"]), x=e["hs"], y=e["as_"], c=e["comp_name"], p=period(e)); L = [mick(s.say("livein", B.LIVE_IN), "excited", "cam", "lean"), cue("show", "b")]
        for e in E[:4]: t = s.say("live", B.LIVE, **k(e)); L.append(mick(t, "excited", "screen", ev=e["id"], sig=sig(e), hot=True))
        return s.seg("live", L + [cue("hide")], {"b": {"type": "board", "title": "Live now", "live": True, "rows": [rowof(e) for e in E]}}, facts=s.facts(E), sport=E[0]["sport"], live=True)

    def alert(s, c):
        """Something just changed in a match we're following."""
        e = s.board.get(c["event"]); d = sum(c["now"]) - sum(c["was"]) if None not in c["was"] + c["now"] else 0; f = {"ev": e["id"], "sig": sig(e), "hot": True}
        if c["what"] == "final": return s.seg("breaking", [cue("sfx", "alert"), mick(s.say("breakin", B.BREAK_IN), "stern", "cam", "lean"), mick(f"It's over in the {e['comp_name']}.", "grand"), cue("show", "r full"), *s.result(e, look="cam"), cue("hide")], {"r": result_panel(e)}, title=N.headline(e), sport=e["sport"], facts=s.facts([e]), tells=["r:" + e["id"]])
        bank = ("goal", B.GOAL) if e["sport"] in ("football", "hockey", "field_hockey") and d == 1 else ("score", B.SCORE); t = s.say(*bank, h=R.short(e["home"]), a=R.short(e["away"]), x=e["hs"], y=e["as_"], c=e["comp_name"], p=period(e)); return s.seg("live", [cue("sfx", "goal" if bank[0] == "goal" else "alert"), cue("show", "r"), mick(t, "excited", "cam", "fist", **f), cue("hide")], {"r": result_panel(e)}, title=N.headline(e), sport=e["sport"], facts=s.facts([e]), live=True)

    def correction(s, p, was):
        e = s.board.get(p["event"]); h, a = R.short(e["home"]), R.short(e["away"]); return s.seg("correction", [cue("sfx", "click"), mick("A correction, because we got one to correct.", "stern", "cam"), cue("show", "r"), mick(f"Earlier we gave you a different score for {h} against {a}. The result is now listed as {h} {e['hs']}, {a} {e['as_']}.", "plain", "cam", ev=e["id"], sig=sig(e)), cue("hide"), mick("I'll have a word with myself.", "dry", "cam", "nod")], {"r": result_panel(e)}, title="Correction: " + N.headline(e), sport=e["sport"], facts=s.facts([e]), tells=[p["id"]])

    def fixtures(s, E, kind="fixtures", title="", now=None):
        if len(E) < 3: return None
        P, L = {}, [mick(s.say("fixin", B.FIX_IN) if kind == "fixtures" else s.say("weekin", B.WEEK_IN), "warm", "cam", "papers")]
        for i in range(0, min(len(E), 10), 5):
            G = E[i:i + 5]; P[f"f{i}"] = {"type": "fixtures", "title": title or "Still to come", "rows": [{**rowof(e), "day": day(e["start"], now).capitalize()} for e in G]}; L.append(cue("show", f"f{i}"))
            for e in G[:3]:
                t = f"{when(e, now)} UTC"; z = f"{day(e['start'], now)} at {spoken(e['start'])}"; k = dict(h=R.short(e["home"]), a=R.short(e["away"])); txt = s.say("fix", B.FIX, **k) if e["home"] else f"{e['name']}, {{t}}."; L.append(mick(fill(txt, t=t), "plain", "screen" if len(L) % 2 else "cam", say=fill(txt, t=z)))
        return s.seg(kind, L + [cue("hide"), s.joke("", s.rng.random() < .4)], P, title=title or script.KINDS[kind], sport=E[0]["sport"])

    def preview(s, now=None, skip=()):
        """One match that's still to come, with what the table says about it."""
        C = [e for e in s.board.coming(40, now) if e["home"] and e["id"] not in skip][:200]; C = sorted(C, key=lambda e: -(e["weight"] + (2 if R.derby(e["home"], e["away"]) else 0) + (4 if N.is_final(e) else 0)))[:8]
        if not C: return None
        i = s.mem.pick("preview", [e["id"] for e in C], s.rng); e = next(e for e in C if e["id"] == i); h, a = R.short(e["home"]), R.short(e["away"]); P = {"f": {"type": "result", "comp": e["comp_name"], "sport": e["sport"], "round": e["round"], "venue": ", ".join(x for x in (e["venue"], e["city"]) if x), "goals": [], **rowof(e), "st": f"{day(e['start'], now).capitalize()}, {clock(e['start'])} UTC"}}; t = s.room.tables.get(e["comp"]); x, y = s.room.rank(e["comp"], e["home"]), s.room.rank(e["comp"], e["away"])
        L = [mick(s.say("prein", B.PRE_IN), "warm", "cam", "lean"), cue("show", "f full"), mick(f"{h} against {a}. {e['comp_name']}. {day(e['start'], now).capitalize()}, {clock(e['start'])} UTC.", "grand", "cam", say=f"{h} against {a}. {e['comp_name']}. {day(e['start'], now).capitalize()} at {spoken(e['start'])}, U T C.")]
        if R.derby(e["home"], e["away"]): L.append(mick(s.say("derby", B.DERBY), "dry", "cam"))
        if x and y:
            P["c"] = {"type": "compare", "a": h, "b": a, "rows": [["League position", str(x[0]), str(y[0])], ["Points", str(x[2]["pts"]), str(y[2]["pts"])], ["Wins", str(x[2]["w"]), str(y[2]["w"])], ["Goal difference", str(x[2]["gd"]), str(y[2]["gd"])]]}; g = x[2]["pts"] - y[2]["pts"]; L += [cue("show", "c"), mick(f"{h} are {ordinal(x[0])}, {a} are {ordinal(y[0])}." + (f" {abs(g)} point{'s' if abs(g) > 1 else ''} between them." if g else " Level on points."), "plain", "screen", "point")]
        return s.seg("fixtures", L + [cue("hide"), mick(s.say("preout", B.PRE_OUT), "dry", "cam", "shrug")], P, title=f"{h} v {a}", sport=e["sport"])

    def numbers(s, now=None):
        X = N.numbers(s.board.results(40, now)); s.rng.shuffle(X); X = [x for i, x in enumerate(X) if x["say"][0] not in [y["say"][0] for y in X[:i]]][:4]
        if len(X) < 2: return None
        L, P = [mick(s.say("numin", B.NUM_IN), "warm", "cam", "count")], {}; E = []
        for i, x in enumerate(X):
            k, nm, u, w = x["say"]; P[f"n{i}"] = {"type": "number", "value": x["value"], "label": x["label"]}; a = dict(v=x["value"], s=nm, u=u, n=w if isinstance(w, int) else ""); a |= dict(h=R.short(w["home"]), a=R.short(w["away"])) if isinstance(w, dict) else {}; E += x["events"]; L += [cue("show", f"n{i} {'full' if i == 0 else 'wall'}"), mick(s.say("num" + k, B.NUM[k], **a), "plain", "cam" if i % 2 == 0 else "screen", ev=x["events"][0]["id"] if len(x["events"]) == 1 else None, sig=sig(x["events"][0]) if len(x["events"]) == 1 else None)]
        P["c"] = {"type": "chart", "title": "Points and goals per match, by sport", "rows": per_match(s.board.results(40, now))}
        if len(P["c"]["rows"]) > 2: L += [cue("show", "c"), mick(s.say("numout", B.NUM_OUT), "dry", "screen")]
        return s.seg("numbers", [l for l in L if l] + [cue("hide"), s.joke("", True)], P, facts=s.facts({e["id"]: e for e in E}.values()))

    def underdog(s, pool):
        for p in pool:
            e = p.get("event") and s.board.get(p["event"]); up = e and s.room.upset(e)
            if not up: continue
            t = s.room.tables[e["comp"]]; w, l = up["winner"], up["loser"]; return s.seg("underdog", [mick(s.say("upin", B.UP_IN), "tender", "cam"), cue("show", "t"), mick(s.say("up", B.UP, w=R.short(w), l=R.short(l), a=ordinal(up["w"]), b=ordinal(up["l"]), c=e["comp_name"], x=max(e["hs"], e["as_"]), y=min(e["hs"], e["as_"])), "excited", "screen", ev=e["id"], sig=sig(e)), cue("show", "r full"), cue("beat", 1.6), cue("hide"), mick(s.say("upout", B.UP_OUT), "tender", "cam")], {"t": table_panel(t, (w, l)), "r": result_panel(e)}, title=f"{w} upset {l}", sport=e["sport"], facts=s.facts([e]), tells=[p["id"]])

    def photo(s, pool):
        G = [p for p in pool if p.get("event") and "close" in p["why"]][:4]; return s.scoreboard(G, "photofinish", intro=s.say("photoin", B.PHOTO_IN)) if len(G) > 1 else None
    def sport(s, pool, kind, sports):
        G = [p for p in pool if p["sport"] in sports and p.get("event")][:5]
        if G: return s.scoreboard(G, kind, intro={"racing": "The Racing Line. Engines on, opinions off.", "fightnight": "Fight Night. I'll be behind the desk if anybody needs me.", "nineteenth": "The Nineteenth Hole. My favourite, because it has chairs."}[kind])
        n = next((p for p in pool if p["sport"] in sports and p.get("news")), None); return s.news(n, kind) if n else None

    def table(s, now=None):
        T = [(k, t) for k, t in s.room.tables.items() if time.time() - t["at"] < 12 * 3600 and len(t["rows"]) > 5 and t["rows"][0]["p"] > 2]
        if not T: return None
        k = s.mem.pick("table", [k for k, _ in T], s.rng); t = dict(T)[k]; a, b = t["rows"][:2]; g = a["pts"] - b["pts"]; return s.seg("scoreboard", [mick(s.say("tablein", B.TABLE_IN, c=t["name"]), "warm", "cam"), cue("show", "t full"), mick(s.say("table1", B.TABLE, a=R.short(a["team"]), p=a["pts"]), "plain", "screen"), mick(s.say("table2", B.TABLE2, b=R.short(b["team"]), g=g) if g else s.say("level", B.LEVEL, b=R.short(b["team"])), "plain", "screen"), mick(f"At the other end, {R.short(t['rows'][-1]['team'])} are bottom with {t['rows'][-1]['pts']}.", "disappointed", "cam"), cue("hide"), s.joke("football", True)], {"t": table_panel(t)}, title=t["name"] + " table", sport="football")

    def onthisday(s, items, label):
        if not items: return None
        G = s.mem.pick("day" + label, items, s.rng, min(3, len(items)), key=lambda x: x["text"]); G = G if isinstance(G, list) else [G]; P = {f"d{i}": {"type": "headline", "kicker": f"On this day, {g['year']}", "text": g["text"].rstrip(".")[:150], "source": "Wikipedia"} for i, g in enumerate(G)}; L = [mick(s.say("dayin", B.DAY_IN), "warm", "cam", "papers")]
        for i, g in enumerate(G): L += [cue("show", f"d{i}"), mick(f"{g['year']}. {tidy(g['text']).rstrip('.')}.", "grand" if i == 0 else "plain", "cam" if i % 2 == 0 else "screen")]
        return s.seg("onthisday", L + [cue("hide"), mick(s.rng.choice(("I remember it well. I don't, but I remember somebody telling me.", "And what did I do on this day? Stretched. Carefully.", "They didn't have a coffee machine then either, not one that worked.")), "dry", "cam", "shrug")], P, topic=label)

    def close(s, now=None):
        E = s.events([p for p in s.room.stories(now) if p["kind"] in ("result", "live")][:5]); P = {"b": {"type": "board", "title": "The final scoreboard", "rows": [rowof(e) for e in E]}} if len(E) > 2 else {}; return s.seg("final", [cue("show", "b full"), mick(s.say("last", B.LAST), "warm", "cam"), cue("beat", 3.2), cue("hide")] * bool(P) + [mick(s.say("out", B.CLOSE_OUT), "warm", "cam", "nod")], P, facts=s.facts(E))


def place(k): n = R.REGIONS[k]["name"]; return "the " + n[4:] if n.startswith("The ") else n
def ordinal(n): return f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def period(e): c = e["clock"]; return f", {c.rstrip(chr(39))} minutes gone" if c.endswith("'") and c[:-1].isdigit() else {"Half-time": " at half-time", "Q1": " in the first quarter", "Q2": " in the second quarter", "Q3": " in the third quarter", "Q4": " in the fourth quarter", "Overtime": " in overtime", "Extra time": " in extra time", "1st half": " in the first half", "2nd half": " in the second half", "1st period": " in the first period", "2nd period": " in the second period", "3rd period": " in the third period", "Penalties": ", and it's gone to penalties"}.get(e["period"], "")
def table_panel(t, mark=()): return {"type": "table", "title": t["name"], "cols": ["P", "W", "D", "L", "GD", "Pts"], "rows": [[r["pos"], R.short(r["team"]), r["p"], r["w"], r["d"], r["l"], r["gd"], r["pts"]] for r in t["rows"]], "mark": [R.short(m) for m in mark], "by": t.get("by", "")}
def per_match(res):
    by = {}
    for e in res:
        if e["hs"] is not None and e["sport"] in ("football", "hockey", "basketball", "american_football", "baseball", "rugby", "handball"): by.setdefault(e["sport"], []).append(e["hs"] + e["as_"])
    return sorted(([R.SPORTS[k]["name"], round(sum(v) / len(v), 1)] for k, v in by.items() if len(v) > 2), key=lambda x: -x[1])[:6]
import re
def tidy(t): t = re.sub(r"\s*\((?:[A-Z][A-Za-z]{0,7}|[^)]{1,60})\)", "", t); return re.sub(r"^In (?:association football|basketball|baseball|tennis|ice hockey|cricket|golf|rugby union|rugby league|motorsport|mixed martial arts|boxing|athletics), (\w)", lambda m: m[1].upper(), t)
def sentences(t): L = [x.strip() for x in re.split(r"(?<=[a-z\d%”\")][.?!])\s+(?=[A-Z“\"])", t) if x.strip()]; return [x if x[-1] in ".?!" else x + "." for x in L]
