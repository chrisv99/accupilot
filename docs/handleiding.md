# Handleiding

1. [Voorbereiden](#1-voorbereiden)
2. [Installeren](#2-installeren)
3. [Dashboard toevoegen](#3-dashboard-toevoegen)
4. [Instellingen overnemen van Gielz](#4-instellingen-overnemen-van-gielz)
5. [Meelezen](#5-meelezen)
6. [Overstappen](#6-overstappen)
7. [Testen op de batterij](#7-testen-op-de-batterij)
8. [Terug naar Gielz](#8-terug-naar-gielz)
9. [Alle instellingen](#9-alle-instellingen)
10. [Acties voor automatiseringen](#10-acties-voor-automatiseringen)
11. [Als er iets niet werkt](#11-als-er-iets-niet-werkt)

**De belangrijkste regel:** laat nooit twee dingen tegelijk sturen. Zet de automatisering van Gielz uit vóór je *Sturing* aanzet, en zet *Sturing* uit vóór je Gielz weer aanzet.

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

1. Open de Marketplace (vóór Home Assistant 2026.11 heette die HACS) en voeg `https://github.com/chrisv99/zendure-integratie` toe als eigen repository, categorie *Integratie*.
2. Installeer *Zendure Integratie* en herstart Home Assistant.
3. Ga naar **Instellingen → Apparaten & diensten → Integratie toevoegen → Zendure Integratie**.
4. Vul het IP-adres en de sensoren in. Vul bij *Beginstand geladen* en *Beginstand ontladen* de standen in van `sensor.zendure_2400_ac_energie_import` en `…_energie_export`.

Zonder Marketplace kan het ook: kopieer de map `custom_components/zendure_integratie` naar `/config/custom_components/` en herstart.

Na het installeren staat *Sturing* uit en de modus op Standby. Er gaat dus niets naar de batterij en Gielz kan blijven draaien.

IP-adres of sensoren later wijzigen: **Apparaten & diensten → Zendure Integratie → ⋮ → Opnieuw configureren**.

## 3. Dashboard toevoegen

Nodig uit de Marketplace: **echarts-card** (4 of nieuwer) en **apexcharts-card**.

1. **Instellingen → Dashboards → Dashboard toevoegen → Nieuw dashboard vanaf nul**.
2. Open het dashboard en kies het potlood, daarna **⋮ → Ruwe configuratie-editor**.
3. Vervang alles door de inhoud van [`dashboard/zendure_integratie_dashboard.yaml`](../dashboard/zendure_integratie_dashboard.yaml) en sla op.

Het tabblad *Overzicht* toont de batterij, de energie, de log en de grafieken. Op *Instellingen* pas je alles aan.

## 4. Instellingen overnemen van Gielz

Nieuwe installaties beginnen voorzichtig, met 2400 W. Neem je eigen waarden over:

| Gielz | Zendure Integratie (dashboard) |
|---|---|
| Max. oplaadvermogen | Gewoon laden **en** Snel laden |
| Max. ontlaadvermogen | Gewoon ontladen **en** Snel ontladen |
| Opladen starten bij, bijvoorbeeld −400 | Laden, starten bij: **400** (zonder min) |
| Ontladen starten bij | Ontladen, starten bij |
| Oplaadmarge / ontlaadmarge | Marge bij laden / ontladen |
| Standby vertraging | Stilstand tot Flash |
| SOC-bescherming uitgeschakeld | *Bijladen* uit; dat is de standaard |
| Minimaal en maximaal laadpercentage | Staan in de batterij en zijn al goed |
| Dynamische modi en prijzen | Vervallen; dat doet de strategie |

Nieuw, dus zelf kiezen:

- **Stoppen onder**: begin met 200 W voor laden en 100 W voor ontladen. Een hogere grens voorkomt onzuinig gebruik, maar dan haal je kleine verbruiken van het net.
- **Fasestroom**: blijf onder je zekering, bijvoorbeeld 23,5 A bij 25 A.

## 5. Meelezen

Laat Gielz sturen en zet in de integratie dezelfde modus, meestal *Nul op de meter*. Kijk een paar dagen mee:

- *Berekend vermogen* is wat de integratie zou doen, *Vermogen* is wat de batterij doet. Bij Nul op de meter horen die dicht bij elkaar te liggen. Onder de stopgrens wijken ze bewust af.
- In de log staat **(meelezen)** voor elke regel.
- *Let op* boven aan het dashboard hoort weg te blijven.
- *Geladen* en *Ontladen* horen even hard te stijgen als bij Gielz.

## 6. Overstappen

Kies een moment waarop je erbij bent.

1. Gebruik je de batterijstrategie, zet die dan eerst uit. Versie 0.x stuurt Gielz aan en werkt niet met deze integratie.
2. Zet de automatisering *Zendure zenSDK (Gielz)* uit. Staan er nog andere automatiseringen die de batterij sturen, bijvoorbeeld een die ontladen stopt op het minimum, zet die ook uit.
3. Zet de modus in de integratie op **Standby**.
4. Zet de tellers gelijk: **Ontwikkelhulpmiddelen (Tools) → Acties → Zendure Integratie: Tellerstanden instellen**, met de actuele standen van Gielz.
5. Zet **Sturing** aan.
6. Doe de [tests](#7-testen-op-de-batterij) en kies daarna je modus.
7. Vervang in het energiedashboard de twee tellers van Gielz door `sensor.zendure_integratie_energie_import` en `…_energie_export`. Doe dit pas na stap 4, anders telt het gelijkzetten als verbruik.

Laat het YAML-bestand van Gielz staan zolang je wilt kunnen terugvallen. De sensoren van Gielz blijven dan gewoon meelopen. De oude geschiedenis blijft onder de oude namen staan.

## 7. Testen op de batterij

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

Meldt de log dat de batterij commando's niet uitvoert, zet *Sturing* dan uit en bewaar de [diagnose](#11-als-er-iets-niet-werkt).

**Wat de integratie niet kan opvangen:** valt Home Assistant plotseling uit, bijvoorbeeld door stroomuitval van alleen de server, dan houdt de batterij het laatste vermogen vast. Hij stopt dan op zijn eigen grenzen voor de accu. De fase wordt op dat moment niet bewaakt.

## 8. Terug naar Gielz

1. Zet **Sturing** uit. De batterij gaat naar 0 W.
2. Zet de automatisering van Gielz aan en kies daar je modus.

De integratie leest daarna weer alleen mee.

## 9. Alle instellingen

| Naam | Standaard | Uitleg |
|---|---|---|
| Gewoon laden / ontladen | 2400 W | Maximum bij Nul op de meter en Handmatig |
| Snel laden / ontladen | 2400 W | Vermogen van de snelle modi |
| Duur handmatig | 0 min | Daarna gaat het vermogen naar 0 W; 0 is onbeperkt |
| Laden, starten bij | 400 W | Begint boven zoveel teruglevering |
| Laden, stoppen onder | 200 W | 0 = doorregelen tot nul, zoals Gielz |
| Ontladen, starten bij | 150 W | Begint boven zoveel verbruik |
| Ontladen, stoppen onder | 100 W | 0 = doorregelen tot nul, zoals Gielz |
| Stopvertraging | 60 s | Zo lang moet het vermogen te laag zijn |
| Marge bij laden | 50 W | Zoveel blijft er naar het net gaan |
| Marge bij ontladen | 5 W | Zoveel ontlaadt hij extra |
| Wisselvertraging | 10 s | Rust tussen laden en ontladen |
| Stilstand tot Flash | 15 min | Daarna terug van RAM naar Flash |
| Bijladen | uit | Laadt van het net als de accu onder de grens komt |
| Bijladen onder | 10% | Stopt 2% boven deze grens |
| Bijlaadvermogen | 1000 W | |
| Fasestroom | 16 A | Maximum op de fase van de batterij |
| Zonder meting | 1000 W | Hoogste vermogen als de fasemeting wegvalt |
| Stoppen zonder P1 na | 60 s | Geldt ook voor een P1 die stilstaat |
| Regelinterval | 5 s | Hoe vaak er gemeten en bijgestuurd wordt |

De stopgrens moet onder de startgrens liggen; bij laden telt ook de marge mee. Een combinatie die pendelt, wordt geweigerd.

Deze instellingen staan in de batterij zelf en zijn alleen te wijzigen met *Sturing* aan: minimaal en maximaal laadpercentage, de grenzen van de omvormer, noodstroom (uit, eco, normaal) en PV-teruglevering.

De **PV-poort** zelf is nog niet te schakelen. Het is nog niet bekend welk veld van de batterij dat doet.

## 10. Acties voor automatiseringen

| Actie | Wat het doet |
|---|---|
| `zendure_integratie.geef_opdracht` | Tijdelijk een andere modus, met een duur in minuten |
| `zendure_integratie.stop_opdracht` | Meteen terug naar de gekozen modus |
| `zendure_integratie.zet_tellers` | Tellerstanden instellen |
| `zendure_integratie.regeldetails` | De laatste wijzigingen van het vermogen, met de reden (48 uur) |

```yaml
action: zendure_integratie.geef_opdracht
data:
  modus: Snel laden
  vermogen: 3600
  duur: 20
  reden: goedkoop kwartier
```

Na de duur gaat de batterij vanzelf terug naar de gekozen modus, ook als de automatisering is vastgelopen. Kies je zelf een modus, dan vervalt de opdracht. Na een herstart ook.

## 11. Als er iets niet werkt

| Wat je ziet | Oorzaak en oplossing |
|---|---|
| Op dit adres antwoordt geen batterij | Controleer het IP-adres en open `http://<ip-adres>/properties/report` |
| P1-meting ontbreekt of staat stil | De P1-sensor gaf te lang geen nieuwe waarde. Een templatesensor meldt een gelijke waarde niet opnieuw: kies dan de oorspronkelijke sensor of verhoog *Stoppen zonder P1 na* |
| Batterij voert commando's niet uit | Er stuurt waarschijnlijk nog iets anders: Gielz, HEMS of een eigen automatisering |
| Zet eerst 'Sturing' aan | Tijdens het meelezen verandert de integratie niets aan de batterij |
| Vermogen lager dan ingesteld | Kijk bij *Berekend vermogen*; daar staat de reden, bijvoorbeeld de fase |

Voor foutzoeken: **Apparaten & diensten → Zendure Integratie → ⋮ → Diagnose downloaden**. Serienummers en het IP-adres worden daarin weggelaten, de namen van je sensoren niet.
