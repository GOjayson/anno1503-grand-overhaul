"""Localized help for the installed Food recipe, including Tavern drinks."""

from __future__ import annotations

import re

from .alcohol_resources import _NAMES as _DRINK_NAMES
from .food_diet import TIER_ORDER, active_weights
from .food_locales import _LABELS as _FOOD_NAMES


# Use the same names as Texte.dat and keep its order separate from diet order.
_FOOD_CHAINS = {
    "NAHRUNG": "PK_Nahrung_FH",
    "WILD2": "PK_Nahrung_JH",
    "KART2": "PK_Nahrung_KF",
    "BROT2": "PK_Nahrung_GF",
    "MEAT2": "PK_Nahrung_RF",
}
_DRINK_CHAINS = ("PK_Alkohol_KF", "PK_Alkohol_B", "PK_Alkohol_RB")
_STALLS = ("Nahrungsstand", "Schmuckstand", "Weinstand")
_TIERS = ("Pioniere", "Siedler", "Buerger", "Kaufleute", "Aristokraten")
_HINTS = (
    "IH_Felderfalsch_Kleinbauer", "IH_Produktionfehlt_alkohol",
    "IH_Produktionfehlt_Nahrung", "IH_marktstandfehlt_nahrung",
)
KEEP_COSTS = frozenset({
    "Fischerhuette", "Jagdhuette", "Kleine_Farm", "Baeckerei", "Fleischerei",
    "Brauerei", "Rumbrennerei", "Nahrungsstand",
    "Hopfenfarm", "Zuckerrohrplantage", "Rinderfarm",
})
REPLACE = KEEP_COSTS.union(
    {"Nahrung", "Alkohol", "PK_Nahrung", "PK_Alkohol", "Produktion_stilllegen", "Wirtshaus",
     "R_Hopfen", "R_Zuckerrohr", "R_Getreide", "R_Mehl", "R_Schlachtvieh",
     "Hopfenfeld", "Zuckerrohrfeld",
     "IH_Produktionfehlt_Salz_wie", "IH_Rohstoff_Fehlt_Salzstein_Wie"},
    _FOOD_CHAINS.values(), _DRINK_CHAINS, _HINTS, (stem + "_wie" for stem in _HINTS),
)


def index_links(locale: str) -> dict[str, str]:
    """Route goods to their specific chains instead of the two shared stock entries."""
    names = _FOOD_NAMES[locale] + _DRINK_NAMES[locale]
    links = dict(zip(names, (*_FOOD_CHAINS.values(), *_STALLS, *_DRINK_CHAINS), strict=True))
    column = _LOCALES.index(locale)
    links[_TEXT["prices_index"][column]] = "Wirtshaus"
    links[_TEXT["large"][column]] = "Wirtshaus"
    links[_TEXT["service_index"][column]] = "Einwohnerstatus"
    return links


_TIER_NAMES = {
    "Eng": ("Pioneers", "Settlers", "Citizens", "Merchants", "Aristocrats"),
    "Fra": ("Pionniers", "Colons", "Citoyens", "Marchands", "Aristocrates"),
    "Ger": ("Pioniere", "Siedler", "Bürger", "Kaufleute", "Aristokraten"),
    "Ita": ("Pionieri", "Coloni", "Cittadini", "Mercanti", "Aristocratici"),
    "Nl": ("Pioniers", "Kolonisten", "Burgers", "Kooplieden", "Aristocraten"),
    "Spa": ("Pioneros", "Colonos", "Ciudadanos", "Mercaderes", "Aristócratas"),
}

# Each row follows the same locale order. The bracketed targets refer to existing
# help topics, so context help, the production chains and the index stay connected.
_LOCALES = ("Eng", "Fra", "Ger", "Ita", "Nl", "Spa")
_TEXT = {
    "food": ("Food", "Alimentation", "Nahrung", "Cibo", "Voedsel", "Alimentos"),
    "tavern": ("Tavern", "Taverne", "Wirtshaus", "Taverna", "Taveerne", "Taberna"),
    "prices_index": (
        "Tavern prices", "Prix à la taverne", "Wirtshauspreise",
        "Prezzi della taverna", "Prijzen in de taveerne", "Precios de la taberna",
    ),
    "service_index": (
        "Tavern service", "Service de la taverne", "Getränkeversorgung",
        "Servizio della taverna", "Drankvoorziening", "Servicio de taberna",
    ),
    "more": ("More", "Détails", "Mehr", "Dettagli", "Meer", "Detalles"),
    "diet": (
        "Select a house to see which foods have reached it. The Food bar counts only unlocked foods for its current tier. Warehouse stock alone does not fill the bar.",
        "Sélectionnez une maison pour voir les aliments livrés. La jauge tient compte des aliments débloqués pour le niveau actuel. Les stocks de l'entrepôt ne suffisent pas.",
        "Wählen Sie ein Haus, um die gelieferten Lebensmittel zu sehen. Der Balken zählt nur freigeschaltete Waren der aktuellen Stufe. Vorräte im Kontor allein reichen nicht.",
        "Seleziona una casa per vedere i cibi consegnati. La barra considera solo i cibi sbloccati per il livello attuale. Le scorte in magazzino da sole non bastano.",
        "Klik op een huis om te zien welk voedsel er is bezorgd. De balk telt alleen vrijgespeelde producten voor het huidige niveau mee. Voorraad in het pakhuis alleen is niet genoeg.",
        "Selecciona una casa para ver los alimentos entregados. La barra solo cuenta los alimentos desbloqueados para el nivel actual. Las reservas del almacén no bastan.",
    ),
    "growth": (
        "Food deliveries affect growth, population loss and promotion. Each food covers only its share. Fish and potatoes together meet 90% of a Pioneer household's needs for food.",
        "Les livraisons influencent la croissance, les départs et la progression. Chaque aliment a sa part. Le poisson et les pommes de terre couvrent 90 % des besoins alimentaires des pionniers.",
        "Die Versorgung beeinflusst Wachstum, Abwanderung und Aufstieg. Jede Ware deckt nur ihren Anteil. Fisch und Kartoffeln decken zusammen 90 % des Nahrungsbedarfs der Pioniere.",
        "Le consegne influiscono su crescita, abbandono delle case e avanzamento. Ogni cibo copre solo la propria quota. Pesce e patate soddisfano insieme il 90% del fabbisogno alimentare dei pionieri.",
        "Leveringen bepalen mede de groei, het vertrek van inwoners en de overgang naar een hoger niveau. Elk product telt tot zijn eigen aandeel. Vis en aardappelen dekken samen 90% van de voedselbehoefte van pioniers.",
        "Las entregas influyen en el crecimiento, la pérdida de población y el ascenso. Cada alimento cubre solo su parte. El pescado y las patatas cubren juntos el 90% de las necesidades alimentarias de los pioneros.",
    ),
    "market": (
        "Build near a warehouse or market hall. Each of the five foods and [Salz|salt] has its own price, stock and sales switch. Select a good to pause or resume sales.",
        "Construisez près d'un entrepôt ou d'un marché. Les cinq aliments et le [Salz|sel] ont chacun leur prix et leur stock. Sélectionnez un produit pour suspendre ou reprendre sa vente.",
        "Bauen Sie in der Nähe eines Kontors oder Markthaupthauses. Jedes der fünf Lebensmittel und [Salz|Salz] hat einen eigenen Preis und Bestand. Klicken Sie auf die Ware, um den Verkauf ein- oder auszuschalten.",
        "Costruisci vicino a un magazzino o a un mercato. I cinque cibi e il [Salz|sale] hanno ciascuno prezzo e scorta propri. Seleziona un prodotto per sospenderne o riprenderne la vendita.",
        "Bouw dicht bij een pakhuis of markthal. De vijf voedingsmiddelen en [Salz|zout] hebben elk hun eigen prijs en voorraad. Klik op een product om de verkoop te stoppen of te hervatten.",
        "Construye cerca de un almacén o mercado. Cada uno de los cinco alimentos y la [Salz|sal] tiene su propio precio y existencias. Selecciona un producto para suspender o reanudar su venta.",
    ),
    "salt_chain": (
        "Place a [Salzbergwerk|salt mine] on a deposit and a [Saline|salt works] within reach of the mine. Connect both entrances to roads. The works turns rock salt into salt for the food market.",
        "Placez une [Salzbergwerk|mine de sel] sur un gisement et une [Saline|saline] à portée de la mine. Reliez les deux entrées à la route. La saline fournit le sel du marché alimentaire.",
        "Bauen Sie ein [Salzbergwerk|Salzbergwerk] auf einem Vorkommen und eine [Saline|Saline] in Reichweite. Schließen Sie beide Eingänge an Straßen an. Die Saline verarbeitet Salzstein zu Salz für den Lebensmittelmarkt.",
        "Colloca una [Salzbergwerk|miniera di sale] su un giacimento e una [Saline|salina] a portata della miniera. Collega entrambi gli ingressi alla strada. La salina produce sale per il mercato alimentare.",
        "Bouw een [Salzbergwerk|zoutmijn] op een zoutader en een [Saline|zoutraffinaderij] binnen bereik van de mijn. Sluit beide ingangen aan op een weg. De raffinaderij verwerkt bergzout tot zout voor de voedselmarkt.",
        "Coloca una [Salzbergwerk|mina de sal] en un yacimiento y una [Saline|salina] a su alcance. Conecta ambas entradas a la carretera. La salina produce sal para el mercado de alimentos.",
    ),
    "stalls": (
        "Residents buy food at the food market and drinks at the Tavern. Wine and jewelry still have their own stands.",
        "Les habitants achètent les aliments au marché alimentaire et les boissons à la taverne. Le vin et les bijoux gardent leurs propres étals.",
        "Die Einwohner kaufen Nahrung auf dem Lebensmittelmarkt und Getränke im Wirtshaus. Wein und Schmuck gibt es weiterhin an eigenen Ständen.",
        "Gli abitanti acquistano cibo al mercato alimentare e bevande in taverna. Vino e gioielli conservano i propri banchi.",
        "Inwoners kopen voedsel op de voedselmarkt en drank in de taveerne. Wijn en juwelen hebben nog steeds hun eigen kraam.",
        "Los habitantes compran comida en el mercado de alimentos y bebidas en la taberna. El vino y las joyas conservan sus propios puestos.",
    ),
    "fish": (
        "Pioneers can build a [Fischerhuette|fishing hut] on the coast near a warehouse. This hut needs fishing grounds at sea.",
        "Les pionniers peuvent construire une [Fischerhuette|cabane de pêcheur] sur la côte près d'un entrepôt. Cette cabane a besoin d'eaux poissonneuses en mer.",
        "Pioniere können eine [Fischerhuette|Fischerhütte] an der Küste nahe einem Kontor bauen. Diese Hütte braucht Fischgründe im Meer.",
        "I pionieri possono costruire una [Fischerhuette|capanna del pescatore] sulla costa vicino a un magazzino. Questa capanna richiede acque marine pescose.",
        "Pioniers kunnen een [Fischerhuette|vissershut] aan de kust bij een pakhuis bouwen. Deze hut heeft visrijk zeewater nodig.",
        "Los pioneros pueden construir una [Fischerhuette|cabaña de pescador] en la costa cerca de un almacén. Esta cabaña necesita bancos de peces en el mar.",
    ),
    "salt": (
        "The food market sells salt separately. Salt does not contribute to the [Nahrung|Food] bar.",
        "Le marché alimentaire vend le sel séparément. Le sel ne contribue pas à la jauge d'[Nahrung|alimentation].",
        "Der Lebensmittelmarkt verkauft Salz gesondert. Salz zählt nicht für den Balken [Nahrung|Nahrung].",
        "Il mercato alimentare vende il sale separatamente. Il sale non contribuisce alla barra del [Nahrung|cibo].",
        "De voedselmarkt verkoopt zout apart. Zout telt niet mee voor de balk [Nahrung|Voedsel].",
        "El mercado de alimentos vende la sal por separado. La sal no cuenta para la barra de [Nahrung|alimentos].",
    ),
    "hop": (
        "Plant [Hopfenfeld|hop fields] within the farm's reach. For a good harvest choose a fertile northern island.",
        "Plantez des [Hopfenfeld|champs de houblon] autour de la ferme. Privilégiez une île fertile du nord pour une bonne récolte.",
        "Legen Sie [Hopfenfeld|Hopfenfelder] im Einzugsbereich der Farm an. Wählen Sie für gute Ernten eine fruchtbare Insel im Norden.",
        "Pianta [Hopfenfeld|campi di luppolo] intorno alla fattoria. Per un buon raccolto scegli un'isola fertile del nord.",
        "Leg [Hopfenfeld|hopvelden] aan binnen het bereik van de boerderij. Kies voor een goede oogst een vruchtbaar eiland in het noorden.",
        "Planta [Hopfenfeld|campos de lúpulo] al alcance de la granja. Elige una isla fértil del norte para obtener una buena cosecha.",
    ),
    "cane": (
        "Plant [Zuckerrohrfeld|sugarcane fields] within the plantation's reach. Look for fertile jungle land.",
        "Plantez des [Zuckerrohrfeld|champs de canne à sucre] autour de la plantation. Cherchez une terre fertile dans la jungle.",
        "Legen Sie [Zuckerrohrfeld|Zuckerrohrfelder] im Einzugsbereich der Plantage an. Suchen Sie fruchtbaren Boden im Dschungel.",
        "Pianta [Zuckerrohrfeld|campi di canna da zucchero] intorno alla piantagione. Cerca terreno fertile nella giungla.",
        "Leg [Zuckerrohrfeld|suikerrietvelden] aan binnen het bereik van de plantage. Zoek vruchtbare grond in het oerwoud.",
        "Planta [Zuckerrohrfeld|campos de caña de azúcar] al alcance de la plantación. Busca terreno fértil en la selva.",
    ),
    "game": (
        "Place a [Jagdhuette|hunting lodge] near woodland with [Wildtiere|wild animals]. Hunters supply game meat and hides for the [Gerberei|tannery].",
        "Placez une [Jagdhuette|cabane de chasse] près de bois peuplés d'[Wildtiere|animaux sauvages]. La chasse fournit du gibier et des peaux pour la [Gerberei|tannerie].",
        "Bauen Sie eine [Jagdhuette|Jagdhütte] an einem Wald mit [Wildtiere|Wildtieren]. Die Jagd liefert Wildbret und Häute für die [Gerberei|Gerberei].",
        "Costruisci una [Jagdhuette|capanna del cacciatore] vicino a un bosco con [Wildtiere|animali selvatici]. La caccia fornisce selvaggina e pelli per la [Gerberei|conceria].",
        "Bouw een [Jagdhuette|jagershut] bij een bos met [Wildtiere|wild]. De jacht levert wildvlees en huiden voor de [Gerberei|looierij].",
        "Sitúa una [Jagdhuette|cabaña de cazador] cerca de un bosque con [Wildtiere|animales salvajes]. La caza suministra carne de caza y pieles para la [Gerberei|curtiduría].",
    ),
    "farm": (
        "Plant [Kartoffelfeld|potato fields] within reach of the [Kleine_Farm|small farm] from the start. Each harvest supplies both potatoes and vodka. Grass and empty land yield neither.",
        "Dès le début, plantez des [Kartoffelfeld|champs de pommes de terre] autour de la [Kleine_Farm|petite ferme]. Chaque récolte fournit des pommes de terre et de la vodka. Les prés et les terrains vides ne donnent rien.",
        "Legen Sie von Anfang an [Kartoffelfeld|Kartoffelfelder] im Einzugsbereich der [Kleine_Farm|kleinen Farm] an. Jede Ernte liefert Kartoffeln und Wodka. Weiden und leere Flächen liefern beides nicht.",
        "Pianta [Kartoffelfeld|campi di patate] intorno alla [Kleine_Farm|piccola fattoria] fin dall'inizio. Ogni raccolto fornisce patate e vodka. Pascoli e terreni vuoti non danno nulla.",
        "Leg vanaf het begin [Kartoffelfeld|aardappelvelden] aan binnen het bereik van de [Kleine_Farm|kleine boerderij]. Elke oogst levert aardappelen en wodka. Gras en lege grond leveren geen van beide op.",
        "Planta [Kartoffelfeld|campos de patatas] al alcance de la [Kleine_Farm|granja pequeña] desde el inicio. Cada cosecha proporciona patatas y vodka. Los pastos y los terrenos vacíos no producen ninguno de los dos.",
    ),
    "switch": (
        "The farm uses only its own harvest. Click either product to stop or restart it. Even when one store is full, the other product can still be made.",
        "La ferme utilise uniquement sa propre récolte. Cliquez sur un produit pour arrêter ou relancer sa production. Si un stock est plein, l'autre production peut continuer.",
        "Die Farm verarbeitet nur ihre eigene Ernte. Klicken Sie auf eine Ware, um die Produktion ein- oder auszuschalten. Ist ein Lager voll, kann die andere Produktion weiterlaufen.",
        "La fattoria usa solo il proprio raccolto. Fai clic su un prodotto per fermare o riavviare la produzione. Se una scorta è piena, l'altra produzione può continuare.",
        "De boerderij verwerkt alleen de eigen oogst. Klik op een product om de productie te stoppen of te hervatten. Als één voorraad vol is, kan de andere productie doorgaan.",
        "La granja solo utiliza su propia cosecha. Haz clic en un producto para detener o reanudar su producción. Si se llena un depósito, la otra producción puede continuar.",
    ),
    "bread": (
        "A [Muehle|mill] grinds grain from a [Getreidefarm|grain farm] into [R_Mehl|flour]. Build a [Baeckerei|bakery] within reach of the mill to supply bread from the Citizen tier onward.",
        "Le [Muehle|moulin] transforme les céréales de la [Getreidefarm|ferme céréalière] en [R_Mehl|farine]. Placez une [Baeckerei|boulangerie] à proximité pour fournir du pain à partir du niveau des citoyens.",
        "Die [Muehle|Mühle] mahlt Getreide der [Getreidefarm|Getreidefarm] zu [R_Mehl|Mehl]. Bauen Sie eine [Baeckerei|Bäckerei] in Reichweite der Mühle. Ab der Bürgerstufe brauchen die Einwohner Brot.",
        "Il [Muehle|mulino] trasforma il grano della [Getreidefarm|fattoria di cereali] in [R_Mehl|farina]. Costruisci un [Baeckerei|forno] nelle vicinanze per fornire pane dal livello dei cittadini in poi.",
        "De [Muehle|molen] maalt graan van de [Getreidefarm|graanboerderij] tot [R_Mehl|meel]. Bouw een [Baeckerei|bakkerij] binnen bereik van de molen. Vanaf het niveau van burgers hebben inwoners brood nodig.",
        "El [Muehle|molino] transforma el grano de la [Getreidefarm|granja de cereales] en [R_Mehl|harina]. Construye una [Baeckerei|panadería] cerca para suministrar pan a partir del nivel de los ciudadanos.",
    ),
    "meat": (
        "Leave pasture for the [Rinderfarm|cattle farm]. A nearby [Fleischerei|butcher] turns [R_Schlachtvieh|cattle] into meat for Settlers and higher tiers.",
        "Réservez des pâturages à l'[Rinderfarm|élevage bovin]. Une [Fleischerei|boucherie] proche transforme le [R_Schlachtvieh|bétail] en viande pour les colons et les niveaux suivants.",
        "Lassen Sie Weideland für die [Rinderfarm|Rinderfarm] frei. Eine nahe [Fleischerei|Fleischerei] verarbeitet [R_Schlachtvieh|Schlachtvieh] zu Fleisch für Siedler und höhere Stufen.",
        "Lascia pascoli per l'[Rinderfarm|allevamento di bovini]. Una [Fleischerei|macelleria] vicina trasforma il [R_Schlachtvieh|bestiame] in carne per i coloni e i livelli successivi.",
        "Laat weiland vrij rond de [Rinderfarm|veehouderij]. Een [Fleischerei|slagerij] in de buurt verwerkt [R_Schlachtvieh|vee] tot vlees voor kolonisten en hogere niveaus.",
        "Deja pastos alrededor de la [Rinderfarm|granja de ganado]. Una [Fleischerei|carnicería] cercana transforma el [R_Schlachtvieh|ganado] en carne para los colonos y niveles superiores.",
    ),
    "beer": (
        "At 360 Settlers, build a [Brauerei|brewery] near a [Hopfenfarm|hop farm]. It brews beer from [R_Hopfen|hops].",
        "À 360 colons, construisez une [Brauerei|brasserie] près d'une [Hopfenfarm|houblonnière]. Le [R_Hopfen|houblon] sert à brasser la bière.",
        "Bauen Sie ab 360 Siedlern eine [Brauerei|Brauerei] nahe einer [Hopfenfarm|Hopfenfarm]. Aus [R_Hopfen|Hopfen] entsteht Bier.",
        "A 360 coloni costruisci un [Brauerei|birrificio] vicino a una [Hopfenfarm|coltivazione di luppolo]. Il [R_Hopfen|luppolo] serve a produrre birra.",
        "Bouw bij 360 kolonisten een [Brauerei|brouwerij] in de buurt van een [Hopfenfarm|hopboerderij]. De brouwerij maakt bier van [R_Hopfen|hop].",
        "Con 360 colonos, construye una [Brauerei|cervecería] junto a una [Hopfenfarm|granja de lúpulo]. El [R_Hopfen|lúpulo] se utiliza para elaborar cerveza.",
    ),
    "rum": (
        "At 200 Citizens, build a [Rumbrennerei|distillery] near a [Zuckerrohrplantage|sugarcane plantation]. It makes rum from [R_Zuckerrohr|sugarcane].",
        "À 200 citoyens, construisez une [Rumbrennerei|distillerie] près d'une [Zuckerrohrplantage|plantation de canne à sucre]. La [R_Zuckerrohr|canne à sucre] sert à produire du rhum.",
        "Bauen Sie ab 200 Bürgern eine [Rumbrennerei|Rumbrennerei] nahe einer [Zuckerrohrplantage|Zuckerrohrplantage]. Aus [R_Zuckerrohr|Zuckerrohr] entsteht Rum.",
        "A 200 cittadini costruisci una [Rumbrennerei|distilleria] vicino a una [Zuckerrohrplantage|piantagione di canna da zucchero]. La [R_Zuckerrohr|canna da zucchero] serve a produrre rum.",
        "Bouw bij 200 burgers een [Rumbrennerei|stokerij] in de buurt van een [Zuckerrohrplantage|suikerrietplantage]. De stokerij maakt rum van [R_Zuckerrohr|suikerriet].",
        "Con 200 ciudadanos, construye una [Rumbrennerei|destilería] junto a una [Zuckerrohrplantage|plantación de caña de azúcar]. La [R_Zuckerrohr|caña de azúcar] se usa para producir ron.",
    ),
    "serve": (
        "At 80 Pioneers, choose the Small Tavern under [Oeffentliche_Gebaeude|Public buildings]. Face its entrance towards a road and keep houses within reach.",
        "À 80 pionniers, choisissez la petite taverne dans [Oeffentliche_Gebaeude|Bâtiments publics]. Orientez l'entrée vers une route et placez les maisons à sa portée.",
        "Wählen Sie ab 80 Pionieren unter [Oeffentliche_Gebaeude|Öffentliche Gebäude] das kleine Wirtshaus. Richten Sie den Eingang zur Straße aus und achten Sie auf Wohnhäuser im Einzugsbereich.",
        "A 80 pionieri scegli la taverna piccola in [Oeffentliche_Gebaeude|Edifici pubblici]. Rivolgi l'ingresso verso una strada e includi le case nel raggio d'azione.",
        "Kies bij 80 pioniers de kleine taveerne onder [Oeffentliche_Gebaeude|Openbare gebouwen]. Richt de ingang naar een weg en zorg dat de huizen binnen het bereik liggen.",
        "Con 80 pioneros, elige la taberna pequeña en [Oeffentliche_Gebaeude|Edificios públicos]. Orienta la entrada hacia un camino y procura que las casas queden a su alcance.",
    ),
    "porter": (
        "The porter collects one drink per trip from a warehouse or market hall. The Tavern can sell it once he returns.",
        "Le porteur va chercher une seule boisson par trajet à l'entrepôt ou au marché. La taverne peut la vendre dès son retour.",
        "Der Träger holt pro Gang eine Getränkesorte aus dem Kontor oder Markthaupthaus. Erst bei seiner Rückkehr kann das Wirtshaus sie verkaufen.",
        "Il portatore preleva un solo tipo di bevanda per viaggio dal magazzino o dal mercato. La taverna può venderla al suo ritorno.",
        "De drager haalt per rit één soort drank uit het pakhuis of de markthal. De taveerne kan de drank verkopen zodra hij terug is.",
        "El porteador recoge un tipo de bebida por viaje en el almacén o el mercado. La taberna puede venderla cuando regresa.",
    ),
    "prices": (
        "Base prices in coins per tonne are listed below. Each column in the Tavern panel shows local stock, capacity and the current price including climate and world bonuses.",
        "Les prix de base ci-dessous sont en pièces par tonne. Chaque colonne de la taverne indique le stock local, la capacité et le prix actuel, bonus du climat et du monde compris.",
        "Die folgenden Grundpreise gelten in Münzen pro Tonne. Im Wirtshaus zeigt jede Spalte den Vorrat vor Ort, die Lagerkapazität und den aktuellen Preis mit Klima- und Weltboni.",
        "I prezzi base qui sotto sono in monete per tonnellata. Ogni colonna della taverna mostra le scorte locali, la capacità e il prezzo attuale con i bonus del clima e del mondo.",
        "Hieronder staan de basisprijzen in goudstukken per ton. Elke kolom in de taveerne toont de plaatselijke voorraad, de opslagruimte en de actuele prijs inclusief klimaat- en wereldbonussen.",
        "Los precios base se indican en monedas por tonelada. Cada columna de la taberna muestra las existencias locales, la capacidad y el precio actual con las bonificaciones del clima y del mundo.",
    ),
    "small": (
        "Small Tavern", "Petite taverne", "Kleines Wirtshaus", "Taverna piccola", "Kleine taveerne", "Taberna pequeña",
    ),
    "large": (
        "Large Tavern", "Grande taverne", "Großes Wirtshaus", "Taverna grande", "Grote taveerne", "Taberna grande",
    ),
    "capacity": (
        "t per drink", "t par boisson", "t je Getränk", "t per bevanda", "ton per drank", "t por bebida",
    ),
    "tavern_cost": (
        "{coins} coins, {wood} t of wood, {bricks} t of bricks and {tools} t of tools. Upkeep costs {upkeep} coins.",
        "{coins} pièces, {wood} t de bois, {bricks} t de briques et {tools} t d'outils. L'entretien coûte {upkeep} pièces.",
        "{coins} Goldstücke, {wood} t Holz, {bricks} t Ziegel und {tools} t Werkzeug. Der Betrieb kostet {upkeep} Goldstücke.",
        "{coins} monete, {wood} t di legno, {bricks} t di mattoni e {tools} t di attrezzi. La gestione costa {upkeep} monete.",
        "{coins} goudstukken, {wood} ton hout, {bricks} ton bakstenen en {tools} ton gereedschap. Het onderhoud kost {upkeep} goudstukken.",
        "{coins} monedas, {wood} t de madera, {bricks} t de ladrillos y {tools} t de herramientas. El mantenimiento cuesta {upkeep} monedas.",
    ),
    "sales": (
        "The Large Tavern earns 5 more coins per tonne sold. If you save and reload, unpaid sales count towards the next income payment.",
        "La grande taverne rapporte 5 pièces de plus par tonne vendue. Après le chargement d'une sauvegarde, les ventes en attente s'ajoutent aux prochaines recettes.",
        "Das große Wirtshaus bringt pro verkaufter Tonne 5 Münzen mehr ein. Nach dem Laden eines Spielstands fließen ausstehende Erlöse in die nächste Abrechnung ein.",
        "La taverna grande rende 5 monete in più per tonnellata venduta. Quando ricarichi una partita, gli incassi in sospeso si aggiungono alle entrate successive.",
        "De grote taveerne levert per verkochte ton 5 goudstukken extra op. Als je een spel laadt, ontvang je openstaande verkoopopbrengsten bij de volgende uitbetaling.",
        "La taberna grande obtiene 5 monedas más por tonelada vendida. Al cargar una partida, las ventas pendientes se abonan en el siguiente pago.",
    ),
    "delivery": (
        "Select a house and hover over the Tavern percentage or a drink icon. Only shoppers returning home fill the drink bars.",
        "Sélectionnez une maison et survolez le pourcentage de la taverne ou l'icône d'une boisson. Les jauges ne montent qu'au retour des acheteurs.",
        "Wählen Sie ein Haus und zeigen Sie auf den Prozentwert des Wirtshauses oder ein Getränkesymbol. Die Balken steigen erst nach der Rückkehr vom Einkauf.",
        "Seleziona una casa e passa il puntatore sulla percentuale della taverna o sull'icona di una bevanda. Le barre salgono solo al ritorno di chi ha fatto la spesa.",
        "Klik op een huis en wijs het percentage van de taveerne of een drankpictogram aan. De balken vullen zich pas als de kopers thuiskomen.",
        "Selecciona una casa y pasa el puntero sobre el porcentaje de la taberna o el icono de una bebida. Las barras solo suben cuando los compradores regresan a casa.",
    ),
    "service": (
        "Pioneers and Settlers use the Vodka bar alone, as do Citizens until the distillery unlocks. After that, Citizens count 20% Vodka and 80% Beer and Rum combined. Merchants count 20% Vodka and 80% of the fuller of the other two bars.",
        "Seule la jauge de vodka compte pour les pionniers et les colons, ainsi que pour les citoyens avant le déblocage de la distillerie. Ensuite, les citoyens comptent 20 % de vodka et 80 % de bière et de rhum réunis. Les marchands comptent 20 % de vodka et 80 % de la plus pleine des deux autres jauges.",
        "Für Pioniere und Siedler zählt nur der Wodkabalken, für Bürger ebenso bis zur Freischaltung der Rumbrennerei. Danach zählen für Bürger 20 % Wodka und 80 % Bier und Rum zusammen. Für Kaufleute zählen 20 % Wodka und 80 % des höheren der beiden anderen Balken.",
        "Per pionieri e coloni conta solo la barra della vodka. Lo stesso vale per i cittadini finché non si sblocca la distilleria. Poi per i cittadini contano il 20% di vodka e l'80% di birra e rum insieme. Per i mercanti contano il 20% di vodka e l'80% della barra più piena tra le altre due.",
        "Voor pioniers en kolonisten telt alleen de wodkabalk. Dat geldt ook voor burgers tot je de stokerij vrijspeelt. Daarna telt voor burgers de wodkabalk voor 20% en de som van bier en rum voor 80%. Bij kooplieden telt de wodkabalk voor 20% en de volste van de andere twee balken voor 80%.",
        "Para pioneros y colonos solo cuenta la barra de vodka. Lo mismo ocurre con los ciudadanos hasta desbloquear la destilería. Después, para los ciudadanos cuenta un 20% el vodka y un 80% la suma de cerveza y ron. Para los mercaderes cuenta un 20% el vodka y un 80% la más llena de las otras dos barras.",
    ),
    "service_example": (
        "For Citizens, Beer and Rum together count up to 100% of their share. With full Vodka, half a bar of Beer and half a bar of Rum, the Tavern score is 100%.",
        "Pour les citoyens, la bière et le rhum couvrent ensemble au maximum 100 % de leur part. Une jauge de vodka pleine et des jauges de bière et de rhum à moitié pleines donnent 100 % pour la taverne.",
        "Bei Bürgern decken Bier und Rum zusammen höchstens 100 % ihres Anteils. Ein voller Wodkabalken und je ein halber Balken Bier und Rum ergeben 100 % für das Wirtshaus.",
        "Per i cittadini, birra e rum insieme coprono al massimo il 100% della loro quota. Con la barra della vodka piena e quelle della birra e del rum a metà, la taverna raggiunge il 100%.",
        "Bij burgers dekken bier en rum samen maximaal 100% van hun aandeel. Een volle wodkabalk en twee halfvolle balken voor bier en rum geven 100% voor de taveerne.",
        "Para los ciudadanos, la cerveza y el ron juntos cubren como máximo el 100% de su parte. Con la barra de vodka llena y las de cerveza y ron a la mitad, la taberna alcanza el 100%.",
    ),
    "Pioniere": (
        "Pioneers need vodka when the small Tavern unlocks.",
        "Les pionniers demandent de la vodka dès que la petite taverne devient disponible.",
        "Pioniere brauchen Wodka, sobald das kleine Wirtshaus verfügbar ist.",
        "I pionieri richiedono vodka quando si sblocca la piccola taverna.",
        "Pioniers hebben wodka nodig zodra de kleine taveerne beschikbaar is.",
        "Los pioneros necesitan vodka al desbloquear la taberna pequeña.",
    ),
    "Siedler": (
        "Settlers buy 80% vodka and 20% beer. They can still advance without beer.",
        "Les colons achètent 80 % de vodka et 20 % de bière. Ils peuvent progresser sans bière.",
        "Siedler kaufen 80 % Wodka und 20 % Bier. Der Aufstieg gelingt auch ohne Bier.",
        "I coloni acquistano 80% di vodka e 20% di birra. Possono avanzare anche senza birra.",
        "Kolonisten kopen 80% wodka en 20% bier. Ze kunnen ook zonder bier doorgroeien.",
        "Los colonos compran un 80% de vodka y un 20% de cerveza. Pueden ascender sin cerveza.",
    ),
    "Buerger": (
        "Citizens can rely on vodka until the distillery unlocks at 200 Citizens. Then vodka covers just 20%. Supply beer, rum or a mixture of both for the other 80%.",
        "La vodka suffit jusqu'au déblocage de la distillerie à 200 citoyens. Elle ne couvre ensuite que 20 % des besoins. Fournissez de la bière, du rhum ou les deux pour les 80 % restants.",
        "Wodka genügt, bis 200 Bürger die Rumbrennerei freischalten. Danach deckt Wodka nur 20 % des Bedarfs. Liefern Sie Bier, Rum oder beides für die übrigen 80 %.",
        "La vodka basta fino allo sblocco della distilleria a 200 cittadini. Poi copre solo il 20%. Fornisci birra, rum o entrambi per il restante 80%.",
        "Wodka volstaat tot je bij 200 burgers de stokerij vrijspeelt. Daarna dekt wodka nog maar 20% van de vraag. Lever bier, rum of een combinatie voor de overige 80%.",
        "El vodka basta hasta desbloquear la destilería con 200 ciudadanos. Después solo cubre el 20%. Suministra cerveza, ron o ambos para el 80% restante.",
    ),
    "Kaufleute": (
        "Merchants buy 20% vodka, 40% beer and 40% rum. Vodka with either beer or rum keeps them happy. Serve all three for full sales.",
        "Les marchands achètent 20 % de vodka, 40 % de bière et 40 % de rhum. La vodka avec de la bière ou du rhum suffit à les satisfaire. Servez les trois pour maximiser les ventes.",
        "Kaufleute kaufen 20 % Wodka, 40 % Bier und 40 % Rum. Wodka mit Bier oder Rum stellt sie zufrieden. Mit allen drei Getränken erzielen Sie den vollen Umsatz.",
        "I mercanti acquistano 20% di vodka, 40% di birra e 40% di rum. Vodka con birra o rum li soddisfa. Offri tutte e tre le bevande per massimizzare le vendite.",
        "Kooplieden kopen 20% wodka, 40% bier en 40% rum. Wodka met bier of rum houdt ze tevreden. Schenk alle drie voor de volle omzet.",
        "Los mercaderes compran un 20% de vodka, un 40% de cerveza y un 40% de ron. El vodka con cerveza o ron los satisface. Sirve las tres bebidas para maximizar las ventas.",
    ),
    "Aristokraten": (
        "Aristocrats still need [Wein|wine] from the [Weinstand|wine stand].",
        "Les aristocrates demandent toujours du [Wein|vin] à l'[Weinstand|étal de vin].",
        "Aristokraten brauchen weiterhin [Wein|Wein] vom [Weinstand|Weinstand].",
        "Gli aristocratici richiedono ancora [Wein|vino] dal [Weinstand|banco del vino].",
        "Aristocraten hebben nog steeds [Wein|wijn] van de [Weinstand|wijnkraam] nodig.",
        "Los aristócratas siguen necesitando [Wein|vino] del [Weinstand|puesto de vino].",
    ),
    "sleep": (
        "Click Zzz in the building panel to pause production and reduce running costs. Click again to resume.",
        "Cliquez sur Zzz dans le panneau du bâtiment pour arrêter la production et réduire les frais. Cliquez à nouveau pour reprendre.",
        "Klicken Sie im Gebäudemenü auf Zzz, um die Produktion anzuhalten und die Betriebskosten zu senken. Ein erneuter Klick startet den Betrieb.",
        "Fai clic su Zzz nel pannello dell'edificio per sospendere la produzione e ridurre i costi. Fai di nuovo clic per riprendere.",
        "Klik op Zzz in het gebouwvenster om de productie stil te leggen en de bedrijfskosten te verlagen. Klik opnieuw om de productie te hervatten.",
        "Pulsa Zzz en el panel del edificio para detener la producción y reducir los costes. Vuelve a pulsar para reanudarla.",
    ),
    "pirate_farm": (
        "The functional Pirate farm also produces both goods. Its decorative version produces nothing.",
        "La ferme pirate fonctionnelle produit également les deux marchandises. La version décorative ne produit rien.",
        "Die funktionale Piratenfarm liefert ebenfalls beide Waren. Die dekorative Variante produziert nichts.",
        "Anche la fattoria dei pirati in modalità funzionale produce entrambi i beni. La versione decorativa non produce nulla.",
        "De functionele piratenboerderij maakt ook beide producten. De sierversie levert niets op.",
        "La granja pirata funcional también produce ambos bienes. La versión decorativa no produce nada.",
    ),
    "pirate_tavern": (
        "The functional Pirate Tavern has the same prices and capacity as the Small Tavern. The decorative version serves no drinks.",
        "La taverne pirate fonctionnelle a les mêmes prix et la même capacité que la petite taverne. La version décorative ne sert aucune boisson.",
        "Für das funktionale Piratenwirtshaus gelten dieselben Preise und Lagergrenzen wie für das kleine Wirtshaus. Die dekorative Variante schenkt nichts aus.",
        "La taverna dei pirati in modalità funzionale ha gli stessi prezzi e la stessa capacità della taverna piccola. La versione decorativa non serve bevande.",
        "De functionele piratentaveerne heeft dezelfde prijzen en opslagruimte als de kleine taveerne. De sierversie schenkt geen drank.",
        "La taberna pirata funcional tiene los mismos precios y capacidad que la taberna pequeña. La versión decorativa no sirve bebidas.",
    ),
    "fields": (
        "Choose the matching field under Farms and plantations. Workers harvest it automatically.",
        "Choisissez le champ correspondant dans Fermes et plantations. Les ouvriers le récoltent automatiquement.",
        "Wählen Sie unter Farmen und Plantagen das passende Feld. Die Arbeiter ernten es automatisch ab.",
        "Scegli il campo adatto in Fattorie e piantagioni. I lavoratori provvedono automaticamente al raccolto.",
        "Kies het juiste veld onder Boerderijen en plantages. De arbeiders oogsten het automatisch.",
        "Elige el campo correspondiente en Granjas y plantaciones. Los trabajadores lo cosechan automáticamente.",
    ),
    "cargo": (
        "In World Settings, the Fish cargo option loads fish alone. Plan other supplies for your first houses.",
        "Dans les paramètres du monde, le chargement de poisson contient uniquement du poisson. Prévoyez d'autres aliments pour les premières maisons.",
        "Die Fischmenge in den Welteinstellungen bestimmt nur die Fischladung. Planen Sie weitere Lebensmittel für die ersten Häuser ein.",
        "Nelle impostazioni del mondo, il carico di pesce contiene solo pesce. Prevedi altri cibi per le prime case.",
        "Met de optie Vis in de wereldinstellingen laad je alleen vis. Zorg ook voor ander voedsel voor de eerste huizen.",
        "En los ajustes del mundo, la carga de pescado solo incluye pescado. Prevé otros alimentos para las primeras casas.",
    ),
}


def articles(locale: str, features: dict) -> dict[str, tuple[str, ...]]:
    """Build the Food pages only for a profile with the five foods and three drinks."""
    column = _LOCALES.index(locale)
    text = {key: values[column] for key, values in _TEXT.items()}
    names = {stem: label for label, stem in index_links(locale).items()}
    names.update(zip(_TIERS, _TIER_NAMES[locale], strict=True))
    names.update(Nahrung=text["food"], Wirtshaus=text["tavern"])

    def link(stem: str) -> str:
        return f"[{stem}|{names[stem]}]"

    food = ", ".join(map(link, _FOOD_CHAINS.values()))
    drinks = ", ".join(map(link, _DRINK_CHAINS))
    market = f"{link('Nahrungsstand')} - {food}"
    tavern = f"{link('Wirtshaus')} - {drinks}"
    stalls = ", ".join(map(link, _STALLS))
    pirate_farm = (text["pirate_farm"],) if features.get("culture_buildings") else ()
    pirate_tavern = (text["pirate_tavern"],) if features.get("culture_buildings") else ()
    cargo = (text["cargo"],) if features.get("world_settings") else ()

    # Show each base price beside the matching production chain. The panel
    # applies shared world/climate modifiers before the Large Tavern premium.
    prices = []
    for size, capacity, premium in (("small", 20, 0), ("large", 30, 5)):
        row = ", ".join(f"{link(stem)} {price + premium}"
                        for stem, price in zip(_DRINK_CHAINS, (50, 55, 60), strict=True))
        prices.append(f"{text[size]} ({capacity} {text['capacity']}) - {row}")

    # Anlagen 1335/1336. The original table omits bricks and some packs
    # list ten tools for the large tavern. Keep costs distinct from sales.
    costs = (
        text["small"] + " - " + text["tavern_cost"].format(coins=500, wood=9, bricks=0, tools=5, upkeep=20),
        text["large"] + " - " + text["tavern_cost"].format(coins=900, wood=10, bricks=8, tools=8, upkeep=50),
    )

    pages = {}
    diets = []
    for stem, tier in zip(_TIERS, TIER_ORDER, strict=True):
        diet = ", ".join(f"{link(_FOOD_CHAINS[good])} {share}%"
                         for good, share in active_weights(tier).items())
        diets.append(f"{link(stem)} - {diet}")
        pages[stem] = (f"{link('Nahrung')} - {diet}", text[stem])
    service = tuple(text[stem] for stem in _TIERS)

    pages.update({
        "Nahrung": (text["diet"], market, text["growth"], *diets, *cargo),
        "Aufstiegsbedingungen": (text["growth"], text["diet"], link("Nahrung"), text["Buerger"]),
        "Nahrungsstand": (text["market"], food, link("Nahrung")),
        "Bedarfsgueter": (text["stalls"], market, tavern),
        "Marktstaende": (text["stalls"], stalls),
        "Schmuckstand": (text["stalls"], stalls),
        "Weinstand": (text["Aristokraten"], text["stalls"], stalls),
        "Salz": (text["salt"],),
        "IH_Produktionfehlt_Salz_wie": (text["salt_chain"], link("Nahrungsstand")),
        "IH_Rohstoff_Fehlt_Salzstein_Wie": (text["salt_chain"], link("Nahrungsstand")),
        "Produktionsketten": (market, tavern),
        "Wildtiere": (link("PK_Nahrung_JH"), text["game"]),
        "Alkohol": (tavern, text["farm"], text["beer"], text["rum"], *service),
        "Wirtshaus": (text["serve"], text["porter"], text["prices"], *prices, *pirate_tavern,
                      text["sales"], link("Einwohnerstatus"), text["delivery"], *service, *costs),
        "Einwohnerstatus": (link("Nahrung"), text["diet"], link("Wirtshaus"),
                            text["delivery"], text["service"], text["service_example"]),
        "IH_Infrahausfehlt_Wirtshaus": (f"{text['serve']} [IH_Infrahausfehlt_Wirtshaus_wie|{text['more']}]",),
        "IH_Infrahausfehlt_Wirtshaus_wie": (tavern, text["serve"], text["porter"],
                                           text["farm"], link("Einwohnerstatus")),
        "Produktion_stilllegen": (text["sleep"], text["farm"], text["switch"]),
        "Kleine_Farm": (text["farm"], text["switch"],
                        f"{link('PK_Nahrung_KF')} - {link('Nahrungsstand')}",
                        f"{link('PK_Alkohol_KF')} - {link('Wirtshaus')}", *pirate_farm),
        "Kartoffelfeld": (text["farm"], text["switch"]),
        "Hopfenfeld": (link("PK_Alkohol_B"), text["hop"], text["fields"], text["beer"]),
        "Zuckerrohrfeld": (link("PK_Alkohol_RB"), text["cane"], text["fields"], text["rum"]),
        "PK_Nahrung": (market, text["fish"], text["farm"], text["game"], text["meat"], text["bread"]),
        "PK_Alkohol": (tavern, text["farm"], text["beer"], text["rum"], text["serve"]),
    })

    # Replace the obsolete image maps with the actual chains. Also update
    # their upstream topics, keeping unrelated placement and cost information.
    for stem, topic, related in (
        ("PK_Nahrung_FH", "fish", ("Fischerhuette",)),
        ("PK_Nahrung_JH", "game", ("Jagdhuette",)),
        ("PK_Nahrung_KF", "farm", ()),
        ("PK_Nahrung_GF", "bread", ("Baeckerei", "R_Mehl", "R_Getreide")),
        ("PK_Nahrung_RF", "meat", ("Fleischerei", "Rinderfarm", "R_Schlachtvieh")),
        ("PK_Alkohol_KF", "farm", ()),
        ("PK_Alkohol_B", "beer", ("Brauerei", "R_Hopfen", "Hopfenfarm")),
        ("PK_Alkohol_RB", "rum", ("Rumbrennerei", "R_Zuckerrohr", "Zuckerrohrplantage")),
    ):
        outlet = "Wirtshaus" if stem in _DRINK_CHAINS else "Nahrungsstand"
        summary = "Alkohol" if stem in _DRINK_CHAINS else "Nahrung"
        route = f"[{summary}|{names[stem]}] - {link(outlet)}"
        pages[stem] = (route, text[topic])
        for page in related:
            pages[page] = (f"{link(stem)} - {link(outlet)}", text[topic])
    pages["Hopfenfarm"] += (text["hop"],)
    pages["Zuckerrohrplantage"] += (text["cane"],)

    # The stock shortage notifications still point to the former combined
    # goods. Those slots now refer to fish and vodka respectively.
    for stem, tip, detail in zip(
        _HINTS, ("farm", "farm", "fish", "market"),
        ("Kleine_Farm", "Alkohol", "PK_Nahrung", "Nahrungsstand"), strict=True,
    ):
        pages[stem] = (f"{text[tip]} [{stem}_wie|{text['more']}]",)
        pages[stem + "_wie"] = pages[detail]

    # Chain descriptions also appear on the linked producer and ingredient
    # pages. Avoid sending the reader back to the same topic.
    for stem, lines in pages.items():
        self_link = re.compile(r"\[" + re.escape(stem) + r"\|([^\]]+)\]")
        pages[stem] = tuple(self_link.sub(r"\1", line) for line in lines)
    return pages
