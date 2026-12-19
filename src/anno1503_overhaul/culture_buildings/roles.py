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
    823: "Herbs|Heilkräuter|Kruiden|Herbes|Erbe|Hierbas",
    824: "Trapper|Fallensteller|Vallenjager|Trappeur|Cacciatore|Trampero",
    1027: "Tailor|Schneider|Kleermaker|Tailleur|Sarto|Sastre",
    1037: "Swordsmith|Waffenschmied|Wapensmid|Armurier|Armaiolo|Armero",
    1039: "Goldsmith|Goldschmied|Goudsmid|Orfèvre|Orafo|Orfebre",
    1301: "Market|Markt|Markt|Marché|Mercato|Mercado",
    1310: "Food stall|Nahrungsstand|Voedselkraam|Alimentation|Alimentari|Alimentos",
    1320: "Chapel|Kapelle|Kapel|Chapelle|Cappella|Capilla",
    1325: "Church|Kirche|Kerk|Église|Chiesa|Iglesia",
    1330: "Cathedral|Kathedrale|Kathedraal|Cathédrale|Cattedrale|Catedral",
    1335: "Tavern|Wirtshaus|Taverne|Taverne|Taverna|Taberna",
    2246: "Watchtower|Wachturm|Wachttoren|Tour de guet|Torre di guardia|Atalaya",
}


def working_labels(source, template, labels):
    from .full_cultures import _labels

    # These are production choices. Never promise a non-existent cocoa or
    # footwear production chain under the original artwork's name.
    if source in (3409, 3979):
        return _labels(ROLES[template])
    if template in (804, 810, 812, 814, 817, 819, 823, 1039, 1335, 2246):
        return labels.copy()
    roles = _labels(ROLES[template])
    return {lang: f"{name} ({roles[lang]})" if roles[lang] != name else name
            for lang, name in labels.items()}
