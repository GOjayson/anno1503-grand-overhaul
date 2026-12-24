"""Build the native Help index and articles from the checked installation profile.

History Edition loads the second table cell from Languages/<pack>/Help/*.htm.
The first cell is an internal key. Links use Word's .doc suffix even though
the game reads .htm files. Never distribute, or modify in place, the originals.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha1, sha256
from html import escape, unescape
from itertools import pairwise
from pathlib import Path
import re
import unicodedata

from . import help_baselines, help_food, help_navy, help_topics, vanilla
from .filesystem import safe_child
from .food_locales import _LABELS


# Add module links to the existing Help article, so the index, history and
# context help all use topics known to the original viewer.
_FOOD = {
    "Eng": ("Household diets", "Tavern drinks"),
    "Fra": ("Alimentation des foyers", "Boissons de la taverne"),
    "Ger": ("Ernährung der Haushalte", "Getränke im Wirtshaus"),
    "Ita": ("Dieta delle famiglie", "Bevande della taverna"),
    "Nl": ("Voeding per huishouden", "Dranken in de taveerne"),
    "Spa": ("Dieta de los hogares", "Bebidas de la taberna"),
}
_STALLS = ("nahrungsstand", "schmuckstand", "weinstand")
# Other original articles with links to the renamed markets.
_RELATED = ("Saline", "Goldschmied", "Schmuck", "Wein", "Weingut")
# Two Dutch retail links miss their target even with the original recipes.
# Preserve the existing label and all surrounding markup.
_DUTCH_LINKS = {
    "IH_Waffefehlt": (b'href="H_Waffefehlt_wie.doc"', b'href="IH_Waffefehlt_wie.doc"'),
    "Baeckerei": (b'href="GB_Nahrungsstand.doc"', b'href="Nahrungsstand.doc"'),
}
# Old coin amount, actual coin amount, wood in the following row.
# Both Classic and Add-on use the same prices with and without Food.
_PRICE_CORRECTIONS = {"fischerhuette": ("80", "180", "6"),   # Anlagen 810
                      "goldschmied": ("400", "300", "7")}   # Anlagen 1039
_CELL = re.compile(r"<td\b[^>]*>(.*?)</td\s*>", re.I | re.S)
_BLOCK = re.compile(r"<(p|h[1-6])\b[^>]*>(.*?)</\1\s*>", re.I | re.S)
_IMAGE = re.compile(r"(?:<!\[if !vml\]>\s*)?<img\b[^>]*>(?:\s*<!\[endif\]>)?", re.I)
_STALL_LINK = re.compile(
    r'<a\b[^>]*?\bhref\s*=\s*["\']?(?:gb_)?(nahrungsstand|schmuckstand|weinstand)\.doc\b[^>]*>.*?</a>',
    re.I | re.S,
)
_LINK = re.compile(r"\[([a-zA-Z0-9_-]+)\|([^\[\]|]+)\]")
_SCOUT_LINK = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*["']?scout\.doc\b[^>]*>.*?</a>""", re.I | re.S)
_HELP_PATH = re.compile(r"Languages/[^/]+/Help/[^/]+\.htm", re.I)
_EOL = "\r\n  "


@dataclass(frozen=True)
class Article:
    name: str
    before: bytes
    after: bytes

    def fingerprint(self) -> dict:
        return dict(before_size=len(self.before), before_sha256=sha256(self.before).hexdigest(),
                    after_size=len(self.after), after_sha256=sha256(self.after).hexdigest(), offset=None)


def _text(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]*>", "", markup)).split())


def _link(stem: str, label: str) -> str:
    return f'<a href="{stem}.doc">{escape(label, quote=False)}</a>'


def _paragraph(line: str) -> str:
    # Translations contain only text and [stem|label] links, never raw HTML.
    out = []
    pos = 0
    for match in _LINK.finditer(line):
        out.extend((escape(line[pos:match.start()], quote=False), _link(*match.groups())))
        pos = match.end()
    out.append(escape(line[pos:], quote=False))
    body = "".join(out)
    if "[" in body or "]" in body:
        raise ValueError("Malformed link in an in-game help paragraph.")
    return "<p>" + body + "</p>"


def _sort_key(label: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", label.casefold())
                   if not unicodedata.combining(c))


def _index(cell: str, links: dict[str, str]) -> str:
    """Insert new terms alphabetically without reordering the stock entries."""
    # Renamed markets can move to a different letter, e.g. Sieradenkraam
    # becomes Juwelenkraam. Reinsert those three entries with the new terms.
    if "Nahrungsstand" in links.values():
        cell = _BLOCK.sub(lambda m: "" if _STALL_LINK.search(m[2]) else m[0], cell)
    blocks = [(block.start(), _sort_key(_text(block[2]))) for block in _BLOCK.finditer(cell)]
    if not any(label for _, label in blocks):
        raise ValueError("Missing original in-game help index.")
    labels = {label for _, label in blocks}
    inserts = {}
    for label, stem in sorted(links.items(), key=lambda item: _sort_key(item[0])):
        key = _sort_key(label)
        if key in labels:
            continue
        at = next((pos for pos, term in blocks if term > key), len(cell.rstrip()))
        inserts.setdefault(at, []).append("<p>" + _link(stem, label) + "</p>" + _EOL)
        labels.add(key)
    for at in sorted(inserts, reverse=True):
        cell = cell[:at] + "".join(inserts[at]) + cell[at:]
    return cell


def _correct_price(stem: str, cell: str) -> str:
    """Keep translated cost labels, markup and any already correct price."""
    old, new, wood = _PRICE_CORRECTIONS[stem]
    for row, material in pairwise(_BLOCK.finditer(cell)):
        if (re.findall(r"\d+", _text(row[2])) == [old]
                and re.findall(r"\d+", _text(material[2])) == [wood]):
            # Only change the visible amount, never an image size or link.
            value = re.sub(r"<[^>]*>|\d+", lambda m: new if m[0] == old else m[0], row[2])
            return cell[:row.start(2)] + value + cell[row.end(2):]
    return cell


def _article(stem: str, cell: str, lines: tuple[str, ...], replace: bool,
             keep_costs: bool, market: str | None) -> str:
    body = _EOL.join(_paragraph(line) for line in lines)
    if stem.startswith("ih_"):  # Immediate tips have no display heading.
        return _EOL + body + "\r\n  "
    heading = _BLOCK.search(cell)
    if not heading:
        raise ValueError("Missing title in in-game help article " + stem)
    title = heading[0] if not market else "<p>" + escape(market, quote=False) + "</p>"
    tail = cell[heading.end():]
    if not replace:
        if stem in ("bedarfsgueter", "marktstaende"):
            # The opening paragraph says every good is sold at a stall.
            # Retain the remaining stock links and market troubleshooting.
            tail = _BLOCK.sub("", tail, count=1)
        return cell[:heading.start()] + title + _EOL + body + tail
    # Keep normal building illustrations. Production maps refer to obsolete
    # goods and are replaced in full, including their separate AREA links.
    image = _IMAGE.search(tail)
    if image and not stem.startswith("pk_"):
        body = "<p>" + image[0] + "</p>" + _EOL + body
    if keep_costs:
        # The cost table is a run of numeric paragraphs below the recipe.
        # Avoid matching image dimensions or, e.g., "ANNO 1503" in the prose.
        costs = []
        for block in _BLOCK.finditer(tail):
            label = _text(block[2])
            if re.search(r"\d", label.replace("1503", "")):
                costs.append(block[0])
            elif label and len(costs) < 2:
                costs.clear()
            elif label:
                break
        if costs:
            body += _EOL + _EOL.join(costs)
    return _EOL + title + _EOL + body + "\r\n  "


def _render(stem: str, original: bytes, lines: tuple[str, ...], links: dict[str, str],
            markets: dict[str, str], *, replace=False, keep_costs=False, survey=None) -> bytes:
    text = original.decode("cp1252", errors="surrogateescape")
    cells = list(_CELL.finditer(text))
    if len(cells) < 2:
        raise ValueError("Missing in-game help table in " + stem)
    start, end = cells[1].span(1)
    cell = text[start:end]
    if stem in _PRICE_CORRECTIONS:
        cell = _correct_price(stem, cell)
    if survey:
        # These stock descriptions require a scout. Preserve the illustrations,
        # climate and extraction advice, and link the alternative Navy method.
        cell = _SCOUT_LINK.sub(lambda m: m[0] + " " + _link("Entdecken_und_Erkunden", survey), cell)
    if markets:
        cell = _STALL_LINK.sub(lambda m: _link(m[1], markets[m[1].lower()]), cell)
    if stem == "index":
        cell = _index(cell, links)
    elif lines:
        cell = _article(stem, cell, lines, replace, keep_costs, markets.get(stem))
    text = text[:start] + cell + text[end:]
    if replace:
        text = re.sub(r"<map\b[^>]*>.*?</map\s*>", "", text, flags=re.I | re.S)
    return text.encode("cp1252", errors="surrogateescape")


def _contents(locale: str, features: dict):
    pages = help_topics.articles(locale, features)
    links = help_topics.index_links(locale, features)
    markets = {}
    if features.get("navy_overhaul"):
        # Navy runs only in the two separate development builds.
        if any(enabled and name not in ("navy_overhaul", "world_settings", "ingame_help")
               for name, enabled in features.items()):
            raise ValueError("Navy Help supports Navy alone or with World Settings.")
        links.update(help_navy.index_links(locale, features))
        for stem, lines in help_navy.articles(locale, features).items():
            pages[stem] = lines + pages.get(stem, ())
    if features.get("food_overhaul"):
        food, drinks = _FOOD[locale]
        links.update({food: "Nahrung", drinks: "Alkohol"})
        for stem, lines in help_food.articles(locale, features).items():
            pages[stem] = lines + pages.get(stem, ())
        markets = dict(zip(_STALLS, _LABELS[locale][5:]))
        for stem in _RELATED:
            pages.setdefault(stem, ())
    if not links:
        raise ValueError("Select at least one other feature to update in-game help.")
    if locale == "Nl":
        for stem in _DUTCH_LINKS:
            pages.setdefault(stem, ())  # Food already replaces the bakery article.
    pages["Aktive_Hilfe"] = ("Grand Overhaul", *(f"[{stem}|{label}]" for label, stem in links.items()))
    # Keep the landing page short. Additional search terms belong in the index.
    links.update(help_topics.extra_index_links(locale, features))
    if features.get("navy_overhaul"):
        links.update(help_navy.extra_index_links(locale, features))
    if markets:
        links.update(help_food.index_links(locale))
    links["Grand Overhaul"] = "Aktive_Hilfe"
    pages["Index"] = ()
    return pages, links, markets


def _stock(root: Path, name: str, expected: tuple[int, str]) -> bytes:
    path = safe_child(root, name)
    if path.is_file() and path.stat().st_size == expected[0]:
        data = path.read_bytes()
        if sha1(data, usedforsecurity=False).hexdigest() == expected[1]:
            return data
    raise ValueError("Missing or modified original in-game help article: " + name)


def articles(root: Path, features: dict, *, originals: Path | None = None) -> list[Article]:
    """Derive the exact whole-file edits from known retail pages."""
    if not features.get("ingame_help"):
        return []
    locales = vanilla.installed_locales(root)
    if not locales:
        raise ValueError("In-game help requires an installed language pack.")
    result = []
    for locale in locales:
        pages, links, markets = _contents(locale, features)
        stock = {key.lower(): (key, pin) for key, pin in help_baselines.ARTICLES[locale].items()}
        folder = "help" if locale in ("Eng", "Spa") else "Help"
        for stem, lines in pages.items():
            key = stem.lower()
            spelling, pin = stock[key]
            name = f"Languages/{locale}/{folder}/{spelling}.htm"
            # A related page may already use the correct label in this
            # language. Unchanged files have no restoration backup.
            source = originals if originals and safe_child(originals, name).exists() else root
            before = _stock(source, name, pin)
            survey = (help_navy.SURVEY_ALTERNATIVE[locale]
                      if features.get("navy_overhaul") and stem in help_navy.DEPOSITS else None)
            after = _render(key, before, lines, links, markets, survey=survey,
                            replace=bool(markets) and stem in help_food.REPLACE,
                            keep_costs=stem in help_food.KEEP_COSTS)
            if locale == "Nl" and stem in _DUTCH_LINKS:
                after = after.replace(*_DUTCH_LINKS[stem])
            if before != after:
                result.append(Article(name, before, after))
    return result


def file_policy(root: Path, features: dict) -> dict:
    return {page.name: page.fingerprint() for page in articles(root, features)}


def is_help_path(name: str) -> bool:
    return _HELP_PATH.fullmatch(name) is not None


def verify_journal(root: Path, backup: Path, installation: dict, journal: dict) -> None:
    """Validate all help outputs against the original backups and installed flags."""
    features = installation.get("profile", {}).get("features", {})
    entries = {entry["name"]: entry for entry in journal["edits"] if is_help_path(entry["name"])}
    if not features.get("ingame_help") and not entries and "help_pages" not in installation:
        return
    pages = articles(root, features, originals=backup / "before")
    if not pages or entries.keys() != {page.name for page in pages} or len(entries) != installation.get("help_pages"):
        raise ValueError("The installed help articles differ from the selected features.")
    for page in pages:
        entry = entries[page.name]
        if entry.get("existed") is not True or any(entry.get(k) != v for k, v in page.fingerprint().items()):
            raise ValueError("The installed help article differs from its recipe: " + page.name)
