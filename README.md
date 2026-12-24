# Fake ad monitor (demo)

Finds search ads pretending to be a brand, using an AI that runs on your own computer. Every brand, advertiser, ad and website in the demo is invented.

## Why marketing should care

Fake ads put customers at risk, and they can also take clicks from the brand's own campaigns. Both show up on the same searches, so someone looking for the brand can click the fake instead of the real ad. That can make brand campaigns look weaker than they are, with nothing in the ad reports to say why.

This demo doesn't measure that effect. The calculator below gives a rough way to size it.

![The review desk: a list of ads on the left, and on the right one ad the AI rates 90% likely to be pretending, with its landing page](docs/review.png)

## Result

| 54 invented ads | Decided correctly | Left for a person | Wrong |
|---|---|---|---|
| Fixed rules only | 10 | 44 | 0 |
| Fixed rules plus the local AI | 30 | 24 | 0 |

- **Good at clearing honest ads.** 22 of 28 were cleared, 17 of them by the AI.
- **Weak at confirming fakes.** Of 26 fakes, rules caught 5, the AI caught 3, and 18 went to a person. None were marked fine.
- **The second question matters.** Two fakes scored under 20% on "is it pretending?" and would have been let through. They went to a person because the AI also labelled them as scams.
- **Fast enough on a laptop.** About 1.4 seconds per AI check on an M3 Max MacBook Pro, with no per-check fee.

Each set was run once, with the ads, answers and cut-offs fixed beforehand. The raw answers are in `results/`.

![Bars showing 44 ads left for a person with rules only and 24 with the AI, and the list of ads sent to a person](docs/score.png)

An ad the AI wasn't sure about:

![A fake desktop app ad sent to a person because the AI's two answers disagree](docs/person.png)

## Run it

1. In one Terminal window, run `./start_model.sh`. The first run downloads about 10 GB to `~/models/imajev`.
2. In a second window, run:

   ```bash
   python3 monitor.py --set first --score
   python3 monitor.py --set fresh --score
   python3 lost_traffic.py
   ```

`python3 build_page.py` turns the results into the page in the screenshots, `page/index.html`.

Add `--rules-only` to see what the fixed rules do with no AI. `python3 test_monitor.py` checks the plumbing.

## How it decides

1. **Fixed rules** settle the certain cases: official websites, ads that show the real address but go elsewhere, and near-copies of the address that ask for logins.
2. **The local AI**, [imajev-4b](https://huggingface.co/mohit67890/imajev-4b), answers two questions about the rest: is this ad pretending to be the brand, and what kind of ad is it? It gives a probability for each answer instead of writing text. It can also read a screenshot of the landing page.
3. **A person** gets anything between 20% and 80%, anything the AI can't tell, any case where its two answers disagree, and any error. A person also sends every report.

The cut-offs were set before the model was run.

## The two ad sets

- `first`: the original 24 ads, 11 fake and 13 fine.
- `fresh`: 30 more, 15 fake and 15 fine, written before the model was run. Four can only be judged from a screenshot.

The AI never sees the answer files. Both sets are small and hand-written, so treat a score as a demo result, not proof of real-world accuracy.

## Lost traffic

`lost_traffic.py` turns six inputs in `lost_traffic.json` into a low, middle and high estimate. All six are invented. The monitor can measure how often a fake shows up; the rest have to come from the company's own data.

![Calculator with six inputs and the clicks and accounts lost](docs/traffic.png)

## What it doesn't do yet

- **Collect live ads.** Real use needs a permitted source of ads and landing pages.
- **See hidden pages.** Scammers may show a reviewer a harmless page and a customer a different one.
- **Read other languages.** The model is English only.
