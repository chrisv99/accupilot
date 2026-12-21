# Accupilot

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/accupilot/brand/dark_logo.png">
  <img src="custom_components/accupilot/brand/logo.png" alt="Logo van Accupilot" height="96">
</picture>

Home Assistant-integratie die een Zendure-thuisbatterij lokaal aanstuurt, zonder cloud. Accupilot is een eigen project en hoort niet bij Zendure.

> **Versie 0.2 is een testversie.** Alle modi zijn kort getest op één echte SolarFlow 4000 MixAC+. Nog niet op een echte batterij getest: laden op zonne-overschot, de fasebewaking, noodstroom, PV-teruglevering, opdrachten van buitenaf en kalibreren. Begin met meelezen en volg de [handleiding](docs/handleiding.md).

Gemaakt voor een SolarFlow 4000 MixAC+ met één omvormer en één accu. Andere modellen met de lokale Zendure-API werken misschien ook, maar dat is niet getest.

## Wat doet de integratie

| Modus | Werking |
|---|---|
| Standby | De batterij doet niets. |
| Handmatig | Vast vermogen: positief laadt, negatief ontlaadt. |
| Nul op de meter | Laadt met zonne-overschot en ontlaadt naar het huis. |
| Alleen laden / Alleen ontladen | Als Nul op de meter, maar in één richting. |
| Snel laden / Snel ontladen | Vol vermogen, met eigen grenzen. |

- **Sturing aan of uit.** Met de schakelaar *Sturing* uit leest de integratie alleen mee. Je ziet dan wat ze zou doen, zonder dat er iets naar de batterij gaat.
- **Stopgrens.** Wordt het vermogen te laag om nog zuinig te zijn, dan stopt de batterij na een korte vertraging. Instelbaar voor laden en ontladen.
- **Fasebewaking.** Met een stroomsensor van je P1-meter blijft de fase van de batterij onder je maximum, bij laden en ontladen.
- **Veilig bij storingen.** Zonder bruikbare P1-meting stopt Nul op de meter. Bij het afsluiten van Home Assistant gaat de batterij naar 0 W.
- **RAM en Flash.** Tijdens het regelen staat de batterij in RAM. Na een instelbare tijd stilstand gaat hij terug naar Flash, want in RAM verbruikt hij meer.
- **Log.** Elke start, stop en ingreep staat met de reden in het logboek.

Alle entiteiten beginnen met `accupilot_`, bijvoorbeeld `sensor.accupilot_laadpercentage`.

## Installeren

Nodig: Home Assistant 2026.10 of nieuwer, een P1-meter met actueel vermogen en een batterij met de lokale API aan.

1. Voeg `https://github.com/chrisv99/accupilot` toe als eigen repository in de Marketplace (voorheen HACS), categorie *Integratie*, en installeer *Accupilot*.
2. Herstart Home Assistant.
3. Ga naar **Instellingen → Apparaten & diensten → Integratie toevoegen** en kies *Accupilot*.

De [handleiding](docs/handleiding.md) beschrijft alle stappen. Gebruik je nu het pakket van Gielz, lees dan ook [Overstappen van Gielz](docs/overstappen-van-gielz.md).

## Tests

```bash
pip install -r requirements_test.txt
pytest
```

De rekenregels staan in `custom_components/accupilot/kern` en gebruiken niets van Home Assistant. Daardoor zijn ze los te testen.

## Herkomst en licentie

De meetwaarden komen uit de lokale API van Zendure. De code is nieuw geschreven, met [Zendure-HA-zenSDK van Gielz](https://github.com/Gielz1986/Zendure-HA-zenSDK), Copyright (c) 2026 Michiel Hofker, als uitgangspunt. Daaruit komen:

- de opzet van Nul op de meter: de marges, de start op 75% en de start vanuit stilstand;
- de tabel van accutype naar capaciteit, de grenzen voor celbalans en wifisignaal, en de betekenis van enkele codes.

Aangepast of nieuw zijn onder meer de vaste regellus, de stopgrenzen, de fasebewaking, de beveiligingen en de namen. De licentie van Gielz staat in [LICENSE-Gielz](LICENSE-Gielz).

Deze integratie is gratis voor persoonlijk, niet-commercieel gebruik. Zie [LICENSE](LICENSE). Dit project hoort niet bij Zendure.
