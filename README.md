# Fashion Finder

Finds a specific archive fashion piece for sale across resale sites, starting from photos.
First look: the Dior Fall/Winter 2003 kimono bomber by John Galliano.

## How it works

1. **Collect.** A headless browser opens the public search pages of Vestiaire Collective, Grailed, 1stDibs,
   The RealReal, Vinted, Poshmark, eBay, Mercari Japan, Yahoo Auctions Japan and Rakuma, using the look's
   search terms in English, French, Italian and Japanese (`finder/sources.py`).
2. **Fast net.** Every listing photo has its background removed and gets a DINOv2 image fingerprint,
   compared against the look's reference photos (`finder/match.py`). In testing this ranked the runway shots
   above every red-jacket decoy.
3. **Detail check.** The 20 closest go to Google Gemini with the look's checklist, which sorts them into
   exact match / same collection / lookalike / not it (`finder/judge.py`).
4. **Save and alert.** Results are kept in a private Hugging Face dataset and shown on the web page.
   The daily run can send a Telegram message when something new turns up.

Run it two ways: the **Search now** button on the web page, or the **Daily search** that runs every morning
(GitHub Actions, `.github/workflows/daily.yml`).

## Adding a look

Make a folder in `looks/` with a few clear photos of the piece (runway, resale, editorial) and a `look.json`
copied from `looks/dior-fw03-kimono-bomber/look.json`, then edit its name, checklist and search terms.

## Secrets (GitHub repo > Settings > Secrets and variables > Actions)

| Name | What for | Needed |
|---|---|---|
| `HF_TOKEN` | Hugging Face write token: hosts the page and stores results | Yes |
| `FFPASSWORD` | Password for the web page (username `ari`) | Yes |
| `GH_READ_TOKEN` | Read-only GitHub token so the public page can build without showing the code | Yes |
| `GEMINI_API_KEY` | Google AI Studio key: the detail check | Recommended |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Daily alerts | Optional |

## Limits

- Sites change their pages and some block automated visitors (eBay showed a bot check in testing).
  A blocked site is skipped and noted in the progress log; it never stops the search.
- Instagram, private sales and sold listings aren't reachable.
- Searching is kept slow and low-volume, for personal use.
