"""Short feedback for the single-player quay overlay. Keep diagnostics in the log."""

from .full_cultures import _labels
from .quay import (AUTO_LOW, AUTO_RAISED, BERTH, CANAL, DRAW, L_ALTERNATE, L_CLOCKWISE,
                   REMOVE_BRIDGE, RESTYLE, SMALL, SQUARE, SURVEY, _MATERIALS)
from .quay_prices import price

_COINS = _labels("coins|Münzen|munten|pièces|monete|monedas")
_COST_KEYS = ("ready", "coins", "bricks", "wood", "tools")
_OFFSHORE_RATE = _labels(
    "Offshore ×1.5|Auf See ×1,5|Op zee ×1,5|En mer ×1,5|Al largo ×1,5|En el mar ×1,5")
_TILE = _labels("tile|Feld|vakje|case|casella|casilla")
_TILES = _labels("tiles|Felder|vakjes|cases|caselle|casillas")
_WIDTH = _labels("L width|L-Breite|L-breedte|Largeur du L|Larghezza a L|Ancho de L")
_SNAP = _labels("Join included|Verbindung inkl.|Aansluiting incl.|Raccord inclus|Raccordo incluso|Unión incluida")
_WALL_STYLES = (
    _labels("Original|Standard|Oorspronkelijk|Motif initial|Originale|Diseño inicial"),
    _labels("Plain stone|Glatter Stein|Gladde steen|Pierre lisse|Pietra liscia|Piedra lisa"),
    _labels("Poles|Pfähle|Palen|Pieux|Pali|Postes"),
    _labels("Stairs|Treppen|Trappen|Escaliers|Scale|Escaleras"),
)
_LANDING = _labels(
    "Recessed landing with steps|Bootsnische mit Treppe|Insteekhaven met trap|"
    "Embarcadère en retrait avec escalier|Approdo rientrante con scale|Embarcadero con escalera")
_CUT = _labels(
    "Stop inside the quay for a landing|Für eine Bootsnische im Kai enden|"
    "Eindig op de kade voor een insteekhaven|Finir dans le quai pour un débarcadère|"
    "Termina sul molo per un approdo|Termina en el muelle para un embarcadero")
_NO_PASSAGE = _labels(
    "No ship clearance|Keine Durchfahrt|Geen doorvaart|Passage bloqué|Navi escluse|Sin paso naval")
_CHECK_DEPTH = _labels(
    "Check depth and turns|Tiefe und Kurven prüfen|Diepte en bochten controleren|"
    "Vérifier profondeur et virages|Verifica fondale e curve|Revisa calado y giros")
_OPEN = _labels("Open berth|Liegeplatz öffnen|Aanlegplaats openen|Ouvrir le quai|Apri ormeggio|Abrir atraque")
_CLOSE = _labels("Close berth|Liegeplatz schließen|Aanlegplaats sluiten|Fermer le quai|Chiudi ormeggio|Cerrar atraque")
_OPENED = _labels("Berth open|Liegeplatz offen|Aanlegplaats open|Quai ouvert|Ormeggio aperto|Atraque abierto")
_CLOSED = _labels("Berth closed|Liegeplatz zu|Aanlegplaats dicht|Quai fermé|Ormeggio chiuso|Atraque cerrado")
_AUTO = _labels("Match bank|Ufer übernehmen|Kade volgen|Selon la rive|Come la riva|Como la orilla")
_ROTATE = _labels("Rotate|Drehen|Draaien|Pivoter|Ruota|Girar")
_SPAN = _labels("Width|Breite|Breedte|Largeur|Larghezza|Ancho")
_MEASURE = _labels("Water {0} · Deep centre {1}|Wasser {0} · Tiefe Mitte {1}|Water {0} · Diepe kern {1}|"
                   "Eau {0} · Centre profond {1}|Acqua {0} · Centro profondo {1}|Agua {0} · Centro profundo {1}")
_DEPTH_NEEDED = _labels("Need 8 across, 4 deep|8 breit, 4 tief nötig|8 breed, 4 diep nodig|"
                        "Prévoir 8 de large, 4 profonds|Servono 8 in larghezza, 4 profondi|Se necesitan 8 de ancho y 4 profundos")
_BLOCK = _labels("Yellow tile|Gelbes Feld|Geel vakje|Case jaune|Casella gialla|Casilla amarilla")


_ARCHES = (
    _labels("High bridge|Hochbrücke|Hoge brug|Pont haut|Ponte alto|Puente alto"),
    _labels("Double arch|Breite Brücke|Brede brug|Pont double|Ponte doppio|Puente doble"),
    _labels("Grand bridge|Große Brücke|Grote brug|Grand pont|Ponte grande|Gran puente"),
    _labels("Covered bridge|Gedeckte Brücke|Overdekte brug|Pont couvert|Ponte coperto|Puente cubierto"),
)
_CAUSEWAY = _labels("Causeway|Dammweg|Damweg|Chaussée|Passaggio basso|Calzada")


def infrastructure_hint(language, title, ident, angle, reason, channel, obstruction, tiles, meta, *,
                        arches=False, frontages=False):
    """Keep the live controls out of the legacy construction profiles."""
    lang = language.lower() if language.lower() in _SPAN else "en"
    if frontages and ident == RESTYLE and reason in ("restyle_first", "restyle_next"):
        from .district_catalog import SECTION_HINT
        title = f"{SECTION_HINT[lang]} · {_ROTATE[lang]} · {_WALL_STYLES[angle][lang]}"
    if frontages and ident == CANAL and reason == "canal_first":
        title += " · " + _CUT[lang]
    if ident == CANAL and channel and reason in ("canal_ready", "canal_done", "canal_measured", *_COST_KEYS):
        if reason == "canal_measured":
            title += " · " + _MESSAGES["canal_lane" if channel.navigable else "canal_narrow"][lang]
        title += " · " + _MEASURE[lang].format(channel.width, channel.deep)
        if not channel.navigable and not channel.landing:
            title += " · " + _DEPTH_NEEDED[lang]
    if arches and ident in (AUTO_RAISED, AUTO_LOW) and reason in (
            "crossing_first", "crossing_next", "crossing_ready", "crossing_done", *_COST_KEYS):
        if ident == AUTO_RAISED:
            title = f"{_ARCHES[angle][lang]} ×{(1, 2, 3, 1)[angle]} · {title}"
            if not tiles:
                title += f" · {_ROTATE[lang]}"
        elif angle:
            title = f"{_CAUSEWAY[lang]} · {title}"
    if ident == AUTO_LOW and reason in ("crossing_first", "crossing_next", "crossing_ready",
                                        "crossing_done", *_COST_KEYS):
        title += f" · {_SPAN[lang]} {(meta[1] if tiles else angle)+1}"
        if not tiles:
            title += f" · {_ROTATE[lang]}"
    if ident in (DRAW, SMALL, SURVEY, SQUARE) and reason in (
            "draw_first", "draw_next", "draw_ready", "draw_done", "built", *_COST_KEYS):
        title += " · " + (_WALL_STYLES[angle] if angle else _AUTO)[lang]
        if reason in ("draw_first", "ready"):
            title += f" · {_ROTATE[lang]}"
    if obstruction is not None:
        title += f" · {_BLOCK[lang]} ({obstruction[0]}, {obstruction[1]})"
    return title


# Same language order as the construction menu (en, de, nl, fr, it, es).
_MESSAGES = {
    "canal_measured": _labels(
        "No dredging needed here|Hier ist kein Aushub nötig|Hier hoeft niet te worden gebaggerd|"
        "Aucun dragage nécessaire ici|Nessun dragaggio necessario qui|Aquí no hace falta dragar"),
    "berth_blocked": _labels(
        "Leave the occupied berth clear.|Belegten Liegeplatz freihalten.|Houd de bezette aanlegplaats vrij.|"
        "Laissez libre le quai occupé.|Lascia libero il molo occupato.|Deja libre el atraque ocupado."),
    "berth_keep": _labels(
        "Leave room for the berth or close it first.|Platz lassen oder Liegeplatz zuerst schließen.|"
        "Laat de aanlegplaats vrij of sluit haar eerst.|Laissez le quai libre ou fermez-le d’abord.|"
        "Lascia libero il molo o chiudilo prima.|Deja libre el atraque o ciérralo primero."),
    "bridge_post": _labels(
        "Blocked landing. Use a plain stone wall.|Zugang blockiert. Glatte Steinmauer wählen.|"
        "Toegang geblokkeerd. Kies een gladde stenen muur.|Accès bloqué. Choisissez un mur en pierre lisse.|"
        "Accesso bloccato. Usa una parete in pietra liscia.|Acceso bloqueado. Usa un muro de piedra lisa."),
    "short_arch": _labels(
        "Allow two tiles for a short arch.|Zwei Felder für einen kurzen Bogen freihalten.|"
        "Laat twee vakjes vrij voor een korte boog.|Prévoyez deux cases pour une arche courte.|"
        "Lascia due caselle per un arco corto.|Deja dos casillas para el arco corto."),
    "crossing_first": _labels(
        "Click shallow water just outside the first bank.|Flachwasser direkt vor dem ersten Ufer anklicken.|"
        "Klik op ondiep water vlak voor de eerste oever.|Cliquez en eau peu profonde au bord de la première rive.|"
        "Clicca in acqua bassa accanto alla prima riva.|Pulsa en aguas poco profundas junto a la primera orilla."),
    "crossing_next": _labels(
        "Choose the last water tile at the opposite bank.|Letztes Wasserfeld am anderen Ufer wählen.|"
        "Kies het laatste watervak bij de overkant.|Choisissez la dernière case d’eau sur la rive opposée.|"
        "Scegli l’ultima casella d’acqua sulla riva opposta.|Elige la última casilla de agua en la otra orilla."),
    "crossing_ready": _labels(
        "Build bridge|Brücke bauen|Brug bouwen|Construire le pont|Costruisci ponte|Construir puente"),
    "crossing_done": _labels(
        "Bridge built|Brücke gebaut|Brug gebouwd|Pont construit|Ponte costruito|Puente construido"),
    "crossing_line": _labels(
        "Align both ends in a straight line.|Beide Enden gerade ausrichten.|"
        "Zet beide uiteinden op een rechte lijn.|Alignez les deux extrémités.|"
        "Allinea le due estremità.|Alinea los dos extremos."),
    "crossing_length": _labels(
        "Allow at least three tiles for a raised bridge.|Mindestens drei Felder für die hohe Brücke einplanen.|"
        "Laat minstens drie vakjes vrij voor een hoge brug.|Prévoyez au moins trois cases pour un pont surélevé.|"
        "Lascia almeno tre caselle per un ponte alto.|Deja al menos tres casillas para el puente alto."),
    "crossing_landing": _labels(
        "Use shallow ends next to clear banks owned by your town.|Flache Enden an freien Ufern der Stadt wählen.|"
        "Kies ondiepe uiteinden bij vrije oevers van je stad.|Choisissez des rives libres en eau peu profonde chez vous.|"
        "Scegli fondali bassi vicino alle rive libere della città.|Elige aguas bajas junto a las orillas libres de tu ciudad."),
    "crossing_water": _labels(
        "Build the crossing over clear water.|Brücke über freiem Wasser bauen.|Bouw de brug over vrij water.|"
        "Construisez le pont sur de l’eau libre.|Costruisci il ponte sull’acqua libera.|Construye el puente sobre agua libre."),
    "crossing_near": _labels(
        "Leave space beside the other bridge.|Abstand zur anderen Brücke halten.|Laat ruimte naast de andere brug.|"
        "Laissez de la place à côté de l’autre pont.|Lascia spazio accanto all’altro ponte.|Deja sitio junto al otro puente."),
    "crossing_coins": _labels(
        "Not enough coins for the bridge.|Zu wenig Münzen für die Brücke.|Te weinig munten voor de brug.|"
        "Pas assez de pièces pour le pont.|Monete insufficienti per il ponte.|Faltan monedas para el puente."),
    "unbridge_first": _labels(
        "Click a piece of the bridge to remove.|Ein Teil der abzureißenden Brücke anklicken.|"
        "Klik op een deel van de te verwijderen brug.|Cliquez sur une partie du pont à retirer.|"
        "Clicca su un tratto del ponte da rimuovere.|Pulsa en una pieza del puente que quieres retirar."),
    "unbridge_next": _labels(
        "Click the same piece again to select the whole bridge.|Für die ganze Brücke erneut dasselbe Stück anklicken.|"
        "Klik nogmaals op hetzelfde deel voor de hele brug.|Recliquez sur la même case pour sélectionner le pont entier.|"
        "Clicca di nuovo sullo stesso tratto per l’intero ponte.|Pulsa otra vez en la misma pieza para elegir todo el puente."),
    "unbridge_ready": _labels(
        "Remove entire bridge · No refund|Ganze Brücke abreißen · Keine Erstattung|"
        "Hele brug verwijderen · Geen teruggave|Retirer le pont entier · Sans remboursement|"
        "Rimuovi l’intero ponte · Nessun rimborso|Retirar todo el puente · Sin reembolso"),
    "unbridge_done": _labels(
        "Bridge removed|Brücke entfernt|Brug verwijderd|Pont retiré|Ponte rimosso|Puente retirado"),
    "unbridge_complete": _labels(
        "Select the full bridge, including both ends.|Ganze Brücke mit beiden Enden wählen.|"
        "Kies de hele brug met beide uiteinden.|Choisissez le pont entier avec ses deux extrémités.|"
        "Seleziona il ponte intero con entrambe le estremità.|Elige todo el puente con ambos extremos."),
    "restyle_first": _labels(
        "Click the paving of an intact quay.|Pflaster eines vollständigen Kais anklicken.|"
        "Klik op de bestrating van een intacte kade.|Cliquez sur le pavage d’un quai intact.|"
        "Clicca sul lastricato di una banchina intatta.|Pulsa en el pavimento de un muelle intacto."),
    "restyle_next": _labels(
        "Click the same paving tile to confirm the new wall.|Zum Bestätigen denselben Stein anklicken.|"
        "Klik op dezelfde tegel om de nieuwe muur te bevestigen.|Recliquez sur la même dalle pour confirmer le mur.|"
        "Clicca sulla stessa pietra per confermare il muro.|Pulsa la misma baldosa para confirmar el muro."),
    "restyle_ready": _labels(
        "Apply wall style|Mauerstil anwenden|Muurstijl toepassen|Changer le mur|Applica stile|Aplicar estilo"),
    "restyle_done": _labels(
        "Wall updated|Mauer geändert|Muur aangepast|Mur modifié|Muro aggiornato|Muro actualizado"),
    "restyle_same": _labels(
        "This wall already uses that style.|Die Mauer hat diesen Stil bereits.|Deze muur heeft die stijl al.|"
        "Ce mur a déjà ce style.|Il muro ha già questo stile.|El muro ya tiene ese estilo."),
    "berth_first": _labels(
        "Click one end of the wall section or opening.|Ein Ende der Mauer oder der Öffnung anklicken.|"
        "Klik op één uiteinde van het stuk muur of de opening.|Cliquez au début du mur ou de l’ouverture.|"
        "Clicca a un’estremità del muro o del varco.|Pulsa en un extremo del muro o de la abertura."),
    "berth_next": _labels(
        "Mark the other end on the same straight wall.|Anderes Ende derselben geraden Mauer wählen.|"
        "Markeer het andere uiteinde op dezelfde rechte muur.|Marquez l’autre extrémité du même mur droit.|"
        "Segna l’altra estremità dello stesso muro diritto.|Marca el otro extremo del mismo muro recto."),
    "berth_ready": _labels(
        "Confirm berth|Liegeplatz bestätigen|Aanlegplaats bevestigen|Confirmer le quai|Conferma ormeggio|Confirmar atraque"),
    "berth_done": _labels(
        "Berth changed|Liegeplatz geändert|Aanlegplaats aangepast|Quai modifié|Ormeggio modificato|Atraque modificado"),
    "berth_line": _labels(
        "Choose one straight section of wall without corners.|Ein gerades Mauerstück ohne Ecken wählen.|"
        "Kies één recht stuk muur zonder hoeken.|Choisissez un tronçon de mur droit sans angles.|"
        "Scegli un tratto di muro diritto senza angoli.|Elige un tramo de muro recto sin esquinas."),
    "berth_gap": _labels(
        "Clear the entire opening and select it from end to end.|Ganze Öffnung räumen und von Ende zu Ende markieren.|"
        "Maak de hele opening vrij en selecteer beide uiteinden.|Videz toute l’ouverture et sélectionnez-la en entier.|"
        "Libera l’intero varco e selezionalo da un capo all’altro.|Despeja toda la abertura y marca ambos extremos."),
    "elbow_short": _labels(
        "Both arms of the L must be longer than the width.|Beide Schenkel müssen länger als die Breite sein.|"
        "Maak beide armen van de L langer dan de breedte.|Les deux bras du L doivent dépasser la largeur.|"
        "Entrambi i lati della L devono superare la larghezza.|Ambos lados de la L deben superar el ancho."),
    "trim_first": _labels(
        "Click the first corner on empty paving.|Erste Ecke auf freiem Pflaster anklicken.|"
        "Klik op de eerste hoek op een leeg kadevak.|Cliquez sur le premier coin du quai libre.|"
        "Scegli il primo angolo sulla riva libera.|Marca la primera esquina del muelle libre."),
    "trim_next": _labels(
        "Choose the opposite corner. Click the same tile to remove one.|"
        "Gegenecke wählen. Für ein Feld dasselbe Feld anklicken.|"
        "Kies de overhoek of klik nogmaals op hetzelfde vakje.|"
        "Choisissez le coin opposé ou recliquez sur la même case.|"
        "Scegli l’angolo opposto o clicca sulla stessa casella.|"
        "Elige la esquina opuesta o vuelve a pulsar la misma casilla."),
    "trim_ready": _labels(
        "Click to remove. No refund.|Zum Entfernen klicken. Keine Erstattung.|"
        "Klik om te verwijderen. Geen teruggave.|Cliquez pour retirer. Sans remboursement.|"
        "Clicca per rimuovere. Nessun rimborso.|Pulsa para retirar. Sin reembolso."),
    "trim_done": _labels(
        "Quay removed.|Kai entfernt.|Kade verwijderd.|Quai retiré.|Riva rimossa.|Muelle retirado."),
    "draw_first": _labels(
        "Click the first corner of the quay.|Erste Kaiecke anklicken.|Klik op de eerste hoek van de kade.|"
        "Cliquez sur le premier coin du quai.|Scegli il primo angolo della banchina.|"
        "Elige la primera esquina del muelle."),
    "draw_next": _labels(
        "Choose the opposite quay corner.|Gegenüberliegende Kaiecke wählen.|"
        "Kies de tegenoverliggende kadehoek.|Choisissez le coin opposé du quai.|"
        "Scegli l’angolo opposto della banchina.|Elige la esquina opuesta del muelle."),
    "draw_ready": _labels(
        "Build quay|Kai bauen|Kade bouwen|Construire le quai|Costruisci banchina|Construir muelle"),
    "draw_done": _labels(
        "Quay built|Kai gebaut|Kade gebouwd|Quai construit|Banchina costruita|Muelle construido"),
    "canal_first": _labels(
        "Start on empty paving or shallow water.|Auf freiem Kai oder im Flachwasser beginnen.|"
        "Begin op een lege kade of in ondiep water.|Commencez sur un quai libre ou en eau peu profonde.|"
        "Inizia su una banchina libera o in acque basse.|Empieza en un muelle libre o en aguas poco profundas."),
    "canal_next": _labels(
        "Mark the opposite corner of the canal.|Gegenüberliegende Kanalecke wählen.|"
        "Kies de tegenoverliggende hoek van het kanaal.|Marquez le coin opposé du canal.|"
        "Segna l’angolo opposto del canale.|Marca la esquina opuesta del canal."),
    "canal_ready": _labels(
        "Dig|Graben|Graven|Creuser|Scava|Excavar"),
    "canal_done": _labels(
        "Dug|Ausgehoben|Gegraven|Creusé|Scavato|Excavado"),
    "canal_lane": _labels(
        "Ship depth|Schiffstiefe|Diep vaarwater|Eau profonde|Acqua profonda|Agua profunda"),
    "canal_narrow": _labels(
        "Decorative|Dekorativ|Decoratief|Décoratif|Decorativo|Decorativo"),
    "canal_banks": _labels(
        "Cut straight across the quay. Leave a bank on each side.|"
        "Gerade durch den Kai graben. Beide Ufer erhalten.|Graaf dwars door de kade. Laat beide oevers staan.|"
        "Traversez le quai en gardant les deux rives.|Taglia la banchina lasciando entrambe le rive.|"
        "Cruza el muelle dejando las dos orillas."),
    "canal_deep": _labels(
        "The channel is already deep enough.|Der Kanal ist bereits tief genug.|De vaargeul is al diep genoeg.|"
        "Le chenal est déjà assez profond.|Il canale è già abbastanza profondo.|"
        "El canal ya tiene suficiente profundidad."),
    "join_gap": _labels(
        "Include the wall to join, or leave three tiles between quays.|"
        "Mauer zum Verbinden einschließen oder drei Felder frei lassen.|"
        "Neem de muur mee of laat drie vakken tussen kades.|"
        "Incluez le mur ou laissez trois cases entre les quais.|"
        "Includi il muro o lascia tre caselle tra le banchine.|"
        "Incluye el muro o deja tres casillas entre muelles."),
    "job_limit": _labels(
        "Select at most 256 new tiles.|Höchstens 256 neue Felder wählen.|Kies maximaal 256 nieuwe vakjes.|"
        "Sélectionnez 256 nouvelles cases au maximum.|Seleziona al massimo 256 nuove caselle.|"
        "Selecciona hasta 256 casillas nuevas."),
    "trim_invalid": _labels(
        "Choose clear paving and leave room for the walls.|Freies Pflaster wählen und Platz für Mauern lassen.|"
        "Kies lege kadevakken en laat ruimte voor de muren.|"
        "Choisissez des cases libres et laissez de la place aux murs.|"
        "Scegli caselle libere e lascia spazio per i muri.|"
        "Elige casillas libres y deja espacio para los muros."),
    "trim_history": _labels(
        "Missing or incompatible original seabed.|Ursprünglicher Meeresboden fehlt oder passt nicht.|"
        "Oorspronkelijke zeebodem ontbreekt of komt niet overeen.|"
        "Fond marin initial manquant ou incompatible.|Fondale originale assente o incompatibile.|"
        "Falta el fondo marino original o es incompatible."),
    "trim_bridge": _labels(
        "Remove the bridge or pier at this landing first.|Zuerst Brücke oder Steg am Zugang entfernen.|"
        "Verwijder eerst de brug of steiger bij dit uiteinde.|Retirez d’abord le pont ou le ponton.|"
        "Rimuovi prima il ponte o il pontile.|Retira primero el puente o embarcadero."),
    "trim_units": _labels(
        "Wait until people and carts leave the site.|Warten, bis Personen und Karren weg sind.|"
        "Wacht tot de mensen en karren weg zijn.|Attendez le départ des passants et des chariots.|"
        "Attendi il passaggio di persone e carri.|Espera a que pasen las personas y los carros."),
    "ready": _labels(
        "Click to build the quay.|Klicken, um den Kai zu bauen.|Klik om de kade te bouwen.|"
        "Cliquez pour construire le quai.|Clicca per costruire la banchina.|Haz clic para construir el muelle."),
    "partial_ready": _labels(
        "Dry land stays intact. Full plan price.|Land bleibt erhalten. Voller Preis.|"
        "Land blijft intact. Volledige prijs.|Terre préservée. Plein tarif.|"
        "Terra conservata. Prezzo intero.|Se conserva la tierra. Precio completo."),
    "island_built": _labels(
        "Quay built at sea. Add a bridge to reach the shore.|"
        "Kai auf See gebaut. Baue eine Brücke zum Ufer.|"
        "Kade op zee gebouwd. Leg een brug naar de kust.|"
        "Quai construit en mer. Ajoutez un pont vers la côte.|"
        "Banchina costruita in mare. Aggiungi un ponte verso la costa.|"
        "Muelle construido en el mar. Añade un puente hacia la costa."),
    "built": _labels(
        "Quay built. You can now place roads and buildings.|"
        "Kai gebaut. Jetzt kannst du Straßen und Gebäude platzieren.|"
        "Kade gebouwd. Je kunt nu wegen en gebouwen plaatsen.|"
        "Quai construit. Vous pouvez y placer des routes et des bâtiments.|"
        "Banchina costruita. Ora puoi collocare strade ed edifici.|"
        "Muelle construido. Ya puedes colocar caminos y edificios."),
    "offshore": _labels(
        "Too far offshore. Start at your beach or touch a quay wall.|"
        "Zu weit draußen. Am Strand oder direkt an einer Kaimauer ansetzen.|"
        "Te ver op zee. Begin aan je strand of sluit aan op een kademuur.|"
        "Trop loin en mer. Partez de votre plage ou touchez un mur du quai.|"
        "Troppo al largo. Parti dalla spiaggia o affianca il muro di una banchina.|"
        "Demasiado lejos. Empieza en tu playa o junto a un muro del muelle."),
    "level_land": _labels(
        "The plan needs some water. Move it toward the sea.|"
        "Der Plan braucht etwas Wasser. Schiebe ihn Richtung Meer.|"
        "Het plan moet deels in het water liggen. Schuif het naar zee.|"
        "Le plan doit couvrir un peu d’eau. Décalez-le vers la mer.|"
        "Il piano deve coprire un po’ d’acqua. Spostalo verso il mare.|"
        "El plano debe cubrir algo de agua. Muévelo hacia el mar."),
    "remove": _labels(
        "Point at the empty quay with 1×2. Press F10 here, then F9 to confirm.|"
        "Zeige mit 1×2 auf den leeren Kai. Drücke hier F10, bestätige mit F9.|"
        "Wijs met 1×2 de lege kade aan. Druk hier op F10 en bevestig met F9.|"
        "Visez le quai vide avec 1×2. Appuyez ici sur F10, puis confirmez avec F9.|"
        "Punta 1×2 sulla banchina vuota. Premi qui F10, poi conferma con F9.|"
        "Apunta al muelle vacío con 1×2. Pulsa F10 aquí y confirma con F9."),
    "remove_confirm": _labels(
        "F9 removes the whole quay ({} {}) in a new save. No refund. Move away to cancel.|"
        "F9 entfernt den ganzen Kai ({} {}) in einem neuen Spielstand. Keine Erstattung. Maus wegbewegen zum Abbrechen.|"
        "F9 sloopt de hele kade ({} {}) in een nieuwe save. Geen teruggave. Beweeg de muis weg om te annuleren.|"
        "F9 retire tout le quai ({} {}) dans une nouvelle sauvegarde. Aucun remboursement. Éloignez le curseur pour annuler.|"
        "F9 rimuove tutta la banchina ({} {}) in un nuovo salvataggio. Nessun rimborso. Sposta il cursore per annullare.|"
        "F9 quita todo el muelle ({} {}) en otro archivo guardado. Sin reembolso. Aleja el cursor para cancelar."),
    "remove_blocked": _labels(
        "Cannot remove this quay. Clear the deck, bridges and nearby ships. Check the original shoreline save.|"
        "Abriss gesperrt. Kai räumen, Brücken entfernen, Schiffe wegfahren. Spielstand mit altem Ufer prüfen.|"
        "Sloop geblokkeerd. Maak de kade vrij, haal bruggen en schepen weg. Controleer de save met de oude kust.|"
        "Retrait bloqué. Videz le quai, retirez les ponts et éloignez les navires. Vérifiez la sauvegarde du rivage initial.|"
        "Rimozione bloccata. Libera la banchina, togli i ponti e allontana le navi. Verifica il salvataggio con la costa iniziale.|"
        "Demolición bloqueada. Despeja el muelle, quita los puentes y aleja los barcos. Revisa la partida con la costa original."),
    "shore_fit": _labels(
        "The coast cuts through the quay. Slide the plan along the shore.|"
        "Die Küste teilt den Kai. Verschiebe den Plan am Ufer entlang.|"
        "De kust snijdt door de kade. Schuif het plan langs de kust.|"
        "La côte coupe le quai. Décalez le plan le long du rivage.|"
        "La costa divide la banchina. Sposta il piano lungo la riva.|"
        "La costa divide el muelle. Mueve el plano a lo largo de la orilla."),
    "island_fit": _labels(
        "Leave open water around the island or move the plan to shore.|"
        "Lass Wasser um die Insel frei oder schiebe den Plan ans Ufer.|"
        "Laat water rond het eiland vrij of schuif het plan naar de kust.|"
        "Laissez de l’eau autour de l’île ou placez le plan sur la côte.|"
        "Lascia acqua libera intorno all’isola o sposta il piano a riva.|"
        "Deja agua libre alrededor de la isla o mueve el plano a la costa."),
    "corner": _labels(
        "Leave room around the corner and keep the basin open to the sea.|"
        "Lass Platz an der Ecke und halte die Einfahrt zum Meer frei.|"
        "Laat ruimte bij de hoek en houd de toegang tot zee open.|"
        "Laissez de la place au coin et gardez le bassin ouvert sur la mer.|"
        "Lascia spazio all’angolo e tieni aperto lo sbocco sul mare.|"
        "Deja espacio en la esquina y mantén la salida al mar abierta."),
    "no_shore": _labels(
        "Align one full side with your flat shore or an intact quay wall.|"
        "Eine ganze Seite an dein flaches Ufer oder die Kaimauer legen.|"
        "Leg één hele zijde tegen je vlakke kust of een intacte kademuur.|"
        "Alignez tout un côté sur votre rive plane ou un mur de quai intact.|"
        "Allinea un lato intero alla tua costa piana o a un muro integro.|"
        "Alinea un lado entero con tu costa llana o un muro intacto."),
    "boundary": _labels(
        "Too close to the map edge. Move closer to shore.|"
        "Zu nah am Kartenrand. Rücke näher ans Ufer.|"
        "Te dicht bij de kaartrand. Schuif de kade naar de kust.|"
        "Trop près du bord de la carte. Rapprochez le quai de la rive.|"
        "Troppo vicino al bordo della mappa. Avvicinati alla costa.|"
        "Demasiado cerca del borde del mapa. Acércate a la costa."),
    "occupied": _labels(
        "Obstacle in the way. Clear the deck and the space around it.|"
        "Hindernis im Weg. Halte den Kai und den Platz ringsum frei.|"
        "Obstakel in de weg. Maak de kade en de ruimte eromheen vrij.|"
        "Obstacle détecté. Dégagez le quai et ses abords.|"
        "Ostacolo presente. Libera la banchina e lo spazio circostante.|"
        "Hay un obstáculo. Despeja el muelle y sus alrededores."),
    "fish": _labels(
        "Fishing ground under the quay or its wall. Move along the shore.|"
        "Fischgrund unter Kai oder Mauer. Versetze den Kai am Ufer entlang.|"
        "Visgrond onder de kade of kademuur. Schuif de kade langs de kust.|"
        "Zone de pêche sous le quai ou son mur. Décalez le quai le long du rivage.|"
        "Zona di pesca sotto la banchina o il muro. Spostati lungo la costa.|"
        "Zona de pesca bajo el muelle o su muro. Desplázate por la costa."),
    "ships": _labels(
        "Keep ships and fishing boats at least 6 tiles from the quay.|"
        "Schiffe und Fischerboote müssen 6 Felder Abstand zum Kai halten.|"
        "Houd schepen en vissersboten minstens 6 vakjes van de kade.|"
        "Gardez navires et bateaux de pêche à au moins 6 cases du quai.|"
        "Tieni navi e pescherecci ad almeno 6 caselle dalla banchina.|"
        "Mantén barcos y pesqueros a 6 casillas o más del muelle."),
    "coins": _labels(
        "Not enough coins for the quay.|Zu wenig Münzen für den Kai.|Te weinig munten voor de kade.|"
        "Pas assez de pièces pour le quai.|Monete insufficienti per la banchina.|Faltan monedas para el muelle."),
    "tools": _labels(
        "Bring more tools to this island.|Bringe mehr Werkzeug auf diese Insel.|"
        "Breng meer gereedschap naar dit eiland.|Apportez plus d’outils sur cette île.|"
        "Porta altri attrezzi su quest’isola.|Trae más herramientas a esta isla."),
    "wood": _labels(
        "Bring more wood to this island.|Bringe mehr Holz auf diese Insel.|"
        "Breng meer hout naar dit eiland.|Apportez plus de bois sur cette île.|"
        "Porta altro legno su quest’isola.|Trae más madera a esta isla."),
    "bricks": _labels(
        "Bring more bricks to this island.|Bringe mehr Ziegel auf diese Insel.|"
        "Breng meer bakstenen naar dit eiland.|Apportez plus de briques sur cette île.|"
        "Porta altri mattoni su quest’isola.|Trae más ladrillos a esta isla."),
    "unavailable": _labels(
        "Quay unavailable. Check the launcher and single-player profile.|"
        "Kai nicht verfügbar. Prüfe den Starter und das Einzelspielerprofil.|"
        "Kade niet beschikbaar. Controleer de launcher en je soloprofiel.|"
        "Quai indisponible. Vérifiez le lanceur et votre profil solo.|"
        "Banchina non disponibile. Verifica il launcher e il profilo singolo.|"
        "Muelle no disponible. Revisa el lanzador y el perfil individual."),
    "pending": _labels(
        "Free 4×4 plan only. Complete the row or remove the plan.|"
        "Nur ein kostenloser 4×4-Plan. Reihe ergänzen oder Plan entfernen.|"
        "Alleen een gratis 4×4-plan. Maak de rij af of verwijder het plan.|"
        "Plan 4×4 gratuit uniquement. Complétez la rangée ou retirez le plan.|"
        "Solo un piano 4×4 gratuito. Completa la fila o rimuovi il piano.|"
        "Solo un plano 4×4 gratuito. Completa la fila o retira el plano."),
    "change_size": _labels(
        "Finish or remove pending 4×4 plans before changing size.|"
        "Vor dem Größenwechsel offene 4×4-Pläne abschließen oder entfernen.|"
        "Voltooi of verwijder openstaande 4×4-plannen voor je van maat wisselt.|"
        "Terminez ou retirez les plans 4×4 en attente avant de changer de taille.|"
        "Completa o rimuovi i piani 4×4 in sospeso prima di cambiare misura.|"
        "Completa o quita los planos 4×4 pendientes antes de cambiar de tamaño."),
    "invalid": _labels(
        "Cannot build here. Check the launcher for details.|"
        "Bau hier nicht möglich. Details stehen im Starter.|"
        "Bouwen kan hier niet. Bekijk de melding in de launcher.|"
        "Construction impossible ici. Consultez le lanceur pour les détails.|"
        "Qui non puoi costruire. Controlla i dettagli nel launcher.|"
        "No se puede construir aquí. Consulta los detalles en el lanzador."),
    "stale": _labels(
        "Site changed. Move the pointer to check again.|"
        "Bauplatz geändert. Maus bewegen, um erneut zu prüfen.|"
        "De plek is veranderd. Beweeg de muis voor een nieuwe controle.|"
        "Le site a changé. Déplacez le curseur pour vérifier à nouveau.|"
        "Il sito è cambiato. Muovi il puntatore per ricontrollare.|"
        "El lugar ha cambiado. Mueve el cursor para volver a comprobarlo."),
    "unowned": _labels(
        "Your town must own the quay, its walls and the seabed around it.|"
        "Kai, Mauern und Meeresboden ringsum müssen deiner Stadt gehören.|"
        "De kade, muren en zeebodem eromheen moeten bij je stad horen.|"
        "Votre ville doit posséder le quai, ses murs et les fonds alentour.|"
        "La città deve possedere la banchina, i muri e il fondale intorno.|"
        "Tu ciudad debe controlar el muelle, sus muros y el fondo alrededor."),
    "land": _labels(
        "Land in the way. Place the whole plan over water.|"
        "Land im Weg. Lege den gesamten Plan ins Wasser.|"
        "Land in de weg. Leg het hele plan in het water.|"
        "La terre gêne. Placez tout le plan sur l’eau.|"
        "Terra in mezzo. Colloca tutto il piano sull’acqua.|"
        "Hay tierra en medio. Coloca todo el plano sobre el agua."),
    "deep": _labels(
        "Water too deep. Choose a shallower stretch of shore.|"
        "Wasser zu tief. Wähle eine flachere Uferstelle.|"
        "Water te diep. Kies een ondieper stuk kust.|"
        "Eau trop profonde. Choisissez une rive moins profonde.|"
        "Acqua troppo profonda. Scegli un tratto di costa meno profondo.|"
        "Agua demasiado profunda. Elige una zona menos profunda."),
    "shallow": _labels(
        "Water too shallow for the outer wall. Try a deeper spot.|"
        "Wasser zu flach für die Außenmauer. Wähle eine tiefere Stelle.|"
        "Water te ondiep voor de buitenmuur. Kies een diepere plek.|"
        "Eau trop peu profonde pour le mur. Essayez plus en profondeur.|"
        "Acqua troppo bassa per il muro. Cerca un punto più profondo.|"
        "Poca profundidad para el muro. Busca aguas más profundas."),
    "clearance": _labels(
        "Leave 8 clear water tiles between quay walls.|"
        "Lass 8 freie Wasserfelder zwischen den Kaimauern.|"
        "Laat 8 vakjes open water tussen de kademuren.|"
        "Laissez 8 cases d’eau libre entre les murs des quais.|"
        "Lascia 8 caselle d’acqua libera tra i muri delle banchine.|"
        "Deja 8 casillas de agua libre entre los muros de los muelles."),
    "wall": _labels(
        "Cover one entire quay wall. Align the plan with its end.|"
        "Decke eine ganze Kaimauer ab. Beginne an einem Ende.|"
        "Bedek één hele kademuur. Begin precies aan het uiteinde.|"
        "Couvrez tout un mur de quai en partant d’une extrémité.|"
        "Copri un intero muro della banchina partendo da un’estremità.|"
        "Cubre un muro entero del muelle empezando por un extremo."),
    "short_wall": _labels(
        "Align one 2×2 plan with this short wall.|"
        "Richte einen 2×2-Plan an dieser kurzen Mauer aus.|"
        "Leg één 2×2-plan langs deze korte kademuur.|"
        "Alignez un plan 2×2 sur ce mur court.|"
        "Allinea un piano 2×2 a questo muro corto.|"
        "Alinea un plano 2×2 con este muro corto."),
    "other_wall": _labels(
        "This wall cannot be extended. Try another side.|"
        "Diese Mauer lässt sich nicht erweitern. Versuche eine andere Seite.|"
        "Deze muur kan niet worden verlengd. Probeer een andere zijde.|"
        "Impossible de prolonger ce mur. Essayez un autre côté.|"
        "Non puoi estendere questo muro. Prova un altro lato.|"
        "No puedes ampliar este muro. Prueba otro lado."),
    "layout": _labels(
        "Join the plans edge to edge in a solid rectangle.|"
        "Lege die Pläne lückenlos zu einem Rechteck zusammen.|"
        "Leg de plannen tegen elkaar in een rechthoek zonder gaten.|"
        "Accolez les plans pour former un rectangle sans espaces.|"
        "Affianca i piani in un rettangolo senza spazi vuoti.|"
        "Une los planos en un rectángulo sin huecos."),
    "banks": _labels(
        "Align the canal banks and keep them parallel and equally long.|"
        "Richte die Kanalufer parallel und gleich lang aus.|"
        "Leg de kanaaloevers evenwijdig en maak ze even lang.|"
        "Alignez les rives du canal, parallèles et de même longueur.|"
        "Allinea le rive del canale, parallele e della stessa lunghezza.|"
        "Alinea las orillas del canal, paralelas y de la misma longitud."),
    "smaller": _labels(
        "Too many plans or too far apart. Try a smaller layout.|"
        "Zu viele Pläne oder zu große Abstände. Verkleinere das Baugebiet.|"
        "Te veel plannen of te ver uit elkaar. Maak het ontwerp kleiner.|"
        "Plans trop nombreux ou trop éloignés. Réduisez la zone de travaux.|"
        "Troppi piani o troppo distanti. Riduci l’area di costruzione.|"
        "Demasiados planos o muy alejados. Reduce la zona de obras."),
    "longer": _labels(
        "Extend both parallel quays at least 8 tiles from shore.|"
        "Ziehe beide parallelen Kais mindestens 8 Felder weit ins Wasser.|"
        "Laat beide evenwijdige kades minstens 8 vakjes in zee uitsteken.|"
        "Prolongez les deux quais parallèles d’au moins 8 cases vers la mer.|"
        "Estendi entrambe le banchine parallele di almeno 8 caselle in mare.|"
        "Extiende ambos muelles paralelos al menos 8 casillas desde la costa."),
    "slope": _labels(
        "The seabed drops too steeply. Try a gentler slope.|"
        "Der Meeresboden fällt zu steil ab. Wähle eine flachere Stelle.|"
        "De zeebodem loopt te steil af. Kies een flauwere helling.|"
        "Le fond est trop raide. Choisissez une pente plus douce.|"
        "Il fondale è troppo ripido. Scegli una pendenza più dolce.|"
        "El fondo es demasiado escarpado. Busca una pendiente más suave."),
    "prepaid": _labels(
        "Finish earlier paid plans first. Save with F10, then reload with F9.|"
        "Bezahlte Pläne abschließen. Mit F10 speichern, dann mit F9 laden.|"
        "Rond eerst betaalde plannen af. Sla op met F10 en laad opnieuw met F9.|"
        "Terminez les plans payés. Sauvegardez avec F10, puis rechargez avec F9.|"
        "Completa prima i piani pagati. Salva con F10 e ricarica con F9.|"
        "Completa los planos pagados. Guarda con F10 y vuelve a cargar con F9."),
    "dredge": _labels(
        "Dredging requires a quicksave (F10) and reload (F9).|"
        "Zum Ausbaggern schnellspeichern (F10) und neu laden (F9).|"
        "Baggeren vereist snel opslaan (F10) en opnieuw laden (F9).|"
        "Pour draguer, faites une sauvegarde rapide (F10) puis rechargez (F9).|"
        "Per dragare, usa il salvataggio rapido (F10) e ricarica (F9).|"
        "Para dragar, usa el guardado rápido (F10) y vuelve a cargar (F9)."),
}


# The same validators serve the live planner and the offline save converter.
# Match stable phrases, leaving coordinates and object IDs in the detailed log.
_REASONS = {
    "crossing_line": ("align both bridge ends",),
    "crossing_length": ("leave a bridge span",),
    "crossing_landing": ("bridge landing", "two clear bridge ends"),
    "crossing_water": ("bridge on clear water",),
    "crossing_near": ("separate from adjacent bridges",),
    "unbridge_complete": ("a complete bridge",),
    "restyle_next": ("same paving tile",),
    "restyle_first": ("paving on one intact quay", "select quay paving"),
    "restyle_same": ("already has the selected style",),
    "berth_keep": ("keep the berth clear",),
    "berth_blocked": ("berth is occupied",),
    "berth_line": ("straight strip of quay wall",),
    "berth_gap": ("complete empty gap", "adjacent quay is incomplete"),
    "elbow_short": ("longer arms",),
    "canal_banks": ("straight canal", "quay on each side", "undermine a quay wall"),
    "canal_first": ("submerged water", "choose clear water"),
    "canal_deep": ("no shoal",),
    "join_gap": ("leave room for two walls", "walls of separate quays"),
    "job_limit": ("256",),
    "level_land": ("level land only",),
    "shore_fit": ("split the paving", "coast blocks the wall"),
    "island_fit": ("offshore island",),
    "fish": ("fish resource", "fish ground", "fishing ground"),
    "ships": ("ships at least six", "ships and fishing boats"),
    "change_size": ("pending 4×4",),
    "boundary": ("terrain boundary", "island boundary", "leave four tiles", "leave three tiles"),
    "unowned": ("must own", "check ownership"),
    "deep": ("water is too deep",),
    "shallow": ("needs deeper water",),
    "land": ("land or a cliff", "canal blocked by land", "another plot or cliff"),
    "no_shore": ("place one full", "exactly one full side", "meet level, owned land",
                 "land side must touch", "room for an intact wall"),
    "occupied": ("contains an object", "shore occupied", "occupied resource", "occupied mine",
                 "occupied wildlife", "still occupies"),
    "clearance": ("eight open", "banks or slopes overlap"),
    "short_wall": ("aligned 2×2 plan",),
    "other_wall": ("no plan fits", "wall facing the water", "old quay wall is incomplete"),
    "corner": ("closed pool", "ambiguous corner", "incomplete wall or shore", "leave a hole"),
    "wall": ("cover the entire", "match the entire", "extend one wall", "incomplete wall",
             "new wall would leave"),
    "layout": ("solid rectangle", "overlapping foundation", "duplicate foundation"),
    "banks": ("opposing shores", "align the full length", "fronts must face"),
    "longer": ("parallel banks",),
    "slope": ("gentler underwater slope", "invalid slope", "undermine the existing quay"),
    "smaller": ("exceeds the live work area", "too many pending", "invalid bridge length",
                "one rectangle within the live work area"),
    "prepaid": ("earlier paid surveys",),
    "dredge": ("canal dredging",),
    "unavailable": ("single-player quay checks failed", "single-player save"),
    "stale": ("edge of the existing quay has changed",),
}


def message(language: str, reason: str, *, tiles: int = 0, offshore=False, dry=0, shape=None,
            district=None, landing=False) -> str:
    """Translate a status key or planner error, never displaying raw native data."""
    key = reason.lower()
    if key not in _MESSAGES:
        key = next((name for name, phrases in _REASONS.items()
                    if any(phrase in key for phrase in phrases)), "invalid")
    if key == "built" and offshore:
        key = "island_built"
    labels = _MESSAGES["partial_ready" if key == "ready" and dry else key]
    lang = language.lower() if language.lower() in labels else "en"
    text = labels[lang]
    if district is not None:
        ident, angle, mode, joined = district
        count = f"{tiles} {(_TILE if tiles == 1 else _TILES)[lang]}"
        if ident in (AUTO_LOW, AUTO_RAISED) and tiles and key in (*_COST_KEYS, "crossing_ready", "crossing_done"):
            from .quay_crossing import crossing_quote
            if key == "coins":
                text = _MESSAGES["crossing_coins"][lang]
            lanes = joined+1 if ident == AUTO_RAISED else 1
            depth = _NO_PASSAGE[lang]
            if ident == AUTO_RAISED and tiles > 2*lanes:
                # A shallow rating below the conservative channel spec
                # does not rule out a straight transit by a smaller vessel.
                depth = _MESSAGES["canal_lane"][lang] if mode else _CHECK_DEPTH[lang]
            text += f" · {count} · {depth}"
            if key != "crossing_done":
                coins, *goods = crossing_quote(ident, tiles, short=True, lanes=lanes)
                text += f"  ·  {coins} {_COINS[lang]}  ·  {_MATERIALS[lang].format(*goods)}"
            return text
        if ident == REMOVE_BRIDGE and tiles and key in ("unbridge_ready", "unbridge_done"):
            return f"{text} · {count}"
        if ident == RESTYLE and key in ("restyle_ready", "restyle_done"):
            return f"{text} · {_WALL_STYLES[mode][lang]}" + (f" · {count}" if joined else "")
        if ident == BERTH and key in ("berth_ready", "berth_done"):
            actions = (_OPEN, _CLOSE) if key == "berth_ready" else (_OPENED, _CLOSED)
            return f"{actions[0 if mode else 1][lang]} · {count}"
        if ident in (L_CLOCKWISE, L_ALTERNATE):
            text += f" · {_WIDTH[lang]} {angle + 1}"
        if ident in (DRAW, L_CLOCKWISE, L_ALTERNATE) and joined:
            text += f" · {_SNAP[lang]} +{joined}"
    if tiles and key in ("trim_ready", "trim_done"):
        return f"{text}  ·  {tiles} {(_TILE if tiles == 1 else _TILES)[lang]}"
    if key == "remove_confirm":
        return text.format(tiles, (_TILE if tiles == 1 else _TILES)[lang])
    if shape and tiles and key in (*_COST_KEYS, "draw_ready", "canal_ready", "draw_done", "canal_done"):
        w, h, lane = shape
        if lane is not None:
            rating = _LANDING if landing else _MESSAGES["canal_lane" if lane else "canal_narrow"]
            text += " · " + rating[lang]
        text += f" · {w}×{h}"
        if tiles != w*h:
            text += f" · {tiles} {(_TILE if tiles == 1 else _TILES)[lang]}"
        if lane is not None:
            tiles *= 2  # Four half-units per dredged tile.
    if tiles and key in (*_COST_KEYS, "draw_ready", "canal_ready"):
        coins, *goods = price(tiles, offshore=offshore)
        if offshore:
            text = f"{_OFFSHORE_RATE[lang]}  ·  {text}"
        text += f"  ·  {coins} {_COINS[lang]}  ·  {_MATERIALS[lang].format(*goods)}"
    return text
