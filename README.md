# Accupilot

<img src="custom_components/accupilot/brand/logo.png" alt="Logo van Accupilot" height="96">

Stuurt een Zendure-thuisbatterij lokaal aan vanuit Home Assistant, zonder cloud. Kies een modus, pas de instellingen van de batterij aan, of laat een eigen strategie de opdrachten geven.

[Installeren](#installeren) · [Functies](#functies) · [Externe aansturing](#externe-aansturing) · [Veiligheidsfuncties](#veiligheidsfuncties) · [Schermen](#schermen) · [Handleiding](docs/handleiding.md)

Gemaakt voor de SolarFlow 4000 MixAC+. Andere modellen met de lokale Zendure-API werken misschien ook.

## Installeren

### Wat je nodig hebt

**Apparaten en software**

- Home Assistant 2026.10 of nieuwer
- een Zendure-batterij met een vast IP-adres en de lokale API aan
- de Marketplace (voorheen HACS)

**Sensoren uit je eigen Home Assistant**

| Sensor | Apparaatklasse | Eenheid | Waarde | Nodig |
|---|---|---|---|---|
| Vermogen van het hele huis (P1-meter) | `power` | W of kW | Positief is afname, negatief is teruglevering | Verplicht |
| Stroom op de fase van de batterij | `current` | A | Positief is afname, **negatief is teruglevering** | Optioneel, voor de fasebewaking |
| Spanning op die fase | `voltage` | V | Tussen 180 en 280 V; anders rekent Accupilot met 230 V | Optioneel |

De sensoren moeten aan het volgende voldoen:

- De waarde is een getal. `unavailable`, `unknown` of tekst telt als geen meting.
- Ze verversen regelmatig, de P1-meter het liefst elke seconde. Komt er 60 seconden niets binnen (instelbaar), dan telt de meting als weggevallen.
- Neem de sensor van de meter zelf. Een templatesensor meldt een gelijke waarde niet opnieuw en lijkt dan stil te staan.
- Geeft je stroomsensor alleen positieve waarden, gebruik hem dan niet: de fasebewaking rekent dan verkeerd.

De entiteiten van de batterij maakt Accupilot zelf aan. Ze beginnen met `accupilot_`.

**Kaart voor het dashboard:** [echarts-card](https://github.com/tvcsantos/echarts-card) 4 of nieuwer. Voeg `https://github.com/tvcsantos/echarts-card` in de Marketplace toe als eigen repository, categorie *Dashboard*.

### Stappen

1. Installeer echarts-card.
2. Voeg `https://github.com/chrisv99/accupilot` toe als eigen repository in de Marketplace, categorie *Integratie*, en installeer *Accupilot*.
3. Herstart Home Assistant.
4. Ga naar **Instellingen → Apparaten & diensten → Integratie toevoegen**, kies *Accupilot* en vul het IP-adres en de sensoren in.
5. Voeg het dashboard toe, zie hieronder.

### Dashboard toevoegen

Het dashboard zit in de integratie, je hoeft niets te kopiëren.

1. Ververs na het herstarten de pagina in je browser.
2. Ga naar **Instellingen → Dashboards → Dashboard toevoegen**.
3. Kies onder *Community-dashboards* **Accupilot**, geef een titel en bevestig.

Het dashboard werkt mee met elke nieuwe versie. Wil je het zelf aanpassen, zie de [handleiding](docs/handleiding.md#3-dashboard-toevoegen).

Na het installeren staat *Sturing* uit: er gaat niets naar de batterij tot jij dat aanzet. De [handleiding](docs/handleiding.md) beschrijft de instellingen en de eerste test.

## Functies

### Modus kiezen

| Modus | Wat de batterij doet |
|---|---|
| Standby | Niets |
| Handmatig | Laadt of ontlaadt met een vast vermogen: positief is laden, negatief is ontladen |
| Nul op de meter | Laadt met zonne-overschot en ontlaadt naar het huis |
| Alleen laden | Laadt met zonne-overschot, ontlaadt niet |
| Alleen ontladen | Ontlaadt naar het huis, laadt niet |
| Snel laden | Laadt met het ingestelde snelle vermogen, ook van het net |
| Snel ontladen | Ontlaadt met het ingestelde snelle vermogen, ook naar het net |

### Batterij instellen

Deze instellingen staan in de batterij zelf en pas je aan vanuit Home Assistant:

- minimaal en maximaal laadpercentage
- maximaal laad- en ontlaadvermogen van de omvormer
- noodstroom: uit, eco of normaal
- teruglevering van zonnestroom via de PV-poort

Daarnaast stel je in hoe Accupilot regelt, zoals het vermogen per modus en de start- en stopgrenzen. Alle instellingen staan in de [handleiding](docs/handleiding.md#7-alle-instellingen).

### Meekijken

Met de schakelaar *Sturing* bepaal je of Accupilot de batterij echt aanstuurt. Staat hij uit, dan **leest Accupilot alleen mee**. Zo controleer je je instellingen zonder risico, bijvoorbeeld direct na het installeren of terwijl een ander pakket de batterij nog aanstuurt.

Tijdens het meelezen:

- leest Accupilot de batterij en je P1-meter gewoon uit;
- rekent het door wat het zou doen: *Berekend vermogen* toont het vermogen en de reden;
- staat in het logboek bij elke regel **(meelezen)**;
- gaat er niets naar de batterij, ook geen wijziging van haar instellingen.

Verder zie je altijd:

- **Metingen:** laadpercentage, vermogen, energie, rendement, temperatuur en celbalans.
- **Log:** elke start, stop en ingreep, met de reden.

## Externe aansturing

Een strategie of automatisering kan de modus tijdelijk overnemen met de actie `accupilot.geef_opdracht`:

```yaml
action: accupilot.geef_opdracht
data:
  modus: Snel laden
  vermogen: 3600   # W, optioneel
  duur: 20         # minuten
  reden: goedkoop kwartier
```

- **Loopt vanzelf af.** Na de duur geldt weer de modus die je zelf hebt gekozen, ook als de automatisering is vastgelopen. `accupilot.stop_opdracht` stopt de opdracht meteen.
- **Jij houdt de regie.** Kies je zelf een modus tijdens een opdracht, dan gaat *Externe opdrachten* uit en worden nieuwe opdrachten genegeerd tot je die schakelaar weer aanzet.
- **Zelfde beveiliging.** De grenzen voor vermogen, laadpercentage en fase gelden ook voor opdrachten.

### Accustrategie

[Accustrategie](https://github.com/chrisv99/accustrategie) gebruikt deze koppeling. Die integratie maakt per kwartier een plan op basis van stroomprijzen, zonvoorspelling en verbruik, en geeft Accupilot de opdrachten. Lees [hoe de strategie werkt](https://github.com/chrisv99/accustrategie#hoe-het-werkt).

## Veiligheidsfuncties

| Beveiliging | Werking |
|---|---|
| Bijladen onder het minimum | Zakt de accu 3% onder het minimale laadpercentage, dan laadt hij van het net tot het minimum. Zet je zelf aan met *Bijladen onder minimum*; werkt niet in de modus Handmatig |
| Fasebewaking | Werkt zodra je een stroomsensor kiest. Verlaagt het vermogen als de fase van de batterij boven het ingestelde maximum komt, bij laden en ontladen. Valt de fasemeting weg, dan geldt een veilig vermogen |
| Laadgrenzen | Laadt niet boven het maximum en ontlaadt niet onder het minimum |
| P1-bewaking | Zonder bruikbare P1-meting stopt het regelen op de meter |
| Netjes afsluiten | Bij het afsluiten van Home Assistant of het uitzetten van *Sturing* gaat de batterij naar 0 W |
| Flash sparen | Tijdens het regelen schrijft Accupilot naar RAM. Pas na een tijd stilstand gaat de batterij terug naar Flash |

> [!WARNING]
> - Valt Home Assistant plotseling uit, dan houdt de batterij het laatste vermogen vast en wordt de fase niet bewaakt.
> - Tijdens het kalibreren stuurt Accupilot niet. Ook dan werkt de fasebewaking niet.
> - Laat nooit twee systemen tegelijk sturen. Zet HEMS en andere pakketten uit voordat je *Sturing* aanzet.

De fasebewaking is een hulpmiddel en vervangt geen zekering of goed aangelegde groep.

## Schermen

Het dashboard zit in de integratie. Kleuren en achtergrond hangen af van je thema.

**Overzicht:** bediening, energie en rendement, en het log.

<img src="docs/schermen/breed-overzicht.jpg" alt="Overzicht op een breed scherm met moduskeuze, metingen en log" width="880">

**Grafieken:** de laatste 15 minuten, de hele dag en het laadpercentage van 7 dagen.

<img src="docs/schermen/breed-grafieken.jpg" alt="Grafieken van vermogen, huisvraag en laadpercentage" width="880">

**Instellingen:** vermogen, start- en stopgrenzen, de batterij zelf, bijladen en beveiliging.

<img src="docs/schermen/breed-instellingen.jpg" alt="Instellingen op een breed scherm" width="880">

**Op de telefoon**

| Overzicht en modus | Batterij instellen |
|:---:|:---:|
| <img src="docs/schermen/overzicht.jpg" alt="Overzicht op de telefoon" width="380"> | <img src="docs/schermen/accu.jpg" alt="Instellingen van de batterij op de telefoon" width="380"> |

## Licentie

[Zendure-HA-zenSDK van Gielz](https://github.com/Gielz1986/Zendure-HA-zenSDK) diende als inspiratie voor deze native Python-integratie.

Deze integratie is gratis voor persoonlijk, niet-commercieel gebruik. Zie [LICENSE](LICENSE).
