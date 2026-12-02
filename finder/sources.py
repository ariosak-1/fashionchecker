"""Where the finder looks. Each site is a search-URL template plus a pattern
that recognises its listing links. A real (headless) browser opens the public
search page, waits for listings to load, and reads every listing link that has
a photo. No logins, slow and polite: one page per query, a pause between.
"""
import asyncio
import urllib.parse
from dataclasses import dataclass, asdict

from playwright.async_api import async_playwright


@dataclass
class Listing:
    source: str
    url: str
    title: str
    image_url: str
    price: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class Site:
    name: str
    search_url: str  # {q} is replaced by the encoded query
    link_pattern: str  # regex a listing's href must match
    languages: tuple = ("en",)
    scrolls: int = 3


SITES = [
    # Site("Vestiaire Collective", "https://www.vestiairecollective.com/search/?q={q}", r"vestiairecollective\.com/.+-\d+\.shtml", ("en", "fr", "it")),  # blocks automated visitors
    # Site("Grailed", "https://www.grailed.com/shop?query={q}", r"grailed\.com/listings/\d+", ("en",)),  # blocks automated visitors
    # Site("1stDibs", "https://www.1stdibs.com/search/?q={q}", r"1stdibs\.com/fashion/.+/id-v_\d+", ("en",)),  # blocks automated visitors
    # Site("The RealReal", "https://www.therealreal.com/products?keywords={q}", r"therealreal\.com/products/.+", ("en",)),  # blocks automated visitors
    # Site("Vinted", "https://www.vinted.com/catalog?search_text={q}", r"vinted\.[a-z.]+/items/\d+", ("en", "fr", "it")),  # blocks automated visitors
    Site("Poshmark", "https://poshmark.com/search?query={q}", r"poshmark\.com/listing/.+", ("en",)),
    # Site("eBay", "https://www.ebay.com/sch/i.html?_nkw={q}", r"ebay\.com/itm/\d+", ("en",)),  # blocks automated visitors
    Site("Mercari Japan", "https://jp.mercari.com/search?keyword={q}", r"jp\.mercari\.com/(item|shops/product)/\w+", ("ja",)),
    Site("Yahoo Auctions JP", "https://auctions.yahoo.co.jp/search/search?p={q}", r"auctions?\.yahoo\.co\.jp/jp/auction/\w+|page\.auctions\.yahoo\.co\.jp/jp/auction/\w+", ("ja",)),
    Site("Rakuten Rakuma", "https://fril.jp/s?query={q}", r"item\.fril\.jp/\w+", ("ja",)),
]

# Reads every link with an image on the page. Titles come from the card text or
# the image's alt text; price is the first thing that looks like money.
EXTRACT_JS = r"""
(pattern) => {
  const re = new RegExp(pattern);
  const out = new Map();
  for (const a of document.querySelectorAll('a[href]')) {
    const href = a.href.split('?')[0];
    if (!re.test(href) || out.has(href)) continue;
    const img = a.querySelector('img') || a.closest('li,article,div')?.querySelector('img');
    if (!img) continue;
    let src = img.currentSrc || img.src || '';
    if (!src || src.startsWith('data:')) {
      const ss = img.getAttribute('srcset') || img.getAttribute('data-src') || '';
      src = ss.split(',').pop().trim().split(' ')[0];
    }
    if (!src || src.startsWith('data:')) continue;
    const text = (a.innerText || '').replace(/\s+/g, ' ').trim();
    const price = (text.match(/([$£€¥]|US\$)\s?[\d,.]+|[\d,.]+\s?(円|€)/) || [''])[0];
    out.set(href, {url: href, image_url: new URL(src, location.href).href,
                   title: (text || img.alt || '').slice(0, 160), price});
  }
  return [...out.values()];
}
"""


async def _search_site(ctx, site: Site, query: str, log) -> list[Listing]:
    url = site.search_url.format(q=urllib.parse.quote(query))
    page = await ctx.new_page()
    try:
        await page.goto(url, timeout=45000, wait_until="domcontentloaded")
        await page.wait_for_timeout(3500)
        for _ in range(site.scrolls):  # load lazy images further down
            await page.mouse.wheel(0, 2500)
            await page.wait_for_timeout(1200)
        rows = await page.evaluate(EXTRACT_JS, site.link_pattern)
        note = "" if rows else f" (page title: {(await page.title())[:60]!r})"
        log(f"{site.name} · “{query}”: {len(rows)} listings{note}")
        return [Listing(source=site.name, **r) for r in rows]
    except Exception as e:  # one site failing never stops the search
        log(f"{site.name} · “{query}”: skipped ({type(e).__name__})")
        return []
    finally:
        await page.close()


async def collect(queries: dict, log=print, sites=None, pause=2.0) -> list[Listing]:
    """queries: {"en": [...], "ja": [...]} from a look.json."""
    sites = sites or SITES
    found: dict[str, Listing] = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox"])
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            viewport={"width": 1280, "height": 2000},
            locale="en-US",
        )
        for site in sites:
            for lang in site.languages:
                for q in queries.get(lang, []):
                    for item in await _search_site(ctx, site, q, log):
                        found.setdefault(item.url, item)
                    await asyncio.sleep(pause)
        await browser.close()
    return list(found.values())


def collect_sync(queries, log=print, sites=None):
    return asyncio.run(collect(queries, log=log, sites=sites))

