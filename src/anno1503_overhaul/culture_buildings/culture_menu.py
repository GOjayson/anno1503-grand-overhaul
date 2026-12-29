"""Culture construction pages inside the History Edition Ornaments tab."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import struct
from ..world_native import _align, checksum
from ..world_runtime_build import PE
from . import menu
from .full_cultures import LABEL_LANGUAGES
from .home_choice import FIXED_IDS
from .residence import residence_ids
from .roles import PANEL_TITLE_BYTES


# Each detour replaces complete stock instructions in both reviewed View.dll builds.
PREPARE = 0x35CFA, "803d08830900007408488bcee855caffff"  # Conditional Ornaments cleanup.
CAPTURE = 0x35D4A, "488b8ec8070000"  # Bind an ornament view to its current world.
SELECT = 0x35DC1, "480f44d1488bce"  # Pick a grid, icon group, tooltip group and size.
CLICK = 0x3398B, "488b8bb0070000"  # Native selected definition is at [rsp+0x38].
FLUSH = 0x35C88, "488b5c2440"      # The page's mouse dispatcher has finished.
CURSOR = 0x3139D, "488b8618080000"  # Default cursor after its native selection callback.
ORNAMENTS_VTABLE = 0xA8EA8
CLEAR_GRID = 0x32760
REBUILD_GRID = 0x35CD0
EXIT_CLICK = 0x339FB


@dataclass(frozen=True)
class CultureBuilding:
    ident: int
    labels: dict[str, str]
    icon: str = "ornament"
    alternate_ids: tuple[int, ...] = ()
    art_source: int | None = None
    tooltips: dict[str, str] | None = None

    @property
    def named_ids(self) -> tuple[int, ...]:
        """Return every selection-panel ID sharing this building's title."""
        tiers = (self.ident, *self.alternate_ids)
        if self.icon in ("residence", "aristocrat"):
            names = tuple(ident for base in tiers for ident in residence_ids(base))
            return names + ((FIXED_IDS[self.ident],) if self.ident in FIXED_IDS else ())
        return tiers


@dataclass(frozen=True)
class CultureCategory:
    key: str
    labels: dict[str, str]
    buildings: tuple[CultureBuilding, ...]
    functional: tuple[CultureBuilding, ...] = ()
    city: bool = False


@dataclass(frozen=True)
class _Cell:
    ident: int
    labels: dict[str, str]
    icon: tuple[str, int]
    marker: str = ""
    badge: str = ""


@dataclass(frozen=True)
class _Grid:
    key: str
    cells: tuple[_Cell, ...]

    @property
    def art(self):
        return "THUMBNAILSTYLE_" + self.key

    @property
    def tooltip(self):
        return "TOOLTIP:BAUMENU_STYLE_" + self.key


@dataclass(frozen=True)
class _Selector:
    main_link: _Cell
    grids: tuple[_Grid, ...]
    routes: dict[tuple[int, int], int]
    names: dict[int, dict[str, str]]

    @property
    def navigation_ids(self):
        return tuple(sorted({ident for _, ident in self.routes}))


LANGUAGES = {
    Path("Texte.dat"): ("de", "Zurück zu Ziergebäuden"),
    Path("Languages/Texte.dat"): ("en", "Back to Ornaments"),
    Path("Languages/Eng/Texte.dat"): ("en", "Back to Ornaments"),
    Path("Languages/Fra/Texte.dat"): ("fr", "Retour aux ornements"),
    Path("Languages/Ger/Texte.dat"): ("de", "Zurück zu Ziergebäuden"),
    Path("Languages/Ita/Texte.dat"): ("it", "Torna agli ornamenti"),
    Path("Languages/Nl/Texte.dat"): ("nl", "Terug naar siergebouwen"),
    Path("Languages/Spa/Texte.dat"): ("es", "Volver a los adornos"),
}

SELECTOR_ID = 520
# Navigation uses always-available definitions in all three game archives.
# 511 and 513 are ruins in classic worlds, including classic LAN matches.
ORNAMENTS_ID = 544
CULTURE_IDS = (521, 522, 540, 541, 542, 543, 503, 505, 507, 509)
DECORATIVE_ID, FUNCTIONAL_ID = CULTURE_IDS[:2]
# Reuse the same always-available, page-local routing definitions.
HOUSING_ID, TRADE_ID = CULTURE_IDS[:2]
WATER_ID = CULTURE_IDS[2]
PREVIOUS_ID, NEXT_ID = 545, 501
GRID_SLOTS = max(grid.cells for grid in menu.ORNAMENT_GRIDS)
MAX_BUILDINGS_PER_GRID = GRID_SLOTS - 3  # Previous, Next and Back
# The small African selector button uses a one-pixel taller stock frame.
MARKER_ADDITIONAL_SIZES = ((39, 40),)

ICONS = {
    "residence": ("THUMBNAILDIVERSES", 0),
    "compact": ("THUMBNAILDIVERSES", 0),
    "canal_house": ("THUMBNAILDIVERSES", 0),
    "aristocrat": ("THUMBNAILDIVERSES", 1),
    "ornament": (menu.ADDON_ORNAMENTS, 14),
    "industry": ("THUMBNAILHANDWERK", 0),
    "public": ("THUMBNAILDIVERSES", 8),
    "road": ("THUMBNAILWEG", 0),
}
SELECTOR_ICONS = (
    (menu.ADDON_ORNAMENTS, 3), (menu.ADDON_ORNAMENTS, 7),
    ("THUMBNAILDIVERSES", 0), ("THUMBNAILLANDWIRTSCHAFT", 0),
    ("THUMBNAILSEEFAHRT", 0), ("THUMBNAILDIVERSES", 8),
    (menu.ADDON_ORNAMENTS, 12), ("THUMBNAILHANDWERK", 0),
    ("THUMBNAILMILITAR", 0), (menu.ADDON_ORNAMENTS, 19),
)
MARKER_FONT = {
    "0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7), "2": (7, 1, 7, 4, 7),
    "3": (7, 1, 7, 1, 7), "4": (5, 5, 7, 1, 1), "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7), "7": (7, 1, 2, 2, 2), "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7), "/": (1, 1, 2, 4, 4),
    "A": (2, 5, 7, 5, 5), "B": (6, 5, 6, 5, 6), "C": (3, 4, 4, 4, 3),
    "D": (6, 5, 5, 5, 6), "E": (7, 4, 6, 4, 7), "F": (7, 4, 6, 4, 4),
    "G": (3, 4, 5, 5, 3), "H": (5, 5, 7, 5, 5), "I": (7, 2, 2, 2, 7),
    "J": (1, 1, 1, 5, 2), "K": (5, 5, 6, 5, 5), "L": (4, 4, 4, 4, 7),
    "M": (5, 7, 7, 5, 5), "N": (5, 7, 7, 7, 5), "O": (2, 5, 5, 5, 2),
    "P": (6, 5, 6, 4, 4), "Q": (2, 5, 5, 7, 3), "R": (6, 5, 6, 5, 5),
    "S": (3, 4, 2, 1, 6), "T": (7, 2, 2, 2, 2), "U": (5, 5, 5, 5, 7),
    "V": (5, 5, 5, 5, 2), "W": (5, 5, 7, 7, 5), "X": (5, 5, 2, 5, 5),
    "Y": (5, 5, 2, 2, 2), "Z": (7, 1, 2, 4, 7), "<": (1, 2, 7, 2, 1),
    ">": (4, 2, 7, 2, 4),
}


def _labelset(labels, max_bytes=72):
    if set(labels) != set(LABEL_LANGUAGES):
        raise ValueError("Every culture name and entry needs labels in all six game languages")
    for value in labels.values():
        if (not isinstance(value, str) or not value or len(value.encode("cp1252")) > max_bytes
                or any(c in value for c in "\r\n\0[]%")):
            raise ValueError(f"Invalid construction menu label {value!r}")


def _selector(categories):
    from .quay import CORNER_TOOLS, DISTRICT_IDS, DISTRICT_TOOLS, SET_IDS, IDS, WATER_MENU, SMALL
    from .construction_labels import CHOOSE, TRADE, choice_cells, describe, job_badge, trade_cells
    from .specialists import SPECIALIST_JOBS

    if not 1 <= len(categories) <= len(CULTURE_IDS):
        raise ValueError("The culture selector needs one to ten cultures")
    title = {"de": "Kulturgebäude", "en": "Cultural Buildings", "nl": "Culturele gebouwen",
             "fr": "Bâtiments culturels", "it": "Edifici culturali", "es": "Edificios culturales"}
    return_to_selector = {"de": "Zurück zu Kulturgebäuden", "en": "Back to Cultural Buildings",
                          "nl": "Terug naar culturele gebouwen", "fr": "Retour aux bâtiments culturels",
                          "it": "Torna agli edifici culturali", "es": "Volver a los edificios culturales"}
    decorative_title = {"de": "Dekorative Gebäude", "en": "Decorative Buildings",
                        "nl": "Decoratieve gebouwen", "fr": "Bâtiments décoratifs",
                        "it": "Edifici decorativi", "es": "Edificios decorativos"}
    functional_title = {"de": "Funktionale Gebäude", "en": "Functional Buildings",
                        "nl": "Functionele gebouwen", "fr": "Bâtiments fonctionnels",
                        "it": "Edifici funzionali", "es": "Edificios funcionales"}
    back_to_decorative = {"de": "Zurück zu dekorativen Gebäuden", "en": "Back to Decorative Buildings",
                          "nl": "Terug naar decoratieve gebouwen", "fr": "Retour aux bâtiments décoratifs",
                          "it": "Torna agli edifici decorativi", "es": "Volver a los edificios decorativos"}
    back_to_functional = {"de": "Zurück zu funktionalen Gebäuden", "en": "Back to Functional Buildings",
                         "nl": "Terug naar functionele gebouwen", "fr": "Retour aux bâtiments fonctionnels",
                         "it": "Torna agli edifici funzionali", "es": "Volver a los edificios funcionales"}
    previous = {"de": "Vorherige Seite", "en": "Previous Page", "nl": "Vorige pagina",
                "fr": "Page précédente", "it": "Pagina precedente", "es": "Página anterior"}
    following = {"de": "Nächste Seite", "en": "Next Page", "nl": "Volgende pagina",
                 "fr": "Page suivante", "it": "Pagina successiva", "es": "Página siguiente"}
    back_to_ornaments = {lang: label for lang, label in LANGUAGES.values()}
    for labels in (title, return_to_selector, decorative_title, functional_title, back_to_decorative,
                   back_to_functional, previous, following, back_to_ornaments):
        _labelset(labels)
    main = _Cell(SELECTOR_ID, title, (menu.ADDON_ORNAMENTS, 3), "CULT")
    back = _Cell(SELECTOR_ID, return_to_selector, (menu.ADDON_ORNAMENTS, 3), "BACK")
    decorative = _Cell(DECORATIVE_ID, decorative_title, (menu.ADDON_ORNAMENTS, 14), "DEC")
    functional = _Cell(FUNCTIONAL_ID, functional_title, ("THUMBNAILDIVERSES", 0), "FUN")
    return_to_ornaments = _Cell(ORNAMENTS_ID, back_to_ornaments, (menu.ADDON_ORNAMENTS, 3), "BACK")
    modes = _Grid("MODES", (decorative, functional, return_to_ornaments))
    routes = {(0, SELECTOR_ID): 1, (1, DECORATIVE_ID): 2, (1, FUNCTIONAL_ID): 3,
              (1, ORNAMENTS_ID): 0, (2, SELECTOR_ID): 1, (3, SELECTOR_ID): 1}
    building_grids, names = [], {}
    used_keys = set()
    reserved_ids = {SELECTOR_ID, ORNAMENTS_ID, PREVIOUS_ID, NEXT_ID, *CULTURE_IDS}
    markers = set()

    for category in categories:
        if (not re.fullmatch(r"[A-Z]{3,12}", category.key)
                or category.key in used_keys or category.key[:3] in markers):
            raise ValueError(f"Invalid, repeated or visually ambiguous culture key {category.key!r}")
        if not category.buildings or not category.functional:
            raise ValueError(f"The {category.key} culture needs both decorative and functional buildings")
        _labelset(category.labels)
        used_keys.add(category.key)
        markers.add(category.key[:3])

    indexes, subpages = [], []
    for index_page, index_key, suffix, field, back_labels in (
        (2, "DECORATIVE", "D", "buildings", back_to_decorative),
        (3, "FUNCTIONAL", "F", "functional", back_to_functional),
    ):
        culture_links = []
        for ordinal, category in enumerate(categories):
            link = CULTURE_IDS[ordinal]
            routes[(index_page, link)] = 4 + len(building_grids)
            culture_links.append(_Cell(link, category.labels, SELECTOR_ICONS[ordinal], category.key[:3]))
            items, traders, waterfront = [], [], []
            water_set = (field == "functional" and category.key == "VENETIAN"
                         and any(item.ident == SMALL for item in category.functional))
            for building in getattr(category, field):
                _labelset(building.labels, PANEL_TITLE_BYTES)
                if building.tooltips is not None:
                    _labelset(building.tooltips)
                for ident in building.named_ids:
                    if type(ident) is not int or not 1 < ident < 4000 or ident in names or ident in reserved_ids:
                        raise ValueError(f"Invalid or repeated culture building ID {ident}")
                    names[ident] = building.labels
                if building.icon not in ICONS:
                    raise ValueError(f"Unknown culture building icon {building.icon}")
                labels = describe(building)
                _labelset(labels)
                badge = "4X4" if water_set and building.ident == 1479 else job_badge(building)
                cell = _Cell(building.ident, labels, ICONS[building.icon], badge=badge)
                if field == "functional" and category.city:
                    items.append(cell)
                elif water_set and building.ident in (*SET_IDS, *IDS, *CORNER_TOOLS, *DISTRICT_TOOLS):
                    waterfront.append(cell)
                elif water_set and building.ident in DISTRICT_IDS:
                    # The building is named once and available on a child
                    # page of the water menu, alongside earlier definitions.
                    continue
                elif field == "functional" and building.ident in SPECIALIST_JOBS:
                    traders.append(cell)
                else:
                    items.append(cell)
            children = {}
            if field == "functional" and category.city:
                from .compact_houses import labels
                from .venetian_city import pages
                items, children = pages(category, items)
                for ident, titles in labels().items():
                    if ident not in names:
                        raise ValueError(f"Missing compact house title {ident}")
                    _labelset(titles, PANEL_TITLE_BYTES)
                    names[ident] = titles
            elif field == "functional":
                if waterfront:
                    _labelset(WATER_MENU)
                    children[WATER_ID] = ("W", waterfront)
                    items.append(_Cell(WATER_ID, WATER_MENU, ICONS["industry"], "QUAY"))
                homes = choice_cells(category)
                if homes:
                    children[HOUSING_ID] = ("H", homes)
                    items.append(_Cell(HOUSING_ID, CHOOSE, ICONS["residence"], "HOME"))
                traders.extend(trade_cells(category))
                if traders:
                    children[TRADE_ID] = ("T", traders)
                    items.append(_Cell(TRADE_ID, TRADE, ICONS["industry"], "SHOP"))
            total = (len(items) + MAX_BUILDINGS_PER_GRID - 1) // MAX_BUILDINGS_PER_GRID
            for page, pos in enumerate(range(0, len(items), MAX_BUILDINGS_PER_GRID), 1):
                page_number = 4 + len(building_grids)
                cells = items[pos:pos + MAX_BUILDINGS_PER_GRID]
                for cell in cells:
                    if cell.ident in children:
                        key, choices = children[cell.ident]
                        subpages.append((page_number, cell.ident, category, key, choices))
                counter = f"{page}/{total}" if total > 1 else ""

                def navigation(ident, labels, marker):
                    if counter:
                        labels = {lang: f"{text} ({counter})" for lang, text in labels.items()}
                    return _Cell(ident, labels, (menu.ADDON_ORNAMENTS, 3), marker,
                                 counter if marker == "BACK" else "")

                if pos:
                    cells.append(navigation(PREVIOUS_ID, previous, "PREV"))
                    routes[(page_number, PREVIOUS_ID)] = page_number - 1
                if pos + MAX_BUILDINGS_PER_GRID < len(items):
                    cells.append(navigation(NEXT_ID, following, "NEXT"))
                    routes[(page_number, NEXT_ID)] = page_number + 1
                cells.append(navigation(SELECTOR_ID, back_labels, "BACK"))
                routes[(page_number, SELECTOR_ID)] = index_page
                building_grids.append(_Grid(f"{category.key}{suffix}{page}", tuple(cells)))
        culture_links.append(back)
        indexes.append(_Grid(index_key, tuple(culture_links)))

    district_pages = []
    for parent, ident, category, suffix, choices in subpages:
        page = 4 + len(building_grids)
        routes[parent, ident] = page
        routes[page, SELECTOR_ID] = parent
        for choice in choices:
            _labelset(choice.labels)
            if choice.ident not in names:
                raise ValueError(f"Unknown submenu definition {choice.ident}")
        links = []
        if not category.city and suffix == "W" and any(c.ident in DISTRICT_TOOLS for c in choices):
            from .district_catalog import pages
            for nav, (key, labels, marker, entries) in zip((HOUSING_ID, TRADE_ID), pages(category), strict=True):
                _labelset(labels)
                links.append(_Cell(nav, labels, ICONS["industry"], marker))
                district_pages.append((page, nav, category.key + key, entries))
        return_link = _Cell(SELECTOR_ID, category.labels, (menu.ADDON_ORNAMENTS, 3), "BACK")
        building_grids.append(_Grid(category.key + suffix, (*choices, *links, return_link)))
    for parent, ident, key, choices in district_pages:
        page = 4 + len(building_grids)
        routes[parent, ident] = page
        routes[page, SELECTOR_ID] = parent
        for choice in choices:
            _labelset(choice.labels)
            if choice.ident not in names:
                raise ValueError(f"Unknown waterfront building {choice.ident}")
        return_link = _Cell(SELECTOR_ID, WATER_MENU, (menu.ADDON_ORNAMENTS, 3), "BACK")
        building_grids.append(_Grid(key, (*choices, return_link)))
    grids = (modes, *indexes, *building_grids)
    if any(category.city for category in categories):
        shown = [cell.ident for grid in grids for cell in grid.cells if cell.ident in names]
        if len(shown) != len(set(shown)):
            raise ValueError("A building appears more than once in the construction menu.")
    if len(grids) > 60:
        raise ValueError("The prototype supports up to 59 construction pages plus the culture selector")
    return _Selector(main, grids, routes, names)


class _Branches:
    """Encode the few position-relative instructions in the checked detours."""

    def __init__(self, start):
        self.start = start
        self.data = bytearray()
        self.labels = {}
        self.fixups = []

    @property
    def at(self):
        return self.start + len(self.data)

    def label(self, name):
        self.labels[name] = self.at

    def emit(self, instruction):
        self.data.extend(bytes.fromhex(instruction))

    def reference(self, instruction, target, tail=b""):
        self.emit(instruction)
        self.fixups.append((len(self.data), target, len(tail)))
        self.data.extend(bytes(4) + tail)

    def jump(self, address):
        self.reference("e9", address)

    def branch(self, condition, address):
        self.reference("0f " + condition, address)

    def call(self, address):
        self.reference("e8", address)

    def close(self):
        for offset, target, tail_length in self.fixups:
            address = self.labels[target] if isinstance(target, str) else target
            displacement = address - (self.start + offset + 4 + tail_length)
            struct.pack_into("<i", self.data, offset, displacement)
        return bytes(self.data)


def _menu_data(base, pages, selector):
    """Give page entries writable art IDs, as required by native grid setup."""
    states = {"view": base, "world": base + 8, "current": base + 16, "pending": base + 20}
    data = bytearray(struct.pack("<QQii", 0, 0, 0, -1))
    page_data = []
    for page in pages:
        first = base + len(data)
        ids = tuple(cell.ident for cell in page.cells)
        if len(ids) > GRID_SLOTS:
            raise ValueError(f"Too many entries for the {page.key} construction grid")
        # View derives its hit rectangle from the physical slot count, clipping
        # a partial last row. Always rebuild the full eight rows, including the
        # previous page's tail. Native ID 1 uses neither an icon nor a tooltip.
        ids += (1,) * (GRID_SLOTS - len(ids))
        for ident in ids:
            data.extend(struct.pack("<II", ident, 0))
        art = base + len(data)
        data.extend(page.art.encode("ascii") + b"\0")
        tooltip = base + len(data)
        data.extend(page.tooltip.encode("ascii") + b"\0")
        data.extend(bytes(_align(len(data), 8) - len(data)))
        page_data.append((first, art, tooltip, len(ids)))
    states["routes"] = base + len(data)
    for page in range(len(pages) + 1):
        for ident in selector.navigation_ids:
            data.extend(struct.pack("<i", selector.routes.get((page, ident), -1)))
    return bytes(data), states, page_data


def _stub_prepare(code):
    # SetViewedObject can run twice on a solo reload. The stock conditional
    # cleanup then leaves the first buttons on the draw layer when the builder
    # overwrites the grid's child pointers. Clean up at this one common point
    # for native rebinds and deferred submenu changes, before binding the world.
    code.emit("48 8b 86 50 07 00 00")          # mov rax, [rsi + 0x750]
    code.emit("48 3b 86 58 07 00 00")          # no controls yet
    code.branch("84", "prepare_done")
    code.emit("48 8b 08")                      # mov rcx, [rax] (grid)
    code.emit("48 85 c9")
    code.branch("84", "prepare_done")
    code.emit("48 8b 81 98 00 00 00")          # first child slot
    code.emit("48 3b 81 a0 00 00 00")          # end of child slots
    code.branch("84", "prepare_done")          # first construction
    code.emit("48 83 38 00")
    code.branch("84", "prepare_done")          # already cleared, vector retained
    # Clear both active row indices before releasing widgets. Otherwise the
    # next mouse event may dereference a slot from the previous page.
    code.emit("48 8b 01")
    code.emit("33 d2 41 b8 04 00 00 00 45 33 c9")
    code.emit("48 c7 44 24 20 00 00 00 00")
    code.emit("ff 90 40 01 00 00")             # native grid command 4
    code.emit("48 85 db")                      # test rbx, rbx (world)
    code.branch("84", "prepare_done")          # native null-world teardown clears it
    code.emit("48 8b ce")
    code.call(CLEAR_GRID)
    code.label("prepare_done")
    code.jump(PREPARE[0] + len(bytes.fromhex(PREPARE[1])))


def _stub_capture(code, state):
    code.reference("48 39 35", state["view"])   # cmp [view], rsi
    code.branch("85", "capture_reset")
    code.reference("48 39 1d", state["world"])  # cmp [world], rbx
    code.branch("84", "capture_done")
    code.label("capture_reset")
    code.reference("c7 05", state["current"], struct.pack("<i", 0))
    code.reference("c7 05", state["pending"], struct.pack("<i", -1))
    code.reference("48 89 35", state["view"])   # mov [view], rsi
    code.reference("48 89 1d", state["world"])  # mov [world], rbx
    code.label("capture_done")
    code.emit(CAPTURE[1])
    code.jump(CAPTURE[0] + len(bytes.fromhex(CAPTURE[1])))


def _stub_select(code, state, page_data):
    # Page zero keeps the native classic or Add-On grid. Both can open the
    # same culture pages, regardless of the current world's Add-On flag.
    code.emit("48 0f 44 d1")                    # Preserve stock classic icon selection.
    code.reference("8b 05", state["current"])
    for page_index in range(len(page_data)):
        code.emit(f"83 f8 {page_index + 1:02x}")  # cmp eax, page_index
        code.branch("84", f"select_page_{page_index}")
    code.jump("select_done")
    for page_index, (entries, art, tooltip, size) in enumerate(page_data):
        code.label(f"select_page_{page_index}")
        code.reference("48 8d 1d", entries)     # lea rbx, [entries]
        code.reference("48 8d 15", art)         # lea rdx, [art]
        code.reference("4c 8d 05", tooltip)     # lea r8, [tooltip]
        code.emit("bf " + struct.pack("<I", size).hex())  # mov edi, size
        code.emit("48 89 5c 24 20 89 7c 24 28")
        code.jump("select_done")
    code.label("select_done")
    code.emit("48 8b ce")                       # mov rcx, rsi
    code.jump(SELECT[0] + len(bytes.fromhex(SELECT[1])))


def _selector_click(code, state, selector):
    code.reference("48 39 1d", state["view"])
    code.branch("85", "click_original")
    code.reference("4c 8d 15", ORNAMENTS_VTABLE)
    code.emit("4c 39 13")
    code.branch("85", "click_original")
    for ident in selector.navigation_ids:
        code.emit("81 7c 24 38 " + struct.pack("<I", ident).hex())
        code.branch("84", f"click_route_{ident}")
    code.label("click_original")
    code.emit(CLICK[1])
    code.jump(CLICK[0] + len(bytes.fromhex(CLICK[1])))
    for column, ident in enumerate(selector.navigation_ids):
        code.label(f"click_route_{ident}")
        code.emit("b9 " + struct.pack("<I", column * 4).hex())  # mov ecx, column byte offset
        code.jump("click_lookup")
    code.label("click_lookup")
    # Each link is resolved against the currently displayed grid. The same
    # native culture and Back IDs are reused in both construction modes.
    code.reference("8b 05", state["current"])
    code.emit(f"83 f8 {len(selector.grids):02x}")  # cmp eax, maximum page
    code.branch("87", "click_original")             # ja
    code.emit("69 c0 " + struct.pack("<I", len(selector.navigation_ids) * 4).hex())
    code.emit("03 c1")                             # add eax, ecx
    code.reference("4c 8d 15", state["routes"])    # lea r10, [routes]
    code.emit("41 8b 04 02")                       # mov eax, [r10 + rax]
    code.emit("83 f8 ff")                          # cmp eax, -1 (absent route)
    code.branch("84", "click_original")
    code.label("click_queue")
    code.emit("40 f6 c7 01")
    code.branch("84", EXIT_CLICK)
    code.reference("89 05", state["pending"])
    code.jump(EXIT_CLICK)


def _stub_flush(code, state):
    code.reference("48 39 1d", state["view"])
    code.branch("85", "flush_original")
    code.reference("8b 05", state["pending"])
    code.emit("83 f8 ff")
    code.branch("84", "flush_original")
    code.reference("89 05", state["current"])
    code.reference("c7 05", state["pending"], struct.pack("<i", -1))
    # REBUILD_GRID runs the same cleanup as a native world rebind.
    code.reference("48 8b 15", state["world"])  # mov rdx, [world]
    code.emit("48 8b cb")
    code.call(REBUILD_GRID)
    code.label("flush_original")
    code.emit(FLUSH[1])
    code.jump(FLUSH[0] + len(bytes.fromhex(FLUSH[1])))


def _keep_cultural_well(code):
    """Keep the selected cultural model when larger wells have been researched.

    AnnoFrame's default setter substitutes 1342 for every BRUNNEN once
    research 52 is active. Only restore these specific clicks, and
    only for the reviewed default cursor thunk and an actual substitution.
    """
    from .full_cultures import WORK_IDS
    from .functional import FUNCTIONAL

    code.emit(CURSOR[1])                         # mov rax, [rsi+818h]
    code.emit("66 83 7f 18 41")                 # cmp word [rdi+18h], BRUNNEN
    code.branch("85", "cursor_done")
    code.emit("0f b7 57 08")                    # movzx edx, word [rdi+8]
    for source in sorted(src for src, recipe in FUNCTIONAL.items() if recipe == 1341):
        code.emit("81 fa " + struct.pack("<I", WORK_IDS[source]).hex())
        code.branch("84", "cursor_well")
    code.jump("cursor_done")
    code.label("cursor_well")
    code.emit("4c 8b 10 4d 8b 92 c8 00 00 00")  # default cursor setter
    code.emit("41 81 3a 48 63 41 fc")
    code.branch("85", "cursor_done")
    code.emit("41 81 7a 04 48 2b c8 e9")
    code.branch("85", "cursor_done")
    code.emit("41 81 7a 08 50 f3 ff ff")
    code.branch("85", "cursor_done")
    # Mirror the virtual base adjustment in AnnoFrame D664 -> C9C0 ->
    # 8070. The setter has already completed all other cursor work.
    code.emit("4c 63 50 fc 48 8b c8 49 2b ca")
    code.emit("66 81 b9 b4 e3 ff ff 3e 05")    # cmp word [rcx-1c4ch],1342
    code.branch("85", "cursor_done")
    code.emit("66 89 91 b4 e3 ff ff")
    code.label("cursor_done")
    code.jump(CURSOR[0] + len(bytes.fromhex(CURSOR[1])))


def _build_view(view, pages, *, selector, venetian_water=False):
    image = PE(view)
    section_align, file_align = image.unpack("<II", image.optional + 32)
    code_rva = _align(image.image_size, section_align)
    code = _Branches(code_rva)
    state_rva = code_rva + section_align
    state_bytes, state, page_data = _menu_data(state_rva, pages, selector)
    stubs = (
        (PREPARE, _stub_prepare, ()),
        (CAPTURE, _stub_capture, (state,)),
        (SELECT, _stub_select, (state, page_data)),
        (CLICK, _selector_click, (state, selector)),
        (FLUSH, _stub_flush, (state,)),
        (CURSOR, _keep_cultural_well, ()),
    )
    if venetian_water:
        from . import quay_quickload
        quay_quickload.verify(image)
        stubs += ((quay_quickload.SITE, quay_quickload.emit, ()),)
    result = bytearray(view)
    originals = image.function_table()
    unwind = []
    for (site, preimage_hex), emit, args in stubs:
        preimage = bytes.fromhex(preimage_hex)
        if image.read(site, len(preimage)) != preimage:
            raise ValueError(f"Unexpected View submenu preimage at {site:#x}")
        parents = [entry for entry in originals if entry[0] <= site < entry[1]]
        if len(parents) != 1:
            raise ValueError(f"Expected one unwind parent for {site:#x}")
        stub_start = code.at
        emit(code, *args)
        unwind.append((stub_start, code.at, parents[0]))
        patch = image.offset(site, len(preimage))
        detour = b"\xe9" + struct.pack("<i", stub_start - site - 5)
        result[patch:patch + len(preimage)] = detour.ljust(len(preimage), b"\x90")

    code_bytes = code.close()
    if len(code_bytes) > section_align:
        raise ValueError("Submenu executable section exceeds its mapped bounds")

    payload = bytearray(state_bytes)
    entries = set(originals)
    for first, last, parent in unwind:
        if not code_rva <= first < last <= code_rva + len(code_bytes):
            raise ValueError("Invalid submenu unwind extent")
        entries.add((first, last, state_rva + len(payload)))
        payload.extend(b"\x21\x00\x00\x00" + struct.pack("<III", *parent))
    table = state_rva + len(payload), len(entries) * 12
    payload.extend(b"".join(struct.pack("<III", *entry) for entry in sorted(entries)))

    for grid in menu.ORNAMENT_GRIDS:
        cells = image.read(grid.table_rva, grid.cells * 8)
        if (sha256(cells).hexdigest() != grid.table_sha256
                or struct.unpack_from("<II", cells, grid.link_slot * 8) != (1, 0)):
            raise ValueError(f"Unexpected stock Ornaments grid {grid.art}")
        slot = image.offset(grid.table_rva + grid.link_slot * 8, 8)
        struct.pack_into("<I", result, slot, selector.main_link.ident)

    section_size = image.unpack("<H", image.pe + 20)[0]
    header = image.optional + section_size + 40 * len(image.sections)
    if header + 80 > image.header_size or result[header:header + 80] != bytes(80):
        raise ValueError("No room for two submenu PE sections")
    for section_index, (name, rva, body, flags) in enumerate((
        (b".venmenu", code_rva, code_bytes, 0x60000020),
        (b".venvars", state_rva, payload, 0xC0000040),
    )):
        raw = _align(len(result), file_align)
        raw_size = _align(len(body), file_align)
        struct.pack_into("<8sIIIIIIHHI", result, header + 40 * section_index,
                         name, len(body), rva, raw_size, raw, 0, 0, 0, 0, flags)
        result.extend(bytes(raw - len(result)) + body + bytes(raw_size - len(body)))
        opt_size = image.optional + 4 + section_index * 4
        struct.pack_into("<I", result, opt_size, image.unpack("<I", opt_size)[0] + raw_size)
    struct.pack_into("<H", result, image.pe + 6, len(image.sections) + 2)
    struct.pack_into("<I", result, image.optional + 56, _align(state_rva + len(payload), section_align))
    struct.pack_into("<II", result, image.optional + 112 + 3 * 8, *table)
    struct.pack_into("<I", result, image.optional + 64, checksum(bytes(result)))

    updated = PE(bytes(result))
    if updated.function_table() != entries or any(
        updated.directory(i) != image.directory(i) for i in range(16) if i != 3
    ):
        raise ValueError("Submenu changed an unexpected native directory")
    return updated.data


def _localized_selector(data, path, selector, *, expected_text=None):
    if expected_text is not None and data != expected_text:
        raise ValueError(f"Unexpected Culture Buildings text input for {path}")
    if expected_text is None and path not in menu.CLASSIC_TOOLTIP_HASHES:
        # Without a verified Food preimage, only the original local text is valid.
        from ..vanilla import verify_locale_text
        verify_locale_text(path.parts[1], data)
    return _insert_labels(data, path, selector)


def _insert_labels(data, path, selector):
    """Add the selector to verified stock or Food text, preserving the pack's encoding."""
    language, _ = LANGUAGES[path]
    for grid in menu.ORNAMENT_GRIDS:
        start, end = menu._section(data, grid.tooltip)
        pinned = grid.tooltip_hashes.get(path)
        if pinned and sha256(data[start:end]).hexdigest() != pinned:
            raise ValueError(f"Unexpected original ornament tooltips in {path} for {grid.art}")
        # Native tooltip indices skip empty slots. Each link fills the first
        # gap, so its label follows the header and all preceding choices.
        lines = data[start:end].splitlines(keepends=True)
        count = 30 if grid.art == menu.ADDON_ORNAMENTS else 20
        if len(lines) < 1 + count or any(not line.strip() for line in lines[1:1 + count]) or any(
                line.strip() for line in lines[1 + count:]):
            raise ValueError(f"Unexpected number of ornament tooltips in {path} for {grid.art}")
        ending = b"\r\n" if lines[0].endswith(b"\r\n") else b"\n"
        lines.insert(1 + grid.link_slot, selector.main_link.labels[language].encode("cp1252") + ending)
        data = data[:start] + b"".join(lines) + data[end:]
    addon = b"[TOOLTIP:BAUMENU_WIGWAMS_ADDON]"
    start, end = menu._section(data, addon)
    ending = b"\r\n" if data.startswith(addon + b"\r\n", start) else b"\n"
    tooltips = []
    for grid in selector.grids:
        tooltips.append(f"[{grid.tooltip}]")
        tooltips.extend(cell.labels[language] for cell in grid.cells)
    data = data[:end] + ending.join(line.encode("cp1252") for line in tooltips) + ending + data[end:]
    start, end = menu._section(data, b"[ANLAGEN]")
    prefixes = tuple(f"{ident}:".encode("ascii") for ident in selector.names)
    if any(line.startswith(prefixes) for line in data[start:end].splitlines()):
        raise ValueError(f"A culture building name already exists in {path}")
    ending = b"\r\n" if data.startswith(b"[ANLAGEN]\r\n", start) else b"\n"
    names = b"".join(f"{ident}:{labels[language]}".encode("cp1252") + ending
                     for ident, labels in selector.names.items())
    return data[:end] + names + data[end:]


def _paint_marker(frame, marker, palette):
    formats = menu.formats
    width, height, pixels = formats._decode(frame, additional_sizes=MARKER_ADDITIONAL_SIZES)
    scale = 2
    label_width = (len(marker) * 4 - 1) * scale
    x0 = (width - label_width) // 2
    y0 = height - 5 * scale - 3
    if x0 < 2 or y0 < 2 or -1 in pixels:
        raise ValueError("Culture marker needs a complete native icon large enough for its lettering")

    def nearest(rgb):
        return min(range(len(palette)),
                   key=lambda i: sum((sample - wanted) ** 2 for sample, wanted in zip(palette[i], rgb)))

    background = nearest((33, 25, 19))
    foreground = nearest((246, 231, 183))
    for y in range(y0 - 2, height - 1):
        start = y * width + x0 - 2
        pixels[start:start + label_width + 4] = [background] * (label_width + 4)
    for letter, character in enumerate(marker):
        for row, bits in enumerate(MARKER_FONT[character]):
            for col in range(3):
                if bits & (4 >> col):
                    x = x0 + (letter * 4 + col) * scale
                    for dy in range(scale):
                        start = (y0 + row * scale + dy) * width + x
                        pixels[start:start + scale] = [foreground] * scale
    return formats._replace_body(frame, pixels, additional_sizes=MARKER_ADDITIONAL_SIZES)


def _texture_selector(index, textures, selector, building_icons=None):
    formats = menu.formats
    entries = formats._access(index)
    access = dict(entries)
    frames = formats._frames(textures)
    art_base = max(frames) + 1
    palettes, indexed, painted = {}, {}, {}

    def colors(palette):
        if palette not in palettes:
            palettes[palette] = formats._palette(textures, palette)[1]
        return palettes[palette]

    def indexed_colors(palette):
        if palette not in indexed:
            from .building_icons import indexed_palette

            indexed[palette] = indexed_palette(colors(palette))
        return indexed[palette]

    def icon(cell, state, ident):
        group, slot = cell.icon
        source = access[group] + slot * 3 + state
        frame = frames[source]
        if building_icons is not None and cell.ident in building_icons.sources:
            frame = building_icons.paint(frame, cell.ident, state, indexed_colors, badge=cell.badge)
        if building_icons is not None and cell.marker and building_icons.supports_marker(cell.marker):
            frame = building_icons.paint_marker(frame, cell.marker, state, indexed_colors, badge=cell.badge)
        elif cell.marker:
            key = source, cell.marker
            if key not in painted:
                head = next(frame[start + 16:end] for tag, start, end in
                            formats._chunks(frame, 24) if tag == "HEAD")
                palette = struct.unpack_from("<H", head, 4)[0]
                painted[key] = _paint_marker(frame, cell.marker, colors(palette))
            frame = painted[key]
        return formats._identify(frame, ident)

    replaced = {}
    for grid in menu.ORNAMENT_GRIDS:
        first = access[grid.art]
        limit = min(offset for offset in access.values() if offset > first)
        main_start = first + grid.link_slot * 3
        for state in range(3):
            ident = main_start + state
            if ident >= limit or ident not in frames:
                raise ValueError(f"Missing Ornaments link artwork in {grid.art}")
            replaced[ident] = icon(selector.main_link, state, ident)
    payload = bytearray()
    for tag, start, end in formats._chunks(textures):
        chunk = textures[start:end]
        if tag == "TEXTURE":
            ident = struct.unpack_from("<I", chunk, 20)[0]
            chunk = replaced.get(ident, chunk)
        payload.extend(chunk)
    for grid in selector.grids:
        entries.append((grid.art, art_base))
        for cell in grid.cells:
            for state in range(3):
                payload.extend(icon(cell, state, art_base))
                art_base += 1
    index_payload = b"".join(f"{name},{ident}".encode("ascii") + b"\0" for name, ident in entries)
    return formats._chunk("ANNO", formats._chunk("ACCESS", index_payload)), formats._chunk("ANNO", bytes(payload))


def _selector_atlases(resolve, selector, building_icons=None, *, locales=("Nl",)):
    outputs = {}
    # The supported packs ship the same indexed UI. Verify each pair before
    # reusing rendered art, without requiring the Dutch directory to exist.
    rendered = {}
    for path, template in menu.atlas_paths(locales):
        index_path = path.with_suffix(".inc")
        index = menu._verified_source(resolve(index_path.as_posix()), menu.INDEX_HASHES[template.with_suffix(".inc")])
        textures = menu._verified_source(resolve(path.as_posix()), menu.ATLAS_HASHES[template])
        key = (index, textures)
        if key not in rendered:
            rendered[key] = _texture_selector(index, textures, selector, building_icons)
        outputs[index_path], outputs[path] = rendered[key]
    return outputs


def _building_icon_atlases(resolve, cultures, selector, *, locales=("Nl",)):
    from .construction_labels import choice_sources
    from .functional import TRADE_UPGRADES

    try:
        from .building_icons import BuildingIcons, StructureArt
    except ModuleNotFoundError as error:
        if error.name != "PIL":
            raise
        raise RuntimeError("Building icon generation requires Pillow. Use the bundled Python with Pillow.") from error

    sources = {building.ident: (building.art_source, building.icon == "aristocrat")
               for category in cultures for building in (*category.buildings, *category.functional)}
    for category in cultures:
        sources.update(choice_sources(category))
        for building in category.functional:
            for ident in TRADE_UPGRADES.get(building.art_source, ()):
                sources[ident] = (building.art_source, False)
    if any(source is None for source, _ in sources.values()):
        raise ValueError("Every culture building needs an in-game art source")
    with StructureArt(resolve("Anlagen.addon")) as native:
        return _selector_atlases(resolve, selector, BuildingIcons(native, sources), locales=locales)


def plan_building_icons(game_root, cultures):
    """Build the same culture atlases with native art in every building slot."""
    from ..vanilla import installed_locales
    return _building_icon_atlases(lambda name: game_root / name, cultures, _selector(cultures),
                                  locales=installed_locales(game_root))


def _plan_selector(resolve, cultures, *, render_buildings=False, locales=("Nl",),
                   expected_texts=None, venetian_water=False) -> dict[Path, bytes]:
    selector = _selector(cultures)
    path = Path("View.dll")
    view = menu._verified_source(resolve(path.as_posix()), menu.VIEW_HASHES)
    outputs = {path: _build_view(view, selector.grids, selector=selector, venetian_water=venetian_water)}
    outputs.update(_building_icon_atlases(resolve, cultures, selector, locales=locales) if render_buildings
                   else _selector_atlases(resolve, selector, locales=locales))
    for path in menu.text_paths(locales):
        outputs[path] = _localized_selector(resolve(path.as_posix()).read_bytes(), path, selector,
                                            expected_text=(expected_texts or {}).get(path))
    return outputs


def plan_culture_menu(
    game_root: Path,
    *,
    cultures: tuple[CultureCategory, ...],
    render_buildings: bool = False,
) -> dict[Path, bytes]:
    """Stage a culture construction selector on reviewed game inputs."""
    from ..vanilla import installed_locales
    return _plan_selector(lambda name: game_root / name, cultures, render_buildings=render_buildings,
                          locales=installed_locales(game_root))
