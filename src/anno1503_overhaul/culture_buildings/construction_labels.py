"""Compact construction descriptions, independent of the installed language packs."""

from .full_cultures import STYLES, _labels, residence_footprint
from .district_catalog import BADGES as DISTRICT_BADGES, PLOTS as DISTRICT_PLOTS
from .functional import EXTRA_JOBS, FUNCTIONAL, TRADE_UPGRADES
from .home_choice import FIXED_IDS
from .quay import CANAL, CORNER_TOOLS, DISTRICT_TOOLS, DRAW, PLAN_SIZES, QUAY, STREET_IDS, SURVEY, TRIM
from .roles import ROLES
from .specialists import STALL_RECIPES


CHOOSE = _labels("Choose house design|Hausmodell wählen|Huismodel kiezen|Choisir la maison|Scegli il modello|Elegir diseño de casa")
TRADE = _labels("Trade and upgrades|Handel und Ausbau|Handel en uitbreidingen|Commerce et améliorations|Commercio e ampliamenti|Comercio y mejoras")
RANDOM = _labels("Random|Zufall|Willekeurig|Aléatoire|Casuale|Aleatorio")
PIONEERS = _labels("Pioneers|Pioniere|Pioniers|Pionniers|Pionieri|Pioneros")
SETTLERS = _labels("Settlers|Siedler|Kolonisten|Colons|Coloni|Colonos")
CITIZENS = _labels("Citizens|Bürger|Burgers|Citoyens|Cittadini|Ciudadanos")
MERCHANTS = _labels("Merchants|Kaufleute|Kooplieden|Marchands|Mercanti|Mercaderes")
ARISTOCRATS = _labels("Aristocrats|Aristokraten|Aristocraten|Aristocrates|Aristocratici|Aristócratas")
RESEARCH = _labels("Research|Forschung|Onderzoek|Recherche|Ricerca|Investigación")

# The policy builder must produce the same labels without opening an archive.
# These native footprints are verified against every emitted definition.
_PLOTS = {
    (1, 1): (3014, 3015, 3016, 3108, 3211, 3307, 3311, 3411, 3412, 3413, 3504, 3514, 3517, 3862,
             3866, 3867, 3959, 3963, 3964, 3965, 3966, 3970, 3974, 3975, 3976, 3977, 3980, 3981,
             3982, 3983, 3984, 3987, 3988, 3990, 3991, 3992, 3994, 3995, 3996, 3997, 3998),
    (2, 2): (3107, 3110, 3204, 3210, 3310, 3501, 3502, 3503, 3506, 3507, 3511, 3512, 3516, 3600,
             3601, 3703, 3705, 3709, 3713, 3854, 3856, 3858, 3868, 3869, 3870, 3871, 3872, 3951,
             3952, 3954, 3955, 3958, 3967, 3968, 3971, 3972, 3985, 3986),
    (4, 4): (3000, 3018, 3104, 3203, 3214, 3314, 3513, 3712, 3855, 3863, 3962, 3989),
    (6, 5): (3002, 3957), (7, 7): (3005,), (5, 5): (3201,), (5, 4): (3402, 3403, 3950),
    (7, 6): (3404, 3405), (4, 3): (3510, 3704, 3706, 3857), (3, 2): (3610,),
    (3, 1): (3611, 3612, 3859, 3860, 3861, 3956), (3, 4): (3701, 3978), (4, 2): (3864,),
    (4, 1): (3961,), (8, 6): (3973,), (2, 1): (3993,),
}
_NATIVE = {source: plot for plot, sources in _PLOTS.items() for source in sources}
_PLAYER = {
    810: (3, 4), 1020: (5, 5), 1301: (4, 3), 1302: (4, 4), 1320: (4, 3), 1325: (6, 7),
    1330: (6, 8), 1335: (4, 3), 2220: (4, 4), 2221: (6, 6), 2223: (8, 8), 3506: (2, 2),
}
_QUOTAS = {
    2220: (30, PIONEERS), 1335: (80, PIONEERS), 1320: (125, PIONEERS),
    1020: (25, SETTLERS), 820: (50, SETTLERS), 804: (50, SETTLERS), 2246: (50, SETTLERS),
    2558: (50, SETTLERS), 812: (80, SETTLERS), 813: (80, SETTLERS), 1017: (80, SETTLERS),
    1315: (80, SETTLERS), 1325: (240, SETTLERS), 819: (120, CITIZENS), 2221: (120, CITIZENS),
    814: (200, CITIZENS), 817: (400, CITIZENS), 1326: (400, CITIZENS), 1318: (400, CITIZENS),
    821: (600, CITIZENS), 1317: (600, CITIZENS), 824: (1100, CITIZENS), 1027: (1100, CITIZENS),
    1303: (50, SETTLERS), 1304: (50, SETTLERS), 1305: (200, CITIZENS), 1306: (200, CITIZENS),
    2223: (250, MERCHANTS), 1039: (750, MERCHANTS), 580: (1900, MERCHANTS),
    1313: (1900, MERCHANTS), 1330: (600, ARISTOCRATS),
}
_RESEARCH = {
    1341: _labels("Wells|Brunnen|Waterputten|Puits|Pozzi|Pozos"),
    823: _labels("Medicine|Medizin|Medicijnen|Médecine|Medicina|Medicina"),
    1006: _labels("Bowyer|Bogenmacher|Bogenmaker|Archerie|Arcaio|Arquero"),
    1037: _labels("Weapons|Waffen|Wapens|Armes|Armi|Armas"),
}
# Use the same short input > output convention in each language. The two
# Food profiles (and the optional Tavern) share these generic food names.
_PRODUCTS = {
    804: "Stone > bricks|Stein > Ziegel|Steen > bakstenen|Pierre > briques|Pietra > mattoni|Piedra > ladrillos",
    807: "Grass > wool|Gras > Wolle|Gras > wol|Herbe > laine|Erba > lana|Hierba > lana",
    809: "Food + drinks|Nahrung + Getränke|Voedsel + drank|Vivres + boissons|Cibo + bevande|Comida + bebidas",
    810: "Fish|Fisch|Vis|Poisson|Pesce|Pescado",
    812: "Spices|Gewürze|Specerijen|Épices|Spezie|Especias",
    813: "Tobacco|Tabak|Tabak|Tabac|Tabacco|Tabaco",
    814: "Cane > sugar|Rohr > Zucker|Riet > suiker|Canne > sucre|Canna > zucchero|Caña > azúcar",
    817: "Silk|Seide|Natuurzijde|Soie|Seta|Seda",
    819: "Cotton > wool|Baumwolle > Wolle|Katoen > wol|Coton > laine|Cotone > lana|Algodón > lana",
    820: "Grass > cattle|Gras > Schlachtvieh|Gras > vee|Herbe > bétail|Erba > bestiame|Hierba > ganado",
    821: "Blubber|Walspeck|Walvisspek|Graisse|Grasso|Grasa",
    823: "Herbs|Heilkräuter|Kruiden|Herbes|Erbe|Hierbas",
    824: "Furs|Pelze|Bont|Fourrures|Pellicce|Pieles",
    1006: "Wood + rope > bows/crossbows|Holz + Seil > Bögen/Armbrüste|Hout + touw > bogen/kruisbogen|Bois + corde > arcs/arbalètes|Legno + funi > archi/balestre|Madera + cuerda > arcos/ballestas",
    1017: "Ore + wood > iron|Erz + Holz > Eisen|Erts + hout > ijzer|Minerai + bois > fer|Minerale + legno > ferro|Mineral + madera > hierro",
    1020: "Wood + rope + cloth|Holz + Seil + Stoff|Hout + touw + stof|Bois + corde + tissu|Legno + funi + tessuto|Madera + cuerda + tela",
    1027: "Cloth + furs > clothing|Stoff + Pelz > Kleidung|Stof + bont > kleding|Tissu + fourrure > habits|Tessuto + pelli > abiti|Tela + pieles > ropa",
    1037: "Iron > swords|Eisen > Schwerter|IJzer > zwaarden|Fer > épées|Ferro > spade|Hierro > espadas",
    1039: "Gold + gems > jewellery|Gold + Edelsteine > Schmuck|Goud + edelstenen > sieraden|Or + gemmes > bijoux|Oro + gemme > gioielli|Oro + gemas > joyas",
    1474: "Leather + cloth > clothing|Leder + Stoff > Kleidung|Leer + stof > kleding|Cuir + tissu > habits|Cuoio + tessuto > abiti|Cuero + tela > ropa",
}
_BADGES = {1310: "basket", 1314: "cloth", 1313: "gem", 1315: "spice", 1317: "oil", 1318: "coat",
           1037: "sword", 1006: "bow", 804: "brick", 1017: "iron", 1027: "coat"}


def _recipe(building):
    if building.icon in ("canal_house", "compact") or building.ident in STREET_IDS or building.ident in PLAN_SIZES:
        return None
    if building.icon == "aristocrat":
        return 580
    if building.icon == "residence":
        return 501
    if building.icon == "ornament":
        return None
    if building.ident in EXTRA_JOBS:
        return EXTRA_JOBS[building.ident][1]
    return FUNCTIONAL.get(building.art_source)


def job_badge(building):
    if building.ident in DISTRICT_BADGES:
        return DISTRICT_BADGES[building.ident]
    if building.ident == TRIM:
        return "remove"
    if building.ident == DRAW:
        return "add"
    if building.ident in (CANAL, 1355, 1356, 1357):
        return "waves"
    if building.ident in (QUAY, SURVEY):
        return "brick"
    if building.ident in PLAN_SIZES:
        return "X".join(map(str, PLAN_SIZES[building.ident]))
    if building.ident == 1474:
        return "shoe"
    return _BADGES.get(_recipe(building), "")


def footprint(building):
    if building.ident in DISTRICT_PLOTS:
        return DISTRICT_PLOTS[building.ident]
    if building.ident in PLAN_SIZES:
        return PLAN_SIZES[building.ident]
    if building.ident in STREET_IDS or building.ident in (*CORNER_TOOLS, *DISTRICT_TOOLS):
        return (1, 1)
    if building.icon == "compact":
        return (2, 2)
    if building.icon == "canal_house":
        return (3, 3)
    recipe = _recipe(building)
    if recipe in (501, 580):
        return residence_footprint(building.ident)
    source = building.art_source
    if (recipe in (None, 1310, 1341, 2246, 2558, *STALL_RECIPES)
            or source in (3000, 3214, 3950, 3505)):
        return _NATIVE.get(source, (3, 3))
    return _PLAYER.get(recipe, (3, 3))


def _requirement(recipe, lang):
    if recipe in _QUOTAS:
        count, people = _QUOTAS[recipe]
        return f"{count} {people[lang]}"
    if recipe in _RESEARCH:
        if recipe == 1006:
            return RESEARCH[lang]
        return f"{RESEARCH[lang]} ({_RESEARCH[recipe][lang]})"
    return ""


def describe(building):
    if (building.icon == "compact" or building.art_source is None
            or building.ident in (*CORNER_TOOLS, *DISTRICT_BADGES, 1355, 1356, 1357)):
        return building.tooltips or building.labels
    recipe = _recipe(building)
    width, height = footprint(building)
    labels = {}
    for lang, name in (building.tooltips or building.labels).items():
        extra = RANDOM[lang] if recipe in (501, 580) else ""
        product = _PRODUCTS.get(1474 if building.ident == 1474 else recipe)
        if product:
            extra = _labels(product)[lang]
            if recipe == 1020:
                name = _labels(ROLES[1020])[lang]
            elif recipe in (1006, 1027, 1037, 1039):
                name = building.labels[lang].partition(" (")[0]
        fields = (name, extra, f"{width}x{height}", _requirement(recipe, lang))
        text = " · ".join(filter(None, fields))
        if len(text) > 72:
            text = " ".join(filter(None, fields))
        labels[lang] = text
    return labels


def _style(category):
    for style in STYLES:
        if (category.key == style.key and
                tuple(item.ident for item in category.functional[:2]) == (style.first, style.houses[-1])):
            return style
    return None


def choice_sources(category):
    style = _style(category)
    if style is None:
        return {}
    sources = {}
    for pos in (0, -1):
        base = style.houses[pos]
        sources[FIXED_IDS[base]] = (style.housing[pos], pos == -1)
        sources[base + 1] = (style.alternate_housing[pos], pos == -1)
    return sources


def choice_cells(category):
    from .culture_menu import ICONS, _Cell

    choices = []
    for offset, (ident, (_, elite)) in enumerate(choice_sources(category).items()):
        tier = ARISTOCRATS if elite else PIONEERS
        width, height = residence_footprint(ident)
        letter = "AB"[offset % 2]
        labels = {lang: " · ".join(filter(None, (
            f"{name} {letter}", f"{width}x{height}", _requirement(580 if elite else 501, lang)
        ))) for lang, name in tier.items()}
        choices.append(_Cell(ident, labels, ICONS["aristocrat" if elite else "residence"], badge=letter))
    return choices


def trade_cells(category):
    """Offer the same higher-tier definitions used by the stock overlay command."""
    from .culture_menu import ICONS, _Cell

    choices = []
    for building in category.functional:
        source = building.art_source
        if source not in TRADE_UPGRADES or building.alternate_ids != TRADE_UPGRADES[source]:
            continue
        width, height = footprint(building)
        role = FUNCTIONAL[source]
        for offset, ident in enumerate(building.alternate_ids, 1):
            level = "I" * (offset + 1)
            labels = {lang: f"{name} {level} · {width}x{height} · {_requirement(role + offset * 2, lang)}"
                      for lang, name in _labels(ROLES[role]).items()}
            choices.append(_Cell(ident, labels, ICONS["industry"], badge=level))
    return choices
