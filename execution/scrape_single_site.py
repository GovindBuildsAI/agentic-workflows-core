"""Fetch one URL and extract its readable text.

    python execution/scrape_single_site.py --url https://example.com
    python execution/scrape_single_site.py --url https://example.com --save out.json

This is the tool referenced by directives/scrape_website.md. It handles one
page — batching across many URLs is the orchestrator's job, so that a single
failure doesn't take down a whole run.
"""

from __future__ import annotations

import argparse
from typing import Any
from urllib.parse import urljoin, urlparse

from common import ExecutionError, emit, env, fail, tmp_path, write_json

# Stripped before text extraction — these carry navigation and markup noise
# that otherwise dominates the extracted text on most sites.
NOISE_TAGS = ("script", "style", "nav", "footer", "header", "aside", "noscript", "form")


def scrape(url: str, max_chars: int = 20000, include_links: bool = False) -> dict[str, Any]:
    import requests
    from bs4 import BeautifulSoup

    if not urlparse(url).scheme:
        url = "https://" + url

    timeout = int(env("SCRAPE_TIMEOUT") or 30)
    headers = {"User-Agent": env("SCRAPE_USER_AGENT") or "Mozilla/5.0"}

    try:
        response = requests.get(url, headers=headers, timeout=timeout)
    except requests.Timeout as exc:
        raise ExecutionError(
            f"{url} did not respond within {timeout}s.", code="timeout"
        ) from exc
    except requests.RequestException as exc:
        raise ExecutionError(f"Could not fetch {url}: {exc}", code="fetch_failed") from exc

    if response.status_code >= 400:
        raise ExecutionError(
            f"{url} returned HTTP {response.status_code}.",
            code=f"http_{response.status_code}",
        )

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(list(NOISE_TAGS)):
        tag.decompose()

    text = "\n".join(
        line.strip() for line in soup.get_text("\n").splitlines() if line.strip()
    )

    description = soup.find("meta", attrs={"name": "description"})

    result: dict[str, Any] = {
        "url": response.url,
        "status": response.status_code,
        "title": soup.title.get_text(strip=True) if soup.title else None,
        "description": description.get("content") if description else None,
        "text": text[:max_chars],
        "truncated": len(text) > max_chars,
        "char_count": len(text),
    }

    if include_links:
        seen: dict[str, str] = {}
        for anchor in soup.find_all("a", href=True):
            href = urljoin(response.url, anchor["href"])
            if href.startswith("http") and href not in seen:
                seen[href] = anchor.get_text(strip=True)
        result["links"] = [{"url": u, "text": t} for u, t in seen.items()]

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--max-chars", type=int, default=20000)
    parser.add_argument("--include-links", action="store_true")
    parser.add_argument(
        "--save",
        nargs="?",
        const="",
        help="Write the full result under .tmp/scrapes/ (optionally a filename)",
    )
    args = parser.parse_args()

    try:
        result = scrape(args.url, args.max_chars, args.include_links)
    except ExecutionError as exc:
        fail(str(exc), code=exc.code)

    if args.save is not None:
        name = args.save or f"{urlparse(result['url']).netloc}.json"
        result["saved_to"] = str(write_json(tmp_path("scrapes", name), result))

    emit(result)


if __name__ == "__main__":
    main()
