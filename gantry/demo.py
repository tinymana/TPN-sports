"""Made-up teams playing made-up matches, for trying the channel with no internet and no keys. SAMPLE DATA stays on the screen the whole time.
It never switches itself on: if the real data stops, the channel goes to its evergreen programs instead. Nobody should ever mistake this for a result."""
import math, random, time
from . import registry as R, sources as X
LEAGUES = [("football", "Felt Premier League", "England", 8, ["Button United", "Corduroy City", "Velvet Rovers", "Thimble Town", "Patchwork Athletic", "Stitchley Wanderers", "Bobbin Albion", "Zipford"], (0, 4)), ("football", "Liga de Tela", "Spain", 7, ["Real Pelusa", "Atlético Botón", "Deportivo Hilo", "Racing Franela"], (0, 4)), ("basketball", "Googly Eye Association", "United States", 7.5, ["Boston Bobbins", "Denver Darners", "Miami Mittens", "Chicago Chenilles"], (88, 124)), ("american_football", "National Felt League", "United States", 7.8, ["Dallas Denims", "Green Bay Gussets", "Kansas City Cuffs", "Buffalo Buttons"], (7, 38)),
           ("cricket", "Big Thread League", "Australia", 5.5, ["Perth Pompoms", "Sydney Seams", "Hobart Hems", "Adelaide Aglets"], (120, 198)), ("hockey", "Northern Yarn League", "Canada", 6.5, ["Toronto Toggles", "Montreal Mufflers", "Calgary Cardigans", "Ottawa Overalls"], (0, 6)), ("baseball", "Nippon Sock Baseball", "Japan", 5, ["Osaka Orlons", "Tokyo Tassels", "Nagoya Nylons", "Sapporo Socks"], (0, 9)), ("rugby", "Southern Tweed Championship", "South Africa", 6, ["Cape Town Corduroys", "Durban Drapes", "Nairobi Knits", "Windhoek Wools"], (9, 41)), ("football", "Copa Costura", "Brazil", 6.5, ["Santos Sedas", "Boca Bordados", "Flaneleros", "São Pano"], (0, 4))]
NEWS = [("Football", "Button United have appointed Bernard Hemline as their new manager following a run of nine draws in a row.", "England"), ("Tennis", "Petra Seam of Finland wins the Quilted Open, beating Ana Tweed in straight sets in the final.", "Finland"), ("Athletics", "A runner in a goat costume has finished third in the Thimble Town half marathon in Kenya, and the goat has been disqualified.", "Kenya"), ("Motorsport", "The Corduroy Grand Prix has been delayed by an hour after a duck was found on turn nine in Japan.", "Japan")]


class Sample(X.Source):
    name = "Sample data"; credit = "SAMPLE DATA. Teams and scores are made up"; live = True; trust = 9; per_minute = 9999
    def __init__(s, S): super().__init__(S); s.t0 = time.time(); s.seed = 7
    def events(s, now=None):
        now = now or time.time(); s.health.update(ok=now, tried=now); out = []; day = int(s.t0 // 3600) * 3600
        for li, (sp, lg, country, w, T, (lo, hi)) in enumerate(LEAGUES):
            for k in range((z := int((now - day) // (4.2 * 3600))) - 5, z + 6):
                r = random.Random(f"{li}|{k}"); a, b = r.sample(T, 2); start = day + k * 4.2 * 3600 + li * 1500 + (900 if k else -1500); dur = R.SPORTS[sp]["clock"] * 60 * .85; f = lambda: round(lo + (hi - lo) * min(r.random(), r.random() + .12)); x, y = f(), f(); u = (now - start) / dur; st = "scheduled" if u < 0 else "live" if u < 1 else "final"
                if u >= 0 and u < 1: g = lambda n: sum(1 for i in range(n) if random.Random(f"{li}|{k}|{n}|{i}").random() < u) if hi < 20 else round(n * u); x, y = g(x), g(y)
                p = {"football": ("1H" if u < .45 else "HT" if u < .52 else "2H"), "rugby": ("1H" if u < .48 else "2H"), "hockey": f"P{min(3, int(u * 3) + 1)}", "baseball": f"IN{min(9, int(u * 9) + 1)}"}.get(sp, f"Q{min(4, int(u * 4) + 1)}") if st == "live" else "FT"
                e = X.event(sport=sp, league=lg, name=f"{a} vs {b}", home=a, away=b, hs=x, as_=y, status=st, start=start, country=country, venue=r.choice(("The Haberdashery", "Needle Park", "Sewing Lane", "The Button Bowl")), period=p, clock=f"{max(1, int(u * 92))}'" if sp == "football" and st == "live" else "", season="sample", ref="sample:" + lg); e["weight"] = w; e["region"] = R.region(country); out.append(e)
        return out
    def jobs(s): return [("sample matches", 12, s.events)]
    def news(s): return [{"topics": [t], "text": x, "sources": [{"name": "the Sample Wire", "url": "https://example.com"}], "day": time.strftime("%Y-%m-%d", time.gmtime()), "grave": False} for t, x, c in NEWS]
    def table(s, e):
        T = next(l[4] for l in LEAGUES if l[1] == e["comp_name"]); r = random.Random(4); rows = sorted(({"team": t, "p": 14, "w": (w := r.randint(2, 11)), "d": (d := r.randint(0, 14 - w)), "l": 14 - w - d, "gd": r.randint(-18, 22), "pts": 3 * w + d, "form": ""} for t in T), key=lambda x: (-x["pts"], -x["gd"])); return [{**x, "pos": i + 1} for i, x in enumerate(rows)]
