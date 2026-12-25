# Fake ad monitor (demo)

People search for a brand, and a scammer pays for an ad that looks like it. This tool collects ads that use your brand's name from public ad libraries, once a day if you like, and sorts them into three groups:

- **Likely fake:** with a draft report ready for someone to send.
- **Needs a person:** the tool isn't sure.
- **Left alone:** reviews, news, competitors and your own ads.

It never reports anything itself. Every brand, advertiser, ad and website in the demo is invented, apart from the [real examples](#real-examples) below.

![The review desk: a list of ads on the left, and on the right one ad the AI rates 90% likely to be pretending, with its landing page](docs/review.png)

## Why marketing should care

Fake ads put customers at risk, and they can also take clicks from the brand's own campaigns. Both show up on the same searches, so someone looking for the brand can click the fake instead of the real ad. That can make brand campaigns look weaker than they are, with nothing in the ad reports to say why.

This demo doesn't measure that effect. The [calculator](#lost-traffic) below gives a rough way to size it.

## Real examples

These three ads were in Google's public [Ads Transparency Center](https://adstransparency.google.com/) on December 24, 2026. They use the name of Kraken, a crypto exchange, and **look like impersonation**:

- They show a real kraken.com address, but they're listed under individuals' names. Most ads for kraken.com there are listed under Kraken's company, Payward Inc.
- They push people to call a support number. Kraken [doesn't publish one](https://support.kraken.com/articles/115013099227-how-to-contact-kraken-phone-support), and says to treat any you find online as possible phishing.

That isn't proof. We didn't click them, Google doesn't show where they lead, and an affiliate or agency could be behind them. The names are covered for that reason. This project isn't connected to Kraken.

![A search ad titled "Kraken Support Number - Reach Kraken by Phone", showing support.kraken.com, last shown December 24, 2026](docs/real_ad_1.png)

![A search ad titled "Official Number - Kraken Support Number", showing support.kraken.com, last shown December 22, 2026](docs/real_ad_2.png)

![A search ad titled "Kraken.com - 24/7 Support", showing www.kraken.com, with links reading "Kraken.com phone number" and "Press Call Us Now"](docs/real_ad_3.png)

The third was last shown on December 16, 2026.

**Checking the address isn't enough, because the address can be real.** The first version of this tool would have left all three alone. It now also checks who paid for the ad, and sends all three to a person.

## How it works

Each ad goes through these steps in order, and stops at the first one that settles it.

| Step | What it checks | Result |
|---|---|---|
| 1. Your real sites | Does the ad go to one of your official websites, and is the advertiser on your approved list? | Left alone if both are true. If only the advertiser is unknown, a person checks it |
| 2. False address | Does it show your address but go somewhere else? | Likely fake |
| 3. Known sites | Does it go to a partner, affiliate or competitor you've listed? | Left alone |
| 4. Near-copy | Is the address within two typos of yours, on a page that uses your name and asks for a password, 2FA code, recovery phrase or similar? | Likely fake |
| 5. Local AI | Is the ad or its page pretending to be you? | Any of the three |

Steps 1 to 4 are plain code. Only what's left reaches the AI.

**Example.** An ad says "Sample Exchange Help" and goes to `care-line.example`. That isn't an official site, a known site or a near-copy, so the rules can't settle it. The AI looks at a screenshot of the page, sees "Sample Exchange Support" and "our agent will connect to your computer", and rates it 90% likely to be pretending. It goes to "Likely fake" with a draft report.

### Why check who paid for the ad?

An ad can show your real address and still not be yours. For example, someone can run a "support number" ad under your name to get your customers on the phone. Ad libraries usually show the address and the advertiser, but not where a click ends up, so the advertiser may be the only clue. An unknown advertiser isn't proof of a scam, because it could be an affiliate or a new agency, so a person decides.

### Isn't a list of real sites enough?

It does the first pass, but "not our site" doesn't mean "scam". Competitors, affiliates, review sites, news stories and unrelated companies with a similar name can all show up on the same search. Report all of those and you'd be reporting honest businesses, maybe including your own partners.

### What the AI adds, and when to skip it

The AI, [imajev-4b](https://huggingface.co/mohit67890/imajev-4b), runs on your own computer. It doesn't write text. It answers two set questions with a probability:

1. Is this ad pretending to be the brand?
2. What kind of ad is it: sign-in theft, fake support, a fake giveaway, a fake app, a fake partner, or openly someone else?

At 80% or more it's likely fake, and at 20% or less it's left alone. An ad goes to a person if it lands in between, if the two answers disagree, if the AI can't tell, or if anything breaks.

**If you only see a few unknown ads a day, you don't need the AI.** Run it with `--rules-only` and have a person check the rest. The AI helps when there are too many to read.

## Result

| 54 invented ads | Decided correctly | Left for a person | Wrong |
|---|---|---|---|
| Fixed rules only | 10 | 44 | 0 |
| Fixed rules plus the local AI | 30 | 24 | 0 |

- **Good at clearing honest ads.** 22 of 28 were cleared, 17 of them by the AI.
- **Weak at confirming fakes.** Of 26 fakes, rules caught 5, the AI caught 3, and 18 went to a person. None were marked fine.
- **The second question matters.** Two fakes scored under 20% on "is it pretending?" and would have been let through. They went to a person because the AI also labelled them as scams.
- **Fast enough on a laptop.** About 1.4 seconds per AI check on an M3 Max MacBook Pro, with no per-check fee.

Each set was run once, with the ads, answers and cut-offs fixed beforehand. Both sets are small and hand-written, so this is a demo result, not proof of real-world accuracy. A second run gave the same decision on every ad. The raw answers are in `results/`.

![Bars showing 44 ads left for a person with rules only and 24 with the AI, and the list of ads sent to a person](docs/score.png)

The approved advertiser check was added after these runs. The sample brand's list has its own company and the two agencies in these sets, and all 54 decisions stayed the same.

That check has its own 8 invented ads, written to test the rule rather than to measure accuracy. Four fakes and one honest affiliate showed the official address with an unapproved advertiser, and all five went to a person. Before the check, all five would have been left alone.

An ad the AI wasn't sure about:

![A fake desktop app ad sent to a person because the AI's two answers disagree](docs/person.png)

## Install it with an AI agent

Paste this into a coding agent that can run commands on your Mac, such as Claude Code:

> Install https://github.com/danielhyr/fake-ad-monitor for me. Follow the "Steps for the agent" section of its README.

### Steps for the agent

Run each step, check the result, and stop to tell the user if a check fails.

**Rules**

- Ask before the 10 GB model download, before turning on the schedule, and before replacing any existing file.
- Never click a collected ad, open its website, or report it to a platform.
- If an ad library blocks the script or asks for a human check, stop and say so. Don't try to get around it.
- Don't commit `runs/`, `found_ads.json`, `my_ads.json`, `meta_token.txt` or the user's own `brand.json` to a public repo.

**1. Check the computer.** The full setup needs a Mac with Apple silicon, Python 3.11 to 3.13, Google Chrome, and about 10 GB free.

```bash
uname -sm                                # expect: Darwin arm64
command -v python3.13 python3.12 python3.11   # expect: at least one path
ls -d "/Applications/Google Chrome.app"
df -h ~
```

If only Python is missing, offer `brew install python@3.12`. On other computers, stop after step 3: the rules work, but the AI and the schedule don't.

**2. Download and set up.** Use the home folder, because macOS blocks scheduled scripts from Documents, Desktop and Downloads.

```bash
cd ~ && git clone https://github.com/danielhyr/fake-ad-monitor && cd fake-ad-monitor
PY=$(command -v python3.13 || command -v python3.12 || command -v python3.11)
"$PY" -m venv .venv && .venv/bin/pip install playwright
```

Don't run `playwright install`. The script uses the Chrome that's already there.

**3. Check the code and the rules.**

```bash
.venv/bin/python -W ignore -m unittest test_collect test_watch test_monitor   # expect: OK
.venv/bin/python monitor.py --set advertisers --rules-only --score           # expect: 1 likely fake, 5 for a person, 2 left alone
```

**4. Install the AI.** Ask first. This runs until it's stopped, so start it in the background. The first run can take a while.

```bash
nohup bash start_model.sh > model.log 2>&1 & echo $! > /tmp/fake-ad-model.pid
curl -s http://127.0.0.1:8765/v1/models      # repeat until it answers; if it doesn't, read model.log
.venv/bin/python monitor.py --set fresh --score --out /tmp/fake-ad-test
```

Expect no `missed` and no `false alarms` lines. Then stop the server you started: `kill $(cat /tmp/fake-ad-model.pid)`. `watch.py` starts and stops it by itself from now on.

**5. Set up the brand.** Ask the user for each of these, then write `brand.json` as shown in [Use it on your own brand](#use-it-on-your-own-brand). Don't guess the approved advertisers.

- The brand's name and its official websites.
- The company, agency and affiliate names that are allowed to run its ads, as the ad platform shows them.
- Partner, affiliate or competitor sites to leave alone. This can be empty.
- Three to five searches, such as the brand's name with "login" or "support".

**6. Run it once.** The first run can take 30 minutes or more for a brand with many ads, so run it in the background and wait.

```bash
.venv/bin/python watch.py
```

Read the summary it prints. Tell the user how many ads need a look, where `report.html` is, and any line that says the check wasn't complete. "Needs a person" doesn't mean an ad is fake. If one advertiser has many flagged ads, ask whether it's their agency and should be in `advertisers`.

**7. Offer the schedule.** Turn it on only if the user says yes, at the time they choose:

```bash
.venv/bin/python watch.py --daily 10:00
launchctl print gui/$(id -u)/fake-ad-monitor | head -3    # expect: details of the job, not an error
```

To undo it, run `.venv/bin/python watch.py --off`. To remove everything, turn the schedule off, then ask before deleting `~/fake-ad-monitor` and `~/models/imajev`.

## Try the demo

You need Python 3. With no AI and nothing to install:

```bash
git clone https://github.com/danielhyr/fake-ad-monitor
cd fake-ad-monitor
python3 monitor.py --set fresh --rules-only --score
python3 monitor.py --set advertisers --rules-only --score
```

To add the AI, you need a Mac with Apple silicon, Python 3.11 to 3.13 and about 10 GB of disk space. It was tested on an M3 Max with 64 GB of memory.

1. In one Terminal window, run `bash start_model.sh`. The first run downloads the model to `~/models/imajev`. Leave the window open.
2. Wait until <http://127.0.0.1:8765/v1/models> opens in your browser. After the first run, that takes about 15 seconds. Then open a second window in the same folder and run:

   ```bash
   python3 monitor.py --set first --score
   python3 monitor.py --set fresh --score
   ```

3. Run `python3 build_page.py`, then open `page/index.html` to see the page in the screenshots.

`first` and `fresh` are two sets of invented ads with known answers, 24 and 30 ads. `--score` compares the results with those answers, which the AI never sees. Your run replaces the saved files in `results/`, so add `--out some-folder` to keep them. `fresh` was written before the model was ever run.

## Use it on your own brand

**1. Describe your brand** in `brand.json`:

```json
{
 "name": "Your Brand",
 "domains": ["yourbrand.com"],
 "advertisers": ["Your Brand Inc", "Your Ad Agency"],
 "known_sites": ["your-affiliate.com", "a-competitor.com"],
 "searches": ["your brand", "your brand login", "your brand support"],
 "model_url": "http://127.0.0.1:8765/v1/systemone"
}
```

For `advertisers`, use the names the ad platform shows for your own accounts, agencies and approved affiliates. Capitals and punctuation don't matter, but the rest must match. If you leave it out, every ad that goes to your site goes to a person.

Subdomains are included, so `yourbrand.com` also covers `help.yourbrand.com`. Everything on a known site is left alone, so don't list places where anyone can make a page, such as free website builders.

**2. Run the whole check:**

```bash
python3 -m venv .venv && .venv/bin/pip install playwright
.venv/bin/python watch.py
```

The first run takes a while (about 27 minutes in our test of a brand with 1,200 Google ads). Later runs only open new ads, and the next one took 2 minutes.

It collects ads, checks the ones it hasn't seen before, and opens a report if any need a look. Playwright drives your installed Google Chrome, in a separate signed-out window. If imajev isn't running, the script starts it and stops it afterwards. Run `bash start_model.sh` once first, so the 10 GB download is out of the way.

**3. Run it every day** (Mac only):

```bash
.venv/bin/python watch.py --daily 10:00
```

You get a notification after each run. Use `--weekly 10:00` for Mondays only, and `--off` to stop. Daily is better, because some scam ads run for less than a day. If the Mac is asleep at that time, the check runs when it wakes. macOS blocks scheduled scripts from Documents, Desktop and Downloads, so keep this folder somewhere else, such as your home folder.

Each run is saved in `runs/`, with the ads, pictures of the Google ones and the decisions, because ads can disappear.

**4. Work through the report.** Start with "Needs a person", then check each "Likely fake" before you send its draft report to the ad platform. If an honest site keeps coming up, add it to `known_sites`. If an honest advertiser does, add it to `advertisers`.

## Where the ads come from

| Source | How | What it covers |
|---|---|---|
| Google | A script reads the public [Ads Transparency Center](https://adstransparency.google.com/) page, slowly | Ads listed under your official sites, anywhere in the world. Not lookalike sites, and not where an ad really goes. Image and video ads are saved as pictures, because the script can't read their words, and a video's picture is sometimes blank |
| Bing | Microsoft's official [Ad Library API](https://learn.microsoft.com/en-us/advertising/guides/ad-library-api?view=bingads-13), no account needed | Ads shown in Europe that match your `searches`, with where they really go |
| Facebook and Instagram | Meta's official [Ad Library API](https://www.facebook.com/ads/library/api/). **Not tested with a real token yet** | Ads shown in the EU or UK that match your `searches` |
| TikTok | Not checked. Its library asks for a human check, and its API needs an approved application | |

- **Meta needs a token.** Its rules [don't allow scripts](https://developers.facebook.com/documentation/development/terms-and-policies/automated-data-collection) on the library website. To use the API, confirm your identity with Meta, create a developer app and save its access token in `meta_token.txt`. That file is never uploaded.
- **Gaps are reported.** If a source blocks the script or returns nothing, the notification and report say the check isn't complete. The script never tries to get around a block or a human check.
- **Check the terms before using this at work.** Google's [ad library terms](https://adstransparency.google.com/terms) allow searching it for your organization's own research, but have your legal team confirm that covers a daily script.

## Check a list of ads you already have

**1. Put the ads in a file.** Copy `my_ads.example.json` to `my_ads.json` and add one entry per ad:

| Field | What to put | Needed? |
|---|---|---|
| `headline` | The ad's headline | Yes |
| `shown_domain` | The address the ad shows | Yes |
| `final_domain` | Where you actually end up. If you only have an ad library entry, repeat the address it shows | Yes |
| `text` | The ad's description | Helps |
| `advertiser` | Who paid for it | Yes, for ads that show your address |
| `page_text` | The words on the landing page | Helps a lot |
| `screenshot` | File name of a PNG saved in `pages/` | Optional |

Without `page_text` or a screenshot, the AI has only the ad to go on. Don't open a suspicious page on your everyday computer.

**2. Run it:**

```bash
python3 monitor.py --ads my_ads.json
```

Add `--rules-only` to skip the AI. If the AI isn't running, every ad it should have judged goes to a person, with a note saying the AI can't be reached.

**3. Work through the review list** in `results/my_ads_imajev.md`.

## What a team would need to run it for real

- **Wider sources.** The free libraries leave out lookalike sites on Google and most ads outside Europe on the others. None of them save landing pages.
- **An owner.** Someone, probably in fraud or legal, has to review the list each day and send the reports.
- **A test on real ads.** Use past scams and honest ads your team has labelled, and set the cut-offs from those.
- **Checks from different places.** Scammers may show a reviewer a harmless page and a customer a different one.
- **Other languages.** The model is English only.

## Lost traffic

`python3 lost_traffic.py` turns six numbers in `lost_traffic.json` into a low, middle and high estimate: brand searches, how often a fake shows, how many people click it, how many were new customers, how many would have funded an account, and what an account is worth. **All six are invented**, so replace them before quoting a result.

![Calculator with six inputs and the clicks and accounts lost](docs/traffic.png)

## Files

| File | What it does |
|---|---|
| `watch.py` | The whole check, by hand or on a schedule |
| `collect.py` | Finds the ads |
| `monitor.py` | The rules, the AI questions and the review list |
| `brand.json` | Your brand, official sites, approved advertisers, known sites and search words |
| `my_ads.example.json` | Two example ads to copy |
| `start_model.sh` | Installs and runs the AI |
| `lost_traffic.py` | The estimate |
| `build_page.py` | Builds the demo page |
| `make_ads.py` | Writes the demo ads and their answers |
| `test_*.py` | Check the code, not how good the AI is |
