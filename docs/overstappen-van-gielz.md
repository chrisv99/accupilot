# Overstappen van Gielz

Voor wie nu het pakket [Zendure-HA-zenSDK van Gielz](https://github.com/Gielz1986/Zendure-HA-zenSDK) gebruikt. Installeer de integratie eerst volgens de [handleiding](handleiding.md), maar laat *Sturing* uit.

**De belangrijkste regel:** laat nooit twee dingen tegelijk sturen. Zet de automatisering van Gielz uit vóór je *Sturing* aanzet, en zet *Sturing* uit vóór je Gielz weer aanzet.

Vul bij het installeren als beginstand de standen in van `sensor.zendure_2400_ac_energie_import` (geladen) en `sensor.zendure_2400_ac_energie_export` (ontladen).

## 1. Instellingen overnemen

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

## 2. Meelezen

Laat Gielz sturen en zet in de integratie dezelfde modus, meestal *Nul op de meter*. Kijk een paar dagen mee:

- *Berekend vermogen* is wat de integratie zou doen, *Vermogen* is wat de batterij doet. Bij Nul op de meter horen die dicht bij elkaar te liggen. Onder de stopgrens wijken ze bewust af.
- In de log staat **(meelezen)** voor elke regel.
- *Let op* boven aan het dashboard hoort weg te blijven.
- *Geladen* en *Ontladen* horen even hard te stijgen als bij Gielz.

## 3. Overstappen

Kies een moment waarop je erbij bent.

1. Gebruik je de batterijstrategie, zet die dan eerst uit. Versie 0.x stuurt Gielz aan en werkt niet met deze integratie.
2. Zet de automatisering *Zendure zenSDK (Gielz)* uit. Staan er nog andere automatiseringen die de batterij sturen, bijvoorbeeld een die ontladen stopt op het minimum, zet die ook uit.
3. Zet de modus in de integratie op **Standby**.
4. Zet de tellers gelijk: **Ontwikkelhulpmiddelen (Tools) → Acties → Zendure Integratie: Tellerstanden instellen**, met de actuele standen van Gielz.
5. Zet **Sturing** aan.
6. Doe de [tests](handleiding.md#6-testen-op-de-batterij) en kies daarna je modus.
7. Vervang in het energiedashboard de twee tellers van Gielz door `sensor.zendure_integratie_energie_import` en `…_energie_export`. Doe dit pas na stap 4, anders telt het gelijkzetten als verbruik.

Laat het YAML-bestand van Gielz staan zolang je wilt kunnen terugvallen. De sensoren van Gielz blijven dan gewoon meelopen. De oude geschiedenis blijft onder de oude namen staan.

## 4. Terug naar Gielz

1. Zet **Sturing** uit. De batterij gaat naar 0 W.
2. Zet de automatisering van Gielz aan en kies daar je modus.

De integratie leest daarna weer alleen mee.
