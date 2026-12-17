# TPN Sports, with Mick Calder

A 24/7 world sports channel for [The Puppet Network](https://www.thepuppet.network). Real scores, real news, hosted by a retired midfielder made of felt.

Every sport. Every continent. One puppet.

## Put it on the streaming PC

In PowerShell:

    irm https://raw.githubusercontent.com/tinymana/TPN-sports/main/install.ps1 | iex

It shares the voices Your Weather Live already installed. Run it again any time to update. Your settings, keys and recordings are kept.

| What | Address |
|---|---|
| Control room | http://127.0.0.1:8013/ |
| OBS browser source, 1920 x 1080, with "Control audio via OBS" on | http://127.0.0.1:8013/studio/?obs |

The first start records Mick's programs, which takes a while. He goes on air as soon as the first ones are ready.

**Live scores:** paste your TheSportsDB key into the TPN Control Center. This show finds it there by itself, usually within a minute. Without one it runs on the free key, with a few results from each league and no live scores.

## Look at it without installing anything

`START_DEMO.bat` on Windows, or `./start_demo.sh`, runs the whole channel with made-up teams. SAMPLE DATA stays on the screen. It needs only Python.

## The rules it never breaks

- A score comes from a source, or it isn't shown. Nothing writes scores: not the scripts, not Claude.
- A score is only called live if a live source confirmed it in the last five and a half minutes. After that it says "In play", with no score.
- If two sources disagree about a result, it's held back until they agree.
- If a result changes after Mick has read it out, he corrects it.
- A news story names who reported it. A sad one gets no jokes.
- Mick never claims to have seen the match.

## Where things are

| Folder | What's in it |
|---|---|
| `gantry/` | the engine: `sources.py` (where facts come from), `board.py` (one honest scoreboard), `newsroom.py` (what's worth telling), `compose.py` and `lines.py` (scripts with no AI), `writer.py` (Claude, with fact checks), `schedule.py` (the half hour), `server.py`, `dashboard.html` |
| `gantry/sports.json` | 31 sports and 140 competitions. Add a line to add another |
| `episodes/shelf/` | Mick's 41 programs and the opening, as plain text. Put your own in `episodes/mine/` |
| `studio/` | the picture: Mick, the set, the graphics and the ticker |
| `index.html`, `site/` | the website |
| `tools/` | turns the Blender files and sounds into what the page uses |

More in [how it works](docs/HOW_IT_WORKS.md) and [where the facts come from](docs/DATA_SOURCES.md).

    npm install && npm run build      after changing anything in studio/src
    npm test                          no internet needed
