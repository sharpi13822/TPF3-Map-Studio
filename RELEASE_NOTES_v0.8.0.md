# TPF3 Map Studio v0.8.0

## Deutsch

### Behoben

- **Exportieren dauerte mehrere Minuten**, bis der Speichern-Dialog kam, wenn getrennte Netzlaufwerke verbunden waren. Das Studio sucht den heightmaps-Ordner von TPF3 jetzt zuerst über den Steam-Pfad aus der Registry und durchsucht danach nur noch lokale Laufwerke, keine Netz- und CD-Laufwerke mehr. Der gefundene Ordner wird für die Sitzung gemerkt, auch Städte-, Industrie- und Biome-Export profitieren davon. Danke an TMR für den Hinweis.

### Geändert

- **Baumgrenze im Biome-Dialog wirkt jetzt wirklich.** Beim Heightmap-Import setzt TPF3 Bäume nach eigenen Regeln: in Biom 1 immer, in Biom 2 ab etwa 30 m Höhe, in Biom 3 zwischen etwa 2 und 310 m. Biom 0 und Biom 4 bleiben frei. Bisher ersetzte die Baumgrenze nur Biom 1, und das Ersatzbiom 2 bekam oben trotzdem Wald. Jetzt werden oberhalb der Grenze Biom 1, 2 und 3 ersetzt, Ersatzbiom ist standardmäßig Biom 4 (wahlweise Biom 0). Geprüft für gemäßigtes Klima. Danke an TMR fürs Testen.

### Download

`TPF3-Map-Studio-v0.8.0-win64.zip` entpacken und `TPF3-Map-Studio.exe` starten.

SHA-256: `0121206fae0331c1f2acb1cb2fd3cc4f6af2e56053d681dcf6eed20c91c11b76`

Das Studio ist kostenlos. Wer mag, kann mir einen Kaffee spendieren: https://paypal.me/PEttelt

## English

### Fixed

- **Exporting took several minutes** until the save dialog appeared when disconnected network drives were mapped. The Studio now looks for the TPF3 heightmaps folder via the Steam path from the registry first and then only searches local drives, no network or CD drives anymore. The folder found is remembered for the session, which also speeds up the town, industry and biome exports. Thanks to TMR for the report.

### Changed

- **The tree line in the biome dialog now really works.** When importing a heightmap, TPF3 places trees by its own rules: always in biome 1, in biome 2 from about 30 m height, in biome 3 between about 2 and 310 m. Biome 0 and biome 4 stay free. Until now the tree line only replaced biome 1, and the replacement biome 2 still got forest up high. Now biomes 1, 2 and 3 are replaced above the line, the replacement biome is biome 4 by default (or biome 0). Checked for the temperate climate. Thanks to TMR for testing.

### Download

Unzip `TPF3-Map-Studio-v0.8.0-win64.zip` and start `TPF3-Map-Studio.exe`.

SHA-256: `0121206fae0331c1f2acb1cb2fd3cc4f6af2e56053d681dcf6eed20c91c11b76`

The Studio is free. If you like, you can buy me a coffee: https://paypal.me/PEttelt
