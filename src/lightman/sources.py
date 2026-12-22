"""User-reviewed public queries. No URL or network destination comes from a transcript."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Plain(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"p", "li", "br", "h2", "h3", "div"}:
            self.parts.append("\n")


def plain(raw):
    parser = Plain()
    parser.feed(raw)
    parser.close()
    return " ".join("".join(parser.parts).split())


def fetch(base, params):
    url = base + "?" + urlencode(params)
    req = Request(
        url,
        headers={
            "User-Agent": "LieToMe-Research/0.22 (https://github.com/felipelobomotta-blip/lie-to-me)",
            "Accept": "application/json",
        },
    )
    with build_opener(NoRedirect).open(req, timeout=9) as response:
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("Oversize response")
        return json.loads(data)


def keywords(query):
    if (
        not isinstance(query, str)
        or not 2 <= len(query.strip()) <= 144
        or not re.fullmatch(r"[\w .,'’%()-]+", query)
    ):
        raise ValueError("Use short public search terms only")
    terms = " ".join(query.split())
    if not 1 <= len(terms.split()) <= 16 or not any(x.isalpha() for x in terms):
        raise ValueError("Invalid topic")
    return terms


def words(s):
    stop = set(
        "the and for was are from this that his her with would could which did has have what been when its they were you their about never not into uma das dos nos nas com pelo para que como foi eram por".split()
    )
    return {w for w in re.findall(r"\w+", s.casefold()) if len(w) > 2 and w not in stop}


def passages(body, q):
    units = re.split(r"(?<=[.!?])\s+", body[:65000])
    choices = []
    for i, unit in enumerate(units):
        common = words(unit) & words(q)
        if not common or not 32 <= len(unit) <= 580:
            continue
        excerpt = unit
        if i + 1 < len(units) and len(excerpt) + len(units[i + 1]) < 475:
            excerpt += " " + units[i + 1]
        choices.append((len(common), excerpt))
    return sorted(choices, key=lambda x: -x[0])[:2]


def wikipedia(q, lang, read):
    site = f"https://{lang}.wikipedia.org"
    data = read(
        site + "/w/api.php",
        dict(
            action="query",
            generator="search",
            gsrsearch=q,
            gsrlimit=4,
            prop="extracts|info",
            explaintext=1,
            exchars=3200,
            exlimit=4,
            format="json",
            formatversion=2,
        ),
    )
    for page in data.get("query", {}).get("pages", []):
        title = page["title"]
        if not isinstance(page.get("lastrevid"), int):
            continue
        link = site + "/w/index.php?oldid=" + str(page["lastrevid"])
        yield title, link, page.get("touched", "")[:10], page.get("extract", "")


def factcheck(q, lang, read):
    data = read(
        "https://www.factcheck.org/wp-json/wp/v2/posts",
        dict(
            search=q, per_page=4, orderby="relevance", _fields="link,title,content,date"
        ),
    )
    for item in data:
        link = item["link"]
        u = urlsplit(link)
        if (
            u.scheme != "https"
            or u.netloc != "www.factcheck.org"
            or re.search(r"[\s\\]", link)
        ):
            continue
        yield plain(item["title"]["rendered"]), link, item["date"][:10], plain(
            item["content"]["rendered"]
        )


def lookup(query, language="en", *, read=fetch, claim=None):
    q = keywords(query)
    if language not in ("pt", "en"):
        raise ValueError("Unsupported language")

    if claim is not None and (not isinstance(claim, str) or len(claim) > 500):
        raise ValueError("Invalid statement")

    def documents(base, params):
        if claim is not None and base.endswith("/w/api.php"):
            params.update(exintro=1, exlimit=5, gsrlimit=5)
            params.pop("exchars", None)
        return read(base, params)

    def collect(fn):
        if claim is not None:
            return list(fn(q, language, documents))
        entries = []
        for title, link, stamp, body in fn(q, language, read):
            for hits, excerpt in passages(body, q):
                entries.append(
                    dict(
                        provider=fn.__name__,
                        title=title[:180],
                        source=link,
                        date=stamp,
                        passage=excerpt,
                        hits=hits,
                    )
                )
        return entries

    pool = ThreadPoolExecutor(max_workers=2)
    futures = {fn.__name__: pool.submit(collect, fn) for fn in (factcheck, wikipedia)}
    results = []
    available = {}
    unavailable = []
    for name, future in futures.items():
        try:
            data = future.result(timeout=10)
            if claim is None:
                results.extend(data)
            else:
                available[name] = data
        except (
            TimeoutError,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            RecursionError,
        ):
            unavailable.append(name)
    pool.shutdown(wait=False, cancel_futures=True)
    if claim is not None:
        from .retrieval import rank

        results = rank(available, q, claim)
    else:
        results = sorted(results, key=lambda x: -x["hits"])[:8]
    return dict(
        query=q,
        checked=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        unavailable=unavailable,
        results=results,
    )
