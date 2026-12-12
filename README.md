# EQOA Hive Mind

*Created by Swagman.*

**[Add the Hive Mind to your Discord](https://discord.com/oauth2/authorize?client_id=1580753023343525991&permissions=309237763072&integration_type=0&scope=bot+applications.commands)**

Once it joins, it posts a setup message for the Discord's admins: pick which game server the Discord plays, an ask
channel and a queue forum ("For Discord admins" below has the details).

A Discord knowledge bot for **EverQuest Online Adventures** communities, powered by Claude: Haiku 5.5 answers questions, and Sonnet 5.5 double-checks its work every night. It answers
questions from a shared knowledge base (KB). When it doesn't know something, the community teaches it.

**One brain, many Discords.** Every Discord the bot joins shares the same KB, the same open questions and the same
votes. An answer given in a 200-person Discord helps a 1,000-person one.

It covers three game servers, **EQOA Classic**, **Sandstorm** and **EQOA EMU**, and keeps their knowledge apart.

> **Maintainers:** [`docs/MAINTAINER.md`](docs/MAINTAINER.md) explains every working piece in detail: flows, rules,
> data, loops and failure handling.

---

## How it works

1. **Ask in the ask channel:** `@EQOA Hive Mind where's the dark elf trainer?`, a reply to the bot, or `/ask`.
2. **It searches the KB** and answers **only** from what it finds, never from memory, because the servers differ too
   much for that to be safe.
3. **It can't answer?** It says so and adds an **Answer** button. The question goes into every hive Discord's queue.
   If someone already asked the same thing, even in different words, it counts as another ask instead of a duplicate.
4. **Anyone answers** with the button, once per question; you can edit your answer until it's voted on (editing resets
   its votes). People in every Discord vote on each answer with its **👍 Answer 1** /
   **👎 Answer 1** buttons, weighted by the voter's title. The other thumb changes your vote, the same thumb again
   takes it back, and the bot tells you the answer's score and what it still needs.
5. **Enough votes** put the answer into the KB, and the bot uses it from then on.
6. **Every KB answer can be rated** right where it was posted. 👍/👎 counts as a vote on the community answers it used.
   👎 also lets people flag official info as wrong or outdated for review, or send the question back to the queue.

**Which game server?** In order:
1. A server named in the question ("…on classic?", "EQOA Classic", or just "sandstorm" / "emu") always wins, for
   that answer.
2. Otherwise, the Discord's server, if it plays on one.
3. Otherwise, the bot asks with one button per server.

Nothing is saved per player, since people play on more than one server. "How does X differ between classic and emu?"
compares the servers.

---

## For Discord admins

### Setting up

When the bot joins, it posts a setup message:

1. **Pick the EQOA server(s) your Discord plays on** from the dropdown (Manage Server needed). Change it later with
   `/config servers`.
2. **Give it two channels.** New or existing, named however you like. Let its role into both:
   - **A text channel where people ask:** run `/config channels ask` and pick it. The bot answers **only** there (and
     in threads inside it), and doesn't answer at all until this is set.
   - **A forum channel for unanswered questions,** with tags named Classic, Sandstorm and EMU: run
     `/config channels queue` and pick it. It follows the servers from step 1. (No Forum option? Enable Community in
     Server Settings, or use a text channel.)
3. `/config show` shows your settings. `/config unqueue` turns the queue off.

**To keep the bot in only those two channels:** on each category, add the bot's role under Permissions and deny
**View Channel**, then allow it on the two channels. Turning off View Channels on the role in Server Settings isn't
enough, because it still inherits it from @everyone. To hide `/ask` outside the ask channel: Server Settings →
Integrations → the bot → `/ask` → Channels.

### Commands

| Command | Who | What |
|---|---|---|
| `/ask question [server]` | everyone (ask channel) | Ask. A chosen server applies to this answer only. |
| `/hive unknowns [server]` | everyone | Most-asked open questions |
| `/hive question <id>` | everyone | See a question's answers, answer it or vote (private) |
| `/hive top [server]` · `/hive me` | everyone | Scoreboard of top contributors · your titles |
| `/config servers` | Manage Server | Which EQOA server(s) your Discord plays on |
| `/config channels ask <channel>` | Manage Server | The ask channel |
| `/config channels queue <channel>` | Manage Server | The queue channel (forum works best) |
| `/config unqueue` · `/config show` | Manage Server | Stop the queue · show settings |

Outside the ask channel, `/hive unknowns` and `/hive top` reply privately. The bot ignores DMs, and none of its
commands work there.

### How answers get into the KB

| Server | Reliability score needed | Min voters |
|---|---|---|
| EQOA EMU | +3 | 2 |
| Sandstorm | +4 | 2 |
| EQOA Classic | +4 | 2 |

- **Titles** (earned per game server, from answers that made it into the KB): Newcomer (vote weight 1), Contributor
  at 1 (weight 1), Veteran at 3 (weight 2), Guru at 8 (weight 3). If an answer later leaves the KB, its credit goes too.
- **"Applies to all servers" answers** need +2 more votes.
- **Anti-ring rule:** once a server has Contributors, an answer needs at least one 👍 from a Contributor or above.
- **Close answers both stay:** the best answer wins, and any within 2 votes of it stay too, marked contested. The bot
  presents each version.
- **Disputed:** a KB answer that drops to 0 or below is marked disputed, and the bot says so. At −3 it's removed and the
  question reopens.
- **Official info beats community answers.** When they disagree, the bot gives the official answer and mentions it.
- **Who can answer, vote and rate:** a Discord account at least 7 days old, in that Discord for at least 3 days. One
  vote per person per answer. You can't vote on your own answer (only the bot's maintainer can).

### What the bot reads and keeps

- **What it reads:** Discord delivers it messages from every channel its role can see, because Message Content Intent is
  on. It only responds to @mentions and replies **in its ask channel**, and ignores everything else.
- **What it sends to Claude:** the question, the knowledge it found, and, only when a question refers to earlier chat
  ("same problem as above"), up to the last 8 messages in the ask channel. Replies to the bot include the answer being
  replied to.
- **What it stores:** clean rewrites of questions, community answers, votes, titles and ratings, plus Discord user IDs
  for askers, authors and voters. Authors' display names are kept for the `/hive top` scoreboard only; queue posts show
  a title like "Veteran", never a name. The raw text of a question is kept only until it's answered, so restarts
  can't lose it. Chat context is never saved.

**Community text is cleaned before storage:**
- mentions removed, and `@everyone`/`@here` defused
- invite links removed
- disguised links shown with their real address
- hidden and invisible characters stripped

Text sent to the model is escaped, so stored text can't pose as instructions.

**The Answer form tells people up front:** answers are shown exactly as typed, in every hive Discord and in public
data exports, so they shouldn't include usernames, @mentions or personal info.

### Maintainer powers and limits

The bot's maintainer (`OWNER_IDS`) has `/kb` commands **only in their own private Discord**. They never appear in yours.

- **The maintainer can:** promote or reject community answers (which locks them against votes), merge duplicate
  questions, grant or remove titles, change thresholds, reload the official KB, back up and check usage. The
  maintainer can also vote on their own answers.
- **The maintainer cannot:** read your messages, post in your channels beyond the bot's normal answers and queue posts,
  change your settings, or kick, ban or mute anyone. The code for those doesn't exist.

The maintainer's activity log only shows hive data that's already public in the queues: questions, answers, votes,
titles, backups and warnings. It never shows raw messages, chat context, or which Discord something came from.

**Leaving:** kick the bot and your Discord's **settings** are wiped: servers, ask channel, queue settings and usage
counters. The bot remembers which questions it already posted in your queue, so inviting it back and picking the same
queue channel doesn't post them twice. If it was offline at the time, the wipe happens when it next starts. What the hive learned stays: questions,
answers, votes, titles and ratings your members contributed remain in the shared, open KB under ODbL, as the Answer
form says.

The code is AGPL-3.0, so you can read all of it or run your own copy.

---

## Deploying

### 1. Discord application

1. In the [Developer Portal](https://discord.com/developers/applications), create an application and add a bot. Copy
   the token.
2. **Bot tab:** turn **Message Content Intent** on, and Server Members and Presence off. **Public Bot** should be off
   for a dev bot and on for production. **Requires OAuth2 Code Grant:** off.
3. **Installation tab:** **Guild Install** only, with scopes `bot` and `applications.commands`, permissions
   **309237763072** (View Channels, Send Messages, Send Messages in Threads, Create Public Threads, Embed Links, Attach
   Files, Read Message History). Manual link:
   `https://discord.com/oauth2/authorize?client_id=YOUR_APP_ID&permissions=309237763072&integration_type=0&scope=bot+applications.commands`
   (the live bot's link is at the top of this README)
4. **Make a private maintainer Discord** with a text channel for the activity log (any name), and invite the bot there
   too.

### 2. Configure

```bash
cp .env.example .env
```

Fill in at least `DISCORD_TOKEN`, `ANTHROPIC_API_KEY` (from the Claude Console), `OWNER_IDS` (your user ID),
`MAINTAINER_GUILD_ID` and `LOG_CHANNEL_ID`, and set `TOTAL_BUDGET_USD` to the API credit you've bought. Every setting
is explained in `.env.example`.

### 3. Run in production (Docker, on a Linux server)

```bash
docker compose up -d --build
docker compose logs -f
```

The database and daily backups live in the `hive-data` volume and survive rebuilds. `kb/` is mounted read-only: edit
the files on the host, then run `/kb reload`. Copy backups off the server regularly:

```bash
docker compose cp eqoa-hive:/data/backups ./backups
```

Restoring a backup is covered in `docs/MAINTAINER.md` (section 21).

### Local development (no Docker)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # set DEV_GUILD_ID to your test Discords (comma-separated) for instant commands
python bot.py
```

For testing, `MIN_ACCOUNT_DAYS=0` and `MIN_MEMBER_DAYS=0` let new accounts vote. **Remove those, and `DEV_GUILD_ID`,
before production.**

### 4. First day

- **Seed your experts:** in your maintainer Discord, run `/kb grant @person emu guru` for a few trusted veterans per
  server. Until a server has Contributors, the anti-ring rule is waived there.
- **Load the KB:** add markdown files to `kb/` and run `/kb reload`.
- **Set `SOURCE_URL`** once the code is public. The join message will link to it.

### Owner commands (maintainer Discord only)

| Command | What |
|---|---|
| `/kb promote <answer_id>` · `/kb reject <answer_id>` | Force an answer into the KB (locked) or out. Your pick stays; other answers to that question need 2 more points than usual to join it (then both are marked contested), and players voting your pick below 0 mark it disputed. Type words from the question or answer (or its id) and pick it from the list |
| `/kb merge <question_id> <into_id>` | Combine duplicate questions: askers, answers and votes move to the kept one |
| `/kb grant <user> <server> <title>` · `/kb ungrant` | Seed or remove a minimum title |
| `/kb thresholds [server score voters]` | Show or change promotion thresholds |
| `/kb reload` · `/kb backup` · `/kb usage` | Reload `kb/` (if it changed, open questions are checked against it and any it now answers are posted to the log with a Close button; also at startup) · back up now · today's token usage |
| `/kb patch <server> <title> [text] [file]` | Load patch notes. Sonnet flags community answers they make outdated, and those questions reopen |
| `/kb review` · `/kb reopen <id>` | Run the Sonnet review now instead of tonight · reopen a question closed as already in the KB |
| `/kb clear [server]` | Delete every open question (or one server's) with its answers, votes and queue posts in every Discord, after a confirm button. For clearing test questions; answered and closed questions and the KB aren't touched |
| `/kb patches` · `/kb unpatch <id>` · `/kb unflag <answer_id>` | List patches · remove one and its flags · clear one wrong flag |

**Exporting the community KB** is a script, on purpose: `docker compose exec eqoa-hive python export.py`, then copy it
out like the backups. Each line is one promoted answer, without Discord IDs, names or votes.

---

## The knowledge base files

```
kb/
  shared/      true on every server
  classic/     EQOA Classic only
  sandstorm/   Sandstorm only
  emu/         EQOA EMU only
  live/        guides from the original live game: a fallback on every server
```

Every `#`, `##` or `###` heading starts a new searchable entry. Keep one topic per heading and name things explicitly
(zones, NPCs, items, spells). Put `<!-- license: CC-BY-SA-4.0 -->` (or whatever applies) at the top of each file.
Imported wiki text keeps its original license. Files starting with `_` are skipped. See `kb/shared/_example.md`.

`kb/classic/` holds Classic's game data (races and classes, quests, drops, items, merchants, spells, masteries, recipes, factions, NPC
locations, fishing, teleports, buff stacking, stats, lycanthropy) and `kb/sandstorm/` Sandstorm's (items, NPCs and drops, quests and
walkthroughs, zones, XP camps, achievements, rare encounters, guides). `kb/live/` holds the guides of the live-era
forum EQoA Quest, Lore, & More... restated as facts. The bot uses those only when nothing current answers a question,
says they're from the live game and may not match the server (or have been right even then), and sends the question
to the queue so the hive can confirm it. Most of it is generated; `docs/MAINTAINER.md`
(section 21) says which files are hand-written.

**Slang goes in `kb/shared/glossary.md`**, one line per term, like `- FP, Fport = Freeport`. Every term on a line
counts as the same thing for search, so a question about "FP" finds entries that say "Freeport". Run `/kb reload` after
editing.

---

## Costs and limits

- **A typical question** costs 2–4 Haiku calls. The system prompt and earlier tool rounds are cached, and each search
  returns at most 6 entries, not the whole KB.
- **Every night Sonnet reviews the day's work** through Anthropic's half-price batch API: it checks the bot's answers
  against the entries they cited, looks for duplicate queue questions, and finds queued questions the KB already
  answers. Findings go to your maintainer Discord with buttons; nothing changes until you press one.
- **Budget, in dollars,** set in `.env`: **$1 a day** hive-wide, **$0.50 a day** per Discord, and a **$20
  lifetime** stop (set it to the API credit you've bought). Spend is calculated from Anthropic's token counts and
  the model prices in `.env`. A question costs roughly a tenth of a cent on Haiku 5.5, so $20 is well over 10,000
  questions, plus a few cents a night for the review. Check with `/kb usage`.
- **Speed limits:** a 15-second cooldown per user. At most 4 questions think at once, at most 2 from any one Discord,
  and up to 20 wait in line. Past that, people are asked to try again in a minute.
- **When Anthropic is busy,** users are asked to retry in a minute.
- **Queues never drop anything on errors.** A queue the bot can't post in is paused, the Discord is told once, and it
  resumes and catches up by itself when fixed.

---

## Licensing

Copyright © 2026 Swagman.

- **Code:** [AGPL-3.0-or-later](LICENSE).
- **Community KB:** [ODbL 1.0](LICENSE-KB-ODbL.txt). Contributors accept this in the Answer form. Anyone who builds a
  database from the hive's data must share it under ODbL too. Publish exports regularly: open data is the best defense
  against anyone locking it up.
- **Official KB files** keep their own licenses, tagged per file.

