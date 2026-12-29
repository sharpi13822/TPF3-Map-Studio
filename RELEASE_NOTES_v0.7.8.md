# TPF3 Map Studio v0.7.8

## Deutsch

### Neu

- **Gewässer auswählen**: Im Heightmap-Dialog gibt es im Abschnitt Wasser zwei neue Einstellungen.
  - **„Bäche (stream) einbeziehen“**: Ohne Haken zählen nur Flüsse und Kanäle als Wasserlauf. Bäche, Gräben und Rinnsale werden nicht mehr eingetieft.
  - **„Nur Gewässer mit diesem Namen“**: Mehrere Namen mit Komma trennen, z. B. „Donau, Kamp, Traisen, Neusiedler See, Stausee“. Dann zählen nur Flüsse, Seen und Stauseen, deren OSM-Name einen dieser Begriffe enthält. Unbenannte Flussflächen bleiben, wenn sie einen ausgewählten Fluss berühren. Leer heißt wie bisher: alle.
  - Beides wirkt beim Bau der Heightmap. Die geladenen OSM-Daten bleiben, du musst nichts neu herunterladen. Die Werte werden im Projekt gespeichert.
- **Eigene Overpass-Server**: Unter Werkzeuge → Overpass-Server… kannst du eigene Server eintragen, z. B. einen bezahlten Zugang. Sie werden vor den freien Servern gefragt, wahlweise ausschließlich. Für eigene Server sind bis zu 8 gleichzeitige Anfragen möglich, die freien Server bekommen weiter höchstens zwei. Der Kachel-Cache bleibt erhalten.

Danke an TMR für beide Anregungen.

### Download

`TPF3-Map-Studio-v0.7.8-win64.zip` entpacken und `TPF3-Map-Studio.exe` starten.

SHA-256: `ee1fdc3bed5878f9c47e92cf1183207e3c8e659d9637d4960fe40a395093975d`

Das Studio ist kostenlos. Wer mag, kann mir einen Kaffee spendieren: https://paypal.me/PEttelt

## English

### New

- **Choose water bodies**: The water section of the heightmap dialog has two new settings.
  - **"Include streams"**: When unchecked, only rivers and canals count as watercourses. Streams, ditches and trickles are no longer carved in.
  - **"Only water bodies with this name"**: Separate several names with commas, e.g. "Donau, Kamp, Traisen, Neusiedler See, Stausee". Only rivers, lakes and reservoirs whose OSM name contains one of these terms count. Unnamed river areas stay if they touch a selected river. Empty means all, as before.
  - Both work when the heightmap is built. The loaded OSM data stay, nothing needs to be downloaded again. The values are saved in the project.
- **Own Overpass servers**: Under Tools → Overpass servers… you can add your own servers, e.g. a paid access. They are asked before the free servers, optionally exclusively. Own servers allow up to 8 parallel requests, the free servers still get two at most. The tile cache is kept.

Thanks to TMR for both suggestions.

### Download

Unzip `TPF3-Map-Studio-v0.7.8-win64.zip` and start `TPF3-Map-Studio.exe`.

SHA-256: `ee1fdc3bed5878f9c47e92cf1183207e3c8e659d9637d4960fe40a395093975d`

The Studio is free. If you like, you can buy me a coffee: https://paypal.me/PEttelt
