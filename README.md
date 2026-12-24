# Fake ad monitor (demo)

Finds search ads pretending to be a brand, using an AI that runs on your own computer. Every brand, advertiser, ad and website in the demo is invented.

## Run it

1. In one Terminal window, run `./start_model.sh`. The first run downloads about 10 GB to `~/models/imajev`.
2. In a second window, run:

   ```bash
   python3 monitor.py --set first --score
   python3 monitor.py --set fresh --score
   python3 lost_traffic.py
   ```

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

## What it doesn't do yet

- **Collect live ads.** Real use needs a permitted source of ads and landing pages.
- **See hidden pages.** Scammers may show a reviewer a harmless page and a customer a different one.
- **Read other languages.** The model is English only.
