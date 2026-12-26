"""Localized Grand Overhaul additions to the original in-game help topics.

Article names are the game's shared file stems. Keep English labels where
the world editor or multiplayer dialog uses them in every language.
"""
from __future__ import annotations


_INDEX = {
    'world_settings': ('Inseln', {
        'Eng': 'World Settings', 'Fra': 'Paramètres du monde', 'Ger': 'Welteinstellungen',
        'Ita': 'Impostazioni del mondo', 'Nl': 'Wereldinstellingen', 'Spa': 'Ajustes del mundo',
    }),
    'culture_buildings': ('B_Baumenue', {
        'Eng': 'Cultural Buildings', 'Fra': 'Bâtiments culturels', 'Ger': 'Kulturgebäude',
        'Ita': 'Edifici culturali', 'Nl': 'Culturele gebouwen', 'Spa': 'Edificios culturales',
    }),
    'lan_multiplayer': ('Optionsmenue', {
        'Eng': 'Local-host multiplayer', 'Fra': 'Multijoueur en réseau', 'Ger': 'Netzwerkspiel',
        'Ita': 'Partita in rete', 'Nl': 'Netwerkspel', 'Spa': 'Partida en red',
    }),
    'bug_fixes': ('R_Eisenerz', {
        'Eng': 'Bug Fixes', 'Fra': 'Correctifs', 'Ger': 'Fehlerbehebungen',
        'Ita': 'Correzioni', 'Nl': 'Opgeloste fouten', 'Spa': 'Correcciones',
    }),
}


def index_links(locale: str, features: dict) -> dict[str, str]:
    return {labels[locale]: stem for feature, (stem, labels) in _INDEX.items()
            if features.get(feature)}


def _ice_fishing_names(locale: str) -> tuple[str, str]:
    """Use the working buildings' menu labels, not the decorative models."""
    from pathlib import Path
    from .culture_buildings.culture_menu import LANGUAGES
    from .culture_buildings.full_cultures import ASSETS, FUNCTIONAL, _labels
    from .culture_buildings.roles import working_labels

    lang, _ = LANGUAGES[Path("Languages") / locale / "Texte.dat"]

    def label(source):
        return working_labels(source, FUNCTIONAL[source], _labels(ASSETS[source]))[lang]

    return label(3506), label(3505)


def extra_index_links(locale: str, features: dict) -> dict[str, str]:
    """Keep search terms separate from the list of installed features."""
    links = {'Terra Incognita': 'Uebersichtskarte'} if features.get('world_settings') else {}
    if not features.get('culture_buildings'):
        return links
    variations = {
        'Eng': 'House variations', 'Fra': 'Variantes de maisons', 'Ger': 'Hausvarianten',
        'Ita': 'Varianti delle case', 'Nl': 'Huisvarianten', 'Spa': 'Variantes de viviendas',
    }
    upgrades = {
        'Eng': 'Cultural house upgrades', 'Fra': 'Évolution des maisons culturelles',
        'Ger': 'Aufstieg von Kulturhäusern', 'Ita': 'Evoluzione delle case culturali',
        'Nl': 'Uitbreiding van culturele huizen', 'Spa': 'Evolución de las viviendas culturales',
    }
    hole, huts = _ice_fishing_names(locale)
    return {**links, variations[locale]: 'Wohnhaus', upgrades[locale]: 'Aufstiegsbedingungen',
            hole: 'Fischerhuette', huts: 'Fischerhuette'}


def articles(locale: str, features: dict) -> dict[str, tuple[str, ...]]:
    """Return extra paragraphs for the selected features in display order."""
    pages = {}

    def add(stems: str, **translations: str) -> None:
        for stem in stems.split():
            pages[stem] = (*pages.get(stem, ()), translations[locale])

    if features.get('world_settings'):
        _world(add, features)
    if features.get('culture_buildings'):
        _buildings(add, features, locale)
    if features.get('lan_multiplayer'):
        _multiplayer(add, features)
    if features.get('bug_fixes'):
        _fixes(add, features)
    return pages


def _world(add, features):
    add('Inseln',
        Eng="Choose Custom world when starting a single-player endless game. On Map, set the world size, island count, spacing and [Fruchtbarkeit|fertility]. Use Presets to save the settings and seed together.",
        Fra="Au début d'une partie libre en solo, choisissez Custom world. Dans Map, réglez la taille du monde, le nombre et l'espacement des îles et la [Fruchtbarkeit|fertilité]. Presets enregistre les réglages et la graine.",
        Ger="Wählen Sie für ein neues Endlosspiel im Einzelspielermodus Custom world. Unter Map legen Sie Weltgröße, Inselzahl, Abstände und [Fruchtbarkeit|Fruchtbarkeit] fest. Presets speichert die Einstellungen samt Kartenstartwert.",
        Ita="All'inizio di una partita libera in solitaria scegli Custom world. In Map imposta le dimensioni del mondo, il numero e la distanza delle isole e la [Fruchtbarkeit|fertilità]. In Presets salva le impostazioni insieme al seme.",
        Nl="Kies Custom world bij een nieuw doorlopend spel voor één speler. Stel onder Map de wereldgrootte, het aantal eilanden, de tussenruimte en de [Fruchtbarkeit|vruchtbaarheid] in. Bewaar je instellingen en kaartcode onder Presets.",
        Spa="Al empezar una partida continua en solitario, elige Custom world. En Map ajusta el tamaño del mundo, el número y la separación de las islas y la [Fruchtbarkeit|fertilidad]. En Presets guarda los ajustes junto con la semilla.")
    add('Inseln',
        Eng="Click a visible island to inspect it in Details. Set money, ships and cargo in Start. You can also choose [Diplomatie|opponents], [Uebersichtskarte|map visibility] and [Katastrophen|disasters]. Huge worlds are experimental.",
        Fra="Cliquez sur une île visible pour l'examiner dans Details. Réglez l'argent, la flotte et la cargaison dans Start. Choisissez les [Diplomatie|adversaires], la [Uebersichtskarte|visibilité] et les [Katastrophen|catastrophes]. Le format Huge est expérimental.",
        Ger="Klicken Sie auf eine sichtbare Insel, um sie unter Details zu prüfen. Unter Start wählen Sie Geld, Schiffe und Ladung. Auch [Diplomatie|Gegner], [Uebersichtskarte|Kartensicht] und [Katastrophen|Katastrophen] sind einstellbar. Huge ist experimentell.",
        Ita="Fai clic su un'isola visibile per esaminarla in Details. In Start scegli denaro, navi e carico. Puoi anche scegliere gli [Diplomatie|avversari], la [Uebersichtskarte|visibilità] e le [Katastrophen|calamità]. Il formato Huge è sperimentale.",
        Nl="Klik op een zichtbaar eiland om het onder Details te bekijken. Kies onder Start je geld, schepen en lading. Je kunt ook [Diplomatie|tegenstanders], [Uebersichtskarte|zicht op de kaart] en [Katastrophen|rampen] instellen. Huge is experimenteel.",
        Spa="Haz clic en una isla visible para examinarla en Details. En Start elige el dinero, los barcos y la carga. También puedes elegir [Diplomatie|rivales], [Uebersichtskarte|visibilidad] y [Katastrophen|catástrofes]. El tamaño Huge es experimental.")
    add('Klimazonen',
        Eng="In Custom world, open Islands. Each of the six climates needs at least one island. Set equal minimum and maximum values for an exact count. Choose Mixed on Map to allow all island sizes.",
        Fra="Dans Custom world, ouvrez Islands. Il faut au moins une île pour chacun des six climats. Pour un nombre exact, indiquez le même minimum et maximum. Choisissez Mixed dans Map pour autoriser toutes les tailles.",
        Ger="Öffnen Sie in Custom world den Reiter Islands. Jede der sechs Klimazonen braucht mindestens eine Insel. Gleiche Mindest- und Höchstwerte legen die genaue Zahl fest. Mixed unter Map erlaubt alle Inselgrößen.",
        Ita="In Custom world apri Islands. Serve almeno un'isola per ciascuno dei sei climi. Per un numero esatto, imposta lo stesso minimo e massimo. Scegli Mixed in Map per ammettere tutte le dimensioni.",
        Nl="Open Islands in Custom world. Elk van de zes klimaten heeft minstens één eiland nodig. Kies hetzelfde minimum en maximum voor een exact aantal. Kies Mixed onder Map om alle eilandgroottes toe te staan.",
        Spa="En Custom world abre Islands. Cada uno de los seis climas requiere al menos una isla. Para fijar una cantidad exacta, iguala el mínimo y el máximo. Elige Mixed en Map para admitir islas de todos los tamaños.")
    add('Fruchtbarkeit',
        Eng="In Custom world, Map sets crop and mineral availability separately. Choosing Very fertile gives more islands suitable resources. Farms and mines keep their normal production speed.",
        Fra="Dans Custom world, Map règle séparément la disponibilité des cultures et des minerais. Very fertile répartit les ressources sur davantage d'îles. Les fermes et les mines gardent leur rythme de production.",
        Ger="In Custom world legen Sie unter Map das Vorkommen von Pflanzen und Bodenschätzen getrennt fest. Mit Very fertile bieten mehr Inseln geeignete Ressourcen. Felder und Minen produzieren im üblichen Tempo.",
        Ita="In Custom world, Map regola separatamente la disponibilità di colture e minerali. Con Very fertile più isole offrono risorse adatte. Fattorie e miniere mantengono il ritmo di produzione abituale.",
        Nl="Stel in Custom world onder Map apart in hoe vaak gewassen en delfstoffen voorkomen. Met Very fertile vind je op meer eilanden geschikte grondstoffen. Boerderijen en mijnen blijven even snel produceren.",
        Spa="En Custom world, ajusta en Map la disponibilidad de cultivos y minerales por separado. Con Very fertile habrá recursos adecuados en más islas. Granjas y minas mantienen su ritmo de producción.")
    if features.get('food_overhaul'):
        add('Fruchtbarkeit',
            Eng="Guaranteed basic resources put grain, flax, potatoes, iron and salt near each start. Plan other sources for a [Nahrung|complete diet].",
            Fra="La garantie de ressources de base fournit céréales, lin, pommes de terre, fer et sel près de chaque départ. Prévoyez d'autres sources pour une [Nahrung|alimentation complète].",
            Ger="Die Grundversorgung sichert Getreide, Flachs, Kartoffeln, Eisen und Salz in Startnähe. Für eine [Nahrung|vollständige Ernährung] brauchen Sie weitere Nahrungsquellen.",
            Ita="Le risorse di base garantite forniscono grano, lino, patate, ferro e sale vicino a ogni partenza. Per una [Nahrung|dieta completa] servono anche altre fonti.",
            Nl="Met de garantie op basisgrondstoffen zijn er graan, vlas, aardappelen, ijzer en zout bij elke startplek. Zoek ook andere voedselbronnen voor een [Nahrung|volledig dieet].",
            Spa="La garantía de recursos básicos proporciona grano, lino, patatas, hierro y sal cerca de cada punto de partida. Busca otras fuentes para una [Nahrung|dieta completa].")
    add('Uebersichtskarte',
        Eng="In Custom world, open Explore. Unexplored hides the preview and leaves the map blank until you explore. Geography revealed shows island locations. Enemy activity has its own visibility setting.",
        Fra="Dans Custom world, ouvrez Explore. Unexplored masque l'aperçu et les zones inexplorées. Geography revealed montre l'emplacement des îles. La visibilité des activités ennemies se règle séparément.",
        Ger="Öffnen Sie in Custom world den Reiter Explore. Unexplored verbirgt die Vorschau und alle unerforschten Gebiete. Geography revealed zeigt die Lage der Inseln. Die Sicht auf Gegneraktivitäten regeln Sie getrennt.",
        Ita="In Custom world apri Explore. Unexplored nasconde l'anteprima e le zone inesplorate. Geography revealed mostra la posizione delle isole. La visibilità delle attività nemiche si regola a parte.",
        Nl="Open Explore in Custom world. Unexplored verbergt het kaartvoorbeeld en alle onverkende gebieden. Geography revealed toont waar de eilanden liggen. Het zicht op vijandelijke activiteiten stel je apart in.",
        Spa="En Custom world abre Explore. Unexplored oculta la vista previa y las zonas sin explorar. Geography revealed muestra la ubicación de las islas. La visibilidad de la actividad enemiga se ajusta por separado.")
    add('Uebersichtskarte',
        Eng="In Terra Incognita, ships, settlements and scouts [Entdecken_und_Erkunden|chart nearby terrain]. With strict line of sight, enemy ships vanish when they sail out of view. Buildings keep their last known appearance until you return.",
        Fra="Dans Terra Incognita, navires, colonies et éclaireurs [Entdecken_und_Erkunden|cartographient les alentours]. En vue stricte, les navires ennemis disparaissent hors de vue. Les bâtiments gardent leur dernier aspect connu jusqu'à votre retour.",
        Ger="In Terra Incognita [Entdecken_und_Erkunden|erkunden] Schiffe, Siedlungen und Scouts die Umgebung. Bei strenger Sichtbegrenzung verschwinden feindliche Schiffe außer Sichtweite. Gebäude zeigen bis zu Ihrer Rückkehr den zuletzt gesehenen Zustand.",
        Ita="In Terra Incognita, navi, insediamenti ed esploratori [Entdecken_und_Erkunden|tracciano la mappa dei dintorni]. Con la visuale limitata, le navi nemiche spariscono fuori vista. Gli edifici conservano l'ultimo aspetto noto fino al tuo ritorno.",
        Nl="In Terra Incognita [Entdecken_und_Erkunden|verkennen] schepen, nederzettingen en verkenners de omgeving. Bij strikt zicht verdwijnen vijandelijke schepen zodra ze uit beeld varen. Gebouwen blijven tot je terugkeer zichtbaar zoals je ze voor het laatst zag.",
        Spa="En Terra Incognita, barcos, asentamientos y exploradores [Entdecken_und_Erkunden|cartografían los alrededores]. Con visión limitada, los barcos enemigos desaparecen al salir de tu campo de visión. Los edificios conservan su último aspecto conocido hasta que vuelvas.")
    # Navy's observer handles mineral discovery on both the Food and LAN hosts.
    if features.get('navy_overhaul') or not (features.get('food_overhaul') or features.get('lan_multiplayer')):
        add('Bodenschaetze Uebersichtskarte',
            Eng="In Terra Incognita, charting a mountain does not reveal its minerals. Send a [Scout|scout] to search it. The symbol appears once you have discovered the deposit and charted its location.",
            Fra="Dans Terra Incognita, cartographier une montagne ne révèle pas ses minerais. Envoyez un [Scout|éclaireur]. Le symbole apparaît quand le gisement est découvert et son emplacement cartographié.",
            Ger="In Terra Incognita zeigt ein erkundeter Berg seine Rohstoffe noch nicht an. Schicken Sie einen [Scout|Scout] dorthin. Das Symbol erscheint, sobald Sie das Vorkommen entdeckt und die Stelle erkundet haben.",
            Ita="In Terra Incognita, tracciare una montagna sulla mappa non ne rivela i minerali. Invia un [Scout|esploratore]. Il simbolo compare quando hai scoperto il giacimento e mappato la zona.",
            Nl="In Terra Incognita zie je op een verkende berg nog geen delfstoffen. Stuur er een [Scout|verkenner] naartoe. Het pictogram verschijnt zodra je de vindplaats hebt ontdekt en het gebied in kaart hebt gebracht.",
            Spa="En Terra Incognita, cartografiar una montaña no revela sus minerales. Envía un [Scout|explorador]. El símbolo aparece cuando descubres el yacimiento y cartografías su ubicación.")
    add('Katastrophen',
        Eng="The Disasters tab in Custom world lets you disable each disaster or adjust its frequency. You can also change the severity of droughts, earthquakes and volcanic eruptions.",
        Fra="Dans Custom world, l'onglet Disasters permet de désactiver chaque catastrophe ou de régler sa fréquence. Vous pouvez aussi régler la gravité des sécheresses, des séismes et des éruptions volcaniques.",
        Ger="Unter Disasters in Custom world können Sie jede Katastrophe abschalten oder ihre Häufigkeit festlegen. Bei Dürren, Erdbeben und Vulkanausbrüchen können Sie auch die Stärke ändern.",
        Ita="In Custom world, nella scheda Disasters puoi disattivare ogni calamità o regolarne la frequenza. Puoi anche cambiare la gravità di siccità, terremoti ed eruzioni vulcaniche.",
        Nl="Onder Disasters in Custom world kun je elke ramp uitschakelen of instellen hoe vaak die voorkomt. Bij droogte, aardbevingen en vulkaanuitbarstingen kun je ook de ernst aanpassen.",
        Spa="En Custom world, la pestaña Disasters permite desactivar cada catástrofe o ajustar su frecuencia. También puedes cambiar la gravedad de las sequías, los terremotos y las erupciones volcánicas.")
    add('Diplomatie',
        Eng="Under Players in Custom world, choose up to three computer opponents for a solo game. On Peaceful they can defend themselves but will never declare war. Choose [Piraten|pirates] and [Kulturen|cultures] separately.",
        Fra="Dans Custom world, choisissez jusqu'à trois adversaires contrôlés par l'ordinateur en solo sous Players. En mode Peaceful, ils se défendent sans déclarer la guerre. Choisissez les [Piraten|pirates] et les [Kulturen|cultures] séparément.",
        Ger="Unter Players in Custom world wählen Sie im Einzelspiel bis zu drei Computergegner. Mit Peaceful verteidigen sie sich, erklären aber keinen Krieg. [Piraten|Piraten] und [Kulturen|Kulturen] wählen Sie gesondert.",
        Ita="In Custom world, sotto Players scegli fino a tre avversari controllati dal computer in solitaria. Con Peaceful si difendono senza dichiarare guerra. Scegli [Piraten|pirati] e [Kulturen|culture] separatamente.",
        Nl="Kies onder Players in Custom world maximaal drie computertegenstanders voor een spel voor één speler. Met Peaceful verdedigen ze zich zonder oorlog te verklaren. Kies [Piraten|piraten] en [Kulturen|volkeren] apart.",
        Spa="En Custom world, elige hasta tres rivales controlados por el ordenador en Players para jugar en solitario. Con Peaceful se defienden sin declarar la guerra. Elige [Piraten|piratas] y [Kulturen|culturas] por separado.")
    add('Kulturen',
        Eng="Open Players in Custom world. Choose which of the eight native cultures to include and whether to add the Venetians. Their islands count towards the total on Map.",
        Fra="Dans Custom world, ouvrez Players pour choisir les peuples présents parmi les huit cultures locales et les Vénitiens. Leurs îles comptent dans le total indiqué dans Map.",
        Ger="Unter Players in Custom world können Sie die acht einheimischen Kulturen und die Venezianer einzeln ein- oder ausschalten. Ihre Inseln zählen zur Gesamtzahl unter Map.",
        Ita="In Custom world apri Players per scegliere quali delle otto culture locali includere e se aggiungere i veneziani. Le loro isole rientrano nel totale indicato in Map.",
        Nl="Schakel in Custom world onder Players de acht inheemse volkeren en de Venetianen afzonderlijk in of uit. Hun eilanden tellen mee voor het totaal onder Map.",
        Spa="En Custom world abre Players para elegir qué culturas locales de las ocho disponibles incluir y si añadir a los venecianos. Sus islas cuentan para el total de Map.")
    add('Piraten',
        Eng="Under Players in Custom world, choose how often pirates receive reinforcements and how well armed their new ships are. Attack times still depend on fleet size and routes.",
        Fra="Dans Custom world, sous Players, réglez la fréquence des renforts pirates et l'armement de leurs nouveaux navires. Les attaques dépendent aussi de la taille de la flotte et des routes suivies.",
        Ger="Unter Players in Custom world bestimmen Sie, wie oft Piraten Verstärkung erhalten und wie stark neue Schiffe bewaffnet sind. Wann sie angreifen, hängt auch von Flottengröße und Routen ab.",
        Ita="In Custom world, sotto Players regola la frequenza dei rinforzi dei pirati e l'armamento delle nuove navi. I tempi degli attacchi dipendono anche dalle rotte e dalle dimensioni della flotta.",
        Nl="Kies onder Players in Custom world hoe vaak piraten versterking krijgen en hoe zwaar hun nieuwe schepen bewapend zijn. De routes en de omvang van de vloot bepalen mee wanneer ze aanvallen.",
        Spa="En Custom world, ajusta en Players la frecuencia de los refuerzos piratas y el armamento de sus nuevos barcos. El momento del ataque también depende de las rutas y del tamaño de la flota.")


def _housing(add):
    add('Wohnhaus',
        Eng="Under [B_Baumenue|Cultural Buildings], choose Functional Buildings. Each of the ten cultures has two house designs per tier. Select a residence once and place several in a row to see the variety. Neighbours can look alike.",
        Fra="Dans [B_Baumenue|Bâtiments culturels], choisissez Bâtiments fonctionnels. Chacune des dix cultures propose deux modèles de maison par niveau. Sélectionnez une maison une seule fois et placez-en plusieurs à la suite. Deux maisons voisines peuvent se ressembler.",
        Ger="Wählen Sie unter [B_Baumenue|Kulturgebäude] die funktionalen Gebäude. Jede der zehn Kulturen bietet zwei Hausvarianten pro Stufe. Wählen Sie das Wohnhaus einmal aus und bauen Sie mehrere Häuser nacheinander. Nachbarhäuser können gleich aussehen.",
        Ita="In [B_Baumenue|Edifici culturali] scegli Edifici funzionali. Ognuna delle dieci culture offre due modelli di casa per livello. Seleziona una casa una sola volta e costruiscine diverse di seguito. Due case vicine possono avere lo stesso aspetto.",
        Nl="Kies Functionele gebouwen onder [B_Baumenue|Culturele gebouwen]. De tien culturen hebben elk twee huisvarianten per niveau. Kies één keer een woning en bouw er meteen een paar achter elkaar. Huizen naast elkaar kunnen er hetzelfde uitzien.",
        Spa="En [B_Baumenue|Edificios culturales], elige Edificios funcionales. Cada una de las diez culturas ofrece dos modelos de vivienda por nivel. Selecciona una vivienda una sola vez y construye varias seguidas. Dos casas vecinas pueden ser iguales.")
    add('Wohnhaus',
        Eng="Allow 3x3 tiles for most homes. All Polynesian homes and Mongolian [Aristokraten|Aristocrat homes] need 4x4. Face the entrance towards a [Strassenanschluss|road]. The plot stays the same size through every [Aufstiegsbedingungen|upgrade].",
        Fra="Prévoyez 3x3 cases par maison, sauf pour les maisons polynésiennes et celles des [Aristokraten|aristocrates] mongols qui occupent 4x4 cases. Orientez l'entrée vers une [Strassenanschluss|route]. La surface reste la même à chaque [Aufstiegsbedingungen|changement de niveau].",
        Ger="Planen Sie meist 3x3 Felder ein. Alle polynesischen Häuser und mongolische [Aristokraten|Aristokratenhäuser] brauchen 4x4 Felder. Richten Sie den Eingang zur [Strassenanschluss|Straße] aus. Die Grundfläche bleibt bei jedem [Aufstiegsbedingungen|Aufstieg] gleich.",
        Ita="Riserva 3x3 caselle per casa. Tutte le case polinesiane e quelle degli [Aristokraten|aristocratici] mongoli richiedono 4x4 caselle. Rivolgi l'ingresso verso una [Strassenanschluss|strada]. Lo spazio occupato resta lo stesso a ogni [Aufstiegsbedingungen|passaggio di livello].",
        Nl="Houd meestal 3x3 vakjes vrij. Alle Polynesische huizen en Mongoolse [Aristokraten|aristocratenhuizen] hebben 4x4 vakjes nodig. Richt de ingang naar een [Strassenanschluss|weg]. Het huis houdt bij elke [Aufstiegsbedingungen|uitbreiding] dezelfde oppervlakte.",
        Spa="Reserva 3x3 casillas por casa. Todas las viviendas polinesias y las de los [Aristokraten|aristócratas] mongoles necesitan 4x4 casillas. Orienta la entrada hacia un [Strassenanschluss|camino]. La casa ocupa el mismo espacio al [Aufstiegsbedingungen|subir de nivel].")
    add('Wohnhaus',
        Eng="A Pioneer home in any of these styles costs 25 coins plus materials. Both designs have the same [Anzahl_Wohnhausbewohner|capacity] and cost. To pick an exact façade, use [Zieranlagen_und_Prunkbauten|Decorative Buildings]. These houses stay empty.",
        Fra="Dans chacun de ces styles, une maison de pionniers coûte 25 pièces en plus des matériaux. Les deux modèles ont la même [Anzahl_Wohnhausbewohner|capacité] et le même prix. Pour choisir une façade précise, ouvrez [Zieranlagen_und_Prunkbauten|Bâtiments décoratifs]. Ces maisons restent vides.",
        Ger="Ein Pionierhaus in einem dieser Baustile kostet 25 Münzen plus Baumaterial. Beide Varianten bieten [Anzahl_Wohnhausbewohner|gleich viel Platz] zum gleichen Preis. Eine bestimmte Fassade wählen Sie unter [Zieranlagen_und_Prunkbauten|Dekorative Gebäude]. Diese Häuser bleiben leer.",
        Ita="In ognuno di questi stili una casa di pionieri costa 25 monete più i materiali. I due modelli hanno la stessa [Anzahl_Wohnhausbewohner|capienza] e lo stesso prezzo. Per scegliere una facciata precisa, apri [Zieranlagen_und_Prunkbauten|Edifici decorativi]. Queste case restano vuote.",
        Nl="Een pioniershuis in een van deze stijlen kost 25 goudstukken plus bouwmateriaal. Beide varianten kosten evenveel en bieden [Anzahl_Wohnhausbewohner|evenveel woonruimte]. Kies voor een specifieke gevel [Zieranlagen_und_Prunkbauten|Decoratieve gebouwen]. In die huizen komt niemand wonen.",
        Spa="En cualquiera de estos estilos, una vivienda de pioneros cuesta 25 monedas más los materiales. Ambos modelos tienen la misma [Anzahl_Wohnhausbewohner|capacidad] y el mismo precio. Para elegir una fachada concreta, abre [Zieranlagen_und_Prunkbauten|Edificios decorativos]. Estas casas quedan vacías.")
    add('Aufstiegsbedingungen',
        Eng="A [Wohnhaus|cultural Pioneer home] can advance through Settler and Citizen to Merchant at the usual cost. Its appearance can change at each step. Build [Aristokraten|Aristocrat homes] separately using the gold diamond.",
        Fra="Une [Wohnhaus|maison de pionniers de style culturel] peut accueillir successivement des colons, des citoyens et des marchands au coût habituel. La façade peut changer à chaque étape. Construisez les maisons des [Aristokraten|aristocrates] séparément avec le losange doré.",
        Ger="Ein [Wohnhaus|Pionierhaus aus dem Kulturmenü] kann zu den üblichen Kosten über die Siedler- und Bürgerstufe bis zum Kaufmannshaus aufsteigen. Dabei kann sich die Fassade ändern. Häuser für [Aristokraten|Aristokraten] bauen Sie separat über die goldene Raute.",
        Ita="Una [Wohnhaus|casa di pionieri del menu culturale] può passare ai coloni, ai cittadini e infine ai mercanti al costo consueto. La facciata può cambiare a ogni passaggio. Per gli [Aristokraten|aristocratici] costruisci case a parte con il rombo dorato.",
        Nl="Een [Wohnhaus|pioniershuis uit Culturele gebouwen] kan tegen de gewone kosten via kolonisten en burgers doorgroeien tot koopmanshuis. De gevel kan bij elke stap veranderen. Bouw huizen voor [Aristokraten|aristocraten] apart via de gouden ruit.",
        Spa="Una [Wohnhaus|vivienda de pioneros del menú cultural] puede pasar a colonos, ciudadanos y por último mercaderes con el coste habitual. La fachada puede cambiar en cada etapa. Construye las casas de los [Aristokraten|aristócratas] por separado con el rombo dorado.")
    add('Aristokraten',
        Eng="At 1,900 Merchants, open [B_Baumenue|Cultural Buildings], choose the hammer and gear and pick a culture. The gold diamond marks the Aristocrat residence. It costs 250 coins plus materials. Check the [Wohnhaus|plot size] before building.",
        Fra="À partir de 1 900 marchands, ouvrez [B_Baumenue|Bâtiments culturels], cliquez sur le marteau et la roue puis choisissez une culture. Le losange doré indique la maison des aristocrates. Elle coûte 250 pièces en plus des matériaux. Vérifiez la [Wohnhaus|taille du terrain].",
        Ger="Ab 1.900 Kaufleuten öffnen Sie [B_Baumenue|Kulturgebäude] und wählen über Hammer und Zahnrad eine Kultur. Die goldene Raute kennzeichnet das Aristokratenhaus. Es kostet 250 Münzen plus Baumaterial. Prüfen Sie vorher die [Wohnhaus|Grundfläche].",
        Ita="Con 1.900 mercanti, apri [B_Baumenue|Edifici culturali], fai clic sul martello con l'ingranaggio e scegli una cultura. Il rombo dorato indica la casa degli aristocratici. Costa 250 monete più i materiali. Controlla prima lo [Wohnhaus|spazio necessario].",
        Nl="Open bij 1.900 kooplieden [B_Baumenue|Culturele gebouwen], klik op de hamer met het tandwiel en kies een cultuur. De gouden ruit geeft het aristocratenhuis aan. Het kost 250 goudstukken plus bouwmateriaal. Kijk vooraf [Wohnhaus|hoeveel ruimte je nodig hebt].",
        Spa="Al llegar a 1900 mercaderes, abre [B_Baumenue|Edificios culturales], pulsa el martillo con el engranaje y elige una cultura. El rombo dorado indica la vivienda de los aristócratas. Cuesta 250 monedas más los materiales. Comprueba el [Wohnhaus|espacio necesario].")
    add('Anzahl_Wohnhausbewohner',
        Eng="Several tiers can share the same [Wohnhaus|house design]. Select the house to check the residents' tier. Both designs at that tier have room for the same number of people.",
        Fra="Plusieurs niveaux peuvent partager la même [Wohnhaus|façade]. Sélectionnez la maison pour vérifier le niveau des habitants. Les deux modèles de ce niveau accueillent autant de personnes.",
        Ger="Mehrere Stufen können dieselbe [Wohnhaus|Fassade] haben. Klicken Sie auf das Haus, um die Stufe der Bewohner zu prüfen. Beide Varianten dieser Stufe bieten gleich viel Platz.",
        Ita="Più livelli possono avere la stessa [Wohnhaus|facciata]. Seleziona la casa per verificare il livello degli abitanti. Entrambi i modelli di quel livello ospitano lo stesso numero di persone.",
        Nl="Huizen van verschillende niveaus kunnen dezelfde [Wohnhaus|gevel] hebben. Klik op een huis om het niveau van de bewoners te zien. In beide varianten van dat niveau passen evenveel mensen.",
        Spa="Varios niveles pueden compartir la misma [Wohnhaus|fachada]. Selecciona la casa para comprobar el nivel de sus habitantes. Los dos modelos de ese nivel admiten el mismo número de personas.")
    add('IH_Keinwohnhaus_wie IH_Wohnhausfehlt_Wie',
        Eng="Choose a house under Public Buildings or a [Wohnhaus|functional residence] under Cultural Buildings. Decorative houses stay empty. Select a warehouse or market to see its service area. Build inside it with the entrance facing a [Strassenanschluss|road].",
        Fra="Choisissez une maison dans les bâtiments publics ou une [Wohnhaus|maison fonctionnelle] dans Bâtiments culturels. Les décors restent vides. Sélectionnez un entrepôt ou un marché pour voir sa zone d'influence. Construisez dans cette zone, l'entrée face à la [Strassenanschluss|route].",
        Ger="Wählen Sie ein Wohnhaus unter Öffentliche Gebäude oder ein [Wohnhaus|funktionales Wohnhaus] unter Kulturgebäude. Zierhäuser bleiben leer. Klicken Sie auf ein Kontor oder Markthaupthaus und bauen Sie in dessen Einzugsbereich mit dem Eingang zur [Strassenanschluss|Straße].",
        Ita="Scegli una casa tra gli edifici pubblici o una [Wohnhaus|casa funzionale] in Edifici culturali. Le case decorative restano vuote. Seleziona un magazzino o un mercato per vedere la sua area di servizio. Costruisci al suo interno con l'ingresso verso la [Strassenanschluss|strada].",
        Nl="Kies een huis onder Openbare gebouwen of een [Wohnhaus|functionele woning] onder Culturele gebouwen. Sierhuizen blijven leeg. Klik op een pakhuis of markthal om het verzorgingsgebied te zien. Bouw daarbinnen met de ingang aan een [Strassenanschluss|weg].",
        Spa="Elige una casa entre los edificios públicos o una [Wohnhaus|vivienda funcional] en Edificios culturales. Las casas decorativas quedan vacías. Selecciona un almacén o mercado para ver su zona de influencia. Construye dentro de ella con la entrada hacia un [Strassenanschluss|camino].")


def _buildings(add, features, locale):
    add('B_Baumenue',
        Eng="Open [Zieranlagen_und_Prunkbauten|Ornaments] and choose Cultural Buildings. The flower opens decorative models. The hammer and gear open working buildings, including [Wohnhaus|homes], [Markthaupthaus|markets] and [Fischerhuette|fishing huts].",
        Fra="Dans [Zieranlagen_und_Prunkbauten|Ornements], choisissez Bâtiments culturels. La fleur ouvre les décors. Le marteau et la roue ouvrent les bâtiments fonctionnels, dont les [Wohnhaus|maisons], [Markthaupthaus|marchés] et [Fischerhuette|cabanes de pêche].",
        Ger="Wählen Sie unter [Zieranlagen_und_Prunkbauten|Zieranlagen] die Kulturgebäude. Die Blume öffnet die Dekorationen. Hammer und Zahnrad öffnen die funktionalen Gebäude wie [Wohnhaus|Wohnhäuser], [Markthaupthaus|Markthaupthäuser] und [Fischerhuette|Fischerhütten].",
        Ita="In [Zieranlagen_und_Prunkbauten|Ornamenti] scegli Edifici culturali. Il fiore apre le decorazioni. Il martello e l'ingranaggio aprono gli edifici funzionali, tra cui [Wohnhaus|case], [Markthaupthaus|mercati] e [Fischerhuette|capanne da pesca].",
        Nl="Kies Culturele gebouwen onder [Zieranlagen_und_Prunkbauten|Siergebouwen]. De bloem opent de decoraties. De hamer en het tandwiel openen de functionele gebouwen zoals [Wohnhaus|huizen], [Markthaupthaus|markthallen] en [Fischerhuette|vissershutten].",
        Spa="En [Zieranlagen_und_Prunkbauten|Adornos] elige Edificios culturales. La flor abre las decoraciones. El martillo y el engranaje abren los edificios funcionales, como [Wohnhaus|casas], [Markthaupthaus|mercados] y [Fischerhuette|cabañas de pesca].")
    add('B_Baumenue',
        Eng="See how a [Kirche|church] on the island affects cultural [Kapelle|chapels].",
        Fra="Découvrez l'effet d'une [Kirche|église] sur les [Kapelle|chapelles] culturelles de l'île.",
        Ger="Lesen Sie, wie eine [Kirche|Kirche] auf der Insel die [Kapelle|Kulturkapellen] beeinflusst.",
        Ita="Scopri come una [Kirche|chiesa] sull'isola influisce sulle [Kapelle|cappelle] culturali.",
        Nl="Lees wat een [Kirche|kerk] op het eiland betekent voor de culturele [Kapelle|kapellen].",
        Spa="Consulta cómo influye una [Kirche|iglesia] en las [Kapelle|capillas] culturales de la isla.")
    add('Zieranlagen_und_Prunkbauten',
        Eng="Cultural Buildings offers ten styles. Each decorative model costs 5 coins and needs no materials or upkeep. Decorative homes stay empty and decorative docks provide no storage. For working buildings choose the hammer and gear.",
        Fra="Le menu Bâtiments culturels propose dix styles. Chaque décor coûte 5 pièces, sans matériaux ni entretien. Les maisons décoratives restent vides et les quais décoratifs ne stockent rien. Le marteau et la roue ouvrent les bâtiments fonctionnels.",
        Ger="Das Menü Kulturgebäude bietet zehn Baustile. Jede Dekoration kostet 5 Münzen und braucht weder Material noch Unterhalt. Zierhäuser bleiben leer und Zierhäfen lagern keine Waren. Funktionale Gebäude finden Sie unter Hammer und Zahnrad.",
        Ita="Il menu Edifici culturali offre dieci stili. Ogni decorazione costa 5 monete, senza materiali né manutenzione. Le case decorative restano vuote e i moli decorativi non conservano merci. Per gli edifici funzionali scegli martello e ingranaggio.",
        Nl="Het menu Culturele gebouwen biedt tien stijlen. Elke decoratie kost 5 goudstukken, zonder bouwmateriaal of onderhoud. Sierhuizen blijven leeg en sierkades slaan geen goederen op. Kies de hamer en het tandwiel voor functionele gebouwen.",
        Spa="En Edificios culturales hay diez estilos. Cada adorno cuesta 5 monedas, sin materiales ni mantenimiento. Las casas decorativas quedan vacías y los muelles decorativos no guardan mercancías. Elige el martillo y el engranaje para edificios funcionales.")
    add('Zieranlagen_und_Prunkbauten',
        Eng="Choose a specific façade under Decorative Buildings. It keeps its original size. Check the plot separately when planning [Wohnhaus|homes for residents].",
        Fra="Dans Bâtiments décoratifs, choisissez une façade précise. Elle conserve sa taille d'origine. Vérifiez la surface nécessaire séparément pour les [Wohnhaus|maisons habitées].",
        Ger="Unter Dekorative Gebäude wählen Sie die Fassade selbst aus. Sie behält ihre ursprüngliche Größe. Prüfen Sie für [Wohnhaus|bewohnbare Häuser] die benötigte Grundfläche separat.",
        Ita="In Edifici decorativi puoi scegliere una facciata precisa. Mantiene le dimensioni originali. Controlla a parte lo spazio necessario per le [Wohnhaus|case abitabili].",
        Nl="Onder Decoratieve gebouwen kies je zelf een gevel. Die behoudt de oorspronkelijke afmetingen. Controleer apart hoeveel ruimte je voor [Wohnhaus|bewoonbare huizen] nodig hebt.",
        Spa="En Edificios decorativos puedes elegir una fachada concreta. Conserva su tamaño original. Comprueba por separado el espacio que necesitan las [Wohnhaus|casas habitables].")
    _housing(add)
    add('Kapelle Kirche',
        Eng="Functional chapels from Cultural Buildings provide church services while there is a church anywhere on the same island. You can build either one first. Removing the last church restores chapel service.",
        Fra="Les chapelles fonctionnelles des Bâtiments culturels assurent les services d'une église tant qu'il en existe une sur la même île, quelle que soit la distance. Si vous démolissez la dernière église, elles redeviennent des chapelles.",
        Ger="Funktionale Kulturkapellen bieten den Dienst einer Kirche, solange irgendwo auf derselben Insel eine Kirche steht. Die Entfernung spielt dabei keine Rolle. Nach Abriss der letzten Kirche bieten sie wieder den Kapellendienst.",
        Ita="Le cappelle funzionali degli Edifici culturali offrono il servizio di una chiesa finché ne esiste una sulla stessa isola, a qualsiasi distanza. Se demolisci l'ultima chiesa, tornano a offrire il servizio di cappella.",
        Nl="Functionele kapellen uit Culturele gebouwen werken als kerk zolang er ergens op hetzelfde eiland een kerk staat. De afstand maakt daarbij niets uit. Sloop je de laatste kerk, dan werken ze weer als kapel.",
        Spa="Las capillas funcionales de Edificios culturales ofrecen los servicios de una iglesia mientras haya una en la misma isla, a cualquier distancia. Si derribas la última iglesia, vuelven a funcionar como capillas.")
    add('Kapelle Kirche',
        Eng="The church range rule below applies to ordinary chapels.",
        Fra="La règle de la zone d'influence de l'église décrite ci-dessous concerne les chapelles ordinaires.",
        Ger="Die folgende Regel zum Einzugsbereich der Kirche gilt für normale Kapellen.",
        Ita="La regola sul raggio d'azione della chiesa descritta qui sotto vale per le cappelle comuni.",
        Nl="De uitleg hieronder over het bereik van de kerk geldt voor gewone kapellen.",
        Spa="La regla sobre el radio de influencia de la iglesia que se explica a continuación se aplica a las capillas normales.")
    add('Kontor Markthaupthaus',
        Eng="To upgrade a cultural market or warehouse, place its regular level II or III version over it. It keeps its style. Level II requires 50 Settlers and level III requires 200 Citizens.",
        Fra="Pour améliorer un marché ou un entrepôt culturel, placez sa version classique de niveau II ou III par-dessus. Il garde son style. Il faut 50 colons pour le niveau II et 200 citoyens pour le niveau III.",
        Ger="Setzen Sie für den Ausbau eines kulturellen Markthaupthauses oder Kontors die normale Stufe II oder III darauf. Der Baustil bleibt erhalten. Stufe II erfordert 50 Siedler, Stufe III 200 Bürger.",
        Ita="Per ampliare un mercato o un magazzino culturale, sovrapponi la versione normale di livello II o III. Lo stile rimane invariato. Servono 50 coloni per il livello II e 200 cittadini per il livello III.",
        Nl="Plaats de gewone versie van niveau II of III boven op een culturele markthal of een cultureel pakhuis om het uit te breiden. De bouwstijl blijft behouden. Voor niveau II heb je 50 kolonisten nodig, voor niveau III 200 burgers.",
        Spa="Para ampliar un mercado o almacén cultural, coloca encima la versión normal de nivel II o III. Conservará su estilo. El nivel II requiere 50 colonos y el III, 200 ciudadanos.")
    hole, huts = _ice_fishing_names(locale)
    add('Fischerhuette',
        Eng=f"For Inuit ice fishing, choose {hole} (2x2) in the working buildings menu. Place it on level land and build {huts} (3x3) nearby. Leave a clear path to the hole and connect the huts to a road. The separate coastal hut needs fish in the water.",
        Fra=f"Pour la pêche sur glace des Inuits, choisissez {hole} (2x2) parmi les bâtiments fonctionnels. Placez-le sur un terrain plat et construisez les {huts} (3x3) à proximité. Dégagez le chemin vers le trou et reliez les huttes à la route. La cabane côtière nécessite des eaux poissonneuses.",
        Ger=f"Wählen Sie bei den funktionalen Gebäuden der Inuit den Eintrag {hole} (2x2). Platzieren Sie es auf ebenem Land und bauen Sie die {huts} (3x3) in der Nähe. Halten Sie den Weg zum Eisloch frei und schließen Sie die Hütten an eine Straße an. Die Küstenhütte braucht Fischgründe.",
        Ita=f"Per la pesca sul ghiaccio degli Inuit scegli {hole} (2x2) tra gli edifici funzionali. Posizionalo in piano e costruisci le {huts} (3x3) nelle vicinanze. Lascia libero il percorso verso il foro e collega le capanne a una strada. La capanna costiera richiede acque pescose.",
        Nl=f"Kies bij de functionele gebouwen van de Inuit voor {hole} (2x2). Plaats de bijt op vlak land en bouw de {huts} (3x3) in de buurt. Houd het pad naar de bijt vrij en sluit de hut aan op een weg. Voor de aparte kusthut heb je visrijk water nodig.",
        Spa=f"Para la pesca en hielo de los inuit, elige {hole} (2x2) entre los edificios funcionales. Colócalo en terreno llano y construye las {huts} (3x3) cerca. Despeja el camino hasta el agujero y conecta las cabañas a una vía. La cabaña costera necesita aguas con peces.")
    if features.get('food_overhaul'):
        add('Fischerhuette',
            Eng="The twin huts supply Fish for the [Nahrung|household diet].",
            Fra="Les cabanes jumelles fournissent du poisson pour [Nahrung|nourrir les foyers].",
            Ger="Die Doppelhütte liefert Fisch für die [Nahrung|Ernährung der Haushalte].",
            Ita="Le capanne gemelle forniscono pesce per la [Nahrung|dieta delle famiglie].",
            Nl="De dubbele hut levert vis voor het [Nahrung|dieet van je inwoners].",
            Spa="Las cabañas gemelas aportan pescado a la [Nahrung|dieta de los hogares].")


def _multiplayer(add, features):
    add('Optionsmenue',
        Eng="For LAN or direct Internet play, open Multiplayer from the main menu. Use the same mod version and features on each PC. For LAN, the host chooses LAN Server and guests choose LAN Client. Everyone enters the host's local IPv4 address.",
        Fra="Ouvrez le mode multijoueur pour jouer en réseau local ou sur Internet. Utilisez la même version du mod et les mêmes modules. En réseau local, l'hôte choisit LAN Server, les invités LAN Client. Tous saisissent l'adresse IPv4 locale de l'hôte.",
        Ger="Öffnen Sie für LAN- oder Internetspiele den Mehrspielermodus. Alle PCs brauchen dieselbe Modversion und dieselben Module. Im LAN wählt der Gastgeber LAN Server und die Gäste LAN Client. Alle geben die lokale IPv4-Adresse des Gastgebers ein.",
        Ita="Apri la modalità multigiocatore per giocare in LAN o via Internet. Usa la stessa versione della mod e gli stessi moduli. In LAN chi ospita sceglie LAN Server, gli ospiti LAN Client. Tutti inseriscono l'indirizzo IPv4 locale di chi ospita.",
        Nl="Kies Meerdere spelers voor een LAN- of internetspel. Gebruik op elke pc dezelfde modversie en modules. Kies op het lokale netwerk LAN Server als host en LAN Client als gast. Vul overal het lokale IPv4-adres van de host in.",
        Spa="Abre el modo multijugador para jugar en LAN o por Internet. Usa la misma versión del mod y los mismos módulos. En LAN el anfitrión elige LAN Server y los invitados LAN Client. Todos introducen la dirección IPv4 local del anfitrión.")
    if features.get('world_settings'):
        add('Optionsmenue',
            Eng="For a new [Inseln|custom map], the host opens World Settings and selects Use this world. Guests check Join a World Settings map. Leave it unchecked for base maps and [Spielstand_laden|saved games].",
            Fra="Pour une nouvelle [Inseln|carte personnalisée], l'hôte ouvre World Settings puis choisit Use this world. Les invités cochent Join a World Settings map. Laissez cette case vide pour les cartes d'origine et les [Spielstand_laden|sauvegardes].",
            Ger="Für eine neue [Inseln|eigene Karte] wählt der Gastgeber in World Settings die Option Use this world. Gäste markieren Join a World Settings map. Bei Standardkarten und [Spielstand_laden|Spielständen] bleibt das Feld leer.",
            Ita="Per una nuova [Inseln|mappa personalizzata], chi ospita apre World Settings e sceglie Use this world. Gli ospiti selezionano Join a World Settings map. Lascia la casella vuota per le mappe standard e i [Spielstand_laden|salvataggi].",
            Nl="Voor een nieuwe [Inseln|eigen kaart] kiest de host Use this world in World Settings. Gasten vinken Join a World Settings map aan. Laat dit vakje leeg bij standaardkaarten en [Spielstand_laden|opgeslagen spellen].",
            Spa="Para un nuevo [Inseln|mapa personalizado], el anfitrión abre World Settings y elige Use this world. Los invitados marcan Join a World Settings map. Deja la casilla vacía para mapas originales y [Spielstand_laden|partidas guardadas].")
    add('Optionsmenue',
        Eng="Set the same player count and use different names. Only two players can share a flag. Choose Host game or Join game. See how to [Spielstand_speichern|save] and [Spielstand_laden|resume] a match.",
        Fra="Indiquez le même nombre de joueurs et des noms distincts. Seuls deux joueurs peuvent partager un drapeau. Choisissez Host game ou Join game. Vous pouvez [Spielstand_speichern|sauvegarder] puis [Spielstand_laden|reprendre] la partie.",
        Ger="Stellen Sie dieselbe Spielerzahl ein und verwenden Sie verschiedene Namen. Nur zwei Spieler können eine Flagge teilen. Wählen Sie Host game oder Join game. So können Sie eine Partie [Spielstand_speichern|speichern] und [Spielstand_laden|fortsetzen].",
        Ita="Indica lo stesso numero di giocatori e nomi diversi. Solo due giocatori possono condividere una bandiera. Scegli Host game o Join game. Puoi [Spielstand_speichern|salvare] e [Spielstand_laden|riprendere] la partita.",
        Nl="Stel hetzelfde aantal spelers in en gebruik verschillende namen. Alleen twee spelers kunnen een vlag delen. Kies Host game of Join game. Lees hoe je een spel kunt [Spielstand_speichern|opslaan] en [Spielstand_laden|hervatten].",
        Spa="Usa el mismo número de jugadores en cada PC y nombres distintos. Solo dos jugadores pueden compartir una bandera. Elige Host game o Join game. Puedes [Spielstand_speichern|guardar] y [Spielstand_laden|reanudar] la partida.")
    add('Spielstand_speichern',
        Eng="In a LAN game, have the host make a named manual save while everyone is connected. Each PC needs its own file from the same moment to [Spielstand_laden|resume]. Keep the same player names.",
        Fra="En réseau local, l'hôte doit nommer et sauvegarder la partie manuellement pendant que tous les joueurs sont connectés. Pour [Spielstand_laden|reprendre], chaque PC a besoin de son propre fichier du même instant. Gardez les mêmes noms.",
        Ger="Im LAN speichert der Gastgeber das Spiel unter einem eigenen Namen, solange alle verbunden sind. Zum [Spielstand_laden|Fortsetzen] braucht jeder PC seine eigene Datei vom selben Zeitpunkt. Behalten Sie die Spielernamen bei.",
        Ita="In LAN chi ospita salva manualmente la partita con un nome mentre tutti sono connessi. Per [Spielstand_laden|riprendere], ogni PC deve avere il proprio file dello stesso momento. Mantieni i nomi dei giocatori.",
        Nl="Laat de host een LAN-spel handmatig onder een naam opslaan terwijl iedereen verbonden is. Om te [Spielstand_laden|hervatten] heeft elke pc zijn eigen bestand van hetzelfde moment nodig. Houd dezelfde spelersnamen aan.",
        Spa="En una partida LAN, el anfitrión debe guardar la partida con un nombre mientras todos siguen conectados. Para [Spielstand_laden|reanudarla], cada PC necesita su archivo del mismo momento. Conserva los nombres de los jugadores.")
    add('Spielstand_laden',
        Eng="To resume a LAN match, reconnect with the same names and host. The host selects the manual save in Load Game and waits for the guest to join before confirming.",
        Fra="Pour reprendre une partie en réseau local, reconnectez-vous avec les mêmes noms et le même hôte. L'hôte sélectionne la sauvegarde manuelle et attend que l'invité rejoigne la partie avant de confirmer.",
        Ger="Verbinden Sie sich zur Fortsetzung eines LAN-Spiels mit denselben Namen und demselben Gastgeber. Der Gastgeber wählt den manuellen Spielstand und bestätigt erst, wenn der Gast beigetreten ist.",
        Ita="Per riprendere una partita LAN, ricollegatevi con gli stessi nomi e lo stesso host. Chi ospita seleziona il salvataggio manuale e attende che l'ospite entri nella partita prima di confermare.",
        Nl="Maak voor een opgeslagen LAN-spel opnieuw verbinding met dezelfde namen en dezelfde host. De host kiest onder Spel laden het handmatig opgeslagen spel en wacht met bevestigen tot de gast zich heeft aangesloten.",
        Spa="Para reanudar una partida LAN, volved a conectar con los mismos nombres y el mismo anfitrión. El anfitrión selecciona la partida guardada manualmente y espera a que el invitado se una antes de confirmar.")
    if features.get('world_settings'):
        add('Spielstand_laden',
            Eng="Even for a custom world save, leave the host preview empty and Join a World Settings map unchecked.",
            Fra="Même pour une carte personnalisée, laissez l'aperçu de l'hôte vide et la case Join a World Settings map décochée.",
            Ger="Auch bei eigenen Welten bleiben die Vorschau des Gastgebers und das Feld Join a World Settings map leer.",
            Ita="Anche per un mondo personalizzato lascia vuota l'anteprima dell'host e deseleziona Join a World Settings map.",
            Nl="Laat ook bij een eigen wereld het kaartvoorbeeld van de host en het vakje Join a World Settings map leeg.",
            Spa="Incluso con un mundo personalizado, deja vacía la vista previa del anfitrión y desmarca Join a World Settings map.")


def _fixes(add, features):
    add('R_Eisenerz',
        Eng="In The King of Ore, stock at least 170 tons of iron ore in each of your six starting cities before time runs out. The objective checks the amount in storage. See also [Sprachmeldungen|sound adjustments].",
        Fra="Dans le scénario du minerai, stockez au moins 170 tonnes de minerai de fer dans chacune des six villes de départ avant la fin du temps imparti. Seuls les stocks comptent. Voir aussi les [Sprachmeldungen|réglages sonores].",
        Ger="Lagern Sie im Erzszenario vor Ablauf der Zeit mindestens 170 Tonnen Eisenerz in jeder Ihrer sechs Startstädte. Entscheidend ist der Lagerbestand. Siehe auch [Sprachmeldungen|Tonkorrekturen].",
        Ita="Nello scenario del minerale, accumula almeno 170 tonnellate di minerale di ferro in ciascuna delle sei città iniziali entro il tempo limite. Conta la quantità in magazzino. Vedi anche le [Sprachmeldungen|modifiche audio].",
        Nl="Zorg in De ertskoning dat je voor het verstrijken van de tijd minstens 170 ton ijzererts in elk van je zes startsteden hebt opgeslagen. De voorraad per stad telt. Zie ook de [Sprachmeldungen|geluidsaanpassingen].",
        Spa="En el escenario del mineral, almacena al menos 170 toneladas de mineral de hierro en cada una de las seis ciudades iniciales antes de que se agote el tiempo. Cuentan las existencias. Consulta también los [Sprachmeldungen|ajustes de sonido].")
    add('Sprachmeldungen',
        Eng="Loud effects such as livestock sounds now play more quietly. Your voice message settings still control the narrator.",
        Fra="Les effets sonores bruyants, comme les cris du bétail, sont atténués. Les réglages des messages vocaux contrôlent toujours le narrateur.",
        Ger="Laute Geräusche wie die des Viehs sind jetzt leiser. Über die Sprachmeldungen steuern Sie weiterhin die Erzählerstimme.",
        Ita="Gli effetti sonori forti, come i versi del bestiame, hanno ora un volume ridotto. Le impostazioni dei messaggi vocali regolano ancora la voce narrante.",
        Nl="Harde geluiden zoals die van het vee klinken nu zachter. Via Gesproken berichten bepaal je nog steeds wat de vertelstem meldt.",
        Spa="Los efectos fuertes, como los sonidos del ganado, ahora suenan más bajos. Los ajustes de los mensajes de voz siguen controlando la narración.")
    if features.get('food_overhaul'):
        add('Sprachmeldungen',
            Eng="The fix for repeated announcements at 500 residents leaves population milestones enabled. An affected save can still trigger one catch-up announcement.",
            Fra="La correction des annonces répétées à 500 habitants conserve les alertes de population. Une ancienne sauvegarde touchée peut encore déclencher une annonce de rattrapage.",
            Ger="Die Korrektur der wiederholten Meldung bei 500 Einwohnern lässt die Bevölkerungsmeldungen aktiv. Bei betroffenen Spielständen kann noch eine Meldung nachgeholt werden.",
            Ita="La correzione degli annunci ripetuti a 500 abitanti conserva gli avvisi sulla popolazione. In un salvataggio già interessato potresti ancora sentire un annuncio in ritardo.",
            Nl="De oplossing voor herhaalde meldingen bij 500 inwoners laat de bevolkingsmeldingen aanstaan. Bij een eerder getroffen spel kun je nog één verlate melding krijgen.",
            Spa="La corrección del aviso repetido al llegar a 500 habitantes mantiene los anuncios de población. Una partida afectada puede generar un último aviso pendiente.")
