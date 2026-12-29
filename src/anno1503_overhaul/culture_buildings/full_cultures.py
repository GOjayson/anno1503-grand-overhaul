"""Build verified local player-owned variants of the ten native art sets."""

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
from struct import pack, unpack_from

from .african import AFRICAN_ORNAMENT, AFRICAN_RESIDENCE, AFRICAN_TIER_ART, AFRICAN_TIER_SOURCES
from .cultural_jobs import REMAPPED_JOBS
from .fountain import FOUNTAIN_ID, _entry_id, entry_fields, make_entry, read_entries
from .functional import CHAPEL_IDS, EXTRA_JOBS, FUNCTIONAL, HIDDEN_LEVELS, functional_entry
from .home_choice import BASE_IDS
from .residence import APPEARANCE_FIELDS, RESIDENCE_ID, TIER_SOURCES, TIER_STEP, make_residences, residence_ids
from .specialists import SPECIALIST_JOBS, stall_labels


@dataclass(frozen=True)
class Style:
    key: str
    labels: str
    residence_labels: str
    first: int
    housing: tuple[int, ...]
    alternate_housing: tuple[int, ...]
    source_ids: range

    @property
    def houses(self) -> tuple[int, ...]:
        return tuple(self.first + TIER_STEP * index for index in range(5))


# Column order for the style names, residences and decorative entries below.
LABEL_LANGUAGES = ("en", "de", "nl", "fr", "it", "es")
# Both art rows follow Pioneer, Settler, Citizen, Merchant, Aristocrat. Keep
# the published IDs stable when changing the art. Adjacent tiers can share a design.
STYLES = (
    Style("VENETIAN", "Venetian Buildings|Venezianische Gebäude|Venetiaanse gebouwen|Bâtiments vénitiens|Edifici veneziani|Edificios venecianos",
          "Venetian Residence|Venezianisches Wohnhaus|Venetiaans woonhuis|Maison vénitienne|Casa veneziana|Casa veneciana", RESIDENCE_ID,
          tuple(art for _, _, art in TIER_SOURCES),
          (3951, 3972, 3969, 3960, 3953), range(3950, 3999)),
    Style("AFRICAN", "African Buildings|Afrikanische Gebäude|Afrikaanse gebouwen|Bâtiments africains|Edifici africani|Edificios africanos",
          "African Residence|Afrikanisches Wohnhaus|Afrikaans woonhuis|Maison africaine|Casa africana|Casa africana", AFRICAN_RESIDENCE,
          AFRICAN_TIER_ART,
          (3303, 3304, 3303, 3309, 3306), range(3301, 3316)),
    Style("MOORISH", "Moorish Buildings|Maurische Gebäude|Moorse gebouwen|Bâtiments mauresques|Edifici moreschi|Edificios moriscos",
          "Moorish Residence|Maurisches Wohnhaus|Moors woonhuis|Maison mauresque|Casa moresca|Casa morisca", 840,
          (3017, 3001, 3003, 3008, 3008),
          (3001, 3003, 3001, 3003, 3003), range(3000, 3019)),
    Style("BEDOUIN", "Bedouin Buildings|Beduinische Gebäude|Bedoeïense gebouwen|Bâtiments bédouins|Edifici beduini|Edificios beduinos",
          "Bedouin Residence|Beduinisches Wohnzelt|Bedoeïenentent|Tente bédouine|Tenda beduina|Tienda beduina", 1040,
          (3107, 3103, 3102, 3101, 3101),
          (3103, 3107, 3103, 3102, 3102), range(3100, 3111)),
    Style("MONGOLIAN", "Mongolian Buildings|Mongolische Gebäude|Mongoolse gebouwen|Bâtiments mongols|Edifici mongoli|Edificios mongoles",
          "Mongolian Residence|Mongolische Jurte|Mongoolse joert|Yourte mongole|Iurta mongola|Yurta mongola", 1880,
          (3205, 3208, 3205, 3208, 3203),
          (3208, 3205, 3208, 3205, 3208), range(3200, 3216)),
    Style("AZTEC", "Aztec Buildings|Aztekische Gebäude|Azteekse gebouwen|Bâtiments aztèques|Edifici aztechi|Edificios aztecas",
          "Aztec Residence|Aztekisches Wohnhaus|Azteeks woonhuis|Maison aztèque|Casa azteca|Casa azteca", 1980,
          (3401, 3407, 3415, 3407, 3415),
          (3407, 3401, 3407, 3415, 3407), range(3400, 3417)),
    Style("INUIT", "Inuit Buildings|Inuit-Gebäude|Inuitgebouwen|Bâtiments inuits|Edifici inuit|Edificios inuit",
          "Inuit Residence|Inuit-Wohnhaus|Inuitwoning|Maison inuite|Casa inuit|Casa inuit", 2080,
          (3501, 3501, 3508, 3505, 3505),
          (3508, 3508, 3505, 3508, 3508), range(3500, 3518)),
    Style("NATIVEAM", "Native American Buildings|Nordamerikanische Gebäude|Inheems-Amerikaanse gebouwen|Bâtiments amérindiens|Edifici dei nativi americani|Edificios indígenas americanos",
          "Native American Residence|Nordamerikanisches Wohnzelt|Inheems-Amerikaanse tent|Tente amérindienne|Tenda dei nativi americani|Tienda indígena americana", 2300,
          (3601, 3608, 3609, 3604, 3604),
          (3608, 3601, 3608, 3609, 3609), range(3600, 3615)),
    Style("POLYNESIAN", "Polynesian Buildings|Polynesische Gebäude|Polynesische gebouwen|Bâtiments polynésiens|Edifici polinesiani|Edificios polinesios",
          "Polynesian Residence|Polynesisches Wohnhaus|Polynesisch woonhuis|Maison polynésienne|Casa polinesiana|Casa polinesia", 2400,
          (3707, 3704, 3707, 3704, 3704),
          (3704, 3707, 3704, 3707, 3707), range(3700, 3714)),
    Style("PIRATE", "Pirate Buildings|Piratengebäude|Piratengebouwen|Bâtiments pirates|Edifici dei pirati|Edificios piratas",
          "Pirate Residence|Piratenwohnhaus|Piratenwoning|Maison de pirate|Casa dei pirati|Casa pirata", 2580,
          (3854, 3851, 3852, 3853, 3853),
          (3851, 3854, 3851, 3852, 3852), range(3850, 3873)),
)


# Local display labels describe the original art, whose game name tables have no entries.
# Include each façade just once, even when two housing tiers share its model.
LABEL_ROWS = """
3000|Market hall|Markthalle|Markthal|Halle du marché|Mercato coperto|Mercado cubierto
3001|Merchant's home|Kaufmannshaus|Koopmanshuis|Maison de négociant|Casa del mercante|Casa del mercader
3002|Mosque|Moschee|Moskee|Mosquée|Moschea|Mezquita
3003|Courtyard house|Hofhaus|Hofwoning|Maison à cour|Casa con cortile|Casa con patio
3004|Muezzin tower|Muezzinturm|Muezzintoren|Tour du muezzin|Torre del muezzin|Torre del almuédano
3005|Garrison|Garnison|Garnizoen|Garnison|Guarnigione|Guarnición
3006|Covered stall|Überdachter Stand|Overdekte kraam|Étal couvert|Bancarella coperta|Puesto cubierto
3007|Well|Brunnen|Waterput|Puits|Pozzo|Pozo
3008|Moorish villa|Maurische Villa|Moorse villa|Villa maure|Villa moresca|Villa morisca
3009|Market shelter|Marktverschlag|Marktafdak|Auvent du marché|Tettoia del mercato|Toldo del mercado
3010|Jeweler's workshop|Goldschmiedewerkstatt|Juweliersatelier|Atelier du joaillier|Bottega del gioielliere|Taller del joyero
3011|Goat pen|Ziegenstall|Geitenstal|Enclos à chèvres|Recinto per capre|Corral de cabras
3012|Spice grower's hut|Gewürzbauerhütte|Specerijentelershut|Cabane du planteur d'épices|Capanna delle spezie|Cabaña de las especias
3013|Camel stable|Kamelstall|Kamelenstal|Étable à chameaux|Stalla per cammelli|Establo de camellos
3014|Paving tile I|Pflasterfeld I|Bestrating I|Dalle I|Lastra I|Baldosa I
3015|Paving tile II|Pflasterfeld II|Bestrating II|Dalle II|Lastra II|Baldosa II
3016|Paving tile III|Pflasterfeld III|Bestrating III|Dalle III|Lastra III|Baldosa III
3017|Moorish tent|Maurisches Zelt|Moorse tent|Tente maure|Tenda moresca|Tienda morisca
3018|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3100|Market tent|Marktzelt|Markttent|Tente du marché|Tenda del mercato|Tienda del mercado
3101|Chief's pavilion|Häuptlingszelt|Hoofdtent|Pavillon du chef|Padiglione del capo|Pabellón del jefe
3102|Four tents|Vier Zelte|Vier tenten|Quatre tentes|Quattro tende|Cuatro tiendas
3103|Two tents|Zwei Zelte|Twee tenten|Deux tentes|Due tende|Dos tiendas
3104|Animal watering place|Viehtränke|Drinkplaats|Abreuvoir|Abbeveratoio|Abrevadero
3105|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3106|Military tent|Militärzelt|Legertent|Tente militaire|Tenda militare|Tienda militar
3107|Single tent|Einzelzelt|Enkele tent|Tente simple|Tenda singola|Tienda individual
3108|Jester's square|Gauklerplatz|Narrenplein|Place du bouffon|Piazza del giullare|Plaza del bufón
3109|Spice tent|Gewürzzelt|Specerijentent|Tente aux épices|Tenda delle spezie|Tienda de especias
3110|Prayer tent|Betzelt|Gebedstent|Tente de prière|Tenda di preghiera|Tienda de oración
3200|Market|Markt|Markt|Marché|Mercato|Mercado
3201|Temple|Tempel|Tempel|Temple|Tempio|Templo
3202|Monastery|Kloster|Klooster|Monastère|Monastero|Monasterio
3203|Harvest tent|Erntezelt|Oogsttent|Tente des récoltes|Tenda del raccolto|Tienda de la cosecha
3204|Portal|Portal|Poort|Portail|Portale|Portal
3205|Small yurt|Kleine Jurte|Kleine joert|Petite yourte|Iurta piccola|Yurta pequeña
3206|Stonecutter's yurt|Steinmetzjurte|Joert van de steenhouwer|Yourte du tailleur de pierre|Iurta dello scalpellino|Yurta del cantero
3207|Empty yurts|Leere Jurten|Lege joerten|Yourtes vides|Iurte vuote|Yurtas vacías
3208|Large yurt|Große Jurte|Grote joert|Grande yourte|Iurta grande|Yurta grande
3209|Square garrison yurt|Eckige Militärjurte|Vierkante legerjoert|Yourte carrée de garnison|Iurta militare quadrata|Yurta militar cuadrada
3210|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3211|Animal enclosure|Tiergehege|Dierenverblijf|Enclos à bétail|Recinto per animali|Corral
3212|Prayer flags|Gebetsfahnen|Gebedsvlaggen|Drapeaux de prière|Bandiere di preghiera|Banderas de oración
3213|Sheep shelter|Schafunterstand|Schapenstal|Bergerie|Ovile|Aprisco
3214|Armorer's workshop|Waffenwerkstatt|Wapensmederij|Atelier de l'armurier|Bottega dell'armaiolo|Taller del armero
3301|Conical hall|Kegelhaus|Kegelvormige hal|Halle conique|Sala conica|Salón cónico
3302|Clay market hall|Lehm-Markthalle|Leemmarkthal|Halle en terre cuite|Mercato in argilla|Mercado de adobe
3303|Clay house II|Lehmhaus II|Leemhuis II|Maison en terre II|Casa di argilla II|Casa de adobe II
3304|Clay house III|Lehmhaus III|Leemhuis III|Maison en terre III|Casa di argilla III|Casa de adobe III
3305|Clay house IV|Lehmhaus IV|Leemhuis IV|Maison en terre IV|Casa di argilla IV|Casa de adobe IV
3306|Clay house V|Lehmhaus V|Leemhuis V|Maison en terre V|Casa di argilla V|Casa de adobe V
3307|Cooking place|Kochplatz|Kookplek|Coin cuisine|Cucina da campo|Cocina al aire libre
3308|Temple|Tempel|Tempel|Temple|Tempio|Templo
3309|Clay house VI|Lehmhaus VI|Leemhuis VI|Maison en terre VI|Casa di argilla VI|Casa de adobe VI
3310|African Cooking Hearth|Afrikanische Kochstelle|Afrikaanse kookplaats|Foyer de cuisine africain|Focolare africano|Fogón africano
3311|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3312|Large hearth|Große Feuerstelle|Grote vuurplaats|Grand foyer|Grande focolare|Fogón grande
3313|Goat shed|Ziegenstall|Geitenstal|Chèvrerie|Stalla per capre|Establo de cabras
3314|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3315|Herbalist's farm|Heilkräuterfarm|Kruidenboerderij|Ferme de l'herboriste|Fattoria dell'erborista|Granja del herbolario
3400|Market|Markt|Markt|Marché|Mercato|Mercado
3401|Aztec house I|Aztekenhaus I|Azteeks huis I|Maison aztèque I|Casa azteca I|Casa azteca I
3402|Garrison|Garnison|Garnizoen|Garnison|Guarnigione|Guarnición
3403|Temple|Tempel|Tempel|Temple|Tempio|Templo
3404|Fire temple|Feuertempel|Vuurtempel|Temple du feu|Tempio del fuoco|Templo del fuego
3405|Four-entrance temple|Tempel mit vier Eingängen|Tempel met vier ingangen|Temple à quatre entrées|Tempio a quattro ingressi|Templo de cuatro entradas
3406|Market ruins|Marktruine|Marktruïne|Ruines du marché|Rovine del mercato|Ruinas del mercado
3407|Aztec house II|Aztekenhaus II|Azteeks huis II|Maison aztèque II|Casa azteca II|Casa azteca II
3408|Statue|Standbild|Standbeeld|Statue|Statua|Estatua
3409|Cocoa farm|Kakaofarm|Cacaoboerderij|Plantation de cacao|Piantagione di cacao|Plantación de cacao
3410|Goldsmith's workshop|Goldschmiede|Goudsmidse|Atelier de l'orfèvre|Bottega dell'orafo|Taller del orfebre
3411|Paving tile I|Pflasterfeld I|Bestrating I|Dalle I|Lastra I|Baldosa I
3412|Paving tile II|Pflasterfeld II|Bestrating II|Dalle II|Lastra II|Baldosa II
3413|Ceremonial paving|Festplatzpflaster|Ceremoniële bestrating|Pavage cérémoniel|Lastricato cerimoniale|Pavimento ceremonial
3414|Elephant graveyard|Elefantenfriedhof|Olifantenkerkhof|Cimetière des éléphants|Cimitero degli elefanti|Cementerio de elefantes
3415|House with passage|Haus mit Durchgang|Huis met doorgang|Maison à passage|Casa con passaggio|Casa con pasaje
3416|Chicken coop|Hühnerstall|Kippenhok|Poulailler|Pollaio|Gallinero
3500|Main hall|Haupthalle|Hoofdgebouw|Salle principale|Sala principale|Salón principal
3501|Igloo|Iglu|Iglo|Igloo|Iglù|Iglú
3502|Polar bear display|Eisbärplatz|IJsbeeropstelling|Exposition d'ours polaires|Esposizione di orsi polari|Exhibición de osos polares
3503|Fish display|Fischplatz|Visopstelling|Étal de poissons|Banco del pesce|Puesto de pescado
3504|Fire pit|Feuerstelle|Vuurplaats|Feu de camp|Falò|Hoguera
3505|Twin huts|Doppelhütte|Tweelinghutten|Cabanes jumelles|Capanne gemelle|Cabañas gemelas
3506|Ice fishing hole|Eisloch|Bijt in het ijs|Trou de pêche sur glace|Foro nel ghiaccio|Agujero en el hielo
3507|Snow well|Schneebrunnen|Sneeuwput|Puits de neige|Pozzo di neve|Pozo de nieve
3508|Snow shelter|Schneeunterstand|Sneeuwhut|Abri de neige|Riparo di neve|Refugio de nieve
3509|Shelter hall|Verbandshaus|Schuilhal|Refuge collectif|Rifugio comune|Refugio comunal
3510|Inuit fishing hut|Inuit-Fischerhütte|Inuit-vissershut|Cabane de pêche inuite|Capanna da pesca inuit|Cabaña de pesca inuit
3511|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3512|Snow mound|Schneehaufen|Sneeuwhoop|Monticule de neige|Cumulo di neve|Montículo de nieve
3513|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3514|Jester's square|Gauklerplatz|Narrenplein|Place du bouffon|Piazza del giullare|Plaza del bufón
3515|Blubber hut|Walspeckhütte|Walvisspekhut|Cabane à graisse de baleine|Capanna del grasso di balena|Cabaña de grasa de ballena
3516|Ice sculpture|Eisskulptur|IJssculptuur|Sculpture de glace|Scultura di ghiaccio|Escultura de hielo
3517|Ruins marker|Ruinenzeichen|Ruïnemarkering|Repère des ruines|Cippo delle rovine|Señal de las ruinas
3600|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3601|Blue tipi|Blaues Tipi|Blauwe tipi|Tipi bleu|Tipi blu|Tipi azul
3602|Chief's tent|Häuptlingszelt|Tent van het stamhoofd|Tente du chef|Tenda del capo|Tienda del jefe
3603|Totem|Totem|Totem|Totem|Totem|Tótem
3604|Twin tipis|Doppeltipi|Dubbele tipi|Tipis jumelés|Tipi gemelli|Tipis gemelos
3605|Fire pit|Feuerstelle|Vuurplaats|Feu de camp|Falò|Hoguera
3606|Fur hunter's camp|Felljägerlager|Kamp van de pelsjager|Camp de trappeurs|Campo dei cacciatori|Campamento de tramperos
3607|Paddock|Koppel|Paardenweide|Enclos à chevaux|Recinto per cavalli|Corral de caballos
3608|Family tipi|Familientipi|Familietipi|Tipi familial|Tipi familiare|Tipi familiar
3609|Plain tipi|Einfaches Tipi|Eenvoudige tipi|Tipi simple|Tipi semplice|Tipi sencillo
3610|Horse shelter|Pferdeunterstand|Paardenoverkapping|Abri pour chevaux|Ricovero per cavalli|Cobertizo para caballos
3611|Fence I|Zaun I|Hek I|Clôture I|Recinto I|Valla I
3612|Fence II|Zaun II|Hek II|Clôture II|Recinto II|Valla II
3613|Sugarcane grower's tent|Zuckerrohrzelt|Suikerriettent|Tente du planteur de canne|Tenda per canna da zucchero|Tienda de la caña de azúcar
3614|Cotton grower's tent|Baumwollzelt|Katoentent|Tente du cultivateur de coton|Tenda del cotone|Tienda del algodonero
3700|Chief's hall|Häuptlingshalle|Hal van het stamhoofd|Grande case du chef|Sala del capo|Salón del jefe
3701|Suspension bridge|Hängebrücke|Hangbrug|Pont suspendu|Ponte sospeso|Puente colgante
3702|Animal shelter|Tierunterstand|Dierenverblijf|Abri pour animaux|Ricovero per animali|Refugio de animales
3703|Square tower|Eckiger Turm|Vierkante toren|Tour carrée|Torre quadrata|Torre cuadrada
3704|Three huts|Drei Hütten|Drie hutten|Trois huttes|Tre capanne|Tres chozas
3705|Figure|Figur|Beeld|Figurine|Figura|Figura
3706|Boatbuilder's hut|Bootsbauerhütte|Botenbouwhut|Cabane du constructeur naval|Capanna del maestro d'ascia|Cabaña del carpintero naval
3707|Bamboo hut|Bambushütte|Bamboehut|Hutte en bambou|Capanna di bambù|Choza de bambú
3708|Water hole|Wasserloch|Waterpoel|Point d'eau|Pozza d'acqua|Charca
3709|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3710|Garrison|Garnison|Garnizoen|Garnison|Guarnigione|Guarnición
3711|Silkworm farm|Seidenraupenfarm|Zijderupskwekerij|Élevage de vers à soie|Allevamento di bachi da seta|Criadero de gusanos de seda
3712|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3713|Swing|Schaukel|Schommel|Balançoire|Altalena|Columpio
3850|Market hall|Markthalle|Markthal|Halle du marché|Mercato coperto|Mercado cubierto
3851|Pirate house I|Piratenhaus I|Piratenhuis I|Maison pirate I|Casa pirata I|Casa pirata I
3852|Pirate house II|Piratenhaus II|Piratenhuis II|Maison pirate II|Casa pirata II|Casa pirata II
3853|Pirate house III|Piratenhaus III|Piratenhuis III|Maison pirate III|Casa pirata III|Casa pirata III
3854|Pirate hut|Piratenhütte|Piratenhut|Hutte pirate|Capanna pirata|Choza pirata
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
3952|Venetian house II|Venezianisches Haus II|Venetiaans huis II|Maison vénitienne II|Casa veneziana II|Casa veneciana II
3953|Venetian house III|Venezianisches Haus III|Venetiaans huis III|Maison vénitienne III|Casa veneziana III|Casa veneciana III
3954|Venetian house IV|Venezianisches Haus IV|Venetiaans huis IV|Maison vénitienne IV|Casa veneziana IV|Casa veneciana IV
3955|Bridge of Sighs|Seufzerbrücke|Brug der Zuchten|Pont des Soupirs|Ponte dei Sospiri|Puente de los Suspiros
3956|Canal bridge|Kanalbrücke|Kanaalbrug|Pont du canal|Ponte sul canale|Puente del canal
3957|Doge's Palace|Dogenpalast|Dogenpaleis|Palais des Doges|Palazzo Ducale|Palacio del Dux
3958|Campanile|Campanile|Campanile|Campanile|Campanile|Campanario
3959|Lighthouse|Leuchtturm|Vuurtoren|Phare|Faro|Faro
3960|Palazzo|Palazzo|Palazzo|Palais vénitien|Palazzo|Palacio veneciano
3961|Stone bridge|Steinbrücke|Stenen brug|Pont de pierre|Ponte di pietra|Puente de piedra
3962|Large fountain|Großer Brunnen|Grote fontein|Grande fontaine|Grande fontana|Fuente grande
3963|Obelisk|Obelisk|Obelisk|Obélisque|Obelisco|Obelisco
3964|Paving tile I|Pflasterfeld I|Bestrating I|Dalle I|Lastra I|Baldosa I
3965|Paving tile II|Pflasterfeld II|Bestrating II|Dalle II|Lastra II|Baldosa II
3966|Jester's paving|Gauklerpflaster|Narrenbestrating|Pavage du bouffon|Lastricato del giullare|Pavimento del bufón
3967|Piazza I|Piazza I|Piazza I|Place I|Piazza I|Plaza I
3968|Piazza II|Piazza II|Piazza II|Place II|Piazza II|Plaza II
3969|Terrace house|Terrassenhaus|Terraswoning|Maison à terrasse|Casa con terrazza|Casa con terraza
3970|Lion statue|Löwenstatue|Leeuwenbeeld|Statue de lion|Statua di leone|Estatua de león
3971|Venetian Fountain|Venezianischer Brunnen|Venetiaanse fontein|Fontaine vénitienne|Fontana veneziana|Fuente veneciana
3972|Tower house|Wohnturm|Woontoren|Maison-tour|Casa torre|Casa torre
3973|Basilica|Basilika|Basiliek|Basilique|Basilica|Basílica
3974|Plain pier|Einfacher Kai|Eenvoudige kade|Quai simple|Molo semplice|Muelle sencillo
3975|Pier with poles|Kai mit Pfählen|Kade met palen|Quai à pieux|Molo con pali|Muelle con postes
3976|Pier stairs I|Kaitreppe I|Kadetrappen I|Escalier de quai I|Scala del molo I|Escalera de muelle I
3977|Pier stairs II|Kaitreppe II|Kadetrappen II|Escalier de quai II|Scala del molo II|Escalera de muelle II
3978|Venetian fishing hut|Venezianische Fischerhütte|Venetiaanse vissershut|Cabane de pêche vénitienne|Capanna da pesca veneziana|Cabaña de pesca veneciana
3979|Shoemaker's house|Schusterhaus|Schoenmakershuis|Maison du cordonnier|Casa del calzolaio|Casa del zapatero
3980|Market stall|Marktstand|Marktkraam|Étal du marché|Bancarella del mercato|Puesto de mercado
3981|Pier corner|Kaiecke|Kadehoek|Angle de quai|Angolo del molo|Esquina de muelle
3982|Red mooring poles|Rote Anlegepfähle|Rode meerpalen|Pieux rouges|Pali rossi|Postes rojos
3983|Mixed mooring poles|Bunte Anlegepfähle|Bonte meerpalen|Pieux multicolores|Pali colorati|Postes de colores
3984|Bollard|Poller|Meerpaal|Bitte d'amarrage|Bitta|Bolardo
3985|Tree square|Baumplatz|Bomenplein|Place arborée|Piazza alberata|Plaza arbolada
3986|Shrub square|Buschplatz|Struikenplein|Place aux arbustes|Piazza con arbusti|Plaza con arbustos
3987|Single square tile|Einzelnes Platzfeld|Losse pleintegel|Dalle de place isolée|Lastra singola della piazza|Baldosa suelta de plaza
3988|Pier with bollard|Kai mit Poller|Kade met bolder|Quai avec bitte|Molo con bitta|Muelle con bolardo
3989|Trading post|Kontor|Handelspost|Comptoir|Emporio|Puesto comercial
3990|Canal bridge end|Kanalbrückenende|Kanaalbrugeinde|Entrée du pont du canal|Testata del ponte|Extremo del puente
3991|Canal bridge span|Kanalbrückenbogen|Kanaalbrugboog|Arche du pont du canal|Arcata del ponte|Arco del puente
3992|Bridge tower|Brückenturm|Brugtoren|Tour du pont|Torre del ponte|Torre del puente
3993|Covered bridge span|Gedeckter Brückenbogen|Overdekte brugboog|Arche couverte|Arcata coperta|Arco cubierto
3994|Pier square|Kaiplatz|Kadeplein|Place du quai|Piazza sul molo|Plaza del muelle
3995|Round pier square|Runder Kaiplatz|Rond kadeplein|Quai circulaire|Molo circolare|Muelle redondo
3996|Stone pier|Steinkai|Stenen kade|Quai en pierre|Molo in pietra|Muelle de piedra
3997|Stone bridge ramp|Steinbrückenrampe|Stenen brughelling|Rampe du pont|Rampa del ponte|Rampa del puente
3998|Stone bridge span|Steinbrückenbogen|Stenen brugboog|Arche en pierre|Arco in pietra|Arco de piedra
"""


# 3215 repeats the 3202 monastery as a scenario resource. Classic has no 3215.
EXCLUDED = {3215: "Duplicate monastery model wired as a scenario raw resource"}
PAVING = {3014, 3015, 3016, 3108, 3411, 3412, 3413, 3514, 3867, 3964, 3965, 3966, 3967, 3968, 3987}
ASSETS = {int(line.partition("|")[0]): line.partition("|")[2] for line in LABEL_ROWS.strip().splitlines()}
# Reserve a persistent ID for every source in the ordered catalogue, including exclusions.
# None of these object IDs may touch any housing variant slot.
_SOURCE_ORDER = tuple(source for style in STYLES for source in style.source_ids)
# Promotions replace the definition in place. Reserve the largest plot needed
# by either appearance through Merchant. Aristocrats are built independently.
_RESIDENCE_PLOTS = {
    ident: (4, 4) if style.key == "POLYNESIAN" or (style.key == "MONGOLIAN" and base == style.houses[-1])
    else (3, 3)
    for style in STYLES for base in style.houses for ident in residence_ids(base)
}
_COMPACT_GEOMETRY = 1350  # Player fire brigade, with a central connection on every side.
_OBJECT_BANK = tuple(ident for ident in (*range(2284, 2500), *range(2711, 2740)) if ident not in _RESIDENCE_PLOTS)
OBJECT_IDS = dict(zip(_SOURCE_ORDER, _OBJECT_BANK[:len(_SOURCE_ORDER)], strict=True))
# Keep the two original prototype ornaments at their published save IDs.
OBJECT_IDS.update({3971: FOUNTAIN_ID, 3310: AFRICAN_ORNAMENT})

# Index by all source IDs rather than by the current list of supported recipes.
# Adding another recipe cannot renumber an existing city.
_WORK_BANK = (*range(2741, 2778), *range(2803, 2900), *range(2910, 3000))
WORK_IDS = dict(zip(_SOURCE_ORDER, _WORK_BANK[:len(_SOURCE_ORDER)], strict=True))
WORK_IDS.update(CHAPEL_IDS)
WORK_IDS.update(REMAPPED_JOBS)
ORNAMENT_TEMPLATES = (2552, 2564)
DECORATION_PRICE = 5
VISUAL_FIELDS = (b"HAEUSER", b"COLORS", b"WALKMASK", b"SHOTMASK", b"OWNMASK", b"VERSION2")
HEAD_BYTES = 56

# These are native art IDs, never the separately allocated functional IDs.
PIERS = frozenset({3974, 3975, 3976, 3977, 3981, 3982, 3983, 3988, 3994, 3995, 3996})
COASTAL = PIERS | frozenset({
    3018, 3314, 3513, 3712, 3855, 3989,  # trading posts
    3510, 3978,  # fishing huts
})
VENETIAN_BRIDGES = frozenset({3955, 3956, 3961, 3990, 3991, 3992, 3993, 3997, 3998})
WATERFRONT_EXTRAS = frozenset({3959, 3984, 3706, 3701})  # lighthouse, bollard, boatbuilder, suspension bridge


def _labels(value: str) -> dict[str, str]:
    return dict(zip(LABEL_LANGUAGES, value.split("|"), strict=True))


def residence_footprint(ident: int) -> tuple[int, int]:
    """Return the working plot for a cultural residence ID, including alternate appearances."""
    return _RESIDENCE_PLOTS[BASE_IDS.get(ident, ident)]


def categories():
    """Return the ten ordered data-only menu categories and labels for all six languages."""
    from .culture_menu import CultureBuilding, CultureCategory
    from .roles import ARISTOCRAT_TITLES, EXTRA_LABELS, decoration_names, panel_names, working_labels

    groups = []
    for style in STYLES:
        house_labels = _labels(style.residence_labels)
        aristocrat_tooltips = {
            "en": house_labels["en"].replace("Residence", "Aristocrat Residence"),
            "de": house_labels["de"] + " (Aristokraten)",
            "nl": house_labels["nl"] + " (aristocraten)",
            "fr": house_labels["fr"] + " (aristocrates)",
            "it": house_labels["it"] + " (aristocratici)",
            "es": house_labels["es"] + " (aristócratas)",
        }
        working = [
            CultureBuilding(style.first, house_labels, "residence", style.houses[1:4],
                            art_source=style.housing[0]),
            CultureBuilding(style.houses[-1], _labels(ARISTOCRAT_TITLES[style.key]), "aristocrat",
                            art_source=style.housing[-1], tooltips=aristocrat_tooltips),
        ]
        decorations = []
        for source in style.source_ids:
            if source in EXCLUDED:
                continue
            labels = _labels(ASSETS[source])
            if source in FUNCTIONAL:
                role = working_labels(source, FUNCTIONAL[source], labels)
                working.append(CultureBuilding(WORK_IDS[source], panel_names(role), "industry",
                                               HIDDEN_LEVELS.get(source, ()), art_source=source, tooltips=role))
            titles, tooltips = decoration_names(source, labels)
            decorations.append(CultureBuilding(OBJECT_IDS[source], titles, art_source=source, tooltips=tooltips))
        for ident, (source, recipe) in EXTRA_JOBS.items():
            if source in style.source_ids:
                if ident in SPECIALIST_JOBS:
                    titles, role = stall_labels(source, recipe)
                else:
                    role = _labels(EXTRA_LABELS[ident])
                    titles = panel_names(role)
                working.append(CultureBuilding(ident, titles, "industry", art_source=source, tooltips=role))
        groups.append(CultureCategory(style.key, _labels(style.labels), tuple(decorations), tuple(working)))
    return tuple(groups)


def save_targets() -> dict[int, tuple[str, str, bool]]:
    """Map all player-owned IDs to their style, English label and residence flag."""
    tiers = ("Pioneer", "Settler", "Citizen", "Merchant", "Aristocrat")
    targets = {}
    for category in categories():
        style = category.labels["en"].removesuffix(" Buildings")
        for building in (*category.buildings, *category.functional):
            if building.icon in ("residence", "aristocrat"):
                levels = tiers[:4] if building.icon == "residence" else tiers[4:]
                for base, tier in zip((building.ident, *building.alternate_ids), levels, strict=True):
                    for ident in residence_ids(base):
                        targets[ident] = (style, tier, True)
            else:
                labels = building.tooltips if building.icon == "ornament" and building.tooltips else building.labels
                targets[building.ident] = (style, labels["en"], False)
                for level, ident in enumerate(building.alternate_ids, 2):
                    targets[ident] = (style, f"{building.labels['en']} {level}", False)
    for ident, base in BASE_IDS.items():
        targets[ident] = targets[base]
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
    head[11] = 0  # A single appearance never selects another ID on its own.
    return make_entry(entry, ident, {b"HEAD": bytes(head), **{tag: donor[tag] for tag in APPEARANCE_FIELDS}})


def _residence_pair(original: bytes, alternate_art: bytes, tier: bytes) -> tuple[bytes, bytes]:
    """Select one of two same-tier façades before applying the shared plot."""
    base, alternate = residence_ids(_entry_id(original))
    fields = entry_fields(original)
    head = bytearray(fields[b"HEAD"])
    if (len(head) != HEAD_BYTES or head[8:10] != b"\0\0" or head[11]
            or fields[b"PRODTYPE"] != tier + b"\0"):
        raise ValueError(f"Unexpected player residence settings for {base}")
    # Charge the existing premium only for directly built homes. Both
    # appearances inherit the same requirements, geometry and household rules.
    head[8:10] = pack("<H", {b"PIONIER": 25, b"ARISTOKRATEN": 250}.get(tier, 0))
    # HEAD[11] stores (stride << 6) | count. Only the base selects a variant.
    head[11] = (1 << 6) | 2
    primary = make_entry(original, base, {b"HEAD": bytes(head)})
    secondary = _residence(primary, alternate_art, alternate, tier)
    if entry_fields(secondary)[b"HAEUSER"] == fields[b"HAEUSER"]:
        raise ValueError(f"Repeated residence appearance for {base}")
    return primary, secondary


def _residence_plot(entry: bytes, compact: dict[bytes, bytes], art: dict[bytes, bytes]) -> bytes:
    """Give every compact appearance the same walkable exits in all rotations."""
    from .plots import fire_positions

    ident = _entry_id(entry)
    fields = entry_fields(entry)
    effects, marker, original = fields[b"OBJECTPOS"].partition(b"CONPO2")
    effects = fire_positions(art, effects)
    if residence_footprint(ident) == (4, 4):
        return make_entry(entry, ident, {b"OBJECTPOS": effects + marker + original})
    head = bytearray(fields[b"HEAD"])
    # NPC façades can lack road connections entirely. Keep the four access
    # masks, subcell masks, entrances and connection points together from one
    # player plot. Only the fire attachments follow the façade.
    head[:2] = compact[b"HEAD"][:2]
    head[32:36] = compact[b"HEAD"][32:36]
    connections = compact[b"OBJECTPOS"].partition(b"CONPO2")[2]
    if tuple(head[:2]) != residence_footprint(ident) or not marker or not connections:
        raise ValueError(f"Unexpected compact residence geometry for {ident}")
    geometry = {tag: compact[tag] for tag in (b"WALKMASK", b"SHOTMASK", b"OWNMASK", b"ENTRANCE")}
    return make_entry(entry, ident, {b"HEAD": bytes(head), b"OBJECTPOS": effects + marker + connections,
                                     **geometry})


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
    # No building materials or maintenance. Every model, including the
    # fountain, hearth and house façades, uses the neutral player ornament.
    head[2:11] = pack("<6xHB", DECORATION_PRICE, 0)
    head[11] = 0
    head[19] = 0xff  # Decorative build placement can use every standard land climate.
    head[20:24] = native[20:24]
    source = _entry_id(art)
    if source in PIERS or source in VENETIAN_BRIDGES or source in WATERFRONT_EXTRAS:
        # Use the player's pier surface rules over mixed terrain. Keep the
        # ornament ID and let waterfront.py raise low decks without joining
        # roads, substituting bridge IDs or enabling a transport role.
        head[28:30] = pack("<H", 0x4087)
    elif source in COASTAL:
        # Native coastal height and orientation check for posts and huts.
        head[28:30] = pack("<H", 0x2087)
    # The structural masks and model references are cosmetic. Keep neutral player
    # behavior fields and exclude NPC entrances, production, and object links.
    fields = {tag: donor[tag] for tag in VISUAL_FIELDS}
    fields.update({b"HEAD": bytes(head), b"INFRAMIN": b"INFRA_EVER\0"})
    return make_entry(template, ident, fields)


def _faction_digest(entries: dict[int, bytes]) -> str:
    digest = sha256()
    for ident in (*_SOURCE_ORDER, *ORNAMENT_TEMPLATES, *(template for _, template, _ in TIER_SOURCES),
                  _COMPACT_GEOMETRY):
        if ident not in entries and ident == 3215:
            continue
        digest.update(pack("<I", ident))
        digest.update(entries[ident])
    return digest.hexdigest()


PINNED_INPUTS = {
    "anlagen.dat": "fe7fad6219c1a9faf2f0a020586ba6d399e1efa1d54ddb7bc01e3e09fe413af7",
    "anlagen.addon": "473a206b7d476473d4e4cc9c47ef8ad776f682809aaef57f8d1f2d16faf27e5d",
    "anlagen.classic": "088a9ce466da13b056993df9bd957b9b9a2fa9ae19b9a3f69538d8d94f2e5846",
}


def archive_entries(path: Path, *, include_prototype: bool = True) -> tuple[bytes, ...]:
    """Return new archive chunks for all ten styles. Existing NPC IDs stay intact.

    The legacy include_prototype=False path leaves the already installed
    Venetian/African prototypes unchanged, including their single appearances.
    The caller must verify the stock Pioneer/Aristocrat endpoint gates before applying
    the packed housing chain allocation to a playtest profile.
    """

    entries = read_entries(path)
    if _faction_digest(entries) != PINNED_INPUTS.get(path.name.lower()):
        raise ValueError(f"Unrecognized faction definition preimages in {path.name}")
    original_pairs = (FOUNTAIN_ID, *STYLES[0].houses, AFRICAN_ORNAMENT, *STYLES[1].houses)
    if not include_prototype and not all(ident in entries for ident in original_pairs):
        raise ValueError("Expected the complete existing Venetian and African prototypes")

    from .home_choice import FIXED_IDS, fixed_house

    new_entries = []
    compact = entry_fields(entries[_COMPACT_GEOMETRY])
    for style in (STYLES if include_prototype else STYLES[2:]):
        occupied = tuple(ident for base in style.houses for ident in residence_ids(base) if ident in entries)
        if occupied:
            raise ValueError(f"Reserved home IDs are occupied by existing definitions: {occupied}")
        if style.key == "VENETIAN":
            originals = make_residences(entries, style.first, TIER_SOURCES, b"Venez")
        elif style.key == "AFRICAN":
            originals = make_residences(entries, style.first, AFRICAN_TIER_SOURCES, b"AfLehm")
        else:
            originals = tuple(_residence(entries[player], entries[art], ident, tier)
                              for ident, art, (tier, player, _) in zip(
                                  style.houses, style.housing, TIER_SOURCES, strict=True))
        # _faction_digest pins every source record, including Venetian Town
        # house 3951, whose original sprite name starts with VeWohnen01.
        for original, first, art, (tier, _, _) in zip(
                originals, style.housing, style.alternate_housing, TIER_SOURCES, strict=True):
            if art not in style.source_ids or art in EXCLUDED:
                raise ValueError(f"Invalid alternate residence art {art} for {style.key}")
            pair = _residence_pair(original, entries[art], tier)
            placed = tuple(_residence_plot(entry, compact, entry_fields(entries[source]))
                           for entry, source in zip(pair, (first, art), strict=True))
            new_entries.extend(placed)
            if _entry_id(original) in FIXED_IDS:
                new_entries.append(fixed_house(placed[0]))

    if ASSETS.keys() != set(_SOURCE_ORDER) - EXCLUDED.keys() or not FUNCTIONAL.keys() <= ASSETS.keys():
        raise ValueError("The menu does not cover the reviewed culture source catalogue")
    for source in _SOURCE_ORDER:
        if source in EXCLUDED:
            continue
        if source in FUNCTIONAL:
            new_entries.append(functional_entry(entries, source, WORK_IDS[source]))
            for level, upgrade in enumerate(HIDDEN_LEVELS.get(source, ()), 1):
                new_entries.append(functional_entry(entries, source, upgrade, level=level))
        ident = OBJECT_IDS[source]
        if not include_prototype and ident in original_pairs:
            continue
        template = ORNAMENT_TEMPLATES[0 if source in PAVING else 1]
        new_entries.append(_ornament(entries[template], entries[source], ident))
    for ident, (source, _) in EXTRA_JOBS.items():
        new_entries.append(functional_entry(entries, source, ident))
    identities = [_entry_id(entry) for entry in new_entries]
    if len(set(identities)) != len(identities) or set(identities) & entries.keys():
        raise ValueError("An assigned culture-building ID overlaps a loaded definition")
    return tuple(new_entries)
