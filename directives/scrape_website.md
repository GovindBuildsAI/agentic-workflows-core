# Directive: Scrape a website

## Goal

Turn one or more URLs into structured text that later steps (summarizing,
enriching, writing to a Sheet) can work from.

## Inputs

| Input | Required | Notes |
|---|---|---|
| `url` | yes | One URL, or a list. Scheme is optional — the script adds `https://`. |
| `max_chars` | no | Cap on extracted text per page. Default 20000. |
| `include_links` | no | Also return outbound links, for crawling one level deeper. |

## Tools

`execution/scrape_single_site.py` — one page per invocation, by design. Loop
over URLs at this layer so one bad page doesn't abort the batch.

```bash
python execution/scrape_single_site.py --url example.com --save
python execution/scrape_single_site.py --url example.com --include-links --max-chars 40000
```

## Steps

1. Normalize the input into a list of URLs.
2. Run the script once per URL. Pass `--save` when downstream steps need the
   full text; the JSON on stdout is enough for quick checks.
3. Collect results, keeping failures separate from successes.
4. Report: how many succeeded, and for each failure, the URL and `error_code`.

## Output

- Per-page JSON under `.tmp/scrapes/<domain>.json` when `--save` is passed.
- Everything in `.tmp/` is disposable — regenerate rather than back it up.

## Edge cases

- **`timeout`** — the site was slow, not necessarily down. Retry once; raise
  `SCRAPE_TIMEOUT` in `.env` if a specific site needs it consistently.
- **`http_403` / `http_429`** — bot protection or rate limiting. Do not hammer
  it. Space out requests; if it persists, report the URL as unscrapeable rather
  than working around the block.
- **`truncated: true`** — text was cut at `max_chars`. Raise the cap only if the
  content you need is actually further down the page.
- **Empty `text` with status 200** — the page renders client-side. This script
  does not run JavaScript; report it rather than retrying, and note the site
  here so the next run doesn't rediscover it.

## Learnings

_(Append dated notes as you learn each site's behavior.)_
