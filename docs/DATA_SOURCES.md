# Where the facts come from

Checked on 17 December 2026. Prices and terms change, so look again before relying on them.

| Source | In use | Cost | What it gives | Terms that matter |
|---|---|---|---|---|
| [TheSportsDB](https://www.thesportsdb.com) | Yes, the backbone | Free key, or $9 a month | Nearly every sport. The paid plan adds scores every two minutes for football, NFL, NBA, MLB and NHL, and full daily lists | Paid plans may be used commercially. The free key is meant for development and testing. Credit is appreciated. Their terms don't mention broadcasting by name. Team logos and photos aren't covered, so this show uses none |
| [OpenLigaDB](https://www.openligadb.de) | Yes | Free, no key | German football and ice hockey, with goal scorers | Open Database License: credit needed, and it's given on the bumper and the website. Entered by volunteers |
| [Wikipedia Current Events](https://en.wikipedia.org/wiki/Portal:Current_events) | Yes, for news | Free | Sports stories, each with the report behind it, and On This Day | CC BY-SA 4.0. Credited on air |
| News feeds (BBC Sport, The Guardian, ESPN, ABC Australia, Al Jazeera) | Headlines only, to see what others are running | Free | Nothing that airs. Their words never go out | |
| [API-Sports](https://api-sports.io) | Ready, off until you add a key | Free for 100 requests a day for each sport. Paid from about $10 to $19 a month for each sport | Faster live scores and more leagues | Check that your plan covers the current season. The terms leave licensing to the user |
| [football-data.org](https://www.football-data.org) | Ready, off until you add a key | Free for 12 competitions, delayed | Football results and tables | Its credit line is required, and it's built in |
| [Jolpica F1](https://github.com/jolpica/jolpica-f1) | Off | Free | Formula 1 results | Non-commercial only (CC BY-NC-SA 4.0). Leave it off if the channel earns anything |
| Sportmonks, Sportradar | No | Sportmonks from about 29 euros a month for a few leagues. Sportradar quotes on request | | Good, but a poor fit: one sport, or enterprise prices |
| ESPN's hidden API, league websites | No | | | Not offered for public use, so they aren't touched |

**Worth knowing:** facts such as a final score generally aren't owned by anybody, but leagues do protect footage, commentary, logos and, in some countries, live data. This show uses none of the first three. I'm not a lawyer, so if the channel starts to earn real money, have somebody qualified look at the live-score side.

## Adding a source

Write a class in `gantry/sources.py` with a `jobs()` list, return events through `event(...)`, and add it to `scores()`. Merging, freshness, disagreements, limits and the control room's health table then work by themselves.
