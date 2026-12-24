# Overstappen van Zendure Integratie 0.1

Versie 0.2 heeft een nieuwe naam: Accupilot. Home Assistant ziet dat als een andere integratie. Je installeert hem daarom opnieuw. Doe dit terwijl de integratie alleen meeleest, met *Sturing* uit.

1. Noteer je instellingen. Ze gaan niet mee.
2. Zet *Sturing* uit als die aan staat.
3. Verwijder de integratie: **Instellingen → Apparaten & diensten → Zendure Integratie → ⋮ → Verwijderen**.
4. Verwijder in de Marketplace *Zendure Integratie* en de eigen repository `chrisv99/zendure-integratie`.
5. Voeg `https://github.com/chrisv99/accupilot` toe als eigen repository, categorie *Integratie*, en installeer *Accupilot*.
6. Herstart Home Assistant en voeg *Accupilot* toe, met dezelfde sensoren. Vul als beginstand de tellers in van je huidige pakket.
7. Zet je instellingen terug op het tabblad *Instellingen* van het dashboard.
8. Vervang je dashboard door [de nieuwe dashboardcode](../custom_components/accupilot/dashboard.yaml).
9. Pas automatiseringen en templates aan: `zendure_integratie` wordt overal `accupilot`.

De geschiedenis van de oude entiteiten blijft onder de oude namen bewaard, maar loopt niet door.
