"""Build verified local player-owned variants of the ten native art sets."""

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
from struct import pack, unpack_from

from .african import AFRICAN_HOUSES, AFRICAN_ORNAMENT, AFRICAN_TIER_ART, native_entries
from .fountain import FOUNTAIN_ID, _entry_id, entry_fields, fountain_entry, make_entry, read_entries
from .residence import APPEARANCE_FIELDS, RESIDENCE_ID, TIER_SOURCES, TIER_STEP, residence_entries


@dataclass(frozen=True)
class Style:
    key: str
    labels: str
    residence_labels: str
    first: int
    housing: tuple[int, ...]
    source_ids: range
    ornament: tuple[int, int, str] | None = None

    @property
    def houses(self) -> tuple[int, ...]:
        return tuple(self.first + TIER_STEP * index for index in range(5))


# Column order for the style names, residences and decorative entries below.
LABEL_LANGUAGES = ("en", "de", "nl", "fr", "it", "es")
STYLES = (
    Style("VENETIAN", "Venetian Buildings|Venezianische Gebäude|Venetiaanse gebouwen|Bâtiments vénitiens|Edifici veneziani|Edificios venecianos",
          "Venetian Residence|Venezianisches Wohnhaus|Venetiaans woonhuis|Maison vénitienne|Casa veneziana|Casa veneciana", RESIDENCE_ID,
          tuple(art for _, _, art in TIER_SOURCES), range(3950, 3999),
          (3971, FOUNTAIN_ID, "Venetian Fountain|Venezianischer Brunnen|Venetiaanse fontein|Fontaine vénitienne|Fontana veneziana|Fuente veneciana")),
    Style("AFRICAN", "African Buildings|Afrikanische Gebäude|Afrikaanse gebouwen|Bâtiments africains|Edifici africani|Edificios africanos",
          "African Residence|Afrikanisches Wohnhaus|Afrikaans woonhuis|Maison africaine|Casa africana|Casa africana", AFRICAN_HOUSES[0],
          AFRICAN_TIER_ART, range(3301, 3316),
          (3310, AFRICAN_ORNAMENT, "African Cooking Hearth|Afrikanische Kochstelle|Afrikaanse kookplaats|Foyer de cuisine africain|Focolare africano|Fogón africano")),
    Style("MOORISH", "Moorish Buildings|Maurische Gebäude|Moorse gebouwen|Bâtiments mauresques|Edifici moreschi|Edificios moriscos",
          "Moorish Residence|Maurisches Wohnhaus|Moors woonhuis|Maison mauresque|Casa moresca|Casa morisca", 840,
          (3017, 3001, 3003, 3008, 3008), range(3000, 3019)),
    Style("BEDOUIN", "Bedouin Buildings|Beduinische Gebäude|Bedoeïense gebouwen|Bâtiments bédouins|Edifici beduini|Edificios beduinos",
          "Bedouin Residence|Beduinisches Wohnzelt|Bedoeïenentent|Tente bédouine|Tenda beduina|Tienda beduina", 1040,
          (3107, 3103, 3102, 3101, 3101), range(3100, 3111)),
    Style("MONGOLIAN", "Mongolian Buildings|Mongolische Gebäude|Mongoolse gebouwen|Bâtiments mongols|Edifici mongoli|Edificios mongoles",
          "Mongolian Residence|Mongolische Jurte|Mongoolse joert|Yourte mongole|Iurta mongola|Yurta mongola", 1880,
          (3205, 3208, 3205, 3208, 3203), range(3200, 3216)),
    Style("AZTEC", "Aztec Buildings|Aztekische Gebäude|Azteekse gebouwen|Bâtiments aztèques|Edifici aztechi|Edificios aztecas",
          "Aztec Residence|Aztekisches Wohnhaus|Azteeks woonhuis|Maison aztèque|Casa azteca|Casa azteca", 1980,
          (3401, 3407, 3415, 3407, 3415), range(3400, 3417)),
    Style("INUIT", "Inuit Buildings|Inuit-Gebäude|Inuitgebouwen|Bâtiments inuits|Edifici inuit|Edificios inuit",
          "Inuit Residence|Inuit-Wohnhaus|Inuitwoning|Maison inuite|Casa inuit|Casa inuit", 2080,
          (3501, 3501, 3508, 3505, 3505), range(3500, 3518)),
    Style("NATIVEAM", "Native American Buildings|Nordamerikanische Gebäude|Inheems-Amerikaanse gebouwen|Bâtiments amérindiens|Edifici dei nativi americani|Edificios indígenas americanos",
          "Native American Residence|Nordamerikanisches Wohnzelt|Inheems-Amerikaanse tent|Tente amérindienne|Tenda dei nativi americani|Tienda indígena americana", 2300,
          (3601, 3608, 3609, 3604, 3604), range(3600, 3615)),
    Style("POLYNESIAN", "Polynesian Buildings|Polynesische Gebäude|Polynesische gebouwen|Bâtiments polynésiens|Edifici polinesiani|Edificios polinesios",
          "Polynesian Residence|Polynesisches Wohnhaus|Polynesisch woonhuis|Maison polynésienne|Casa polinesiana|Casa polinesia", 2400,
          (3707, 3704, 3707, 3704, 3704), range(3700, 3714)),
    Style("PIRATE", "Pirate Buildings|Piratengebäude|Piratengebouwen|Bâtiments pirates|Edifici dei pirati|Edificios piratas",
          "Pirate Residence|Piratenwohnhaus|Piratenwoning|Maison de pirate|Casa dei pirati|Casa pirata", 2580,
          (3854, 3851, 3852, 3853, 3853), range(3850, 3873)),
)


# Local display labels describe the original art, whose game name tables have no entries.
# Housing artworks named by a tier are omitted here unless also offered as a separate ornament.
LABEL_ROWS = """
3000|Market hall|Markthalle|Markthal|Halle du marché|Mercato coperto|Mercado cubierto
3002|Mosque|Moschee|Moskee|Mosquée|Moschea|Mezquita
3004|Muezzin tower|Muezzinturm|Muezzintoren|Tour du muezzin|Torre del muezzin|Torre del almuédano
3005|Garrison|Garnison|Garnizoen|Garnison|Guarnigione|Guarnición
3006|Covered stall|Überdachter Stand|Overdekte kraam|Étal couvert|Bancarella coperta|Puesto cubierto
3007|Well|Brunnen|Waterput|Puits|Pozzo|Pozo
3009|Market shelter|Marktverschlag|Marktafdak|Auvent du marché|Tettoia del mercato|Toldo del mercado
3010|Jeweler's workshop|Goldschmiedewerkstatt|Juweliersatelier|Atelier du joaillier|Bottega del gioielliere|Taller del joyero
3011|Goat pen|Ziegenstall|Geitenstal|Enclos à chèvres|Recinto per capre|Corral de cabras
3012|Spice grower's hut|Gewürzbauerhütte|Specerijentelershut|Cabane du planteur d'épices|Capanna delle spezie|Cabaña de las especias
3013|Camel stable|Kamelstall|Kamelenstal|Étable à chameaux|Stalla per cammelli|Establo de camellos
3014|Paving tile I|Pflasterfeld I|Bestrating I|Dalle I|Lastra I|Baldosa I
3015|Paving tile II|Pflasterfeld II|Bestrating II|Dalle II|Lastra II|Baldosa II
3016|Paving tile III|Pflasterfeld III|Bestrating III|Dalle III|Lastra III|Baldosa III
3018|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3100|Market tent|Marktzelt|Markttent|Tente du marché|Tenda del mercato|Tienda del mercado
3104|Animal watering place|Viehtränke|Drinkplaats|Abreuvoir|Abbeveratoio|Abrevadero
3105|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3106|Military tent|Militärzelt|Legertent|Tente militaire|Tenda militare|Tienda militar
3108|Jester's square|Gauklerplatz|Narrenplein|Place du bouffon|Piazza del giullare|Plaza del bufón
3109|Spice tent|Gewürzzelt|Specerijentent|Tente aux épices|Tenda delle spezie|Tienda de especias
3110|Prayer tent|Betzelt|Gebedstent|Tente de prière|Tenda di preghiera|Tienda de oración
3200|Market|Markt|Markt|Marché|Mercato|Mercado
3201|Temple|Tempel|Tempel|Temple|Tempio|Templo
3202|Monastery|Kloster|Klooster|Monastère|Monastero|Monasterio
3203|Harvest tent|Erntezelt|Oogsttent|Tente des récoltes|Tenda del raccolto|Tienda de la cosecha
3204|Portal|Portal|Poort|Portail|Portale|Portal
3206|Stonecutter's yurt|Steinmetzjurte|Joert van de steenhouwer|Yourte du tailleur de pierre|Iurta dello scalpellino|Yurta del cantero
3207|Empty yurts|Leere Jurten|Lege joerten|Yourtes vides|Iurte vuote|Yurtas vacías
3209|Square garrison yurt|Eckige Militärjurte|Vierkante legerjoert|Yourte carrée de garnison|Iurta militare quadrata|Yurta militar cuadrada
3210|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3211|Animal enclosure|Tiergehege|Dierenverblijf|Enclos à bétail|Recinto per animali|Corral
3212|Prayer flags|Gebetsfahnen|Gebedsvlaggen|Drapeaux de prière|Bandiere di preghiera|Banderas de oración
3213|Sheep shelter|Schafunterstand|Schapenstal|Bergerie|Ovile|Aprisco
3214|Armorer's workshop|Waffenwerkstatt|Wapensmederij|Atelier de l'armurier|Bottega dell'armaiolo|Taller del armero
3301|Conical hall|Kegelhaus|Kegelvormige hal|Halle conique|Sala conica|Salón cónico
3302|Clay market hall|Lehm-Markthalle|Leemmarkthal|Halle en terre cuite|Mercato in argilla|Mercado de adobe
3307|Cooking place|Kochplatz|Kookplek|Coin cuisine|Cucina da campo|Cocina al aire libre
3308|Temple|Tempel|Tempel|Temple|Tempio|Templo
3311|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3312|Large hearth|Große Feuerstelle|Grote vuurplaats|Grand foyer|Grande focolare|Fogón grande
3313|Goat shed|Ziegenstall|Geitenstal|Chèvrerie|Stalla per capre|Establo de cabras
3314|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3315|Herbalist's farm|Heilkräuterfarm|Kruidenboerderij|Ferme de l'herboriste|Fattoria dell'erborista|Granja del herbolario
3400|Market|Markt|Markt|Marché|Mercato|Mercado
3402|Garrison|Garnison|Garnizoen|Garnison|Guarnigione|Guarnición
3403|Temple|Tempel|Tempel|Temple|Tempio|Templo
3404|Fire temple|Feuertempel|Vuurtempel|Temple du feu|Tempio del fuoco|Templo del fuego
3405|Four-entrance temple|Tempel mit vier Eingängen|Tempel met vier ingangen|Temple à quatre entrées|Tempio a quattro ingressi|Templo de cuatro entradas
3406|Market ruins|Marktruine|Marktruïne|Ruines du marché|Rovine del mercato|Ruinas del mercado
3408|Statue|Standbild|Standbeeld|Statue|Statua|Estatua
3409|Cocoa farm|Kakaofarm|Cacaoboerderij|Plantation de cacao|Piantagione di cacao|Plantación de cacao
3410|Goldsmith's workshop|Goldschmiede|Goudsmidse|Atelier de l'orfèvre|Bottega dell'orafo|Taller del orfebre
3411|Paving tile I|Pflasterfeld I|Bestrating I|Dalle I|Lastra I|Baldosa I
3412|Paving tile II|Pflasterfeld II|Bestrating II|Dalle II|Lastra II|Baldosa II
3413|Ceremonial paving|Festplatzpflaster|Ceremoniële bestrating|Pavage cérémoniel|Lastricato cerimoniale|Pavimento ceremonial
3414|Elephant graveyard|Elefantenfriedhof|Olifantenkerkhof|Cimetière des éléphants|Cimitero degli elefanti|Cementerio de elefantes
3416|Chicken coop|Hühnerstall|Kippenhok|Poulailler|Pollaio|Gallinero
3500|Main hall|Haupthalle|Hoofdgebouw|Salle principale|Sala principale|Salón principal
3502|Polar bear display|Eisbärplatz|IJsbeeropstelling|Exposition d'ours polaires|Esposizione di orsi polari|Exhibición de osos polares
3503|Fish display|Fischplatz|Visopstelling|Étal de poissons|Banco del pesce|Puesto de pescado
3504|Fire pit|Feuerstelle|Vuurplaats|Feu de camp|Falò|Hoguera
3505|Twin huts|Doppelhütte|Tweelinghutten|Cabanes jumelles|Capanne gemelle|Cabañas gemelas
3507|Snow well|Schneebrunnen|Sneeuwput|Puits de neige|Pozzo di neve|Pozo de nieve
3509|Shelter hall|Verbandshaus|Schuilhal|Refuge collectif|Rifugio comune|Refugio comunal
3511|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3512|Snow mound|Schneehaufen|Sneeuwhoop|Monticule de neige|Cumulo di neve|Montículo de nieve
3513|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3514|Jester's square|Gauklerplatz|Narrenplein|Place du bouffon|Piazza del giullare|Plaza del bufón
3515|Blubber hut|Walspeckhütte|Walvisspekhut|Cabane à graisse de baleine|Capanna del grasso di balena|Cabaña de grasa de ballena
3516|Ice sculpture|Eisskulptur|IJssculptuur|Sculpture de glace|Scultura di ghiaccio|Escultura de hielo
3517|Ruins marker|Ruinenzeichen|Ruïnemarkering|Repère des ruines|Cippo delle rovine|Señal de las ruinas
3600|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3602|Chief's tent|Häuptlingszelt|Tent van het stamhoofd|Tente du chef|Tenda del capo|Tienda del jefe
3603|Totem|Totem|Totem|Totem|Totem|Tótem
3605|Fire pit|Feuerstelle|Vuurplaats|Feu de camp|Falò|Hoguera
3606|Fur hunter's camp|Felljägerlager|Kamp van de pelsjager|Camp de trappeurs|Campo dei cacciatori|Campamento de tramperos
3607|Paddock|Koppel|Paardenweide|Enclos à chevaux|Recinto per cavalli|Corral de caballos
3610|Horse shelter|Pferdeunterstand|Paardenoverkapping|Abri pour chevaux|Ricovero per cavalli|Cobertizo para caballos
3611|Fence I|Zaun I|Hek I|Clôture I|Recinto I|Valla I
3612|Fence II|Zaun II|Hek II|Clôture II|Recinto II|Valla II
3613|Sugarcane grower's tent|Zuckerrohrzelt|Suikerriettent|Tente du planteur de canne|Tenda per canna da zucchero|Tienda de la caña de azúcar
3614|Cotton grower's tent|Baumwollzelt|Katoentent|Tente du cultivateur de coton|Tenda del cotone|Tienda del algodonero
3700|Chief's hall|Häuptlingshalle|Hal van het stamhoofd|Grande case du chef|Sala del capo|Salón del jefe
3702|Animal shelter|Tierunterstand|Dierenverblijf|Abri pour animaux|Ricovero per animali|Refugio de animales
3703|Square tower|Eckiger Turm|Vierkante toren|Tour carrée|Torre quadrata|Torre cuadrada
3705|Figure|Figur|Beeld|Figurine|Figura|Figura
3706|Boatbuilder's hut|Bootsbauerhütte|Botenbouwhut|Cabane du constructeur naval|Capanna del maestro d'ascia|Cabaña del carpintero naval
3708|Water hole|Wasserloch|Waterpoel|Point d'eau|Pozza d'acqua|Charca
3709|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3710|Garrison|Garnison|Garnizoen|Garnison|Guarnigione|Guarnición
3711|Silkworm farm|Seidenraupenfarm|Zijderupskwekerij|Élevage de vers à soie|Allevamento di bachi da seta|Criadero de gusanos de seda
3712|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3713|Swing|Schaukel|Schommel|Balançoire|Altalena|Columpio
3850|Market hall|Markthalle|Markthal|Halle du marché|Mercato coperto|Mercado cubierto
3855|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3856|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3857|Tavern|Wirtshaus|Herberg|Taverne|Taverna|Taberna
3858|Pirate square|Piratenplatz|Piratenplein|Place des pirates|Piazza dei pirati|Plaza de los piratas
3859|Wall I|Mauer I|Muur I|Mur I|Muro I|Muro I
3860|Wall II|Mauer II|Muur II|Mur II|Muro II|Muro II
3861|Wall III|Mauer III|Muur III|Mur III|Muro III|Muro III
3862|Watchtower|Wachturm|Wachttoren|Tour de guet|Torre di guardia|Torre de vigilancia
3863|Ruined garrison|Verfallene Garnison|Vervallen garnizoen|Garnison en ruines|Guarnigione in rovina|Guarnición en ruinas
3864|Warehouse|Lagerhaus|Pakhuis|Entrepôt|Magazzino|Almacén
3865|Cage|Zwinger|Kooi|Cage|Gabbia|Jaula
3866|Carriage|Kutsche|Koets|Calèche|Carrozza|Carruaje
3867|Jester's square|Gauklerplatz|Narrenplein|Place du bouffon|Piazza del giullare|Plaza del bufón
3868|Wall corner I|Mauerecke I|Muurhoek I|Angle de mur I|Angolo del muro I|Esquina de muro I
3869|Wall corner II|Mauerecke II|Muurhoek II|Angle de mur II|Angolo del muro II|Esquina de muro II
3870|Wall corner III|Mauerecke III|Muurhoek III|Angle de mur III|Angolo del muro III|Esquina de muro III
3871|Roasting spit|Spanferkelgrill|Braadspit|Tournebroche|Spiedo|Asador
3872|Pigsty|Schweinestall|Varkensstal|Porcherie|Porcile|Pocilga
3950|Fish hall|Fischhalle|Vishal|Halle aux poissons|Mercato del pesce|Lonja de pescado
3951|Town house|Stadthaus|Stadshuis|Maison de ville|Casa di città|Casa urbana
3957|Doge's Palace|Dogenpalast|Dogenpaleis|Palais des Doges|Palazzo Ducale|Palacio del Dux
3958|Campanile|Campanile|Campanile|Campanile|Campanile|Campanario
3959|Lighthouse|Leuchtturm|Vuurtoren|Phare|Faro|Faro
3962|Large fountain|Großer Brunnen|Grote fontein|Grande fontaine|Grande fontana|Fuente grande
3963|Obelisk|Obelisk|Obelisk|Obélisque|Obelisco|Obelisco
3964|Paving tile I|Pflasterfeld I|Bestrating I|Dalle I|Lastra I|Baldosa I
3965|Paving tile II|Pflasterfeld II|Bestrating II|Dalle II|Lastra II|Baldosa II
3966|Jester's paving|Gauklerpflaster|Narrenbestrating|Pavage du bouffon|Lastricato del giullare|Pavimento del bufón
3967|Piazza I|Piazza I|Piazza I|Place I|Piazza I|Plaza I
3968|Piazza II|Piazza II|Piazza II|Place II|Piazza II|Plaza II
3970|Lion statue|Löwenstatue|Leeuwenbeeld|Statue de lion|Statua di leone|Estatua de león
3972|Tower house|Wohnturm|Woontoren|Maison-tour|Casa torre|Casa torre
3973|Basilica|Basilika|Basiliek|Basilique|Basilica|Basílica
3979|Shoemaker's house|Schusterhaus|Schoenmakershuis|Maison du cordonnier|Casa del calzolaio|Casa del zapatero
3980|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3984|Bollard|Poller|Meerpaal|Bitte d'amarrage|Bitta|Bolardo
3985|Tree square|Baumplatz|Bomenplein|Place arborée|Piazza alberata|Plaza arbolada
3986|Shrub square|Buschplatz|Struikenplein|Place aux arbustes|Piazza con arbusti|Plaza con arbustos
3987|Single square tile|Einzelnes Platzfeld|Losse pleintegel|Dalle de place isolée|Lastra singola della piazza|Baldosa suelta de plaza
3989|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
"""


EXCLUDED = {
    3215: "Duplicate monastery model wired as a scenario raw resource",
    3506: "Ice hole needs ice terrain and its native fishing logic",
    3510: "Inuit fishing operation requires shore placement and workers",
    3701: "Polynesian suspension bridge needs custom river and path conditions",
    3978: "Venetian fishing operation requires shore placement and workers",
    **dict.fromkeys((3955, 3956, 3961, 3990, 3991, 3992, 3993, 3997, 3998),
                   "Venetian bridge or segment requires bridge placement and path rules"),
    **dict.fromkeys((3974, 3975, 3976, 3977, 3981, 3982, 3983, 3988, 3994, 3995, 3996),
                   "Venetian pier or segment requires coastal or water placement rules"),
}
PAVING = {3014, 3015, 3016, 3108, 3411, 3412, 3413, 3514, 3867, 3964, 3965, 3966, 3967, 3968, 3987}
ASSETS = {int(line.partition("|")[0]): line.partition("|")[2] for line in LABEL_ROWS.strip().splitlines()}
# Reserve a persistent ID for every source in the ordered catalogue, including exclusions.
# None of these object IDs may touch any housing variant slot.
_SOURCE_ORDER = tuple(source for style in STYLES for source in style.source_ids)
_RESIDENCE_SLOTS = {base + offset for style in STYLES for base in style.houses for offset in (0, 1)}
_OBJECT_BANK = tuple(ident for ident in (*range(2284, 2500), *range(2711, 2740)) if ident not in _RESIDENCE_SLOTS)
OBJECT_IDS = dict(zip(_SOURCE_ORDER, _OBJECT_BANK[:len(_SOURCE_ORDER)], strict=True))
ORNAMENT_TEMPLATES = (2552, 2564)
VISUAL_FIELDS = (b"HAEUSER", b"COLORS", b"WALKMASK", b"SHOTMASK", b"OWNMASK", b"VERSION2")
HEAD_BYTES = 56


def _labels(value: str) -> dict[str, str]:
    return dict(zip(LABEL_LANGUAGES, value.split("|"), strict=True))


def categories():
    """Return the ten ordered data-only menu categories and labels for all six languages."""
    from .culture_menu import CultureBuilding, CultureCategory

    groups = []
    for style in STYLES:
        house_labels = _labels(style.residence_labels)
        aristocrat_labels = {
            "en": house_labels["en"].replace("Residence", "Aristocrat Residence"),
            "de": house_labels["de"] + " (Aristokraten)",
            "nl": house_labels["nl"] + " (aristocraten)",
            "fr": house_labels["fr"] + " (aristocrates)",
            "it": house_labels["it"] + " (aristocratici)",
            "es": house_labels["es"] + " (aristócratas)",
        }
        buildings = [
            CultureBuilding(style.first, house_labels, "residence", style.houses[1:4],
                            art_source=style.housing[0]),
            CultureBuilding(style.houses[-1], aristocrat_labels, "aristocrat",
                            art_source=style.housing[-1]),
        ]
        if style.ornament:
            source, ident, labels = style.ornament
            buildings.append(CultureBuilding(ident, _labels(labels), art_source=source))
        for source in style.source_ids:
            if source not in ASSETS:
                continue
            labels = _labels(ASSETS[source])
            if source not in PAVING:
                labels["en"] += " (decorative)"
                labels["de"] += " (Dekoration)"
                labels["nl"] += " (decoratie)"
                labels["fr"] += " (décoration)"
                labels["it"] += " (decorazione)"
                labels["es"] += " (decoración)"
            buildings.append(CultureBuilding(OBJECT_IDS[source], labels, art_source=source))
        groups.append(CultureCategory(style.key, _labels(style.labels), tuple(buildings)))
    return tuple(groups)


def save_targets() -> dict[int, tuple[str, str, bool]]:
    """Map all player-owned IDs to their style, English label and residence flag."""
    tiers = ("Pioneer", "Settler", "Citizen", "Merchant", "Aristocrat")
    targets = {}
    for category in categories():
        style = category.labels["en"].removesuffix(" Buildings")
        for building in category.buildings:
            if building.icon == "residence":
                for ident, tier in zip((building.ident, *building.alternate_ids), tiers[:4], strict=True):
                    targets[ident] = (style, tier, True)
            elif building.icon == "aristocrat":
                targets[building.ident] = (style, tiers[-1], True)
            else:
                targets[building.ident] = (style, building.labels["en"], False)
    return targets


def require_endpoint_rules(path: Path) -> None:
    """Refuse group rules that could cross into the neighboring residence series."""
    raw = path.read_text(encoding="cp1252")
    groups = {name: body for name, body in re.findall(
        r"(?ms)^[ \t]*BGruppeNr:[ \t]+([A-Z]+)[^\n]*\n(.*?)(?=^[ \t]*BGruppeNr:|^\s*\[|\Z)", raw
    )}
    for name, required in (("PIONIER", "NoDowngrade"), ("KAUFLEUTE", "NoUpgrade"),
                           ("ARISTOKRATEN", "NoUpgrade"), ("ARISTOKRATEN", "NoDowngrade")):
        if re.findall(r"(?m)^\s*" + required + r":[ \t]+(\w+)", groups.get(name, "")) != ["TRUE"]:
            raise ValueError(f"The stock {name} group must have {required} enabled")


def _residence(entry: bytes, art: bytes, ident: int, expected_tier: bytes) -> bytes:
    house = entry_fields(entry)
    donor = entry_fields(art)
    if house[b"PRODTYPE"] != expected_tier + b"\0" or house[b"HEAD"][:2] != b"\x04\x04":
        raise ValueError(f"Unexpected stock residence for {ident}")
    if donor[b"PRODTYPE"] not in {b"PIONIER\0", b"STEINMETZ\0"}:
        raise ValueError(f"Unexpected residence façade for {ident}")
    head = bytearray(house[b"HEAD"])
    head[11] = 0  # No lookups into unidentified random-variant slots.
    return make_entry(entry, ident, {b"HEAD": bytes(head), **{tag: donor[tag] for tag in APPEARANCE_FIELDS}})


def _ornament(template: bytes, art: bytes, ident: int) -> bytes:
    stock = entry_fields(template)
    donor = entry_fields(art)
    head = bytearray(stock[b"HEAD"])
    native = donor[b"HEAD"]
    if len(head) != HEAD_BYTES or len(native) != HEAD_BYTES or stock[b"PRODTYPE"] != b"ZIERDE\0":
        raise ValueError(f"Unexpected decorative source for {ident}")
    width, height = native[:2]
    scale, = unpack_from("<f", native, 20)
    if (not 1 <= width <= 8 or not 1 <= height <= 8 or not isfinite(scale) or not 0 <= scale <= 12
            or any(len(donor[tag]) != 3 * height * 4 for tag in (b"WALKMASK", b"SHOTMASK", b"OWNMASK"))):
        raise ValueError(f"Unexpected decorative footprint or scale for art {_entry_id(art)}")
    head[:2] = native[:2]
    head[11] = 0
    head[19] = 0xff  # Decorative build placement can use every standard land climate.
    head[20:24] = native[20:24]
    # The structural masks and model references are cosmetic. Keep neutral player
    # behavior fields and exclude NPC entrances, production, and object links.
    fields = {tag: donor[tag] for tag in VISUAL_FIELDS}
    fields.update({b"HEAD": bytes(head), b"INFRAMIN": b"INFRA_EVER\0"})
    return make_entry(template, ident, fields)


def _faction_digest(entries: dict[int, bytes]) -> str:
    digest = sha256()
    for ident in (*_SOURCE_ORDER, *ORNAMENT_TEMPLATES, *(template for _, template, _ in TIER_SOURCES)):
        if ident not in entries and ident == 3215:
            continue
        digest.update(pack("<I", ident))
        digest.update(entries[ident])
    return digest.hexdigest()


PINNED_INPUTS = {
    "anlagen.dat": "8e06856c7d1543dbeb2a9cd5522088c897e9448b83245be0333a11154269f561",
    "anlagen.addon": "8d3fb4478f7d43a9c7d383db679c880e5f1ad586aaf4efbcf4ac63fb41cc1ef3",
    "anlagen.classic": "77c4bc557a3d5ae2b3de1a0c303087306580740acc243c1aacbcef8472c8c559",
}


def archive_entries(path: Path, *, include_prototype: bool = True) -> tuple[bytes, ...]:
    """Return new archive chunks for all ten styles. Existing NPC IDs stay intact.

    Passing include_prototype=False extends an already-patched Venetian/African archive.
    The caller must verify the stock Pioneer/Aristocrat endpoint gates before applying
    the packed housing chain allocation to a playtest profile.
    """
    entries = read_entries(path)
    if _faction_digest(entries) != PINNED_INPUTS.get(path.name.lower()):
        raise ValueError(f"Unrecognized faction definition preimages in {path.name}")
    original_pairs = (FOUNTAIN_ID, *STYLES[0].houses, AFRICAN_ORNAMENT, *STYLES[1].houses)
    new_entries = []
    if include_prototype:
        new_entries.extend((fountain_entry(path), *residence_entries(path), *native_entries(path)))
    elif not all(ident in entries for ident in original_pairs):
        raise ValueError("Expected the complete existing Venetian and African prototypes")

    for style in STYLES[2:]:
        occupied = tuple(ident for base in style.houses for ident in (base, base + 1) if ident in entries)
        if occupied:
            raise ValueError(f"Reserved home IDs are occupied by existing definitions: {occupied}")
        new_entries.extend(_residence(entries[player], entries[art], ident, tier)
                           for ident, art, (tier, player, _) in zip(style.houses, style.housing, TIER_SOURCES, strict=True))
    for source in ASSETS:
        ident = OBJECT_IDS[source]
        template = ORNAMENT_TEMPLATES[0 if source in PAVING else 1]
        new_entries.append(_ornament(entries[template], entries[source], ident))
    identities = [_entry_id(entry) for entry in new_entries]
    if len(set(identities)) != len(identities) or set(identities) & entries.keys():
        raise ValueError("An assigned culture-building ID overlaps a loaded definition")
    uncovered = set(_SOURCE_ORDER) - EXCLUDED.keys() - ASSETS.keys()
    uncovered -= {ident for style in STYLES for ident in style.housing}
    uncovered -= {style.ornament[0] for style in STYLES if style.ornament}
    if uncovered:
        raise ValueError(f"Unclassified culture sources: {sorted(uncovered)}")
    return tuple(new_entries)
