"""Native help for Navy Overhaul. The Captain panel uses English in every pack."""
from __future__ import annotations


# Names in the native index lead straight to the relevant ship or shipyard page.
_LOCALES = ("Eng", "Fra", "Ger", "Ita", "Nl", "Spa")
_CAPTAINS = ("Captains", "Capitaines", "Kapitäne", "Capitani", "Kapiteins", "Capitanes")
DEPOSITS = frozenset({"Bodenschaetze", "Erzvorkommen", "Goldvorkommen", "Salzvorkommen",
                      "Edelsteinvorkommen", "Marmorvorkommen"})
SURVEY_ALTERNATIVE = {
    "Eng": "or a captain with Survey", "Fra": "ou un capitaine avec Survey",
    "Ger": "oder einem Kapitän mit Survey", "Ita": "o un capitano con Survey",
    "Nl": "of een kapitein met Survey", "Spa": "o un capitán con Survey",
}
_TOPICS = {
    "Schiffe": ("Captain XP", "Expérience du capitaine", "Kapitänserfahrung",
                "Esperienza del capitano", "Ervaring van kapiteins", "Experiencia del capitán"),
    "Werft": ("Captain transfers", "Transfert de capitaine", "Kapitänswechsel",
              "Trasferimento del capitano", "Kapiteins overplaatsen", "Traslado de capitanes"),
    "Kriegsschiffe": ("Naval pursuit", "Poursuite en mer", "Verfolgung auf See",
                      "Inseguimento in mare", "Achtervolging op zee", "Persecución naval"),
    "Schiffskanonen": ("Cannon accuracy", "Précision des canons", "Trefferchance der Schiffskanonen",
                       "Precisione dei cannoni", "Trefkans van kanonnen", "Precisión de los cañones"),
    "Handelsschiffe": ("Extra cargo capacity", "Capacité de chargement accrue", "Zusätzlicher Laderaum",
                       "Capacità di carico extra", "Extra laadruimte", "Capacidad de carga adicional"),
    "Entdecken_und_Erkunden": ("Mineral survey from sea", "Prospection depuis la mer", "Erzsuche vom Schiff aus",
                               "Ricerca di giacimenti dal mare", "Delfstoffen zoeken vanaf zee",
                               "Prospección desde el mar"),
}


def index_links(locale: str, features: dict) -> dict[str, str]:
    if not features.get("navy_overhaul"):
        return {}
    return {"Navy Overhaul - " + _CAPTAINS[_LOCALES.index(locale)]: "Schiffsmenue"}


def extra_index_links(locale: str, features: dict) -> dict[str, str]:
    if not features.get("navy_overhaul"):
        return {}
    column = _LOCALES.index(locale)
    return {_CAPTAINS[column]: "Schiffsmenue", **{names[column]: stem for stem, names in _TOPICS.items()}}


def articles(locale: str, features: dict) -> dict[str, tuple[str, ...]]:
    if not features.get("navy_overhaul"):
        return {}
    pages = {}

    def add(stems: str, **translations: str) -> None:
        for stem in stems.split():
            pages[stem] = (*pages.get(stem, ()), translations[locale])

    add("Scout " + " ".join(sorted(DEPOSITS)),
        Eng="You can also find deposits from sea. Train a [Schiffsmenue|captain] in Lookout, Charts and [Entdecken_und_Erkunden|Survey], then sail within sight of the mountain. Send a scout ashore for treasure.",
        Fra="Vous pouvez aussi repérer les gisements depuis la mer. Enseignez Lookout, Charts et [Entdecken_und_Erkunden|Survey] à un [Schiffsmenue|capitaine], puis naviguez à portée de vue de la montagne. Pour les trésors, débarquez un éclaireur.",
        Ger="Sie können Vorkommen auch auf See entdecken. Bringen Sie einem [Schiffsmenue|Kapitän] Lookout, Charts und [Entdecken_und_Erkunden|Survey] bei und segeln Sie in Sichtweite des Berges. Für Schätze schicken Sie einen Scout an Land.",
        Ita="Puoi scoprire giacimenti anche dal mare. Insegna Lookout, Charts e [Entdecken_und_Erkunden|Survey] a un [Schiffsmenue|capitano] e naviga fino ad avere la montagna in vista. Per i tesori sbarca un esploratore.",
        Nl="Je kunt ook vanaf zee delfstoffen ontdekken. Leer een [Schiffsmenue|kapitein] Lookout, Charts en [Entdecken_und_Erkunden|Survey] en vaar tot de berg in zicht is. Zet een verkenner aan land om schatten te vinden.",
        Spa="También puedes descubrir yacimientos desde el mar. Enseña Lookout, Charts y [Entdecken_und_Erkunden|Survey] a un [Schiffsmenue|capitán] y navega hasta tener la montaña a la vista. Para buscar tesoros, desembarca un explorador.")
    add("Schiffsmenue",
        Eng="Select one of your ships. Open the Captain scroll below the trade route arrow. Stop beside your own shipyard, finish any orders or repairs and choose Recruit under Shipyard. Confirm on the same row to spend 5,000 gold.",
        Fra="Sélectionnez un de vos navires. Ouvrez le parchemin Captain sous la flèche de la route commerciale. Arrêtez le navire près de votre chantier naval et terminez les ordres ou réparations en cours. Dans Shipyard, cliquez sur Recruit puis confirmez sur la même ligne pour 5 000 pièces d'or.",
        Ger="Wählen Sie eines Ihrer Schiffe und öffnen Sie die Schriftrolle Captain unter dem Handelsroutenpfeil. Halten Sie an Ihrer Werft an und schließen Sie Aufträge und Reparaturen ab. Wählen Sie unter Shipyard die Option Recruit und bestätigen Sie in derselben Zeile für 5.000 Goldstücke.",
        Ita="Seleziona una delle tue navi. Apri la pergamena Captain sotto la freccia della rotta commerciale. Fermati presso un tuo cantiere navale e termina gli ordini o le riparazioni in corso. In Shipyard scegli Recruit e conferma sulla stessa riga per 5.000 monete d'oro.",
        Nl="Selecteer één van je schepen. Open de rol Captain onder de pijl voor de handelsroute. Leg het schip stil bij je eigen scheepswerf en rond opdrachten en reparaties af. Kies bij Shipyard voor Recruit en bevestig op dezelfde regel voor 5.000 goudstukken.",
        Spa="Selecciona uno de tus barcos. Abre el pergamino Captain bajo la flecha de la ruta comercial. Detén el barco junto a uno de tus astilleros y termina las órdenes o reparaciones pendientes. En Shipyard elige Recruit y confirma en la misma línea por 5000 monedas de oro.")
    add("Schiffsmenue",
        Eng="A new captain has one point. Hover over a skill on any of the eight tabs and click its gold plus to learn it, even at sea. Follow the arrows to unlock skills. A blue check means this ship cannot use a learned skill.",
        Fra="Le capitaine commence avec un point. Survolez une compétence dans l'un des huit onglets et cliquez sur le signe plus doré pour l'apprendre, même en mer. Suivez les flèches pour débloquer les suivantes. Une coche bleue indique une compétence acquise mais inutilisable sur ce navire.",
        Ger="Ein neuer Kapitän hat einen Punkt. Zeigen Sie in einem der acht Reiter auf eine Fähigkeit und klicken Sie zum Lernen auf das goldene Plus. Das geht auch auf See. Die Pfeile zeigen die Reihenfolge. Ein blaues Häkchen bedeutet, dass die erlernte Fähigkeit auf diesem Schiff wirkungslos ist.",
        Ita="Il capitano inizia con un punto. Passa il mouse su un'abilità in una delle otto schede e fai clic sul più dorato per impararla, anche in mare. Segui le frecce per sbloccare le altre. Una spunta blu indica un'abilità appresa ma inutilizzabile su questa nave.",
        Nl="Een nieuwe kapitein krijgt één punt. Wijs op een van de acht tabbladen een vaardigheid aan en klik op het gouden plusje om die te leren, ook op zee. Volg de pijlen voor de volgorde. Een blauw vinkje betekent dat je schip de geleerde vaardigheid niet kan gebruiken.",
        Spa="El capitán empieza con un punto. Pasa el cursor por una habilidad en una de las ocho pestañas y pulsa el signo más dorado para aprenderla, incluso en alta mar. Sigue las flechas para desbloquear otras. Una marca azul indica que el barco no puede usar la habilidad aprendida.")
    if features.get("lan_multiplayer"):
        add("Schiffsmenue",
            Eng="In [Optionsmenue|multiplayer], captain orders take effect when the game next synchronizes. In co-op you share a fleet. If a teammate changes the same captain first, check the panel before trying again.",
            Fra="En [Optionsmenue|multijoueur], les ordres concernant les capitaines prennent effet à la prochaine synchronisation. En coopération, vous partagez la flotte. Si un équipier modifie le même capitaine en premier, vérifiez le panneau avant de réessayer.",
            Ger="Im [Optionsmenue|Mehrspielermodus] werden Kapitänsbefehle bei der nächsten Synchronisierung wirksam. Im Koop-Modus teilen Sie sich eine Flotte. Hat ein Mitspieler denselben Kapitän zuerst geändert, prüfen Sie das Menü vor einem neuen Versuch.",
            Ita="In [Optionsmenue|multigiocatore], gli ordini per i capitani hanno effetto alla sincronizzazione successiva. In cooperativa condividete la flotta. Se un compagno modifica prima lo stesso capitano, controlla il pannello prima di riprovare.",
            Nl="Bij [Optionsmenue|meerdere spelers] worden opdrachten voor kapiteins bij de volgende synchronisatie uitgevoerd. In coöp delen jullie een vloot. Heeft een teamgenoot dezelfde kapitein al aangepast, kijk dan in het paneel voordat je het opnieuw probeert.",
            Spa="En [Optionsmenue|multijugador], las órdenes para los capitanes se aplican en la siguiente sincronización. En cooperativo compartís la flota. Si un compañero modifica antes al mismo capitán, revisa el panel antes de intentarlo de nuevo.")
    # Keep every special topic reachable from the Grand Overhaul entry.
    pages["Schiffsmenue"] += tuple(f"[{stem}|{names[_LOCALES.index(locale)]}]" for stem, names in _TOPICS.items())

    add("Schiffe",
        Eng="At levels 1 to 4, a [Schiffsmenue|captain] earns 1 XP per 16 tiles sailed, even on [Automatische_Handelsroute|automatic routes]. From level 5, only combat earns XP. Each damaging hit on a hostile ship earns 5 XP, or 25 XP total for the sinking hit.",
        Fra="Aux niveaux 1 à 4, un [Schiffsmenue|capitaine] gagne 1 XP toutes les 16 cases parcourues, même sur une [Automatische_Handelsroute|route automatique]. Dès le niveau 5, seul le combat rapporte de l'expérience. Chaque tir qui endommage un navire ennemi rapporte 5 XP, ou 25 XP au total si le tir le coule.",
        Ger="Auf Stufe 1 bis 4 erhält ein [Schiffsmenue|Kapitän] 1 XP je 16 gesegelte Felder, auch auf [Automatische_Handelsroute|automatischen Handelsrouten]. Ab Stufe 5 gibt es nur noch Kampf-XP. Jeder Treffer mit Schaden an einem feindlichen Schiff bringt 5 XP, der versenkende Treffer insgesamt 25 XP.",
        Ita="Dal livello 1 al 4, il [Schiffsmenue|capitano] guadagna 1 XP ogni 16 caselle percorse, anche sulle [Automatische_Handelsroute|rotte automatiche]. Dal livello 5 solo il combattimento dà esperienza. Ogni colpo che danneggia una nave nemica vale 5 XP, oppure 25 XP in totale se la affonda.",
        Nl="Op niveau 1 tot en met 4 verdient een [Schiffsmenue|kapitein] 1 XP per 16 gevaren vakjes, ook op [Automatische_Handelsroute|automatische handelsroutes]. Vanaf niveau 5 levert alleen vechten XP op. Elke treffer die een vijandelijk schip beschadigt, levert 5 XP op. De genadeslag levert in totaal 25 XP op.",
        Spa="Del nivel 1 al 4, el [Schiffsmenue|capitán] gana 1 XP por cada 16 casillas navegadas, incluso en [Automatische_Handelsroute|rutas automáticas]. Desde el nivel 5 solo se gana experiencia en combate. Cada impacto que dañe un barco enemigo da 5 XP, o 25 XP en total si lo hunde.")
    add("Schiffe",
        Eng="Each promotion grants a point. At level 10 an Admiral has ten regular points and one legendary choice on the crown tab. Save in a new slot and load that career with the same mods.",
        Fra="Chaque promotion donne un point. Au niveau 10, un amiral dispose de dix points ordinaires et d'un choix légendaire dans l'onglet à la couronne. Créez une sauvegarde séparée et rechargez cette carrière avec les mêmes mods.",
        Ger="Jede Beförderung bringt einen Punkt. Auf Stufe 10 hat ein Admiral zehn normale Punkte und eine legendäre Fähigkeit zur Wahl im Reiter mit der Krone. Speichern Sie in einem neuen Spielstand und laden Sie ihn mit denselben Mods.",
        Ita="Ogni promozione dà un punto. Al livello 10 un ammiraglio ha dieci punti normali e può scegliere un'abilità leggendaria nella scheda con la corona. Salva in un nuovo spazio e riprendi la carriera con le stesse mod.",
        Nl="Elke promotie levert een punt op. Op niveau 10 heeft een admiraal tien gewone punten en mag je op het tabblad met de kroon één legendarische vaardigheid kiezen. Sla het spel apart op en laad het met dezelfde mods.",
        Spa="Cada ascenso otorga un punto. En el nivel 10 el almirante tiene diez puntos normales y puede elegir una habilidad legendaria en la pestaña de la corona. Guarda en una nueva ranura y continúa la carrera con los mismos mods.")

    add("Kleine_Werft Werft",
        Eng="Stop two of your ships at this yard with no orders or repairs in progress. Select the ship carrying your [Schiffsmenue|captain]. Under Captain, open Shipyard and click the destination row to choose the other ship. Confirm Transfer or Swap for 2,500 gold in total. The captain keeps all XP and skills.",
        Fra="Arrêtez deux de vos navires ici, sans ordre ni réparation en cours. Sélectionnez le navire du [Schiffsmenue|capitaine]. Dans la section Shipyard de Captain, cliquez sur la ligne de destination pour choisir l'autre navire. Confirmez Transfer ou Swap pour 2 500 pièces d'or au total. Le capitaine conserve son expérience et ses compétences.",
        Ger="Halten Sie zwei eigene Schiffe ohne laufende Aufträge oder Reparaturen an dieser Werft an. Wählen Sie das Schiff Ihres [Schiffsmenue|Kapitäns]. Klicken Sie im Menü Captain unter Shipyard auf die Zielzeile, um das zweite Schiff auszuwählen. Bestätigen Sie Transfer oder Swap für insgesamt 2.500 Goldstücke. Erfahrung und Fähigkeiten bleiben erhalten.",
        Ita="Ferma al cantiere due delle tue navi senza ordini o riparazioni in corso. Seleziona quella del [Schiffsmenue|capitano]. Nel pannello Captain, sotto Shipyard, fai clic sulla riga di destinazione per scegliere l'altra nave. Conferma Transfer o Swap per un totale di 2.500 monete d'oro. Il capitano conserva esperienza e abilità.",
        Nl="Leg twee eigen schepen zonder lopende opdrachten of reparaties stil bij deze werf. Selecteer het schip met de [Schiffsmenue|kapitein]. Klik bij Captain onder Shipyard op de bestemmingsregel om het andere schip te kiezen. Bevestig Transfer of Swap voor in totaal 2.500 goudstukken. De kapitein behoudt zijn ervaring en vaardigheden.",
        Spa="Detén dos de tus barcos junto al astillero sin órdenes ni reparaciones en curso. Selecciona el barco del [Schiffsmenue|capitán]. En la sección Shipyard de Captain, pulsa la línea de destino para elegir el otro barco. Confirma Transfer o Swap por un total de 2500 monedas de oro. El capitán conserva su experiencia y habilidades.")
    add("Kleine_Werft Werft",
        Eng="To retrain, confirm Reset skills for 10,000 gold. One idle ship is enough. You recover all points and keep your rank and XP. Before a transfer or reset removes a capacity bonus, unload [Handelsschiffe|excess cargo] and empty any extra troop berths.",
        Fra="Pour récupérer les points sans perdre le grade ni l'expérience, confirmez Reset skills pour 10 000 pièces d'or. Un seul navire au repos suffit. Avant de perdre un bonus de capacité lors d'un transfert ou d'une réinitialisation, déchargez le [Handelsschiffe|surplus de marchandises] et libérez les places supplémentaires des soldats.",
        Ger="Bestätigen Sie Reset skills für 10.000 Goldstücke, um alle Punkte bei gleichem Rang und XP zurückzuerhalten. Ein ruhendes Schiff genügt. Entladen Sie vor dem Verlust eines Kapazitätsbonus durch Wechsel oder Zurücksetzen die [Handelsschiffe|überschüssige Fracht] und räumen Sie zusätzliche Truppenplätze.",
        Ita="Conferma Reset skills per 10.000 monete d'oro per recuperare tutti i punti mantenendo grado ed esperienza. Basta una nave ferma. Se il trasferimento o il ripristino riduce la capacità, prima scarica il [Handelsschiffe|carico in eccesso] e libera i posti extra per le truppe.",
        Nl="Bevestig Reset skills voor 10.000 goudstukken om alle punten terug te krijgen met behoud van rang en XP. Eén stilgelegd schip volstaat. Vervalt er bij een wissel of reset een capaciteitsbonus? Los dan eerst de [Handelsschiffe|overtollige lading] en maak de extra plaatsen voor soldaten vrij.",
        Spa="Confirma Reset skills por 10 000 monedas de oro para recuperar todos los puntos y conservar rango y experiencia. Basta un barco inactivo. Si un traslado o reinicio reduce la capacidad, descarga primero el [Handelsschiffe|exceso de mercancías] y libera las plazas adicionales de las tropas.")
    add("Schiff_verkaufen Schiff_versenken",
        Eng="Before selling or scuttling this ship, [Werft|transfer its captain] to another vessel. There is no reserve for officers without a ship.",
        Fra="Avant de vendre ou de saborder ce navire, [Werft|transférez son capitaine] sur un autre. Il n'y a pas de réserve pour les officiers sans navire.",
        Ger="Lassen Sie den [Werft|Kapitän wechseln], bevor Sie das Schiff verkaufen oder versenken. Es gibt keine Reserve für Offiziere ohne Schiff.",
        Ita="Prima di vendere o affondare questa nave, [Werft|trasferisci il capitano] su un'altra. Non esiste una riserva per ufficiali senza nave.",
        Nl="Laat de [Werft|kapitein overstappen] voordat je dit schip verkoopt of laat zinken. Er is geen reserve voor officieren zonder schip.",
        Spa="Antes de vender o hundir este barco, [Werft|traslada al capitán] a otro. No hay reserva de oficiales sin barco.")

    add("Kriegsschiffe",
        Eng="All three warship sizes sail faster. To catch a fleeing ship, train Rigging, Helm and Pursuit under Seamanship. Order an attack on the hostile ship. During the chase, the 15% speed bonus replaces the peacetime bonus. You can [Schiff_formieren|send several ships] after one target.",
        Fra="Les trois tailles de navires de guerre gagnent en vitesse. Pour rattraper un fuyard, apprenez Rigging, Helm puis Pursuit dans Seamanship. Ordonnez d'attaquer le navire ennemi. Pendant la poursuite, le bonus de vitesse de 15 % remplace celui de temps de paix. Vous pouvez envoyer [Schiff_formieren|plusieurs navires] sur la même cible.",
        Ger="Alle drei Kriegsschiffgrößen segeln schneller. Lernen Sie unter Seamanship erst Rigging, dann Helm und Pursuit. Geben Sie den Befehl zum Angriff auf ein feindliches Schiff. Bei der Verfolgung ersetzt der Geschwindigkeitsbonus von 15 % den Friedensbonus. Auch [Schiff_formieren|mehrere Schiffe] können dasselbe Ziel verfolgen.",
        Ita="Le navi da guerra di ogni dimensione sono più veloci. Impara Rigging, Helm e Pursuit in Seamanship. Ordina di attaccare la nave nemica in fuga. Durante l'inseguimento il bonus di velocità del 15% sostituisce quello di pace. Puoi inviare [Schiff_formieren|più navi] contro lo stesso bersaglio.",
        Nl="Alle drie de maten oorlogsschepen varen sneller. Leer bij Seamanship eerst Rigging, dan Helm en Pursuit. Geef opdracht om een vluchtend vijandelijk schip aan te vallen. Tijdens de achtervolging vervangt de snelheidsbonus van 15% de bonus in vredestijd. Je kunt [Schiff_formieren|meerdere schepen] op hetzelfde doel afsturen.",
        Spa="Los tres tamaños de buque de guerra navegan más rápido. Aprende Rigging, Helm y Pursuit en Seamanship. Ordena atacar al barco enemigo que huye. Durante la persecución la bonificación de velocidad del 15% sustituye a la de tiempos de paz. Puedes enviar [Schiff_formieren|varios barcos] contra el mismo objetivo.")
    add("Kriegsschiffe",
        Eng="In Naval Warfare, learn Shore and then Troops to carry eight soldiers on a small warship or ten on a medium one. A large warship already has the maximum of twelve.",
        Fra="Dans Naval Warfare, apprenez Shore puis Troops pour transporter huit soldats à bord d'un petit navire de guerre ou dix sur un moyen. Un grand navire de guerre dispose déjà du maximum de douze places.",
        Ger="Lernen Sie unter Naval Warfare erst Shore und dann Troops. So können kleine Kriegsschiffe acht und mittlere zehn Soldaten mitnehmen. Große Kriegsschiffe haben bereits die Höchstzahl von zwölf Plätzen.",
        Ita="In Naval Warfare impara Shore e poi Troops per trasportare otto soldati su una nave da guerra piccola o dieci su una media. Una nave da guerra grande ha già il massimo di dodici posti.",
        Nl="Leer bij Naval Warfare eerst Shore en dan Troops om acht soldaten op een klein oorlogsschip of tien op een middelgroot schip te vervoeren. Een groot oorlogsschip heeft al het maximum van twaalf plaatsen.",
        Spa="En Naval Warfare aprende Shore y luego Troops para llevar ocho soldados en un buque de guerra pequeño o diez en uno mediano. El grande ya dispone del máximo de doce plazas.")
    add("Schiff_formieren",
        Eng="Order several armed ships to attack one fleeing enemy. Nearby pursuers spread out, even without the [Kriegsschiffe|Pursuit skill]. They can keep closing the gap while their [Schiffskanonen|cannons] reload.",
        Fra="Ordonnez à plusieurs navires armés d'attaquer un même ennemi en fuite. Les poursuivants proches se répartissent sur plusieurs trajectoires, même sans [Kriegsschiffe|Pursuit]. Ils peuvent se rapprocher pendant le rechargement des [Schiffskanonen|canons].",
        Ger="Schicken Sie mehrere bewaffnete Schiffe gegen dasselbe fliehende Ziel. Nahe Verfolger verteilen sich auch ohne [Kriegsschiffe|Pursuit] auf mehrere Kurse. Sie können beim Nachladen der [Schiffskanonen|Kanonen] weiter aufholen.",
        Ita="Ordina a più navi armate di attaccare lo stesso nemico in fuga. Le navi vicine si distribuiscono su più rotte, anche senza [Kriegsschiffe|Pursuit]. Possono avvicinarsi mentre ricaricano i [Schiffskanonen|cannoni].",
        Nl="Laat meerdere bewapende schepen dezelfde vluchtende vijand aanvallen. Nabije achtervolgers spreiden zich, ook zonder [Kriegsschiffe|Pursuit]. Ze kunnen dichterbij komen terwijl ze hun [Schiffskanonen|kanonnen] herladen.",
        Spa="Ordena a varios barcos armados que ataquen al mismo enemigo en fuga. Los perseguidores cercanos se reparten en varios rumbos, incluso sin [Kriegsschiffe|Pursuit]. Pueden acercarse mientras recargan los [Schiffskanonen|cañones].")
    add("Schiffskanonen",
        Eng="Against another ship, each cannonball has a 70% chance to hit. In the [Schiffsmenue|Captain panel], open Accuracy. Aim raises the chance to 80% and Marksman to 90%. Each ball from Double Shot has its own chance. Shore attacks use separate rules.",
        Fra="Contre un autre navire, chaque boulet a 70 % de chances de toucher. Ouvrez Accuracy dans le [Schiffsmenue|panneau Captain]. Aim porte les chances à 80 % et Marksman à 90 %. Chaque boulet de Double Shot a sa propre chance. Le bombardement côtier suit d'autres règles.",
        Ger="Gegen ein anderes Schiff hat jede Kugel 70 % Trefferchance. Öffnen Sie Accuracy im [Schiffsmenue|Menü Captain]. Aim erhöht die Chance auf 80 %, Marksman auf 90 %. Bei Double Shot zählt jede Kugel einzeln. Für Küstenbeschuss gelten eigene Regeln.",
        Ita="Contro un'altra nave ogni palla di cannone ha il 70% di probabilità di colpire. Apri Accuracy nel [Schiffsmenue|pannello Captain]. Aim aumenta la probabilità all'80% e Marksman al 90%. Con Double Shot ogni palla ha una probabilità indipendente. Il bombardamento costiero segue regole diverse.",
        Nl="Elke kanonskogel heeft 70% kans om een ander schip te raken. Open Accuracy in het [Schiffsmenue|menu Captain]. Aim verhoogt de kans tot 80% en Marksman tot 90%. Bij Double Shot telt elke kogel apart. Voor kustbeschietingen gelden andere regels.",
        Spa="Contra otro barco, cada bala tiene un 70% de probabilidad de acertar. Abre Accuracy en el [Schiffsmenue|panel Captain]. Aim aumenta la probabilidad al 80% y Marksman al 90%. Cada bala de Double Shot tiene su propia probabilidad. El bombardeo costero sigue otras reglas.")

    add("Handelsschiffe",
        Eng="In Commerce, train Cargo, Loading and Holds to raise each cargo slot from 50 to 60 tons. Before a [Werft|captain change] removes Holds, reduce every slot to 50 tons or less. On a large merchant, Shore and Troops under Naval Warfare add a fourth troop berth.",
        Fra="Dans Commerce, apprenez Cargo, Loading et Holds pour passer de 50 à 60 tonnes par emplacement. Si un [Werft|changement de capitaine] vous fait perdre Holds, ramenez d'abord chaque emplacement à 50 tonnes au maximum. Sur un grand navire marchand, Shore et Troops dans Naval Warfare ajoutent une quatrième place pour les soldats.",
        Ger="Lernen Sie unter Commerce erst Cargo, dann Loading und Holds. Jeder Laderaum fasst so 60 statt 50 Tonnen. Entfällt Holds beim [Werft|Kapitänswechsel], reduzieren Sie die Fracht vorher auf höchstens 50 Tonnen je Laderaum. Große Handelsschiffe erhalten unter Naval Warfare mit Shore und Troops einen vierten Soldatenplatz.",
        Ita="In Commerce impara Cargo, Loading e Holds per passare da 50 a 60 tonnellate per scomparto. Se [Werft|cambiando capitano] perdi Holds, riduci prima ogni scomparto a un massimo di 50 tonnellate. Su una nave mercantile grande, Shore e Troops in Naval Warfare aggiungono un quarto posto per i soldati.",
        Nl="Leer bij Commerce achtereenvolgens Cargo, Loading en Holds. Elk laadruim kan dan 60 in plaats van 50 ton bevatten. Vervalt Holds bij een [Werft|kapiteinswissel]? Breng dan eerst elk laadruim terug tot hoogstens 50 ton. Met Shore en Troops bij Naval Warfare krijgt een groot handelsschip plaats voor een vierde soldaat.",
        Spa="En Commerce aprende Cargo, Loading y Holds para pasar de 50 a 60 toneladas por compartimento. Si pierdes Holds al [Werft|cambiar de capitán], reduce primero cada compartimento a 50 toneladas como máximo. En un mercante grande, Shore y Troops de Naval Warfare añaden una cuarta plaza para soldados.")
    add("Automatische_Handelsroute",
        Eng="The [Schiffe|captain] earns sailing XP even on empty trips until level 5. Under Commerce, learn Cargo and then Loading to cut loading and unloading waits on automatic routes by 25%.",
        Fra="Le [Schiffe|capitaine] gagne de l'expérience en naviguant jusqu'au niveau 5, même à vide. Dans Commerce, apprenez Cargo puis Loading pour réduire de 25 % le temps d'attente au chargement et au déchargement sur les routes automatiques.",
        Ger="Der [Schiffe|Kapitän] sammelt bis Stufe 5 auch auf Leerfahrten Erfahrung. Lernen Sie unter Commerce erst Cargo, dann Loading. So verkürzen sich die Wartezeiten beim Be- und Entladen auf automatischen Handelsrouten um 25 %.",
        Ita="Il [Schiffe|capitano] guadagna esperienza navigando fino al livello 5, anche senza carico. In Commerce impara Cargo e poi Loading per ridurre del 25% l'attesa durante il carico e lo scarico sulle rotte automatiche.",
        Nl="De [Schiffe|kapitein] verdient tot niveau 5 ook op lege vaarten XP. Leer bij Commerce eerst Cargo en dan Loading om op automatische routes 25% minder lang te wachten bij het laden en lossen.",
        Spa="El [Schiffe|capitán] gana experiencia al navegar hasta el nivel 5, incluso sin carga. En Commerce aprende Cargo y luego Loading para reducir un 25% la espera al cargar y descargar en rutas automáticas.")
    add("Schiff_reparieren",
        Eng="Under Survival, train Repairs to shorten the time between shipyard repair steps by 10%. Then learn Patch. Outside combat, it restores 1% of hull strength every 10 seconds up to 25%, even at sea. Patch pauses during shipyard repairs.",
        Fra="Dans Survival, apprenez Repairs pour raccourcir de 10 % l'intervalle entre deux réparations au chantier. Apprenez ensuite Patch. Hors combat, la coque récupère 1 % toutes les 10 secondes jusqu'à 25 %, même en mer. Patch s'interrompt pendant les réparations au chantier.",
        Ger="Lernen Sie unter Survival zuerst Repairs. Das verkürzt die Abstände zwischen Reparaturschritten der Werft um 10 %. Mit Patch gewinnt der Rumpf außerhalb des Kampfes alle 10 Sekunden 1 % Stärke bis zu 25 % zurück, auch auf See. Während der Werftreparatur pausiert Patch.",
        Ita="In Survival impara Repairs per ridurre del 10% l'intervallo tra le fasi di riparazione in cantiere. Poi impara Patch. Fuori dal combattimento lo scafo recupera l'1% ogni 10 secondi fino al 25%, anche in mare. Patch si sospende durante le riparazioni in cantiere.",
        Nl="Leer bij Survival eerst Repairs om de tijd tussen reparatiestappen op de werf met 10% te verkorten. Leer daarna Patch. Buiten gevechten herstelt de romp elke 10 seconden 1% tot maximaal 25%, ook op zee. Tijdens reparaties op de werf pauzeert Patch.",
        Spa="En Survival aprende Repairs para reducir un 10% el intervalo entre reparaciones en el astillero. Luego aprende Patch. Fuera del combate el casco recupera un 1% cada 10 segundos hasta el 25%, incluso en alta mar. Patch se interrumpe durante las reparaciones en el astillero.")

    add("Entdecken_und_Erkunden",
        Eng="In the [Schiffsmenue|Captain panel], open Exploration and learn Lookout, Charts and Survey. Sail along the coast to discover deposits from sea within 56 tiles. Nest extends that to 64 tiles. The legendary Explore skill adds another eight.",
        Fra="Dans le [Schiffsmenue|panneau Captain], ouvrez Exploration et apprenez Lookout, Charts et Survey. Longez les côtes pour découvrir les gisements depuis la mer dans un rayon de 56 cases. Nest porte ce rayon à 64 cases. La compétence légendaire Explore ajoute huit cases.",
        Ger="Öffnen Sie Exploration im [Schiffsmenue|Menü Captain] und lernen Sie Lookout, Charts und Survey. Segeln Sie an der Küste entlang, um Rohstoffvorkommen vom Schiff aus im Umkreis von 56 Feldern zu entdecken. Nest erhöht den Radius auf 64 Felder. Die legendäre Fähigkeit Explore bringt acht weitere Felder.",
        Ita="Nel [Schiffsmenue|pannello Captain] apri Exploration e impara Lookout, Charts e Survey. Costeggia le isole per scoprire dal mare i giacimenti entro 56 caselle. Nest estende il raggio a 64 caselle. L'abilità leggendaria Explore ne aggiunge altre otto.",
        Nl="Open Exploration in het [Schiffsmenue|menu Captain] en leer Lookout, Charts en Survey. Vaar langs de kust om vanaf zee delfstoffen te ontdekken binnen 56 vakjes. Nest vergroot het bereik tot 64 vakjes. De legendarische vaardigheid Explore voegt nog acht vakjes toe.",
        Spa="En el [Schiffsmenue|panel Captain] abre Exploration y aprende Lookout, Charts y Survey. Navega junto a la costa para descubrir yacimientos desde el mar en un radio de 56 casillas. Nest amplía el radio a 64 casillas. La habilidad legendaria Explore añade otras ocho.")
    if features.get("world_settings"):
        add("Entdecken_und_Erkunden",
            Eng="In Terra Incognita, ships reveal terrain and spot other ships within 48 tiles. Lookout extends that radius to 56, Nest to 64 and Explore with both to 72. [Uebersichtskarte|Charted terrain] stays visible when the captain leaves.",
            Fra="Dans Terra Incognita, les navires révèlent le terrain et repèrent les autres navires dans un rayon de 48 cases. Lookout porte ce rayon à 56, Nest à 64 et les deux avec Explore à 72. Le [Uebersichtskarte|terrain cartographié] reste visible après le départ du capitaine.",
            Ger="In Terra Incognita decken Schiffe im Umkreis von 48 Feldern Gelände auf und sichten andere Schiffe. Lookout erhöht den Radius auf 56, Nest auf 64 und beide zusammen mit Explore auf 72 Felder. [Uebersichtskarte|Kartiertes Gelände] bleibt nach dem Weggang des Kapitäns sichtbar.",
            Ita="In Terra Incognita le navi rivelano il terreno e avvistano altre navi entro 48 caselle. Lookout estende il raggio a 56, Nest a 64 e le due abilità insieme a Explore a 72. Il [Uebersichtskarte|terreno cartografato] rimane visibile quando il capitano se ne va.",
            Nl="In Terra Incognita brengen schepen terrein in kaart en zien ze andere schepen binnen 48 vakjes. Lookout vergroot die straal tot 56, Nest tot 64 en beide samen met Explore tot 72 vakjes. Het [Uebersichtskarte|verkende terrein] blijft zichtbaar als de kapitein vertrekt.",
            Spa="En Terra Incognita los barcos revelan terreno y avistan otros barcos en un radio de 48 casillas. Lookout lo amplía a 56, Nest a 64 y ambas junto con Explore a 72. El [Uebersichtskarte|terreno cartografiado] sigue visible cuando se marcha el capitán.")
        if features.get("lan_multiplayer"):
            add("Entdecken_und_Erkunden",
                Eng="In [Optionsmenue|multiplayer], Terra Incognita uses your own fleet and discoveries. Extra range alone cannot reveal undiscovered islands or deposits.",
                Fra="En [Optionsmenue|multijoueur], Terra Incognita tient compte de votre flotte et de vos découvertes. La portée accrue ne suffit pas à révéler les îles et gisements inconnus.",
                Ger="Im [Optionsmenue|Mehrspielermodus] berücksichtigt Terra Incognita Ihre eigene Flotte und Ihre Entdeckungen. Die größere Reichweite allein zeigt keine unentdeckten Inseln oder Vorkommen.",
                Ita="In [Optionsmenue|multigiocatore], Terra Incognita tiene conto della tua flotta e delle tue scoperte. La portata aggiuntiva da sola non rivela isole o giacimenti ancora sconosciuti.",
                Nl="Bij [Optionsmenue|meerdere spelers] gebruikt Terra Incognita je eigen vloot en ontdekkingen. Alleen een groter bereik maakt onontdekte eilanden of vindplaatsen nog niet zichtbaar.",
                Spa="En [Optionsmenue|multijugador], Terra Incognita tiene en cuenta tu flota y tus descubrimientos. El alcance adicional por sí solo no revela islas ni yacimientos aún desconocidos.")
    return pages
