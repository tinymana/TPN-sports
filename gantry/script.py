"""Reads the show's script files, checks them, and turns them into what the studio plays.

A script is a plain text file, so anybody can write one:

    kind: weird
    title: Cheese rolling
    sport: extreme
    panel sheet = card | Cheese rolling | Where: Cooper's Hill, England | Prize: The cheese
    memory: Mick called the defending at the cheese rolling atrocious
    gag: knee

    MICK (grand; look=cam; act=gesture): We now turn our attention to cheese rolling.
    * show sheet
    MICK (dry; look=screen): The defending is atrocious.
    * beat 1.2
    * hide

Scripts in the episodes folder never hold scores or news. Those only ever come from the board."""
import hashlib, os, re
KINDS = {"opening": "TPN Sports", "welcome": "Good Evening, Good Morning", "scoreboard": "The Scoreboard", "around": "Around the World in 90 Seconds", "whistle": "The Final Whistle", "take": "Mick's Take", "tactics": "The Tactics Board", "transfer": "The Transfer Window", "injury": "The Injury Report", "hotseat": "The Hot Seat", "onthisday": "On This Day in Sports", "underdog": "The Underdog Report",
         "weird": "The World's Weirdest Sports", "kidding": "You've Got to Be Kidding Me", "legend": "The Legend's Corner", "numbers": "The Numbers Game", "backinmyday": "Back in My Day", "weekend": "The Weekend Preview", "morning": "The Morning Briefing", "photofinish": "The Photo Finish", "nineteenth": "The 19th Hole", "middle": "The Man in the Middle", "racing": "The Racing Line", "fightnight": "Fight Night",
         "knee": "The Questionable Knee", "fixtures": "The Global Fixture Guide", "news": "Top Story", "live": "Live Update", "breaking": "Breaking News", "correction": "Correction", "trivia": "Omar's Trivia Corner", "crossover": "Around The Network", "final": "The Final Scoreboard", "bumper": "Bumper"}
EVERGREEN = ("take", "tactics", "weird", "kidding", "legend", "backinmyday", "nineteenth", "middle", "knee", "trivia", "crossover")       # what keeps the channel on the air when the facts stop arriving
WHO = ("mick", "announcer", "do")
MOODS = ("plain", "warm", "grand", "excited", "dry", "stern", "disbelief", "laugh", "tender", "disappointed", "grave", "whisper"); LOOKS = ("cam", "screen", "logo", "notes", "left", "right", "up", "mug", "globe", "knee")
ACTS = ("lean", "gesture", "point", "shrug", "shake", "nod", "fist", "facepalm", "headinhands", "laugh", "chop", "count", "mug", "papers", "knee", "cross", "wave", "glance", "sigh"); SFX = ("sting", "whoosh", "whistle", "crowd", "goal", "bell", "buzzer", "groan", "click", "alert", "coffee")
CUES = {"beat": 1., "show": .35, "hide": .3, "sfx": 0., "prop": 0., "cam": 0.}
PANELS = ("result", "board", "table", "leaders", "fixtures", "headline", "map", "tactics", "number", "compare", "bracket", "card", "chart")
PLAYS = ("433", "442", "press", "offside", "overlap", "falsenine", "lowblock", "counter", "pickroll", "corner", "parkbus")


class Bad(ValueError): pass
ONES = "nil one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
def spell(n, zero="nil"): n = int(n); return zero if n == 0 else ONES[n] if n < 20 else TENS[n // 10 - 2] + ("" if n % 10 == 0 else "-" + ONES[n % 10]) if n < 100 else str(n)


SAY = [(r"\bTPN\b", "T P N"), (r"\b(\d{1,3})[–-](\d{1,3})\b", lambda m: f"{spell(m[1])} {spell(m[2])}"), (r"\bVAR\b", "V A R"), (r"\bUEFA\b", "You-ay-fa"), (r"\bFIFA\b", "Feefa"), (r"\bLBW\b", "L B W"), (r"\bUFC\b", "U F C"), (r"\b(NFL|NBA|NHL|MLB|WNBA|MLS|ATP|WTA|PGA|LPGA|AFL|NRL|IPL|WSL|URC|CFL|PDC|BWF|DFB|WRC|WEC|KBO|NPB)\b", lambda m: " ".join(m[1])), (r"\bvs?\.?(?= )", "versus"), (r"(\d)\s?%", r"\1 percent"), (r"£(\d[\d,.]*)(?:\s(million|billion))?", lambda m: f"{m[1]} {m[2] + ' ' if m[2] else ''}pounds"), (r"€(\d[\d,.]*)(?:\s(million|billion))?", lambda m: f"{m[1]} {m[2] + ' ' if m[2] else ''}euros"), (r"(?:US)?\$(\d[\d,.]*)(?:\s(million|billion))?", lambda m: f"{m[1]} {m[2] + ' ' if m[2] else ''}dollars"),
       (r"\b(\d+)th\b", r"\1th"), (r"\bUTC\b", "U T C"), (r"\bSt\b\.?(?= [A-Z])", "Saint"), (r"\bkm\b", "kilometres"), (r"\s*\.\.\.\s*", "... "), (r"[“”\"*_]", ""), (r"\s+", " ")]
def say(t):
    for a, b in SAY: t = re.sub(a, b, t)
    return t.strip()


def mick(text, mood="plain", look="cam", act="", **k): return {"who": "mick", "text": text, "mood": mood, "look": look, **({"act": act} if act else {}), **k}
def cue(do, arg=""): return {"who": "do", "do": do, "arg": str(arg)}
def cue_len(l): k, a = l["do"], l.get("arg") or ""; return float(a or 1) if k == "beat" else CUES[k]


def finish(seg, where="script"):
    """Checks a segment and fills in what the studio needs. Raises Bad with a plain reason."""
    def no(m): raise Bad(f"{where}: {m}")
    if seg.get("kind") not in KINDS: no(f"unknown kind '{seg.get('kind')}'")
    seg["title"] = (seg.get("title") or KINDS[seg["kind"]]).strip(); P = seg.setdefault("panels", {}); seg.setdefault("sport", ""); seg.setdefault("topic", ""); seg.setdefault("facts", [])
    for k, p in P.items():
        if p.get("type") not in PANELS: no(f"unknown panel '{p.get('type')}'")
        if p["type"] == "tactics" and p.get("play") not in PLAYS: no(f"unknown move '{p.get('play')}'")
    n = 0
    for l in seg["lines"]:
        if l["who"] == "do":
            if l["do"] not in CUES: no(f"unknown cue '{l['do']}'")
            a = l["arg"].split()
            if l["do"] == "show" and (not a or a[0] not in P or a[1:] not in ([], ["wall"], ["full"], ["side"])): no(f"there is no panel called '{l['arg']}'")
            if l["do"] == "sfx" and l["arg"] not in SFX: no(f"unknown sound '{l['arg']}'")
            if l["do"] == "prop" and l["arg"] not in ("ball", "globe"): no(f"unknown prop '{l['arg']}'")
            continue
        n += 1
        if l["who"] not in WHO: no(f"unknown speaker '{l['who']}'")
        l.setdefault("mood", "plain"); l.setdefault("look", "cam")
        for k, ok in (("mood", MOODS), ("look", LOOKS), ("act", ACTS)):
            if l.get(k) and l[k] not in ok: no(f"unknown {k} '{l[k]}' at '{l['text'][:40]}'")
        if not l["text"].strip(): no("an empty line")
        l["say"] = say(l.get("say") or l["text"])
    if not n and seg["kind"] != "bumper": no("nobody says anything")
    for k in ("memory", "gag"): seg.setdefault(k, [])
    if not seg.get("id"): seg["id"] = seg["kind"] + "-" + hashlib.sha1("|".join(l.get("text", l.get("arg", "")) for l in seg["lines"]).encode()).hexdigest()[:10]
    return seg


def panel(v, where):
    """panel lines: kind | title | Label: value | Label: value"""
    k, *r = [x.strip() for x in v.split("|")]; p = {"type": k}
    if k == "tactics": p.update(play=r[0], title=r[1] if len(r) > 1 else "Match analysis")
    elif k in ("card", "compare"):
        p["title"] = r[0]; rows = [x.split(":", 1) for x in r[1:]]
        if any(len(x) != 2 for x in rows): raise Bad(f"{where}: a card needs 'Label: value'")
        p["rows"] = [[a.strip(), b.strip()] for a, b in rows]
        if k == "compare": p["a"], p["b"] = [x.strip() for x in r[0].split(" v ")]; p["rows"] = [[a, *[z.strip() for z in b.split("/")]] for a, b in p["rows"]]
    elif k == "number": p.update(value=r[0], label=r[1] if len(r) > 1 else "")
    elif k == "headline": p.update(kicker=r[0], text=r[1], source=r[2] if len(r) > 2 else "")
    elif k == "map":
        p["title"] = r[0]; p["pins"] = []
        for x in r[1:]: a, b = x.rsplit("@", 1); la, lo = b.split(","); p["pins"].append({"label": a.strip(), "lat": float(la), "lon": float(lo), "hot": True})
    else: raise Bad(f"{where}: a script can't draw a '{k}' panel. Those come from the board")
    return p


def parse(text, where="script"):
    seg = {"lines": [], "panels": {}}
    for no, raw in enumerate(text.splitlines(), 1):
        s = raw.strip(); at = f"{where}, line {no}"
        if not s or s.startswith("#"): continue
        if m := re.match(r"\* (\w+)\s*(.*)", s): seg["lines"].append(cue(m[1], m[2]))
        elif m := re.match(r"([A-Z]+) \(([^)]*)\): (.*)", s):
            l = {"who": m[1].lower(), "text": m[3]}
            for i, p in enumerate(x.strip() for x in m[2].split(";")):
                if i == 0: l["mood"] = p
                elif "=" in p: k, _, v = p.partition("="); l[k] = v
                else: raise Bad(f"{at}: can't read '{p}'")
            seg["lines"].append(l)
        elif not seg["lines"] and (m := re.match(r"panel (\w+) = (.*)", s)): seg["panels"][m[1]] = panel(m[2], at)
        elif not seg["lines"] and (m := re.match(r"(\w+):\s*(.*)", s)):
            k, v = m[1], m[2]
            if k == "memory": seg.setdefault(k, []).append(v)
            elif k == "gag": seg[k] = [x.strip() for x in v.split(",")]
            else: seg[k] = v
        else: raise Bad(f"{at}: can't read '{s[:50]}'")
    return finish(seg, where)


def load(path):
    with open(path, encoding="utf-8") as f: seg = parse(f.read(), os.path.basename(path))
    seg["file"] = os.path.basename(path); return seg
def folder(d): return [load(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".txt")] if os.path.isdir(d) else []
