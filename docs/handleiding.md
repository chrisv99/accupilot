# Handleiding

Had je de Zendure Integratie 0.1 al? Lees dan eerst [Overstappen van 0.1](overstappen-van-0.1.md).

Gebruik je nu het pakket van Gielz? Lees dan ook [Overstappen van Gielz](overstappen-van-gielz.md).

1. [Voorbereiden](#1-voorbereiden)
2. [Installeren](#2-installeren)
3. [Dashboard toevoegen](#3-dashboard-toevoegen)
4. [Instellen en meelezen](#4-instellen-en-meelezen)
5. [Sturing aanzetten](#5-sturing-aanzetten)
6. [Testen op de batterij](#6-testen-op-de-batterij)
7. [Alle instellingen](#7-alle-instellingen)
8. [Acties voor automatiseringen](#8-acties-voor-automatiseringen)
9. [Als er iets niet werkt](#9-als-er-iets-niet-werkt)

**De belangrijkste regel:** laat nooit twee dingen tegelijk sturen. Zet andere aansturing van de batterij uit voordat je *Sturing* aanzet.

## 1. Voorbereiden

- Geef de batterij in je router een vast IP-adres.
- Open `http://<ip-adres>/properties/report` in je browser. Zie je een lange tekst met `properties`, dan staat de lokale API aan.
- Zet HEMS uit in de Zendure-app. Nieuwere firmware zet de lokale API standaard uit. Die gaat dan meestal weer aan door in de app HEMS toe te voegen en daarna weer te verlaten.
- Zoek deze sensoren op:

| Wat | Voorbeeld bij HomeWizard | Verplicht |
|---|---|---|
| Vermogen van het hele huis | `sensor.p1_meter_…_actueel_vermogen` | ja |
| Stroom op de fase van de batterij | `sensor.p1_meter_…_actuele_stroom_fase_3` | nee |
| Spanning op die fase | `sensor.p1_meter_…_actuele_spanning_fase_3` | nee |

Neem de P1-sensor die het vaakst ververst, het liefst elke seconde. De stroomsensor moet **negatief** worden als die fase teruglevert. Anders rekent de fasebewaking verkeerd.

## 2. Installeren

1. Open de Marketplace (vóór Home Assistant 2026.11 heette die HACS) en voeg `https://github.com/chrisv99/accupilot` toe als eigen repository, categorie *Integratie*.
2. Installeer *Accupilot* en herstart Home Assistant.
3. Ga naar **Instellingen → Apparaten & diensten → Integratie toevoegen → Accupilot**.
4. Vul het IP-adres en de sensoren in. Had je al een ander pakket, vul dan bij *Beginstand geladen* en *Beginstand ontladen* de totalen daarvan in.

Zonder Marketplace kan het ook: kopieer de map `custom_components/accupilot` naar `/config/custom_components/` en herstart.

Na het installeren staat *Sturing* uit en de modus op Standby. Er gaat dus niets naar de batterij.

IP-adres of sensoren later wijzigen: **Apparaten & diensten → Accupilot → ⋮ → Opnieuw configureren**.

## 3. Dashboard toevoegen

Nodig: [**echarts-card**](https://github.com/tvcsantos/echarts-card) 4 of nieuwer. Voeg die in de Marketplace toe als eigen repository, categorie *Dashboard*.

1. Ververs na het herstarten de pagina in je browser.
2. Ga naar **Instellingen → Dashboards → Dashboard toevoegen** en kies onder *Community-dashboards* **Accupilot**.
3. Geef een titel en bevestig. Het dashboard werkt mee met elke nieuwe versie.

Wil je het zelf aanpassen, maak dan een leeg dashboard, kies het potlood, daarna **⋮ → Ruwe configuratie-editor**, en plak de inhoud van [`dashboard.yaml`](../custom_components/accupilot/dashboard.yaml). Die kopie werkt niet vanzelf bij.

Het tabblad *Overzicht* toont de batterij, de energie, de log en de grafieken. Op *Instellingen* pas je alles aan.

## 4. Instellen en meelezen

Zet op het tabblad *Instellingen* eerst je eigen waarden:

- **Vermogen**: nieuwe installaties beginnen voorzichtig, met 2400 W.
- **Stoppen onder**: begin met 200 W voor laden en 100 W voor ontladen. Een hogere grens voorkomt onzuinig gebruik, maar dan haal je kleine verbruiken van het net.
- **Fasestroom**: blijf onder je zekering, bijvoorbeeld 23,5 A bij 25 A.

Kies daarna een modus en laat *Sturing* nog uit. *Berekend vermogen* toont wat de integratie zou doen, en in de log staat **(meelezen)** voor elke regel. *Let op* boven aan het dashboard hoort weg te blijven.

## 5. Sturing aanzetten

1. Zet alles uit wat de batterij nu aanstuurt: andere pakketten, eigen automatiseringen en HEMS.
2. Zet de modus op **Standby** en zet **Sturing** aan.
3. Doe de [tests](#6-testen-op-de-batterij) en kies daarna je modus.

Zet je *Sturing* weer uit, dan gaat de batterij eerst naar 0 W. Daarna leest de integratie alleen nog mee.

**Kalibreren:** staat *Kalibreren* op *Ja*, dan stuurt Accupilot niets en laat hij de batterij haar gang gaan. Hij rekent wel door. Is het kalibreren klaar, dan neemt hij het meteen weer over. Beide staan in de log.

## 6. Testen op de batterij

Dit kan alleen op het echte apparaat. Wacht na elke stap ongeveer 20 seconden.

| Doe dit | Dit hoort te gebeuren |
|---|---|
| Modus *Handmatig*, vermogen 500 W | De batterij laadt met ongeveer 500 W |
| Vermogen −500 W | Hij gaat in één keer over op ontladen |
| Vermogen 500 W | Hij gaat weer laden |
| Modus *Standby* | 0 W, het relais klikt niet |
| 15 minuten wachten | *Opslagmodus* gaat van RAM naar Flash |
| *Snel laden*, daarna *Snel ontladen* | De ingestelde snelle vermogens |
| *Snel laden* met een oven of kookplaat op dezelfde fase | Het vermogen zakt, de fase blijft onder je maximum |
| *Nul op de meter* | De P1 komt binnen ongeveer 15 seconden rond nul |
| *Sturing* uit tijdens het laden | De batterij stopt |
| Home Assistant herstarten tijdens het laden | De batterij stopt en gaat na de herstart verder |

Meldt de log dat de batterij commando's niet uitvoert, zet *Sturing* dan uit en bewaar de [diagnose](#9-als-er-iets-niet-werkt).

**Wat de integratie niet kan opvangen:** valt Home Assistant plotseling uit, bijvoorbeeld door stroomuitval van alleen de server, dan houdt de batterij het laatste vermogen vast. Hij stopt dan op zijn eigen grenzen voor de accu. De fase wordt op dat moment niet bewaakt.

## 7. Alle instellingen

| Naam | Standaard | Uitleg |
|---|---|---|
| Gewoon laden / ontladen | 2400 W | Maximum bij Nul op de meter en Handmatig |
| Snel laden / ontladen | 2400 W | Vermogen van de snelle modi |
| Duur handmatig | 0 min | Daarna gaat het vermogen naar 0 W; 0 is onbeperkt |
| Laden, starten bij | 400 W | Begint boven zoveel teruglevering |
| Laden, stoppen onder | 200 W | 0 = doorregelen tot nul |
| Ontladen, starten bij | 150 W | Begint boven zoveel verbruik |
| Ontladen, stoppen onder | 100 W | 0 = doorregelen tot nul |
| Stopvertraging | 60 s | Zo lang moet het vermogen te laag zijn. Bij 0 W stopt hij meteen; daarna geldt weer de startgrens |
| Marge bij laden | 50 W | Zoveel blijft er naar het net gaan |
| Marge bij ontladen | 5 W | Zoveel ontlaadt hij extra |
| Wisselvertraging | 60 s | Rust tussen laden en ontladen |
| Stilstand tot Flash | 15 min | Daarna terug van RAM naar Flash |
| Bijladen | uit | Laadt van het net als de accu te ver onder het minimale laadpercentage zakt |
| Starten na daling | 3% | Zoveel onder het minimum begint het bijladen; het stopt op het minimum. Verhoog je het minimum ver boven de lading, dan begint het ook |
| Bijlaadvermogen | 1000 W | |
| Fasestroom | 16 A | Maximum op de fase van de batterij |
| Zonder meting | 1000 W | Hoogste vermogen als de fasemeting wegvalt |
| Stoppen zonder P1 na | 60 s | Geldt ook voor een P1 die stilstaat |
| Regelinterval | 5 s | Hoe vaak er gemeten en bijgestuurd wordt |
| Externe opdrachten | aan | Uit = opdrachten van een strategie of automatisering negeren |
| Uitgebreide log | aan | Zet ook elke bijstelling van het vermogen in de log; uit = alleen starten, stoppen en meldingen |

De stopgrens moet onder de startgrens liggen; bij laden telt ook de marge mee. Een combinatie die pendelt, wordt geweigerd.

Deze instellingen staan in de batterij zelf en zijn alleen te wijzigen met *Sturing* aan: minimaal en maximaal laadpercentage, de grenzen van de omvormer, noodstroom (uit, eco, normaal) en PV-teruglevering.

De **PV-poort** zelf is nog niet te schakelen. Het is nog niet bekend welk veld van de batterij dat doet.

## 8. Acties voor automatiseringen

| Actie | Wat het doet |
|---|---|
| `accupilot.geef_opdracht` | Tijdelijk een andere modus, met een duur in minuten |
| `accupilot.stop_opdracht` | Meteen terug naar de gekozen modus |
| `accupilot.zet_tellers` | Tellerstanden instellen |
| `accupilot.regeldetails` | De laatste wijzigingen van het vermogen, met de reden (48 uur) |

```yaml
action: accupilot.geef_opdracht
data:
  modus: Snel laden
  vermogen: 3600
  duur: 20
  reden: goedkoop kwartier
```

Na de duur gaat de batterij vanzelf terug naar de gekozen modus, ook als de automatisering is vastgelopen.

**Na een herstart** is de opdracht weg. Liep er een, dan staat de batterij hooguit 60 seconden stil tot er een nieuwe komt. Komt die niet, dan geldt de gekozen modus.

**Zelf ingrijpen:** zet *Externe opdrachten* uit. Een lopende opdracht stopt dan meteen en nieuwe worden genegeerd, ook na een herstart. De gekozen modus geldt. Kies je zelf een modus terwijl er een opdracht loopt, dan gaat deze schakelaar vanzelf uit. Zet hem zelf weer aan als opdrachten weer mogen. Zet de modus eerst terug op *Nul op de meter*: daar valt de batterij op terug als een opdracht afloopt.

## 9. Als er iets niet werkt

| Wat je ziet | Oorzaak en oplossing |
|---|---|
| Op dit adres antwoordt geen batterij | Controleer het IP-adres en open `http://<ip-adres>/properties/report` |
| P1-meting ontbreekt of staat stil | De P1-sensor gaf te lang geen nieuwe waarde. Een templatesensor meldt een gelijke waarde niet opnieuw: kies dan de oorspronkelijke sensor of verhoog *Stoppen zonder P1 na* |
| Batterij onbereikbaar, of commando's komen niet aan | Het ging drie keer achter elkaar mis. Een enkele misser wordt stil opgevangen. Controleer de wifi bij de batterij |
| Batterij voert commando's niet uit | Er stuurt waarschijnlijk nog iets anders: een ander pakket, HEMS of een eigen automatisering |
| Zet eerst 'Sturing' aan | Tijdens het meelezen verandert de integratie niets aan de batterij |
| Vermogen lager dan ingesteld | Kijk bij *Berekend vermogen*; daar staat de reden, bijvoorbeeld de fase |

Voor foutzoeken: **Apparaten & diensten → Accupilot → ⋮ → Diagnose downloaden**. Serienummers en het IP-adres worden daarin weggelaten, de namen van je sensoren niet.
