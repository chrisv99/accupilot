# Wijzigingen

## 0.3.6 (27 december 2026)

- *Fase zit vol* komt niet meer in de log als Accupilot alleen wacht op een nieuwe fasemeting, bijvoorbeeld vlak na een herstart. De bewaking zelf is niet veranderd

## 0.3.5 (27 december 2026)

- *Fase zit vol* komt alleen nog in de log als de fase de batterij echt afremt. Neemt een bijna volle batterij zelf al minder op, dan blijft de melding weg. De bewaking zelf is niet veranderd

## 0.3.4 (26 december 2026)

- Liep er voor een herstart een opdracht, dan wacht de batterij daarna hooguit 60 seconden stil op een nieuwe. Zo volgt hij niet eerst kort de gekozen modus
- De log noemt bij *Alleen laden* en *Alleen ontladen* de echte modus als reden, niet meer nul op de meter

## 0.3.3 (26 december 2026)

- Dashboard: het pictogram van *Sinds kalibratie* wordt rood vanaf 22 dagen

## 0.3.2 (26 december 2026)

- Tijdens het kalibreren meldt de log geen start of stop meer die alleen berekend is en niet gestuurd

## 0.3.1 (24 december 2026)

- De grafieken lopen door als er even geen data is: ze tonen dan de laatst bekende waarde

## 0.3.0 (24 december 2026)

- Het dashboard zit in de integratie: kies bij **Dashboard toevoegen** onder *Community-dashboards* **Accupilot**. Het werkt mee met elke nieuwe versie.
- Het dashboardbestand is verhuisd naar `custom_components/accupilot/dashboard.yaml`.

## 0.2.7 (24 december 2026)

- Het dashboard heeft alleen nog **echarts-card** nodig; apexcharts-card is vervallen. De grafieken *Live* en *Hele dag* zijn omgezet, met de legenda onder de grafiek en zonder de dekking die meeliep met het vermogen.
- *Laadpercentage (7 dagen)* staat onderaan het dashboard, over de volle breedte en in dezelfde stijl als de andere grafieken.
- Het logo heeft turkooise tekst en is nu ook op een donkere achtergrond leesbaar.
- De README is herschreven: eerst installeren, met de eisen aan de sensoren, daarna de functies, externe aansturing, veiligheidsfuncties en schermafbeeldingen.

## 0.2.6 (22 december 2026)

- *Nul op de meter*: zakt het laden of ontladen naar 0 W, dan begint het pas weer boven de startgrens. Eerst ging het binnen de stopvertraging verder met soms maar een paar watt, met een melding als *Laden gestart met 7 W*.

## 0.2.5 (21 december 2026)

- *Bijladen* hoort nu bij het minimale laadpercentage: het begint 3% onder het minimum (instelbaar met *Starten na daling*) en stopt op het minimum. Eerst stopte het 2% boven een vaste grens, waardoor de batterij kon blijven afwisselen tussen bijladen en ontladen. De instelling *Bijladen onder* vervalt.
- De *Wisselvertraging* is bij een nieuwe installatie 60 seconden in plaats van 10. Een bestaande instelling verandert niet.

## 0.2.4 (21 december 2026)

- Accupilot heeft een eigen logo, ook te zien in Home Assistant.

## 0.2.3 (21 december 2026)

- *Rendement ontladen 24 uur* telt het eigen verbruik van de batterij in rust niet meer mee. Op dagen met weinig ontladen was het rendement daardoor veel te laag. Na het bijwerken duurt het hooguit 24 uur voordat de oude metingen eruit zijn.
- Dashboard: *Max. laden* en *Max. ontladen* staan niet meer op de hoofdpagina, alleen nog bij de instellingen.

## 0.2.2 (20 december 2026)

- De reden bij *Berekend vermogen*, bij *Opdracht* en in *Regeldetails* begint met een hoofdletter.

## 0.2.1 (20 december 2026)

- Kalibreert de batterij, dan stuurt Accupilot niets en laat de batterij haar gang gaan. Daarna neemt hij het weer over. Beide staan in de log.
- Dashboard: de toestand bovenaan opent het detailvenster en er is een tegel *Kalibreren*.

## 0.2.0 (20 december 2026)

- Nieuwe naam: **Accupilot**. De integratie heette eerst Zendure Integratie; met een eigen naam is duidelijk dat ze niet van Zendure is.
- Domein, acties en alle entiteiten beginnen nu met `accupilot`, bijvoorbeeld `sensor.accupilot_laadpercentage` en `accupilot.geef_opdracht`.
- De repository heet nu `chrisv99/accupilot`. Het oude adres stuurt door.
- Overstappen van 0.1: verwijder de oude integratie, installeer Accupilot en stel alles opnieuw in. Zie [overstappen van 0.1](docs/overstappen-van-0.1.md).

## 0.1.4 (20 december 2026)

- Nieuw: schakelaar *Externe opdrachten*, standaard aan. Uit stopt een lopende opdracht en negeert nieuwe, tot je hem weer aanzet.
- Kies je zelf een modus terwijl er een opdracht loopt, dan gaat die schakelaar vanzelf uit.

## 0.1.3 (20 december 2026)

- De sensoren *Nul import* en *Nul import vandaag* zijn vervallen en worden bij het bijwerken opgeruimd.
- *Vermogen import* en *Vermogen export* zijn vervallen: *Vermogen* toont hetzelfde, met plus voor laden en min voor ontladen. De tellers *Energie import* en *Energie export* blijven.
- *Reden* begint met een hoofdletter.

## 0.1.2 (20 december 2026)

- Nieuw: schakelaar *Uitgebreide log*, standaard aan. Elke bijstelling van het vermogen staat dan in de log.
- Een gemiste uitlezing of een gemist commando wordt stil opgevangen. Pas na drie keer achter elkaar volgt een melding. De sensoren houden tot dan hun laatste waarde.
- Stoppen en instellingen van de batterij wijzigen wordt tot drie keer geprobeerd.

## 0.1.1 (20 december 2026)

- Teksten in de integratie, het dashboard en de handleiding zijn algemener gemaakt.
- Overstappen van Gielz staat nu in een eigen bestand.
- De herkomst in de README is preciezer beschreven.

Aan de werking is niets veranderd.

## 0.1.0 (20 december 2026)

Eerste versie, bedoeld om te testen.

- Modi: Standby, Handmatig, Nul op de meter, Alleen laden, Alleen ontladen, Snel laden en Snel ontladen.
- Schakelaar *Sturing*: uit betekent alleen meelezen.
- Stopgrens en stopvertraging, apart voor laden en ontladen.
- Eigen vermogens voor snel laden en snel ontladen.
- Bewaking van de fasestroom in alle modi, bij laden en ontladen.
- Terug naar Flash na een instelbare tijd stilstand.
- Tellers met een eigen beginstand, rendement en log.
- Acties waarmee een strategie tijdelijk een opdracht kan geven.
- Dashboard en handleiding.

Nog niet getest op een echte batterij. De PV-poort is nog niet te schakelen.
