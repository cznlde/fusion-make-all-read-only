# Make All Read-Only voor Autodesk Fusion op macOS

## Installeren

1. Pak de ZIP uit. Laat `MakeAllReadOnly.py` en `MakeAllReadOnly.manifest` samen in de map `MakeAllReadOnly`.
2. Stop een eventueel draaiende oudere versie via **Scripts and Add-Ins → Add-Ins → Stop**. Open in Finder **Ga → Ga naar map** (`⇧⌘G`) en plak:
   ```text
   ~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns
   ```
3. Kopieer de map `MakeAllReadOnly` naar `AddIns`. Als Fusion de map op jouw installatie elders beheert, kies in **Scripts and Add-Ins → Add-Ins** de optie om een add-in toe te voegen en selecteer de uitgepakte map.
4. Start Fusion opnieuw of kies **Run** bij de add-in. Het manifest zet **Run on Startup** standaard aan. Controleer in het tabblad **Add-Ins** of deze optie is aangevinkt.
5. Open **Design → Utilities**. Kies het slotpictogram in het eigen paneel **Read-Only**. De bestaande menu-ingang blijft beschikbaar.

[Installatiehandleiding van Autodesk](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html)

## Gedrag

- Werkt met de lijst **Editable** van Fusion for Personal Use, over de projecten heen die Fusion in die lijst opneemt. De batch verwerkt één bestand tegelijk.
- Een bestaand document met niet-opgeslagen wijzigingen wordt overgeslagen en blijft open. Een nieuw document dat nog nooit is opgeslagen valt buiten de Editable-lijst.
- Oorspronkelijk geopende tabbladen blijven open. Bij normale afronding activeert de add-in zo mogelijk het oorspronkelijke tabblad opnieuw.
- De add-in sluit een door hem geopend tabblad alleen als het document ongewijzigd is, de bestandsstatus Read-Only aangeeft en het bestand uit de Editable-lijst is verdwenen.
- Als Fusion de status binnen 15 seconden niet bevestigt, breekt de add-in de batch af en blijft het betrokken tabblad open. Het rapport toont de uitkomst per bestand en, indien beschikbaar, het resterende aantal Editable-bestanden.
- Automatisch laden registreert alleen de knop. De batch start via de knop. Bij afsluiten wordt geen batch gestart.

## Verificatie

Het interne commando `ActiveDocumentDeactivateCommand` werkte in de eerdere Fusion-consoletest. Autodesk documenteert dit commando niet als publieke API. Deze add-in is lokaal gecontroleerd op Python-syntaxis, manifest, ZIP-structuur en batchgedrag met gesimuleerde Fusion-objecten. Latere tests in Fusion bevestigden dat de batch bestanden Read-Only maakt, zelf geopende tabbladen sluit en documenten met niet-opgeslagen wijzigingen overslaat. Het slotpictogram is zichtbaar in het Add-Ins-menu. De weergave van het eigen werkbalkpaneel in versie 1.2.2 is nog niet in Fusion gecontroleerd.

Voor een eerste controle in Fusion kun je drie Editable-testbestanden gebruiken. Laat er één gesloten, open er één zonder wijzigingen en laat bij het derde een wijziging onopgeslagen. Verwacht na een klik twee Read-Only-resultaten en één overgeslagen bestand. Alleen het eerder gesloten bestand hoort automatisch te sluiten.
