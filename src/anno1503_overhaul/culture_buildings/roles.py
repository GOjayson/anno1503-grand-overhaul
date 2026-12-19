"""Localized stock roles for buildings whose appearance can hide their job."""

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
}


EXTRA_LABELS = {
    1472: "Bowyer (bows and crossbows)|Bogenmacher (Bögen und Armbrüste)|Bogenmaker (bogen en kruisbogen)|Archerie (arcs et arbalètes)|Arcaio (archi e balestre)|Arquero (arcos y ballestas)",
    1473: "Iron smelter|Eisenschmelze|IJzersmelterij|Fonderie de fer|Fonderia di ferro|Fundición de hierro",
    1474: "Shoemaker (leather and cloth)|Schuster (Leder und Stoffe)|Schoenmaker (leer en stoffen)|Cordonnier (cuir et tissu)|Calzolaio (cuoio e stoffa)|Zapatero (cuero y tela)",
}


def panel_names(labels):
    """Keep long job descriptions in tooltips. The native title bar can draw a blank instead."""
    return {lang: label.partition(" (")[0] if len(label) > 25 else label
            for lang, label in labels.items()}


def working_labels(source, template, labels):
    from .full_cultures import _labels

    if source == 3505:
        return _labels("Ice fishers' twin huts|Eisfischerhütten|Dubbele ijsvissershut|Huttes de pêche sur glace|Capanne di pesca sul ghiaccio|Cabañas de pesca en hielo")
    if source in (3506, 3515):
        return labels.copy()

    # Preserve the existing tailor's name alongside the new shoemaker.
    if source == 3979:
        return _labels(ROLES[template])
    if template in (804, 810, 812, 814, 817, 819, 823, 1039, 1335, 2246):
        return labels.copy()
    roles = _labels(ROLES[template])
    return {lang: f"{name} ({roles[lang]})" if roles[lang] != name else name
            for lang, name in labels.items()}
