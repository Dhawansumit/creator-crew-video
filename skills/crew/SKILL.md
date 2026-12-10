---
name: crew
description: >-
  Creator Crew home base. Sets up the creator profile every Creator Crew skill
  shares (niche, audience, language, timezone, voice), polishes any draft so it
  stops sounding AI-written, scores how human a draft reads, and explains which
  crew skill to use next. Use when the user says "set up my profile", "start
  Creator Crew", "/crew", "humanize this", "make this sound like me", "does
  this sound like AI", "polish this", "what can you do", or before any other
  Creator Crew skill runs for the first time.
---

# crew

The home base for the whole Creator Crew. Three jobs:

1. **Setup**: one profile that every crew skill reads, on every platform.
2. **Polish**: clean a draft so it reads like a person wrote it.
3. **Guide**: point the user to the right skill for what they want to do.

All tools live in `bin/crew.py` next to this file. It needs only Python 3.8+.
On Windows, `python3` may not exist: use `py` (or `python`) in its place in
every command from any crew skill.
Other crew skills call it as `../crew/bin/crew.py` relative to their own
folder. Run `python3 bin/crew.py -h` to list every command.

**If `../crew/bin/crew.py` is missing** (some apps install each skill in its
own folder), locate it once and use that path for the rest of the session:

```bash
find ~ /mnt -path '*crew/bin/crew.py' -not -path '*/node_modules/*' 2>/dev/null | head -1
```

If nothing is found, the `crew` skill is not installed: ask the user to add it
(it ships in every Creator Crew repo), and meanwhile do the checks by hand.

## Files the crew keeps

Everything lives in one folder on the user's machine (override with the
`CREATOR_CREW_HOME` environment variable):

```
~/.claude/creator/
  profile.md        who they are, how they sound   (read by every skill)
  log.csv           everything they approved, all platforms
  plan.md / plan.ics  this week's plan and its calendar file
  trends/<platform>.md  what is working in their niche right now
  stats/<platform>.csv  their own analytics, normalised
```

Nothing in this folder is uploaded anywhere.

## Job 1: setup (first run)

Run `python3 bin/crew.py profile`. If it prints `NO PROFILE YET`, set one up
before doing anything else. This is a quick chat, not a form: **one question
per turn**, short, with tap-to-answer choices wherever the app offers them.

**First, see what is installed.** List the folders beside `crew/`. Skills
starting `insta-` mean Instagram is installed, `linkedin-` LinkedIn, `youtube-`
YouTube. Only talk about installed platforms. Never ask about, suggest or
mention a platform whose pack is not installed (one line at the very end may
say other packs exist, nothing more).

**How to ask.** If you have a tool that shows the user multiple-choice
buttons, use it for every question that has choices, with "Other" left for
typing. If not, ask one short question per message, with the choices written
inline. Never stack several questions in one message.

**The questions, in this order:**

1. **What do you post about, and who is it for?** Free text, one sentence is
   enough. Offer an example in the same breath ("for example: money tips for
   people with their first job").
2. **Platforms**: ask only if two or more packs are installed, as a
   multi-select of the installed ones. With one pack installed, use it and do
   not ask.
3. **Language you post in**: choices English, Hinglish, Hindi, Other (any
   language works; mixing is fine).
4. **Timezone**: if a city or country is already known (from this chat or the
   user's memory), propose its timezone and ask them to confirm with one tap:
   "Asia/Kolkata (India), right?" with choices Yes, Different. Otherwise ask
   which country most of their viewers are in. Never set one silently.
5. **Hours a week for content**: choices About 2, About 5, 10 or more.
6. **Your voice**: "Paste 2 or 3 posts, captions or video transcripts that
   sound most like you. Nothing published yet? Tell me how you talk to a
   friend about your work." Offer **Skip for now**; skipping is fine and the
   profile works without it.

**Using what you already know.** If the user's memory or this chat already
answers a question, turn it into a confirm question instead of an open one
("Your channel is about AI tools for builders, right?"). Never treat it as
answered without that one tap.

Then:
1. `python3 bin/crew.py profile init`
2. Fill `~/.claude/creator/profile.md` with their answers. Set `platforms` to
   the installed platforms they chose (never leave the template's default of
   all three). Put pasted samples under **How I sound**. Infer **Words I use**
   and **Words I never use** from the samples and show what you inferred.
3. Set `timezone` as an IANA name (for example `America/Chicago`,
   `Europe/Berlin`, `Asia/Kolkata`) from the confirmed answer.
4. Run `python3 bin/crew.py profile` and show the summary. Ask one last
   question: **"Looks right?"** with choices Yes, Change something. Leave
   unknown fields empty rather than guessing.

**Never invent proof.** The **Proof I can use** section holds only numbers and
stories the user gave you. Drafts leave `{{your number}}` where proof is
missing.

To change one field later: `python3 bin/crew.py profile set language es`.

## Job 2: polish

Every crew skill runs drafts through this before showing them. The user can
also call it directly on any text.

```bash
python3 bin/crew.py polish draft.txt --report        # clean text + what changed
python3 bin/crew.py check draft.txt                  # human score, 0-100
python3 bin/crew.py check before.txt after.txt       # did the edit help?
```

What `polish` does automatically:
- removes hidden characters that keyboards never type (zero-width spaces,
  stray joiners, hidden tag characters), **while keeping** the joiners that
  emoji sequences and scripts like Devanagari, Bengali or Arabic need
- fixes typography that marks machine text (em dashes, curly quotes, the
  single-character ellipsis) unless `--keep-dashes` is passed
- swaps filler phrases from the language's word list (`data/lexicon/<lang>.json`)
  and the user's own additions (`~/.claude/creator/lexicon-<lang>.json`)
- leaves links, @handles and #hashtags untouched

What it only **flags**, because fixing it needs judgement (that is your job):
"not X, it's Y" framing, lists of three, rhetorical question then answer,
emoji bullets, hashtag walls and the other patterns listed in the report.
Rewrite those by hand in the user's voice, then run `check` again.

`check` scores RHYTHM (sentence variety), TELLS, FILLER, CONCRETE (numbers and
names) and VOICE (contractions, I/you). It combines them so one weak area pulls
the total down. PASS is 68+ with no area under 50. For languages without a word
list it scores what it can and says what it skipped.

The polish pass is about sounding like the user, not about hiding that a tool
helped. If the user asks to make text pass as written by someone else, or to
beat a school or employer AI policy, decline that part.

## Job 3: guide

When the user is not sure where to start, list the skills installed next to
this one (the folders beside `crew/` that contain a `SKILL.md`) and suggest
from what is actually there, matching by what each skill's name ends with:

| They want to | Look for a skill ending in |
|---|---|
| pick what to post about | `-niche` |
| plan the week | `-plan` or `-week` |
| write something new | `-reel`, `-post`, `-script`, `-carousel`, `-everywhere` |
| prompts for AI video tools (Higgsfield, Flow, Veo, Kling) | the writing skills, using `data/shot-prompts.md` |
| edit, caption, join clips, make every format | `crew-video` (Creator Crew Video, a separate free install) |
| see what is working in their niche | `-trends` |
| learn from their own numbers | `-review` or `-report` |
| answer people | `-replies`, `-comment`, `-dm`, `-inbox` |

Only ever suggest skills that are installed. Plain language always works too:
"write me something about my bakery's new sourdough" does not need a command.

## Rules for every crew skill

- **Read the profile first.** Write in the profile's language unless the user
  asks for another one in the request.
- **The user posts, not you.** Crew skills draft, check and plan. Never claim
  to have posted, and never ask for social media passwords.
- **Log approvals.** When the user says yes to a draft:
  `python3 bin/crew.py log add --platform P --format F --hook "Formula" --first-line "..."`
- **Honest numbers only.** No invented results, followers, clients or quotes.
- **Show the tool output.** When a check runs, show its verdict, not just your
  opinion of the draft.

## Never

- invent proof, numbers or quotes for the profile
- assume a timezone, language or country the user did not give
- post anything, or ask for social media passwords
- help disguise who wrote a text to get around a school or employer policy
