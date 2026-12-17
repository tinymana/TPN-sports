"""Everything you might want to change is in settings.json. This file only reads it. Keys live in .env, never here."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = {
    "block_minutes": 30,            # how long one programming block runs
    "buffer_minutes": 25,           # how much unseen, fully recorded feature material to keep ready
    "writer": "auto",               # auto: Claude writes when there's a key. off: the plain scripts and the line banks in this folder
    "writer_model": "claude-haiku-5-5",    # the cheap one. claude-sonnet-5-5 writes better and costs twenty times as much
    "checker_model": "claude-haiku-5-5",
    "daily_usd": 0.25,              # the most Claude can spend in a day. Hard limit
    "new_segments_per_day": 0,      # 0: every script comes from the real scores and the line banks, with no Claude. New ones are written in the Claude app
    "rerun_rest_hours": 10,         # how long before the same feature can air again, when there's a choice
    "captions": False,
    "comedy": True,                 # Mick's jokes between the facts
    "speed": 1.0,                   # how fast he talks, 0.85 to 1.15
    "mode": "auto",                 # auto: the channel runs itself. emergency: evergreen programs only, no scores
    "approve_stories": False,       # true: no news story airs until you approve it
    "settle_minutes": 30,           # how long a news report has to have stood before it's used
    "live_stale_seconds": 330,      # a live score older than this comes off the air
    "story_hours": 30,              # how old a result can be and still be news
    "sport_priority": {},           # nudge sports up or down, such as {"cricket": 1.5, "golf": 0.5}
    "region_priority": {},          # the same for parts of the world, such as {"africa": 1.4}
    "api_sports": ["football", "basketball", "american_football", "hockey", "baseball", "rugby"],
    "api_sports_per_day": 100,      # your API-Sports plan's allowance for each sport
    "non_commercial": False,        # only set this to true if the channel earns nothing. It switches on the Formula 1 results source
    "demo": False,                  # true: made-up teams and scores, with SAMPLE DATA on the screen the whole time
}


def load():
    s = dict(DEFAULT)
    try:
        with open(os.path.join(ROOT, "settings.json"), encoding="utf-8") as f: s.update({k: v for k, v in json.load(f).items() if k in DEFAULT})
    except (OSError, ValueError) as e: print("settings.json could not be read, using the usual settings:", e, flush=True)
    try:
        with open(os.path.join(ROOT, ".env"), encoding="utf-8-sig") as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k and not k.startswith("#") and v.strip(): os.environ.setdefault(k.strip(), v.strip().strip('"'))
    except OSError: pass
    if os.environ.get("SPORTS_DEMO") == "1": s["demo"] = True
    return s


def keep(name, value):
    """Puts a key in .env, beside the show, and nowhere else."""
    p = os.path.join(ROOT, ".env"); L = []
    try:
        with open(p, encoding="utf-8-sig") as f: L = [x for x in f.read().splitlines() if not x.startswith(name + "=")]
    except OSError: pass
    with open(p + ".tmp", "w", encoding="utf-8") as f: f.write("\n".join(L + [f"{name}={value}"]) + "\n")
    os.replace(p + ".tmp", p); os.environ[name] = value


HOME = os.environ.get("SPORTS_HOME") or os.path.join(ROOT, "showdata")
