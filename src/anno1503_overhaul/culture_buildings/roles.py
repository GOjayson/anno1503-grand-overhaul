"""Localized job descriptions and compact titles for placed buildings."""

from .cultural_jobs import JOB_ROLES, barricade_labels

# Titles of 32 bytes and up have appeared blank in the selection panel.
# Keep this budget separate from the longer construction menu tooltips.
PANEL_TITLE_BYTES = 31

# These are short descriptions of the player templates, independent of NPC names.
# Keep the art name visible for picking between e.g. two different chapels.
ROLES = {
    804: "Stonemason|Steinmetz|Steenhouwer|Tailleur de pierre|Scalpellino|Cantero",
    807: "Sheep farm|Schaffarm|Schapenboerderij|Bergerie|Ovile|Ovejas",
    809: "Small farm|Kleine Farm|Kleine boerderij|Petite ferme|Piccola fattoria|Granja pequeña",
    810: "Fishing|Fischfang|Visserij|Pêche|Pesca|Pesca",
    812: "Spices|Gewürze|Specerijen|Épices|Spezie|Especias",
    813: "Tobacco farm|Tabakplantage|Tabaksplantage|Plantation de tabac|Tabacco|Tabaco",
    814: "Sugar|Zucker|Suiker|Sucre|Zucchero|Azúcar",
    817: "Silk|Seide|Zijde|Soie|Seta|Seda",
    819: "Cotton|Baumwolle|Katoen|Coton|Cotone|Algodón",
    820: "Cattle farm|Rinderfarm|Veeboerderij|Élevage bovin|Bovini|Ganadería",
    821: "Blubber|Walspeck|Walvisspek|Graisse de baleine|Grasso di balena|Grasa de ballena",
    823: "Herbs|Heilkräuter|Kruiden|Herbes|Erbe|Hierbas",
    824: "Trapper|Fallensteller|Vallenjager|Trappeur|Cacciatore|Trampero",
    1027: "Tailor|Schneider|Kleermaker|Tailleur|Sarto|Sastre",
    1037: "Swordsmith|Waffenschmied|Wapensmid|Armurier|Armaiolo|Armero",
    1039: "Goldsmith|Goldschmied|Goudsmid|Orfèvre|Orafo|Orfebre",
    1301: "Market|Markt|Markt|Marché|Mercato|Mercado",
    1302: "Warehouse|Kontor|Pakhuis|Entrepôt|Magazzino|Almacén",
    1310: "Food stall|Nahrungsstand|Voedselkraam|Alimentation|Alimentari|Alimentos",
    1320: "Chapel|Kapelle|Kapel|Chapelle|Cappella|Capilla",
    1325: "Church|Kirche|Kerk|Église|Chiesa|Iglesia",
    1326: "Gallows|Galgen|Galg|Potence|Patibolo|Horca",
    1330: "Cathedral|Kathedrale|Kathedraal|Cathédrale|Cattedrale|Catedral",
    1335: "Tavern|Wirtshaus|Taverne|Taverne|Taverna|Taberna",
    1341: "Well|Brunnen|Waterput|Puits|Pozzo|Pozo",
    2220: "Small fort|Kleine Burg|Klein fort|Petit fort|Forte piccolo|Fuerte pequeño",
    2221: "Medium fort|Mittlere Burg|Middelgroot fort|Fort moyen|Forte medio|Fuerte mediano",
    2223: "Large fort|Große Burg|Groot fort|Grand fort|Forte grande|Fuerte grande",
    2246: "Watchtower|Wachturm|Wachttoren|Tour de guet|Torre di guardia|Atalaya",
    3506: "Ice fishing hole|Eisloch|Bijt in het ijs|Trou de pêche sur glace|Foro nel ghiaccio|Agujero de pesca en hielo",
    **JOB_ROLES,
}


EXTRA_LABELS = {
    1472: "Bowyer (bows and crossbows)|Bogenmacher (Bögen und Armbrüste)|Bogenmaker (bogen en kruisbogen)|Archerie (arcs et arbalètes)|Arcaio (archi e balestre)|Arquero (arcos y ballestas)",
    1473: "Iron smelter|Eisenschmelze|IJzersmelterij|Fonderie de fer|Fonderia di ferro|Fundición de hierro",
    1474: "Shoemaker (leather and cloth)|Schuster (Leder und Stoffe)|Schoenmaker (leer en stoffen)|Cordonnier (cuir et tissu)|Calzolaio (cuoio e stoffa)|Zapatero (cuero y tela)",
}


# Compact household titles in LABEL_LANGUAGES order. The build menu keeps
# the full residence descriptions in its tooltips.
ARISTOCRAT_TITLES = {
    "VENETIAN": "Venetian Aristocrats|Venezianische Adlige|Venetiaanse aristocraten|Aristocrates vénitiens|Aristocratici veneziani|Aristócratas venecianos",
    "AFRICAN": "African Aristocrats|Afrikanische Adlige|Afrikaanse aristocraten|Aristocrates africains|Aristocratici africani|Aristócratas africanos",
    "MOORISH": "Moorish Aristocrats|Maurische Adlige|Moorse aristocraten|Aristocrates maures|Aristocratici moreschi|Aristócratas moriscos",
    "BEDOUIN": "Bedouin Aristocrats|Beduinische Adlige|Bedoeïenenadel|Aristocrates bédouins|Aristocratici beduini|Aristócratas beduinos",
    "MONGOLIAN": "Mongolian Aristocrats|Mongolische Adlige|Mongoolse aristocraten|Aristocrates mongols|Aristocratici mongoli|Aristócratas mongoles",
    "AZTEC": "Aztec Aristocrats|Aztekische Adlige|Azteekse aristocraten|Aristocrates aztèques|Aristocratici aztechi|Aristócratas aztecas",
    "INUIT": "Inuit Aristocrats|Inuit-Adlige|Inuit-aristocraten|Aristocrates inuits|Aristocratici inuit|Aristócratas inuit",
    "NATIVEAM": "Native American Aristocrats|Nordamerikanische Adlige|Inheems-Amerikaanse adel|Aristocrates amérindiens|Aristocratici amerindi|Aristócratas amerindios",
    "POLYNESIAN": "Polynesian Aristocrats|Polynesische Adlige|Polynesische aristocraten|Aristocrates polynésiens|Aristocratici polinesiani|Aristócratas polinesios",
    "PIRATE": "Pirate Aristocrats|Piratenadlige|Piratenadel|Aristocrates pirates|Aristocratici pirati|Aristócratas piratas",
}


# Where even a short decoration marker would overflow, use a shorter
# translation of the asset name. Never truncate a name mid-word.
_SHORT_DECORATIONS = {
    3012: {"fr": "Cabane à épices"},
    3206: {"fr": "Yourte du carrier"},
    3209: {"fr": "Yourte militaire carrée"},
    3310: {"fr": "Foyer africain"},
    3405: {"de": "Tempel mit 4 Eingängen", "it": "Tempio a 4 ingressi", "es": "Templo de 4 entradas"},
    3502: {"fr": "Ours polaires", "it": "Orsi polari", "es": "Osos polares"},
    3515: {"fr": "Graisse de baleine", "it": "Grasso di balena", "es": "Grasa de ballena"},
    3613: {"fr": "Tente à canne à sucre", "it": "Canna da zucchero", "es": "Tienda de caña de azúcar"},
    3614: {"fr": "Tente du coton"},
    3706: {"fr": "Cabane du charpentier", "it": "Capanna del carpentiere", "es": "Taller naval"},
    3711: {"it": "Bachi da seta", "es": "Gusanos de seda"},
    3978: {"de": "Fischerhütte Venedigs", "fr": "Pêcherie vénitienne",
           "it": "Capanno da pesca veneto", "es": "Pesquería veneciana"},
    3987: {"it": "Lastra della piazza"},
}


def decoration_names(source, labels):
    """Keep the mode visible even when the working version uses the same art."""
    from .full_cultures import _labels

    modes = _labels("decorative|Dekoration|decoratie|décoration|decorazione|decoración")
    short_modes = _labels("decor|Deko|sier|déco|dec.|dec.")
    tooltips = {lang: f"{name} ({modes[lang]})" for lang, name in labels.items()}
    titles = tooltips.copy()
    for lang, text in tooltips.items():
        if len(text.encode("cp1252")) > PANEL_TITLE_BYTES:
            name = _SHORT_DECORATIONS.get(source, {}).get(lang, labels[lang])
            titles[lang] = f"{name} ({short_modes[lang]})"
    return titles, tooltips


def panel_names(labels):
    """Keep long job descriptions in tooltips. The native title bar can draw a blank instead."""
    return {lang: label.partition(" (")[0] if len(label) > 25 else label
            for lang, label in labels.items()}


def working_labels(source, template, labels):
    from .full_cultures import _labels

    if source == 3505:
        return _labels("Ice fishers' twin huts|Eisfischerhütten|Dubbele ijsvissershut|Huttes de pêche sur glace|Capanne di pesca sul ghiaccio|Cabañas de pesca en hielo")
    if source in (3506, 3515, 3862):
        return labels.copy()
    if template == 2558:
        return barricade_labels(source)

    # Preserve the existing tailor's name alongside the new shoemaker.
    if source == 3979:
        return _labels(ROLES[template])
    if template in (804, 810, 812, 814, 817, 819, 823, 1039, 1335):
        return labels.copy()
    roles = _labels(ROLES[template])
    return {lang: f"{name} ({roles[lang]})" if roles[lang] != name else name
            for lang, name in labels.items()}
