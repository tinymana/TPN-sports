# How TPN Sports works

1. **Sources** ask their suppliers at set intervals, inside each one's limits. One that fails is rested and tried again, and the others carry on.
2. **The board** turns every answer into the same kind of event, joins up matches that two sources describe differently, and decides what can be said. It writes down every change.
3. **The newsroom** scores each story: how big the competition is, how fresh, whether it's a final, a rivalry, close, or an upset by the league table, and whether it's been told. Then it picks a spread of sports and places.
4. **The scheduler** builds half an hour at a time. A big story gets more room. With nothing to report, Mick's own programs carry the channel.
5. **Scripts** are put together by code from the board. With a Claude key, the biggest stories get original commentary. A script is thrown out if it holds a number or a name that isn't in the facts, and a second model checks it before it airs.
6. **The voice** is made on the PC. Each line is named by its words, so it's only recorded once.
7. **The last check** happens as a part goes to air. A line about a match that has changed since it was written is dropped. Scores on graphics are read again at that moment.
8. **The studio page** draws Mick, the set and the graphics live. The ticker has its own clock and its own data.

## The control room

Stories can go next, go now, be approved or be rejected. "Break some news" puts your own headline on air, and it needs a source. "Emergency programming" drops every score and runs the evergreen programs. Cameras: 1 desk, 2 Mick close, 3 over the shoulder, 4 full graphic, 5 world map, 6 wall screen, 7 news, 8 wide, 9 statistics, 10 opinion.

## Settings (`settings.json`)

| Setting | What it does |
|---|---|
| `daily_usd` | the most Claude can spend in a day. A hard limit |
| `new_segments_per_day` | how many scripts it can write in a day |
| `writer` | `auto`, or `off` to never use Claude |
| `comedy` | turns the jokes off |
| `approve_stories` | news waits for you |
| `sport_priority`, `region_priority` | such as `{"cricket": 1.5}` |
| `speed` | how fast he talks, 0.85 to 1.15 |
| `demo` | made-up teams, labelled on screen |

## Writing a program

Copy a file from `episodes/shelf/` into `episodes/mine/` and change the words. It's checked when the show starts, and a mistake is reported in the control room's log. Scores can't go in one: those only come from the board.

## What it costs to run

| | A month |
|---|---|
| Scores: TheSportsDB | $9 |
| Claude, if you use it | about $20 at the usual 24 scripts a day. It can never pass $2 a day, which is about $60 |
| Voices | nothing. They're made on your PC |
| Website | nothing, on GitHub Pages |
| The PC | one page in OBS and a small program. No extra computer |

The Claude figure is an estimate from script length and December 2026 prices. The control room shows what's really been spent.
