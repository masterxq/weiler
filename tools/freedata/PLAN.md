# Umsetzungsplan: freie Spielwelt für Weiler ("Spandorf")

## 0. Kurzfassung

- **Format:** Die freien Daten bekommen dasselbe Ordner-Layout wie der Spielordner der Gold Edition (`DATA/...`, `GFX/...`) und dieselben Containerformate (LST, BOB, DAT/IDX, BBM, LBM, WLD). Gemappt wird der Ordner als `<RTTR_GAME>`. Damit laufen Loader, `GameLoader`, `fillCaches`, die Weltbeschreibung (`RTTR/gamedata/world/*.lua`) und `weiler-headless` ohne Änderung an RTTR.
- **Pipeline:** Python-Generatoren (nur PIL und numpy) erzeugen 8-Bit-BMPs mit eigener Palette, benannt nach der RTTR-Ordnerkonvention `<nr>.<typ>.nx<..>.ny<..>.bmp`. Daraus baut ein C++-Werkzeug `weiler-datatool` (gegen libsiedler2 und s25Main gelinkt) die Archive. Das passiert zur Build-Zeit; generierte Dateien werden nicht eingecheckt.
- **Vollständigkeit vor Schönheit:** Ein Inventar-Werkzeug zieht aus den Originaldaten nur Strukturdaten (Index, Typ, Größe, Anker, sichtbare Bounding-Box, Frame- und Overlay-Zahlen) in ein eingechecktes JSON. Ein Platzhalter-Generator deckt danach jeden Index ab, und jedes weitere Grafik-AP ersetzt nur Platzhalter. So bleibt der Build nach jedem AP grün und das Spiel ab AP3 lauffähig.
- **Theme "Spandorf":** eine lebendige Holzspielzeug-Welt im Stil gedrechselter Volkskunst. Kegelfiguren, Bauklotzhäuser, Spanbäume, Rolltiere, Filz- und Lackgründe. Das lässt sich mit einfachen Primitiven prozedural bauen, ist auf kleinen Bildschirmen gut lesbar und rechtfertigt starke Vereinfachung: Kegelfiguren brauchen keine Beine, Laufen ist Hüpfen und Wippen.
- **Ketten unverändert:** Waren, Gebäude, Berufe, Mengen und Zeiten werden 1:1 über die Enums abgebildet. Umbenannt werden nur die Anzeigenamen (Tabelle in 2.5).
- **Nur ein Volksbild:** Die freie Version zeichnet nur das römische Layout, weil alle Versatztabellen pro Volk verschieden sind. Die anderen drei Völker und die Wintervarianten sind Kopien, damit fremde Spielstände nicht abstürzen.

**Kennzeichnung:** [A#] = von mir gesetzte, begründete Annahme. "ungeprüft" = im Code nicht verifiziert.

---

## 1. Bestandsaufnahme

### 1.1 Was der Loader und Weiler tatsächlich laden (im Code verifiziert)

| Stelle | Datei / Archiv (`<RTTR_GAME>`-relativ) | Bemerkung |
|---|---|---|
| `DataPaths::isGameData` (`src/engine/DataPaths.cpp`, `requiredFiles`) | `DATA/RESOURCE.DAT`, `DATA/IO/IO.DAT`, `DATA/BOBS/JOBS.BOB`, `DATA/SOUNDDAT/SOUND.LST`, `GFX/PALETTE/PAL5.BBM`, `DATA/MBOB/ROM_Z.LST` | Muss als reguläre Datei existieren (`is_regular_file`), Ordner reichen nicht |
| `Loader::loadFilesAtStart` (`third_party/rttr/libs/s25main/Loader.cpp`) | `PAL5/PAL6/PAL7/PALETTI0/PALETTI1/PALETTI8.BBM`, `colors` (RTTR-Asset `assets/base/colors.act`, bleibt), `RESOURCE.DAT`, `IO.DAT`, `SOUND.LST` | Schlägt eins fehl, liefert `ensureStartFilesLoaded()` false und der Datendialog erscheint |
| `Loader::loadSounds` + `convertSounds` + `RTTR/sound.scs` | `SOUND.LST` | An allen 53 Indizes aus `sound.scs` (51 bis 114, mit Lücken) muss eine **Mono-WAV** liegen, sonst Exception. [AP1-Korrektur] Die Abtastrate im Header wird je Index auf den Wert aus `sound.scs` gesetzt (meist 11025 Hz, aber 78/94: 6000, 104: 6500, 105: 10025, 82/107/110: 9000) |
| `Loader::loadFilesAtGame` | `CBOB/ROM_BOBS.LST`, `BOBS/CARRIER.BOB`, `BOBS/JOBS.BOB`, `BOBS/BOAT.LST`, `BOOT_Z.LST`, `MIS0BOBS..MIS5BOBS.LST`, je benutztem Volk `MBOB/<ROM/VIK/AFR/JAP>_Z.LST` + `_ICON.LST` (Winter: `W<..>_Z.LST`), Map-Grafik `MAP_<0/1/2>_Z.LST` (aus `mapGfx` in `greenland/wasteland/winterworld.lua`) | Addon-Grafiken werden nur bei aktivem Addon geladen, Weiler lässt sie aus |
| `GameLoader::loadTextures` + `TerrainLayer::init` (`src/app/gfx/TerrainLayer.cpp`) | `GFX/TEXTURES/TEX5.LBM` (Grünland), `TEX6`, `TEX7` | Terrain, Kanten und Straßen liegen in einem 256x256-Atlas. Positionen stehen in den Welt-Lua-Dateien (GPL, nicht im Original) |
| `SpriteAtlas::preloadGameSprites` (`src/app/gfx/SpriteAtlas.cpp`) | alle Caches, `getMapArchive()`, `rom_bobs`, `boot_z`, `jobs`, `carrier`, Volks-Icons, Volksbilder `250+5*type(+1)`, `450/451/455/456`, `500+5*i` | |
| Weiler-UI (`EconomySheets.cpp`, `Sheets.cpp`, `Hud.cpp`) | Waren-Icons `MAP_0_Z 2250+ware`, Berufs-Icons `2300+job`, Gebäude-Icons `<NAT>_ICON.LST`, Gebäudebild `250+5*type`, Missionsbild `io[helpImage]` | Die Icons sind die sichtbarsten Grafiken in der UI |
| `scanMaps` (`src/app/menu/Menus.cpp`) | `DATA/MAPS4`, `MAPS3`, `MAPS2`, `WORLDS`, `<userData>/WORLDS` | |
| `MenuBackdrop::loadStep` | feste Kandidaten `DATA/MAPS4/KARTE01.WLD` u.a. | Braucht einen Fallback für die freien Karten |
| `loadCampaigns` (`src/engine/Campaign.cpp`) | nur `<RTTR_RTTR>/campaigns` | Kampagnen, deren Karten fehlen, fallen automatisch weg (`complete=false`) |

### 1.2 Mengengerüst (Strukturzählung aus `/home/masterq/Projekte/weiler-intern/spieldaten/S2`)

| Archiv | Einträge belegt / Größe | Typen | Inhalt (Rolle, aus Code-Referenzen) |
|---|---|---|---|
| `DATA/MAP_0_Z.LST` | 1124 von 3200 (inkl. Palette an Index 0) | 767 RLE, 309 Shadow, 47 Player, 1 Palette | Bäume `200+t*15+f` (9 Typen x 15) und Schatten `350+..`; Granit `516+..`/`616+..`; Getreide `532+..`/`632+..`; Tiere 1600-2073 (`ANIMALCONSTS`); Esel 2000-2050; Figurenschatten 900-947; Schweine 2100-2161; Feuer 2500-2545; Rauch 692+; Warenstapel 2200+, Waren-Icons 2250+, Berufs-Icons 2300+, Eselwaren 2350+; Katapultstein 3100-3105; Grenzflaggen 3150-3169; HQ-Flagge 3162+; Tor 561/661 |
| `DATA/MAP_1_Z.LST`, `MAP_2_Z.LST` | je wie MAP_0_Z | | Ödland und Winter |
| `DATA/MBOB/ROM_Z.LST` | 240 von 550 | 108 RLE, 98 Shadow, 34 Player | 31 Gebäude je 5 Bilder (Gebäude, Schatten, Rohbau, Rohbauschatten, Tür); Flaggen `100+20*type` (+10 Schatten); Grenzstein 0/1; Baustellenschilder 450-456; 460-496; 500-535 |
| `VIK/AFR/JAP_Z.LST`, `W*_Z.LST` | ähnlich | | |
| `DATA/MBOB/ROM_ICON.LST` (x4 Völker) | 31 | RLE 32x32 | Bauring-Icons |
| `DATA/CBOB/ROM_BOBS.LST` | 1803 (0-1802 lückenlos) | Player, Höhe 10-40 px | Arbeitsanimationen (`nof*.cpp`), Kämpfe (`FIGHT_ANIMATIONS`, `HIT_SOLDIERS`, alle 4 Völker), Katapult, Geologe, Schiffbau, Bauarbeiter |
| `DATA/BOBS/JOBS.BOB` | 96 Körper, 2269 Overlays, 8928 Sprite-Links (93 bobIds) | Player | Laufende Berufe. Körper 12-16 px hoch, Overlays bis 24 px, **Breite fest 32, nx fest 16** |
| `DATA/BOBS/CARRIER.BOB` | 96 Körper, 602 Overlays, 3264 Links (34 bobIds) | Player | Träger mit Ware |
| `DATA/BOBS/BOAT.LST` | 48 | Player | Bootsträger, 6 Richtungen x 8 |
| `DATA/BOOT_Z.LST` | 42 | RLE, Shadow, Player | Schiffe, Schiffbaustellen 24-29, Post-Icon 12 |
| `DATA/MIS0..5BOBS.LST` | 23 + 23 Schatten | RLE, Shadow | Missionsdeko, HQ-Zelt (`mis0bobs` 6/7) |
| `DATA/SOUNDDAT/SOUND.LST` | 55 Sounds | | 53 Pflicht-Indizes (sound.scs) |
| `GFX/TEXTURES/TEX5/6/7.LBM` | 256x256 palettiert + 16 CRNG | | Aktiv in TEX5: CRNG 240-247 (Wasser, Archivindex 10) und 248-251 (Lava, Index 11), passend zu `palAnimIdx=10/11` in `greenland.lua`. [AP1: geprüft] Archivindex = `palAnimIdx`; TEX6: Lava an 7 (und unbenutzt an 1), Wasser an 10; TEX7 wie TEX5 |
| `GFX/PALETTE/*.BBM` | 6 | | |
| `DATA/IO/IO.DAT`+`.IDX` | 264 | | In Weiler nur Missionsbilder 234-236 und 239-250 (`MissionStatement`); Porträts und alles Übrige ungenutzt [AP1: geprüft] |
| `DATA/RESOURCE.DAT`+`.IDX` | 57 | | Von Weiler nicht gezeichnet (geladen und Pflichtdatei, kein Index wird gelesen) [AP1: geprüft] |

**Größenordnung nach Reduktion:** etwa 2.500 bis 4.000 eigenständig zu erzeugende Bilder. Alles Übrige sind Kopien, Spiegelungen und Farbvarianten.

### 1.3 Technische Randbedingungen aus dem Code (verifiziert)

1. **Palettierte Pflicht.** `ArchivItem_Bitmap_Player::create` sucht bei BGRA-Quellen jede Farbe exakt in der Palette (`palette->lookup(clr)`, wirft sonst). `Loader::extractTexture` und `extractAnimatedTexture` arbeiten mit `PixelBufferPaletted`. **Darum ist alles 8-Bit mit eigener PAL5.**
   - Spielerfarbe = Indizes 128-131.
   - Wasser- und Lava-Zyklus = 240-247 und 248-251; das Tor (`fillCaches`, Bild 561) zyklisiert ebenfalls 248-251.
   - Transparenz = `TRANSPARENT_COLOR (255,0,143)`, per Konvention auf Index 254.
2. **Schatten sind binär.** `glSmartBitmap::drawTo` zeichnet jedes Schattenpixel mit Alpha ungleich 0 als Schwarz mit Alpha 0x40.
3. **Fehlende Writer in libsiedler2.** BOB fehlt (`ArchivItem_Bob::write` liefert `UNSUPPORTED_FORMAT`), DAT/IDX fehlt ebenfalls. Vorhanden sind LST, BBM, LBM (mit CRNG), MAP (WLD/SWD), BMP und ACT.
4. **Ordner als Archiv geht, aber nicht für BOB.** `ArchiveLoader::loadFileOrDir` lädt einen Ordner als Archiv, nur BMP, Namen über `libsiedler2::readFolderInfo`. Ein Ordner `JOBS.BOB` wird als `NestedArchive` verpackt; `getBob("jobs")` liefert dann `nullptr` und `fillCaches` wirft "jobs not found". BOB muss also binär geschrieben werden.
5. **BOB-Format** (`ArchivItem_Bob.cpp`): 96 Körper `[fat][dir][step]`, Overlays je Richtung in einem eigenen Farbblock (`raw[i % 6]`), Links `[bobId][step][fat][dir]` mit `nyOffset`, Breite 32, nx 16, Höhe und ny je 8 Bit.
6. **Projektion.** `TR_W=56`, `TR_H=28`, `HEIGHT_FACTOR=5` (`gameData/MapConsts.h`), also 2:1-Dimetrie. [AP7-Korrektur: Das Knotengitter ist ein gleichseitiges Dreiecksgitter, wenn die Bodentiefe mit `TR_H/(TR_W·√3/2)` = 0,577 gestaucht wird (Blickwinkel 35,3°, Höhen 0,816 px je Einheit); das nutzt `freedata/iso.py`.]
7. **Volksabhängige Versätze.** Je Volk verschieden sind `DOOR_CONSTS`, `TROOPS_FLAG_OFFSET`, `BORDER_FLAG_OFFSET`, `BUILDING_SMOKE_CONSTS`, die `offsets[wpNation]` in `figures/nof*.cpp`, `FIGHT_ANIMATIONS`, `HIT_SOLDIERS` und die Volks-bobIds in `JOB_SPRITE_CONSTS`.
8. **Karten.** `rttr::mapGenerator` (s25Main) ist seedbar (`RandomUtility(uint64_t)`). `Map::createArchiv` setzt die Hafenbits mit `size.y` statt `size.x`, das ist bei nicht quadratischen Karten falsch. **Darum nur quadratische Karten.**
9. **`weiler-headless` braucht keine Grafik** (kein `LOADER`). Headless-Tests laufen in CI mit freien Karten.
10. **`ensureStartFilesLoaded()`** (`src/app/game/GameScreen.cpp`) hat ein statisches Flag; Umschalten braucht einen Reload-Pfad.
11. **Namen.** `src/engine/Names.cpp` hat feste deutsche Arrays. Kernmeldungen laufen über gettext (`rttr-de.mo` = msgcat `weiler-de.po` vor `rttr-de.po`). Feste Namen stehen auch in `Tutorial.cpp` und `EconomySheets.cpp` (Zeile ~137) sowie im Hauptmenü ("Benötigt die Daten der Gold Edition", `Menus.cpp:632`).
12. **Kampagnen.** `CampaignDescription` erlaubt `mapFolder=""`, d.h. Karten und Lua liegen neben `campaign.lua`.

### 1.4 Pflicht vs. Reduktion

**Pflicht, damit nichts abstürzt:** Jeder Index, den das Original belegt, ist belegt und hat **denselben BobType** (Player/RLE/Shadow/Bitmap/Palette/PaletteAnim/Sound). Außerdem:
- BOB-Dateien mit 96 Körpern und `bobIds*96` Links auf gültige Overlays;
- Mono-WAVs an den `sound.scs`-Indizes;
- LBM 256x256 palettiert mit PaletteAnim an den in den Welt-Lua-Dateien referenzierten Indizes;
- alle 6 Paletten;
- IO/RESOURCE nicht leer;
- alle 4 Völker, Winterdateien und MAP_1/2_Z bzw. TEX6/7 vorhanden.

Die Regel "Index-Menge des Originals" deckt zugleich Original-Karten und Original-Spielstände ab, die im freien Modus geladen werden (z.B. `mis?bobs`-Deko über `noStaticObject`).

**Reduktion:**
- **Völker:** Nur das römische Layout wird generiert. VIK/AFR/JAP und `W*_Z` sind zunächst Kopien; Winter später optional mit Schneedächern.
- **Kämpfe:** ein Volk generieren, die Indexbereiche der anderen drei Völker per Kopierregel füllen. Die fünf Ränge sind Farbvarianten des Helmbuschs. [AP1-Korrektur] Die Bereiche der Völker sind nicht 1:1 deckungsgleich (andere Frame-Zahlen und Wiederholungen); die Kopierregel ist deshalb eine Code-Tabelle (`"table": "fights"` in `roles.json`, Paare aus `FIGHT_ANIMATIONS`/`HIT_SOLDIERS`). `Loader::fillCaches` fällt nur für nicht native Völker auf die Römer zurück, die Kopien sind also nötig.
- **Richtungen:** 3 von 6 rendern, die anderen per Spiegelung (W↔E, NW↔NE, SW↔SE). Licht kommt von oben, damit Spiegeln nicht auffällt.
- **Frames:** 8 Laufschritte = 4 eigenständige Posen, wiederholt. Baum-Wind 4 Posen, Wachstum durch Skalierung.
- **BOB-Overlays:** 1 Overlay je (Beruf, Richtung, dick/dünn), das Wippen läuft über `nyOffset`, statt 2269 Einzelbilder. Träger: 1 Overlay je (Ware, Richtung). [AP12-Korrektur: `nyOffset` bleibt 0, weil das Spiel ihn in seinen zwei Zeichenwegen mit verschiedenem Vorzeichen anwendet (`glSmartBitmap`: nach unten, `glArchivItem_Bob::draw`: nach oben); das Hüpfen läuft über das `ny` der Overlays (gleiche Zeilen speichert der Writer einmal). 3 Bilder je (Beruf, Richtung, dick/dünn) für Armschwung/Wippen.]
- **Waren:** ein Modell je Ware, gerendert als Icon (2250+), Stapel (2200+) und Esellast (2350+).
- **Landschaften:** `MAP_1/2_Z` anfangs Kopie von MAP_0_Z. `TEX6/TEX7` sind Material-Umfärbungen desselben Generators (Kork/Sand, Watte/Wolle).
- **IO/RESOURCE:** Platzhalter.
- **Große Leinwände:** Die 320x200-Einträge (z.B. MAP_0_Z 740-747, 3100-3169; ROM_Z 180-187) bekommen eine knappe Leinwand mit gleicher Ankerlogik. Der Packer schneidet transparente Ränder ab und korrigiert nx/ny.

---

## 2. Theme-Konzept "Spandorf" [A1: Name frei wählbar, eine Konstante plus `FREEDATA.INI`]

### 2.1 Idee
Ein Dorf aus bemaltem Holzspielzeug auf einem Tischgelände aus Filz, Kork und Lack.
- Siedler sind gedrechselte Kegelfiguren mit Kugelkopf.
- Häuser sind Bauklötze mit Satteldach.
- Bäume sind Spanbäume und Kegelstapel.
- Tiere sind Rolltiere.
- Soldaten sind Holzsoldaten mit farbigem Helmbusch je Rang.
- Schiffe sind Spielzeugboote.

**Warum stimmig:** Ein Aufbauspiel ist ein lebendiges Diorama. Das Material Holz trägt die Kette sinngemäß (Fäller, Säger, Bausteine). Die Spielzeuglogik erklärt die Vereinfachung: beinlose, hüpfende Figuren, die bewusst keine Nachbildung des Original-Looks sind.

**Abgrenzung:** Keine Klemmbaustein- oder Systemfiguren-Ästhetik bekannter Marken. Vorbild ist allgemeine Volkskunst-Drechselware, gemeinfreie Formensprache.

### 2.2 Grafikstil (prozedural umsetzbar)
- **Render:** Flat-Shading aus Primitiven (Quader, Prisma, Zylinder, Kegel, Low-Poly-Kugel, Extrusion), orthographische 2:1-Projektion.
  - 4-fach überabgetastet, auf Zielgröße verkleinert und auf die Palette quantisiert, ohne Dithering bei Figuren und Icons.
  - 1 px dunkle Kontur (Tinte `#2A1E16`, je Material abgedunkelt) für Figuren, Icons, Waren und Bäume.
  - Lichtrichtung fest von oben links.
  - Schatten als projizierte Silhouette auf die Bodenebene. Die Wurfrichtung leitet AP7 aus den Schatten-Bounding-Boxen im Inventar ab (ungeprüft, welche Richtung das ist).
  - [AP7: geprüft] Schatten fallen nach rechts hinten (Nordost): Bildschirmversatz (+0,62·h, −0,46·h) für einen Punkt h px über dem Boden (Bäume 200-207/350-357, Gebäude, Figurenschatten 900-947). Die Sonne steht damit im Südwesten (~50° hoch); nicht gespiegelte Objekte werden mit dieser Sonne beleuchtet, gespiegelte (Figuren, Tiere) mit Licht von vorn oben (`iso.LIGHT_SYMMETRIC`).
- **Lesbarkeit auf dem Phone:**
  - Figuren mit übergroßem Kopf und Werkzeug.
  - Gebäude farbcodiert nach Gruppe: Holz ocker, Nahrung rot, Bergbau/Metall schiefer, Militär in Spielerfarbe mit Fahne.
    [AP10-Korrektur] Die Gebäudebilder sind im Inventar `rle` (keine Spielerschicht, das Spiel färbt sie nicht ein): Militär hat blaue Dächer, die Spielerfarbe kommt von den Wimpeln, die das Spiel an `TROOPS_FLAG_OFFSET` zeichnet (MAP_0_Z 3162+, Fahnenmast im Modell). Logistik (Vorratshaus, Hafen, Werft) grün, Stammhaus pflaumenfarben.
  - Icons mit maximal 3-4 Flächenfarben, kräftiger Kontur und eindeutiger Silhouette. [AP11: dazu ein 1 px heller Halo um die dunkle Kontur, sonst verschwinden dunkle Teile im dunklen UI-Glas]
  - Prüfmaßstab: Screenshot 1080x2400 bei `--scale 3`.
- **Terrain:**
  - Wiese: grüner Filz mit Faserrauschen.
  - Berg: grauer Stein mit Blockfugen; Schnee: weiße Wolle.
  - Wüste/Steppe: Kork und Sand; Sumpf: dunkler Filz mit Flecken.
  - Wasser: Blaulack mit Wellenstrichen über den Paletten-Zyklus 240-247; Lava: Glut-Zyklus 248-251.
  - Straßen: getupfter Pfad; Eselstraße: Bohlenweg; Bootsstraße: gestrichelt blau; Bergstraße: Stufen.
  - [AP8-Korrektur] Berg: runde graue Steine dicht an dicht statt Blockfugen (jede Kachel wiederholt sich alle 28 px, Mauerwerk wirkte wie eine Burgmauer); Bergwiese felsige Wiese; Bootsstraße hell gestrichelt mit blauem Rand (blau auf Wasser unlesbar); Ödland: Korkfilz, Schiefer, graublaues Moor; Winter: Wolle, Eis, Schiefer mit Schneekappen. Details in PROGRESS.md AP8.

### 2.3 Palette (PAL5, eigene Werte)

| Indizes | Inhalt |
|---|---|
| 0 | schwarz |
| 1-15 | Grau- und Tintentöne |
| 16-63 | Holz: Birke `#E8C99A`, Eiche `#B9874F`, Nuss `#6B4A2E` |
| 64-95 | Grün: Filz `#5E9C4A` / `#7DB55A` |
| 96-127 | Blau: Lack `#3D7FB8` |
| 128-131 | Spielerfarbe, 4 Stufen hell→dunkel, eindeutig |
| 132-159 | Rot und Orange: Dach `#C8553D` |
| 160-191 | Stein und Schiefer `#5B6770` |
| 192-207 | Haut und Farbe |
| 208-223 | Senf und Gold `#E0A93B` |
| 224-239 | Sand und Erde |
| 240-247 | Wasserzyklus [AP8: Glanz, der über die Wellenstriche läuft; die Wasserfläche selbst ist statischer Lack] |
| 248-251 | Glut- und Torzyklus |
| 252 | frei |
| 253 | Weiß `(255,255,255)` [AP2-Korrektur: Pflicht, libsiedler2 dekodiert jeden Schatten mit dem Index von Weiß (`lookup` wirft sonst); `pack` und `check` prüfen das] |
| 254 | `(255,0,143)` transparent |
| 255 | Creme `#F3E9D2` |

[AP7] Unterbereiche (Grenzen der Tabelle unverändert): 96-111 Lackblau, 112-127 Hellblau (`sky`); 160-175 Granitgrau, 176-191 Schiefer (`slate`); 200-203 Pflaume, 204-207 Türkis (zusammen `paint`). Jede Rampe dunkel → hell mit Farbtonverschiebung (Schatten violett/blau, Lichter warm). Werte in `freedata/palette.py`, Materialien in `freedata/material.py`.

Regel: **keine doppelten Farben**. `lookup` nimmt den ersten Treffer, das würde die Spielerfarbe zerstören. `weiler-datatool check` prüft das. PAL6/7 und PALETTI* sind Kopien.

### 2.4 Sounds
Holz-Klacks, Marimba, Glockenspiel, Filz-Plopps, synthetisiert mit numpy:
- Modalsynthese: gedämpfte Sinus-Teiltöne mit Holzstab-Verhältnissen 1 : 2,76 : 5,40 : 8,93, dazu ein kurzer Rausch-Transient.
- Metall: höhere Güte. Säge: moduliertes Bandrauschen. Wasser: Rauschen plus Blasen-Chirps. Vögel: FM-Chirps. Meer: Braunrauschen mit LFO (Loop).
- Ausgabe mono 16 Bit, Tiefpass unter 5 kHz, Pegel normalisiert. [AP1-Korrektur] Abtastrate je Index wie in `RTTR/sound.scs` (6000 bis 11025 Hz), weil `convertSounds` sie in den Header schreibt; 16 Bit ist ok (SDL konvertiert). Vogel- und Meeresgeräusche (87-91, 98-100) spielt Weiler derzeit nicht ab.
- Die Musik ist schon frei (eigene Kompositionen in `data/music`) und bleibt.
- [AP14] Pegel je Klasse als Lautheitsziel im Spiel (dB K200: K-gewichtet, gleitendes 200-ms-Fenster; Arbeit -24, Ereignis -23, leise -26, Umgebung -28, Vögel -30), die Datei bekommt Ziel minus Abspiellautstärke des Kerns (Tiere/Vögel 50-70, Bauarbeiter 100-160, Schaufel 200). Spitze höchstens -1 dBFS, erstes und letztes Sample 0, Tonhöhen in C-Dur-Pentatonik (passt zu den Tonarten der Musik). Messwerkzeug `tools/freedata/soundreport.py`.

### 2.5 Namensliste (1:1 über die Enums; Spiellogik unverändert)
"Bisher" = aktuelle Weiler-Namen aus `Names.cpp`. Addon-Typen (in Weiler deaktiviert) bekommen Namen nur der Vollständigkeit halber.

**Gebäude (`BuildingType`)**

| # | Enum | Bisher | Spandorf (de) | en |
|---|---|---|---|---|
| 0 | Headquarters | Hauptquartier | Stammhaus | Main House |
| 1 | Barracks | Baracke | Schilderhaus | Sentry Box |
| 2 | Guardhouse | Wachstube | Torhaus | Gatehouse |
| 4 | Watchtower | Wachturm | Wehrturm | Tower |
| 9 | Fortress | Festung | Burg | Castle |
| 10 | GraniteMine | Granitmine | Steinstollen | Stone Shaft |
| 11 | CoalMine | Kohlemine | Kohlestollen | Coal Shaft |
| 12 | IronMine | Eisenmine | Erzstollen | Ore Shaft |
| 13 | GoldMine | Goldmine | Goldstollen | Gold Shaft |
| 14 | LookoutTower | Spähturm | Ausguck | Lookout |
| 16 | Catapult | Katapult | Schleuderturm | Sling Tower |
| 17 | Woodcutter | Holzfäller | Fällerhütte | Feller's Hut |
| 18 | Fishery | Fischerei | Anglerhütte | Angler's Hut |
| 19 | Quarry | Steinbruch | Steinbruch | Quarry |
| 20 | Forester | Förster | Baumschule | Tree Nursery |
| 21 | Slaughterhouse | Schlachterei | Metzgerei | Butchery |
| 22 | Hunter | Jäger | Jagdhütte | Hunting Lodge |
| 23 | Brewery | Brauerei | Brauserei | Fizz Works |
| 24 | Armory | Schmiede | Waffenschmiede | Weaponsmith |
| 25 | Metalworks | Schlosserei | Werkzeugstube [AP5-Korrektur: "Werkstatt" ist schon ein Reiter im Bau-Menü] | Toolshop |
| 26 | Ironsmelter | Eisenschmelze | Schmelzhütte | Smeltery |
| 28 | PigFarm | Schweinezucht | Schweinestall | Pigsty |
| 29 | Storehouse | Lagerhaus | Vorratshaus [AP5-Korrektur: "Speicher" verwechselbar mit "Speichern"] | Depot |
| 31 | Mill | Mühle | Windmühle | Windmill |
| 32 | Bakery | Bäckerei | Backstube | Bakehouse |
| 33 | Sawmill | Sägewerk | Sägerei | Sawyer's |
| 34 | Mint | Münzprägerei | Talerpresse | Coin Press |
| 35 | Well | Brunnen | Brunnen | Well |
| 36 | Shipyard | Werft | Bootswerft | Boatyard |
| 37 | Farm | Bauernhof | Kornhof | Grain Farm |
| 38 | DonkeyBreeder | Eselzucht | Eselhof | Donkey Farm |
| 39 | HarborBuilding | Hafengebäude | Hafen | Harbour |
| 3/5/6/7/8/15/27 | Addons | | Abdeckerei, Weinberg, Kelterei, Tempel, Gerberei, Sattlerei, Meiler | (aus) |

**Waren (`GoodType`)**

| # | Enum | Bisher | Spandorf | en |
|---|---|---|---|---|
| 0 | Beer | Bier | Brause | Fizz |
| 1 | Tongs | Zange | Zange | Tongs |
| 2 | Hammer | Hammer | Hammer | Hammer |
| 3 | Axe | Axt | Axt | Axe |
| 4 | Saw | Säge | Säge | Saw |
| 5 | PickAxe | Spitzhacke | Hacke | Pick |
| 6 | Shovel | Schaufel | Schaufel | Shovel |
| 7 | Crucible | Schmelztiegel | Tiegel | Crucible |
| 8 | RodAndLine | Angel | Angel | Rod |
| 9 | Scythe | Sense | Sense | Scythe |
| 10 | WaterEmpty | Wasser | Eimer | Bucket |
| 11 | Water | Wasser | Wasser | Water |
| 12 | Cleaver | Beil | Hackmesser | Cleaver |
| 13 | Rollingpin | Nudelholz | Nudelholz | Rolling Pin |
| 14 | Bow | Bogen | Bogen | Bow |
| 15 | Boat | Boot | Boot | Boat |
| 16 | Sword | Schwert | Säbel | Sabre |
| 17 | Iron | Eisen | Eisen | Iron |
| 18 | Flour | Mehl | Mehl | Flour |
| 19 | Fish | Fisch | Fisch | Fish |
| 20 | Bread | Brot | Brot | Bread |
| 21/25/26/34 | Shield* | Schild | Schild | Shield |
| 22 | Wood | Holz | Stämme | Logs |
| 23 | Boards | Bretter | Bretter | Planks |
| 24 | Stones | Steine | Bausteine | Blocks |
| 27 | Grain | Getreide | Korn | Grain |
| 28 | Coins | Münzen | Taler | Thalers |
| 29 | Gold | Gold | Gold | Gold |
| 30 | IronOre | Eisenerz | Erz | Ore |
| 31 | Coal | Kohle | Kohle | Coal |
| 32 | Meat | Fleisch | Fleisch | Meat |
| 33 | Ham | Schinken | Schwein | Pig |
| 35-39 | Addons | | Trauben, Saft, Felle, Leder, Rüstung | (aus) |

**Berufe (`Job`)**

| # | Enum | Bisher | Spandorf | en |
|---|---|---|---|---|
| 0 | Helper | Träger | Träger | Porter |
| 1 | Woodcutter | Holzfäller | Fäller | Feller |
| 2 | Fisher | Fischer | Angler | Angler |
| 3 | Forester | Förster | Gärtner | Gardener |
| 4 | Carpenter | Schreiner | Säger | Sawyer |
| 5 | Stonemason | Steinmetz | Steinmetz | Mason |
| 6 | Hunter | Jäger | Jäger | Hunter |
| 7 | Farmer | Bauer | Bauer | Farmer |
| 8 | Miller | Müller | Müller | Miller |
| 9 | Baker | Bäcker | Bäcker | Baker |
| 10 | Butcher | Metzger | Metzger | Butcher |
| 11 | Miner | Bergmann | Hauer | Miner |
| 12 | Brewer | Brauer | Brausemacher | Fizzmaker |
| 13 | PigBreeder | Schweinezüchter | Schweinehirt | Swineherd |
| 14 | DonkeyBreeder | Eselzüchter | Eselhirt [AP5-Korrektur: wie Schweinehirt] | Donkey Herd |
| 15 | IronFounder | Schmelzer | Schmelzer | Smelter |
| 16 | Minter | Münzpräger | Talermacher | Coiner |
| 17 | Metalworker | Schlosser | Werkzeugmacher | Toolmaker |
| 18 | Armorer | Schmied | Waffenschmied | Weaponsmith |
| 19 | Builder | Bauarbeiter | Zimmerer | Builder |
| 20 | Planer | Planierer | Ebner | Leveller |
| 21-25 | Soldaten | Gefreiter … General | Rekrut, Wächter, Veteran, Hauptmann, Marschall (Helmbusch grün/blau/rot/silber/gold) | Recruit, Guard, Veteran, Captain, Marshal |
| 26 | Geologist | Geologe | Schürfer | Prospector |
| 27 | Shipwright | Schiffbauer | Bootsbauer | Boatwright |
| 28 | Scout | Späher | Kundschafter | Scout |
| 29 | PackDonkey | Packesel | Packesel | Pack Donkey |
| 30 | BoatCarrier | Bootsträger | Fährmann | Ferryman |
| 31-37 | Addons | | Köhler, Winzer, Kelterer, Tempeldiener, Abdecker, Gerber, Sattler | (aus) |

[AP5] Verbindliche Liste: `data/free/theme/names.tsv` (dort auch Addon-Namen, englische Namen und Texte der UI mit Namen, `kind=text`). Allgemeine Wörter (Steinbruch, Brunnen, Träger, Steinmetz usw.) sind bewusst gleich geblieben.

[A2] Die Weiler-UI ist rein deutsch. Die englischen Namen werden für `RegisterTranslations` in den Missionen und für eine spätere englische UI mitgeführt.

---

## 3. Technische Architektur

### 3.1 Datenformat: Entscheidung
**Gewählt: Originalformate, geschrieben vom eigenen Packer.** Abgelehnt:
- Ordner mit PNGs: libsiedler2 liest kein PNG.
- Ordner mit BMPs zur Laufzeit: Tausende Dateizugriffe beim Spielstart auf dem Phone, kein BOB möglich, `isGameData` verlangt reguläre Dateien.

Vorteil der gewählten Lösung: identischer Codepfad zu den Originalen, schnell, kompakt.

**Zwischenformat (Quellbaum):** das RTTR-Ordner-Namensschema, damit `libsiedler2::readFolderInfo` die Namen parsen kann.

```
build/freedata/src/                       (Ausgabe der Python-Generatoren, nie eingecheckt)
  DATA/MAP_0_Z.LST/0200.rle.nx12.ny40.bmp   8-Bit-BMP, Palette == PAL5 (Indexwerte zählen)
  DATA/MAP_0_Z.LST/0350.shadow.nx..ny...bmp
  DATA/MAP_0_Z.LST/0000.palette.act
  DATA/CBOB/ROM_BOBS.LST/0016.player.nx..ny...bmp
  DATA/BOBS/JOBS.BOB/body/f0_d3_s5.ny12.bmp  (32 px breit, nx implizit 16)
  DATA/BOBS/JOBS.BOB/overlay/0042.ny20.bmp
  DATA/BOBS/JOBS.BOB/links.txt               (Format ArchivItem_Bob::writeLinks/readLinks)
  DATA/IO/IO.DAT/0000.bmp ...                (Packer schreibt IO.DAT + IO.IDX)
  GFX/TEXTURES/TEX5.LBM/0000.bmp + paletteanims.txt (CRNG-Einträge mit Zielindex; inaktiv = Rate 0)
  GFX/PALETTE/PAL5.BBM/0000.palette.act       [AP2-Korrektur: jede Palette ist ein Archivordner wie alles andere]
  DATA/SOUNDDAT/SOUND.LST/0051.wav ...
  copies.json                                (Kopierregeln: VIK_Z <- ROM_Z, Kampfbereiche, MAP_1_Z <- MAP_0_Z ...) [AP3-Korrektur: nicht im Quellbaum; pack liest die Regeln mit --inventory/--roles direkt aus roles.json]
  provenance.json                            (Index -> erzeugendes Modul, "placeholder" oder echt)
  FREEDATA.INI
```

[AP2] Verbindliche Beschreibung des Quellbaums: `data/free/reference/FORMAT.md` (Grenzen der Formate, Kopierregeln, Farbzyklen, BOB-Layout).

Der Packer erzeugt die Items über den **palettierten** Pfad (`baseArchivItem_Bitmap_RLE::create(..., TextureFormat::Paletted, pal5)`, `ArchivItem_Bitmap_Player::create(paletted, pal5, 128)` usw.), also ohne RGB-Lookup. Dazu schreibt er:
- LST über `libsiedler2::write`, BBM, LBM (mit `ArchivItem_PaletteAnimation`);
- BOB und DAT/IDX über eigene Writer.

### 3.2 Ablage im Repo und Build

```
tools/freedata/                    GPL-2.0-or-later (Generatoren)
  build.py                         Orchestrator: Platzhalter für alle Inventar-Indizes, dann echte Module drüber, -j N, inkrementell (Hash je Modul)
  [AP7: Toolkit zusätzlich `material.py`, `render.py` (Einstieg), `sprite.py`; Tests in `tools/freedata/tests/`, ctest `free_py_tests`; Demo-Modul `modules/demo.py`]
  sheet.py, mappreview.py, mapgen.py
  freedata/  (Paket: manifest, roles, palette, bmpio, raster, mesh, iso, outline, shadow, puppet, terrain, sound, maps)   [AP3: dazu world (Lua-Atlas-Parser), wav (WAV, XMIDI, sound.scs)]
  modules/   (placeholder, terrain, nature, buildings, icons, figures, work, fights, ships, sounds)   [AP3: dazu palette; Registry und Schnittstelle in modules/__init__.py]
  tests/     (python3 -m unittest)
src/tools/datatool/                GPL-2.0-or-later, Ziel weiler-datatool (wird nicht installiert)
  main.cpp Inventory.* Check.* Roles.* Json.* Pack.* BobWriter.* DatIdxWriter.* MapWrite.* RandomMap.* Compare.*   [AP1: Roles, Json ergänzt]
data/free/                         CC0-1.0 [A3] (handgeschriebene Spezifikationen)
  LICENSE, README.md, FREEDATA.INI
  reference/inventory.json         nur Strukturzahlen aus den Originalen (kein Pixel, keine Farbe, keine Namen)
  reference/roles.json             Rollenkarte Index -> Rolle, Parameter, Code-Referenz, Kopierregel
  reference/FORMAT.md              Quellbaum-Format
  theme/names.tsv                  enum, de, en
  lang/spandorf-de.po              Overrides der Kernmeldungen
  maps/*.json                      Karten-DSL   [AP6: Format in data/free/maps/README.md]
  campaign/spandorf/campaign.lua, SP01.lua, SP02.lua
```

**CMake:** Option `WEILER_FREE_DATA` (Default ON) in `CMakeLists.txt`, Regeln in `data/free/CMakeLists.txt` (von `data/CMakeLists.txt` eingebunden):
1. `python3 tools/freedata/build.py --inventory ... --roles ... --out ${CMAKE_BINARY_DIR}/freedata/src -j <n>`
2. `weiler-datatool pack ${...}/src ${CMAKE_BINARY_DIR}/freedata/free/S2`
3. `python3 tools/freedata/mapgen.py` + `weiler-datatool map` für jede Karte
4. `weiler-datatool check` (bricht den Build bei Lücken ab)
5. msgcat/msgfmt für `free/languages/rttr-de.mo`

Ausgabe:
```
${CMAKE_BINARY_DIR}/freedata/free/{S2/, campaigns/spandorf/, theme/, languages/, LICENSE, README}
```
Weitere Punkte:
- Installation nach `${WEILER_INSTALL_DATADIR}/free` (Debian: `/usr/share/games/weiler/free`).
- Entwicklungsbuild: Compile-Definition `WEILER_FREE_DATA_DIR`.
- Fehlen python3, PIL oder numpy, gibt es eine Warnung und die freie Welt wird nicht gebaut. Im Debian-Build wird das über `Build-Depends: python3, python3-numpy, python3-pil` erzwungen.
- [A4] Bleibt im Paket `weiler` (Arch any), kein Paket-Split. Ein Arch-all-Paket würde von beiden CI-Runnern doppelt in die Registry geladen. Ein Split ist später möglich.
- [A5] Inkscape und ImageMagick nur optional zur Sichtprüfung, nie im Build.

### 3.3 Erkennung, Auswahl, Umschalten
- **`DataPaths` (`src/engine/DataPaths.{h,cpp}`):**
  - Neu: `enum class DataSet { Original, Free }`, Felder `originalData`, `freeRoot` (`appData/free`, dev: `WEILER_FREE_DATA_DIR`), `freeGameData` (`freeRoot/S2`), `dataSet`.
  - `gameData` bleibt der **aktive** Ordner, damit der übrige Code unverändert funktioniert.
  - Neu: `static bool isFreeData(dir)` (Marker `FREEDATA.INI` + `isGameData`), `hasOriginalData()`, `hasFreeData()`, `selectDataSet(DataSet)`.
  - `detect(gameDataArg, remembered, dataSetSetting)`: zeigt `--data` auf einen freien Ordner, ist der Modus frei. Settings-Schlüssel `data.set = original|free`. Ohne Original und mit Einstellung "free" wird direkt frei gestartet.
  - `apply()` mappt GAME auf `gameData` wie bisher.
  - [AP4-Korrektur] `apply()` darf nur einmal laufen (`LOG.setLogFilepath` wirft nach dem Öffnen des Logs); das Umschalten nutzt `applyGameData()` (nur GAME). `App::run` ruft `apply()` jetzt direkt nach `detect`. Weitere Felder: `freeName` (aus `FREEDATA.INI`), `baseLangDir`, `campaignDirs()`, `has(DataSet)`, `dataSetKey()`. Freie Welt: `$WEILER_FREE_DATA` (allein, Wurzel oder S2), `<appData>/free`, `WEILER_FREE_DATA_DIR`.
- **DataSetup (`src/app/menu/DataSetup.cpp`):** Im Modus `Missing` mit vorhandener freier Welt gibt es einen zusätzlichen Primärknopf "Freie Spielwelt Spandorf spielen" (merkt `data.set=free`). "Ordner wählen" wird zum Sekundärknopf, der Text wird angepasst. Test-Hook `expect` wird um `free` erweitert.
- **Einstellungen (`SettingsScreen` in `Menus.cpp`):** Abschnitt "Spielwelt" mit zwei Wahlknöpfen "Gold Edition" und "Spandorf (frei)"; ein Knopf ist deaktiviert mit Hinweis, wenn sein Datensatz fehlt. `App::switchDataSet(DataSet)` macht:
  1. Setting speichern;
  2. `paths_.selectDataSet` und `apply()`;
  3. Start-Dateien neu laden (statisches Flag in `ensureStartFilesLoaded` durch `reloadStartFiles()` ersetzen; `Loader::loadImpl` lädt neu, weil sich der aufgelöste Pfad ändert); [AP4: geprüft und umgesetzt als `ensureStartFilesLoaded()`, das sich den geladenen `<RTTR_GAME>`-Ordner merkt. Spielarchive (ROM_BOBS, JOBS, MAP_x_Z, TEXn, Völker) werden beim nächsten `GameLoader::load` ersetzt; `Loader::fillCaches` leert jetzt die Caches nicht geladener Völker (sonst zeigten sie in freigegebene Archive, Absturz beim Atlas-Preload), siehe THIRD_PARTY.md. Sprite-Atlas: `SpriteAtlas::clear()`; Effekte: `Audio::stopAll()`; Menühintergrund wird freigegeben.]
  4. `menuBackdrop().reset()`;
  5. Namensthema setzen und Textdomain neu binden [AP4: geprüft, `mygettext::bindtextdomain` verwirft den aktiven Katalog und lädt beim nächsten `gettext` neu; `App::applyLanguage()` bindet neu, sobald `paths.langDir` wechselt. `selectDataSet(Free)` nimmt `freeRoot/languages`, wenn dort `rttr-de.mo` liegt. Achtung AP5: Zeiger aus früheren `gettext`-Aufrufen werden dabei ungültig; das Namensthema (`setNameTheme`) gehört in `App::switchDataSet` und nach dem `detect` in `App::run`];
  6. Kampagnenliste neu lesen.
- **Im laufenden Spiel** (Spielmenü, `src/app/game/Sheets.cpp`, [AP4: Kachel "Spielwelt" in `sheetGameMenu`, Ablauf in `GameScreen::switchDataSet`; Kamera, Tempo und Pause bleiben]): "Spielwelt wechseln", nur wenn beide Datensätze da sind. Ablauf: `Session::save` nach `SAVE/datasetswitch.sav`, umschalten, laden über den vorhandenen `startGame`-Pfad (`startLoaded` aus `Menus.cpp` exportieren). Grafik und Logik sind getrennt, der Spielstand ist logikgleich. Eine neue Replay-Aufzeichnung beginnt.
- **Völker:** Im freien Modus wird die Volkswahl in `NewGameScreen` ausgeblendet. `makeSkirmishSetup` (`src/app/menu/StartScreen.cpp`) setzt KI-Völker auf `Nation::Romans` statt `Nation((i+1)%4)`. Missionen setzen ohnehin Römer. Fremde Spielstände mit anderen Völkern laden dank Kopien, nur mit leichten Versatzfehlern (dokumentiert).
- **Karten:** `scanMaps` überspringt Karten, deren `DATA/MAP_<gfx>_Z.LST` im aktiven Datensatz fehlt. Freie Freispielkarten liegen in `free/S2/DATA/MAPS4/`. `MenuBackdrop` fällt auf die erste Grünland-Karte aus `scanMaps` zurück, wenn kein fester Kandidat existiert. `startTutorialGame` nimmt dann automatisch die kleinste freie Karte.
- **Kampagnen:** `loadCampaigns(extraDirs)` scannt zusätzlich `freeRoot/campaigns`, aber nur im freien Modus. Gold-Kampagnen verschwinden dort automatisch, weil ihre Karten fehlen.
- **Spielstände und Replays:** Logisch datensatzunabhängig, das RTTR-Format bleibt unverändert. Weiler schreibt eine Sidecar-Datei `<slot>.sav.ini` (`dataset=original|free`, Weiler-Version). Der Laden-Dialog zeigt sie als Badge an; [A6] beim Laden wird nicht automatisch umgeschaltet. Replays brauchen nichts (Karte und Lua sind eingebettet).
- **headless:** neue Option `--free` (nimmt `freeGameData`).

### 3.4 Texte und Übersetzung
- `data/free/theme/names.tsv` (Spalten `kind`, `enum`, `de`, `en`). Wird zur Laufzeit von `Names.cpp` geladen: `setNameTheme(const bfs::path&)` bzw. `resetNameTheme()`; ohne Thema bleiben die bisherigen Arrays.
- UI-Literale mit Waren- und Gebäudenamen laufen über `wareName/buildingName/jobName`: `Tutorial.cpp`, `EconomySheets.cpp`, Fußzeile im Hauptmenü, DataSetup.
- Kernmeldungen: `data/free/lang/spandorf-de.po` mit msgids aus `rttr-de.po`, deren deutsche Übersetzung Originalnamen enthält. Build: `msgcat --use-first spandorf-de.po weiler-de.po rttr-de.po` ergibt `free/languages/rttr-de.mo`. Im freien Modus wird `bindtextdomain("rttr", freeRoot/languages)` gesetzt. [AP5-Korrektur: Die Namen des Kerns (`BUILDING_NAMES`, `WARE_NAMES`, `JOB_NAMES`, z.B. in "Neuer Gebäudetyp:") erzeugt `weiler-datatool names --po` aus `names.tsv` als `names-de.po`; Reihenfolge `spandorf-de.po names-de.po weiler-de.po rttr-de.po`. Texte der UI mit Namen in Sätzen (Hilfe, Einführung, "Gold"/"Taler", "Mine"/"Stollen", "Granit") laufen über `themeText(ThemeText::…)`.]
- Missionstexte: `rttr:RegisterTranslations{ de=..., en=... }` in den Lua-Dateien.

---

## 4. Werkzeuge (vorab, damit die Grafikmenge leicht entsteht)

1. **`weiler-datatool inventory <S2>`:** Lädt alle Archive aus 1.1 mit libsiedler2. Ausgabe sortiertes JSON nur mit Typ, w, h, nx, ny, sichtbarer Bounding-Box relativ zum Anker und Spielerpixel ja/nein. Für BOB Körper-, Overlay- und Linkzahlen, für Sounds Kanal und Länge, für LBM Größe und CRNG-Bereiche, für DAT/IDX Anzahl und Typen. **Nie Pixel, Farben oder Namen.**
2. **`weiler-datatool check --inventory --roles <S2frei>`:** Prüft die Pflichtregeln aus 1.4, Palettenregeln (eindeutige Farben, Transparenz, reservierte Bereiche), Marker und unzugeordnete Rollen. bbox-Abweichung über 50 % gibt nur eine Warnung. Exit 0/1, Zusammenfassungszeile.
3. **`weiler-datatool pack <src> <out>`:** inklusive `BobWriter` (Gegenstück zu `ArchivItem_Bob::load` und `ArchivItem_Bitmap_Player::load(width, image, starts, absolute=true)`), `DatIdxWriter` (IDX: count, je 16 Byte Name, u32 Offset, 6 Nullbytes, i16 Typ; DAT: i16 Typ + `loader::writeType`), Kopierregeln und automatischem Randtrimmen mit nx/ny-Korrektur.
4. **`weiler-datatool selftest`:** Synthetische Bilder in allen Typen packen, mit libsiedler2 laden, pixel- und spielerschichtgenau vergleichen; BOB-Roundtrip über `getBody/getOverlay`.
5. **`weiler-datatool randommap --seed --players --size --name <out.WLD>`:** `rttr::mapGenerator::generateRandomMap(RandomUtility(seed), ...)` und `libsiedler2::write`, nur quadratisch.
6. **`weiler-datatool map <layers-dir> <out.WLD>`** [AP6: umgesetzt in `MapWrite.cpp`, Layer `z t1 t2 objtype objinfo res animal` als `.bin`, liest die Datei zur Kontrolle zurück]: Liest rohe Knotenlayer (`z`, `t1`, `t2` inkl. `HARBOR_MASK`, `objtype`, `objinfo`, `res`, `animal`) plus `meta.json` (Name höchstens 19 Zeichen [AP3: geprüft, `ArchivItem_Map_Header::write`: 20-Byte-Feld mit Nullbyte, bis 23 Zeichen überschreibt es die Größenanzeige; `randommap` lehnt mehr als 19 ab]; Autor, Spieler, HQs, gfxset) und schreibt über `ArchivItem_Map` und `ArchivItem_Map_Header`.
7. **`weiler-datatool compare --orig <S2> --free <S2frei>`:** lokale Schutzprüfung gegen versehentliche Übernahme (Alpha-IoU und Histogrammnähe je Index, Liste verdächtiger Einträge über 8x8 px zur Sichtprüfung). Läuft nie in CI.
8. **Python-Toolkit (`tools/freedata/freedata/`):**
   - `palette.py`: Spandorf-Palette, `quantize()` ohne Dither, reservierte Bereiche, ACT-Export.
   - `mesh.py`: Primitive und Transformationen.
   - `iso.py`: 2:1-Projektion passend zu `TR_W/TR_H/HEIGHT_FACTOR`, Anker = Knotenpunkt.
   - `raster.py`: numpy-Dreiecksrasterizer mit z-Buffer, Flat-Shading, 4x Supersampling, Materialkanal und Spielerfarbmaske → Indizes 128-131 nach Helligkeit.
   - `outline.py`: Konturen.
   - `shadow.py`: Projektion auf den Boden → Shadow-Item.
   - `puppet.py`: Gliederpuppe für Kegelfiguren mit Gelenken Körper, Kopf, 2 Arme, optional Rad oder Fuß; Posen je Richtung und Frame; Anhängsel Werkzeug, Ware, Hut; Spiegelregeln; fat/thin.
   - `terrain.py`: Kachelgenerator für die Atlas-Positionen aus den Welt-Lua-Dateien (Regex-Parser), Kanten, Straßen, CRNG.
   - `sound.py`: Modalsynthese, WAV-Writer. [AP14: WAV-Writer bleibt in `wav.py`; `sound.py` hat Bausteine (Schlag, Rauschen, Blasen, Formantstimme, Saite), Abschluss mit Pegelziel und die Messwerte]
   - `maps.py`: Karten-DSL (Inseln, Berge, Seen, Flüsse, Wälder, Steinfelder, Ressourcenzonen, Tiere, HQs, Häfen). [AP6-Korrektur: eigenes Paket `tools/freedata/mapkit/` (geom, noise, s2, gen, analyze, preview, layers) statt `freedata/maps.py`, weil `build.py` den Code von `freedata/` in jeden Grafikjob hasht; Flüsse entfallen (Wasser trennt Land, S2 hat keine Brücken)]
   - `bmpio.py`: 8-Bit-BMP mit fester Palette und RTTR-Dateiname.
9. **`sheet.py`:** Kontaktbogen-PNG für einen Archivbereich mit Indexbeschriftung, wählbarer Vergrößerung und Filz-Hintergrund. Daneben der vorhandene Weiler-Testmodus (`--script`, Befehl `shot`) für In-Game-Screenshots bei 1080x2400 und 2400x1080.
10. **`build.py --report`:** Anteil Platzhalter je Rollengruppe aus `provenance.json`. Abnahmen fordern "0 Platzhalter in Gruppe X".

---

## 5. Die zwei Level

Beide entstehen aus `data/free/maps/*.json` über `mapgen.py` und `weiler-datatool map`: Generator für Grundform und Rauschen, Handarbeit über benannte Features und Koordinaten in der DSL, Kontrolle mit `mappreview.py`. Jede Spezifikation erzeugt zwei Karten:
- die Kampagnenkarte in `free/campaigns/spandorf/`;
- eine Freispiel-Variante mit zusätzlichen HQ-Plätzen in `free/S2/DATA/MAPS4/`, ohne Lua.

**Level 1 "Erste Späne" (SP01):**
- 64x64, Grünland, 1 Spieler. Eine Insel mit Wiese in der Mitte, Wald im Nordwesten, Steinklötze im Osten, kleines Gebirge im Norden (Kohle, Erz, Granit, wenig Gold), See im Süden mit Fischen, Hasen und Rehe.
- Lua `SP01.lua` mit `rttr:MissionStatement`; Gebäude werden schrittweise per `DisableAllBuildings`/`EnableBuilding` freigeschaltet und die Kette so gelehrt. Abfrage in `onGameFrame` alle ~100 GF über `GetBuildingCount`/`GetWareCount`, `onOccupied` für Gebietsziele.
- Ziele:
  1. Fällerhütte, Baumschule, Sägerei, 20 Bretter.
  2. Steinbruch, 15 Bausteine.
  3. Angler- und Jagdhütte.
  4. Schilderhaus und Gebiet bis zum Berg; Schürfer schicken.
  5. Kohle- und Erzstollen, Schmelzhütte, 10 Eisen.
  6. Werkzeugstube. [AP5-Korrektur: Name]
  7. Brotkette (Kornhof, Windmühle, Brunnen, Backstube), 10 Brot. Danach Sieg: `rttr:SetCampaignChapterCompleted("spandorf", 1)`.
- Startwaren per `ClearResources`/`AddWares`. Ziel: 45-75 Minuten bei 1x.

**Level 2 "Zwei Ufer" (SP02):**
- 96x96, 2 Spieler: Mensch auf der Westinsel, KI (`SetAI`, leicht) auf dem Ostufer. Beide Ufer sind über eine schmale, befestigte Landbrücke im Norden verbunden. In der Mitte liegt eine "Goldinsel" mit Gold und Kohle, nur per Schiff erreichbar; Hafenplätze auf allen drei Landmassen.
- Ziele:
  1. Hafen und Bootswerft.
  2. Expedition zur Goldinsel, Kolonie gründen (`onOccupied` am Inselpunkt).
  3. Goldstollen und Talerpresse, 20 Taler.
  4. Ränge ausbilden, KI-Vorposten an der Brücke halten.
- Sieg bei 20 Talern plus Insel im eigenen Besitz. [A7] Sieg ohne Pflicht-Eroberung, damit die Mission nicht an der KI hängt.
- Seefahrt: Ungeprüft ist, ob sie in RTTR allein über die Hafenplätze der Karte aktiv wird. Prüfung in AP6 mit Headless und dem Test-Hook `game seafaring`; falls nötig über `rttr:SetAddon` in `onSettingsInit`. [AP6: geprüft, kein Addon nötig: Hafenplätze kommen aus dem Hafenbit der Karte (`MapLoader::initNodes`, nur `t1`), Hafen, Werft im Schiffsmodus, Expedition und Kolonie laufen ohne Addon; Addons betreffen nur Seeangriffe (`SEA_ATTACK`) und Schiffstempo. Headless: die KI gründet auf "Zwei Ufer" nach ~65 Minuten eine Kolonie auf der Goldinsel.]

**Weitere freie Karten:**
- "Vier Winde": 96x96, 4 Spieler, Ersatz für `KARTE01` in den Tests. [AP6: spiegelsymmetrisch, `S2/DATA/MAPS4/VIERWIND.WLD`]
- "Lichtung": 48x48, 1-2 Spieler, für das Tutorial. [AP6: 2 HQ, Drehsymmetrie, `LICHTUNG.WLD`; Freispielvarianten `SPAENE.WLD` (2 Spieler) und `ZWEIUFER.WLD` (4 Spieler); Kampagnenkarten `campaigns/spandorf/SP01.WLD`, `SP02.WLD`]

---

## 6. Tests und CI

Heutiger Stand: CI hat keine Originaldaten, die meisten Tests überspringen sich (`if(NOT EXISTS "${DATA}/DATA/RESOURCE.DAT")`).

Neu (die freien Daten werden immer gebaut, also laufen diese Tests in CI):

| Test | Inhalt |
|---|---|
| `datatool_selftest` | Packer- und BOB-Roundtrip |
| `datatool_roles` | [AP1] Rollenkarte deckt jeden Inventar-Index ab (ohne Originaldaten, läuft in CI) |
| `free_check` | `weiler-datatool check` auf `build/freedata/free/S2` |
| `free_py_tests` | `python3 -m unittest discover tools/freedata/tests` |
| `free_headless_determinism` | vorhandenes `HeadlessDeterminism.cmake` mit `DATA=free/S2`, `MAP=DATA/MAPS4/SP4WIND.WLD` |
| `free_damaged_files` | vorhandenes `DamagedFiles.cmake` mit freien Daten |
| `free_foreign_figures` | vorhandenes `ForeignFigures.cmake` mit freien Daten |
| `free_replay` | vorhandenes `Replay.cmake` mit freien Daten |
| `free_missions` | neue headless-Option `--mission <campaignDir>:<idx>` über `makeMissionSetup`: Lua lädt, erste MissionStatement kommt, 20 Minuten ohne Lua-Fehler, Spieler 0 per KI |
| `free_ui_audio` [AP14] | Label `ui`: `tests/ui/free_audio.txt` mit `WEILER_AUDIO_WAV`, `soundreport.py mix --check` (kein Clipping, alle Effekte bekannt, keiner mit mehr als der Hälfte der Effektenergie) |
| `free_ui_smoke`, `free_ui_switch`, `ui_datasetup_free` [AP4: heißen `free_ui_smoke`, `ui_free_switch` (`tests/ui/FreeSwitch.cmake`, braucht Originaldaten), `ui_datasetup_free` (ohne Originaldaten); dazu `free_headless_option` (`weiler-headless --free`)] | Label `ui`, offscreen. Ob SDL-offscreen mit GLES/EGL im Debian-Container ohne GPU läuft, ist ungeprüft; sonst in CI mit `-LE ui` ausschließen und lokal fahren |
| `datatool_inventory_original` | nur mit `WEILER_TEST_DATA`: Inventar der Originale == eingechecktes JSON; Originale bestehen `check` |

Bestehende Tests mit Originaldaten bleiben unverändert. Die freien Varianten sind zusätzliche Registrierungen mit Präfix `free_`, die Map-Parameter sind variabel.

---

## 7. Risiken, offene Punkte, rechtlicher Rahmen

**Risiken**
1. **Optik:** Prozedurale Kunst kann steril wirken. Gegenmittel: Stilregeln aus 2.2, Kontaktbögen und Phone-Screenshots als Abnahme in jedem Grafik-AP, ein abschließender QA-Durchgang.
2. **Winzige Sprites:** Figuren sind 12-28 px hoch und werden mit `GL_LINEAR` vergrößert, das macht sie weich. Gegenmittel: Kontur und kräftige Flächen. Ausblick (nicht Teil dieses Plans): HiDPI-Pfad mit 2x-Quellen und Skalierungsattribut im `SpriteAtlas`.
3. **256-Farben-Grenze:** Paletten-Budget je Materialgruppe festlegen, `check` prüft.
4. **Völker:** Nicht-römische Völker in fremden Spielständen haben falsche Versätze. Mit Hinweis akzeptiert.
5. **BOB-Writer:** Fehlerquelle, durch Roundtrip-Selbsttest abgesichert.
6. **gettext-Reload und GL in CI:** beide ungeprüft, siehe 3.3 und 6.
7. **Build-Zeit und Reproduzierbarkeit:** Python-Rendering auf dem arm64-Runner [A8: unter 5 Minuten]. Fließkomma kann zwischen x86 und arm einzelne Pixel ändern, darum keine Bit-Hash-Golden-Tests über Architekturen hinweg, nur je Architektur.
8. **Harbor-Bug** in `Map::createArchiv` bei nicht quadratischen Karten. Darum nur quadratische Karten bzw. Hafenbits selbst setzen.
9. **Missionsbalance:** Die KI kann Ziele blockieren. Darum Siege, die nicht an die KI gebunden sind.
10. **Lizenzkompatibilität:** siehe [A3].

**Offene Punkte (als Annahme gesetzt):**
- [A1] Theme-Name "Spandorf".
- [A3] Lizenz CC0-1.0 für `data/free` und die generierten Daten. Begründung: maximal kompatibel, auch mit GPL-2.0-only-Projekten wie einer möglichen Übernahme durch RTTR. CC-BY-SA-4.0 ist nur einseitig mit GPLv3 kompatibel. Alternative: CC-BY-SA-4.0, wenn Namensnennung und Share-Alike wichtiger sind.
- [A9] Freie Karten und die Kampagne erscheinen nur im freien Modus.
- [A2] Englische UI wird nicht gebaut.

**Rechtlicher Hinweis (kein Rechtsrat; vor Veröffentlichung menschlich prüfen, bei Unsicherheit externe Beratung):**
- Aus den Originaldaten gehen nur funktionale Strukturzahlen in `inventory.json` ein (Indizes, Typen, Größen, Anker, Bounding-Boxen, Frame-Zahlen). Keine Pixel, keine Farben, keine Samples, keine Karten, keine Texte.
- Generatoren dürfen die Originale nie lesen. CI hat sie ohnehin nicht, das Inventar ist eingecheckt.
- `weiler-datatool compare` dient als zusätzliche lokale Schutzprüfung gegen versehentliche Ähnlichkeit.
- Keine Marken- oder Figurennamen des Originals in den freien Daten, Texten und Dateinamen (kein "Siedler"; keine Porträtnamen wie in `PortraitConsts.h`).
- "Gold Edition" nur beschreibend für die Kompatibilität (wie bisher im README).
- KI-Einsatz: README und `data/free/README.md` nennen, dass die freien Daten mit KI-gestützten prozeduralen Werkzeugen entstanden sind (README erwähnt KI-Tools schon allgemein).

---

## 8. Arbeitspakete (strikt sequenziell, je ein Agent)

Gemeinsame Abnahme für **jedes** AP:
- `cmake -S . -B build -G Ninja && ninja -C build` grün;
- `ctest --test-dir build -LE ui --output-on-failure` grün;
- ab AP3 zusätzlich `weiler-datatool check` mit 0 Fehlern.

Lokale Originaldaten für Prüfungen: `/home/masterq/Projekte/weiler-intern/spieldaten/S2` (`-DWEILER_TEST_DATA=...`).

### AP1: Inventar, Abdeckungsprüfung, Rollenkarte
- **Ziel:** Strukturreferenz und Prüfwerkzeug, Grundlage aller weiteren APs.
- **Dateien:** `src/tools/datatool/{main.cpp,Inventory.{h,cpp},Check.{h,cpp}}`; `src/CMakeLists.txt` (Ziel `weiler-datatool`, linkt `weiler_engine`/`s25Main`, `siedler2`, `Boost::program_options`); `data/free/reference/{inventory.json,roles.json,README.md}`; `tests/CMakeLists.txt` (`datatool_inventory_original`).
- **Schritte:**
  1. CLI mit Unterbefehlen.
  2. `inventory` gemäß Abschnitt 4, Archivliste aus 1.1; PAL5 zuerst laden und an alle Loads übergeben.
  3. `check` gemäß 1.4 inkl. Parser für `palAnimIdx` aus `RTTR/gamedata/world/*.lua` und `sound.scs`.
  4. `roles.json`: jeden belegten Index einer Rolle zuordnen, mit Parameterformel und Code-Referenz:
     - `Loader::fillCaches`, `ANIMALCONSTS`, `GoodTypes.h`-Offsets, `noFire`, `noSign`, `noSkeleton`, `nobUsual`, `nobMilitary`, `nobHQ`, `CatapultStone`, `FOWObjects`;
     - `figures/nof*.cpp` für ROM_BOBS, `MilitaryConsts.cpp` (`FIGHT_ANIMATIONS`, `HIT_SOLDIERS`), `JobConsts.cpp` (`JOB_SPRITE_CONSTS`);
     - Sounds aus `playNOSound(...)`-Aufrufen inkl. Datei und Ereignis;
     - Kopierregeln (Völker, Winter, Kampfbereiche, MAP_1/2_Z).
  5. `check --roles` meldet unzugeordnete Indizes.
- **Abnahme:**
  - `weiler-datatool inventory <S2>` zweimal gleich und identisch mit dem eingecheckten JSON;
  - `check` auf die Originale meldet 0 Fehler;
  - `--roles` meldet 0 unzugeordnete Indizes;
  - das JSON enthält keine Farb- oder Pixelfelder (Review plus Grep nach `"colors"`/`"pixels"`).
- **Abhängigkeiten:** keine.

### AP2: Packer mit BOB- und DAT/IDX-Writer
- **Ziel:** Quellbaum (3.1) → Originalformate, verifiziert per Roundtrip.
- **Dateien:** `src/tools/datatool/{Pack,BobWriter,DatIdxWriter,SelfTest}.{h,cpp}`; `data/free/reference/FORMAT.md`; `tests/CMakeLists.txt` (`datatool_selftest`).
- **Schritte:**
  1. Namen über `libsiedler2::readFolderInfo` parsen; BMP über `loader::loadBMP` lesen, palettiert erzwingen.
  2. Items über den palettierten `create`-Pfad bauen; LST, BBM, LBM (CRNG an Zielindizes; Reihenfolge per Reload prüfen) und SOUND.LST schreiben.
  3. BOB-Writer: Header `0x01F6`, Farbblock `0x01F5`, Bildheader `0x01F4`, 6 Richtungsblöcke, Overlays je Richtung des ersten verweisenden Sprites, Links. Zeilenkodierung exakt invers zu `ArchivItem_Bitmap_Player::load(width, image, starts, absolute=true)`.
  4. DAT/IDX-Writer.
  5. `copies.json` und Randtrimmen umsetzen. [AP1] Die Kopierregeln liefert `weiler-datatool copies --inventory --roles` als Indexpaare; Vorrang: Index-Kopie (Bereich/Tabelle) vor eigener Rolle vor Archivkopie.
  6. `selftest`.
- **Abnahme:** `ctest -R datatool_selftest` grün; bei einer synthetischen BOB liefern `getBody`/`getOverlay` pixelgleiche Bilder und dieselbe Spielerschicht; ein mit `weiler-datatool pack` erzeugtes Mini-LST lädt mit `libsiedler2::load` fehlerfrei.
- **Abhängigkeiten:** AP1.

### AP3: Platzhalter-Datensatz, Build-Integration, erste Karte, freie Headless-Tests (erste lauffähige freie Version)
- **Dateien:** `tools/freedata/build.py`, `tools/freedata/freedata/{manifest,roles,palette,bmpio}.py`, `tools/freedata/modules/placeholder.py`; `data/free/{FREEDATA.INI,LICENSE,README.md,CMakeLists.txt}`; `data/CMakeLists.txt`; `CMakeLists.txt` (Option); `src/CMakeLists.txt` (`WEILER_FREE_DATA_DIR`); `src/tools/datatool/RandomMap.cpp`; `tests/CMakeLists.txt` (`free_check`, `free_headless_determinism`, `free_damaged_files`, `free_foreign_figures`, `free_replay`); `tests/ui/free_smoke.txt`; `debian/control` (Build-Depends).
- **Schritte:**
  1. Palette mit reservierten Bereichen (vorläufige Farben).
  2. Platzhalter je Rolle: farbige Formen in Größe der Inventar-bbox, Spielerfarbband, Ellipsenschatten, Terrain einfarbig mit Rauschen, Töne je Index.
     [AP2-Hinweis] Nur die Inventar-`box` füllen, nicht die ganze Leinwand: eine volle 320x200-Player-Leinwand sprengt die 65535-Byte-Grenze des Formats. `SOUND.LST` 0 braucht ein XMIDI (minimales XMIDI siehe `SelfTest.cpp`, `makeXMidi`), `RESOURCE.DAT` drei Fonts (Ordner `<i>.dx..dy...fon/`). Inaktive Farbzyklen mit Rate 0. Packen mit `pack --inventory ... --roles ...`; ein solcher Probe-Datensatz (AP2, nur lokal) bestand `check` mit 0 Fehlern und lief im Spiel.
  3. Ablauf `build.py` → `pack` → `randommap --seed 4711 --players 4 --size 96` → `DATA/MAPS4/SP4WIND.WLD` → `check`.
  4. Installationsregel.
  [AP3: erledigt, siehe PROGRESS.md. Pack, Karte und Check laufen in `data/free/BuildFreeData.cmake`; Test heißt `free_ui_smoke` (Label `ui`), Ring-Ziel im Skript ist der Anzeigename `Holzfäller` (AP5: auf `Fällerhütte` umgestellt).]
- **Abnahme:**
  - frischer Build erzeugt `build/freedata/free/S2` (Zeit protokollieren, Ziel unter 3 Minuten auf 12 Kernen);
  - `ctest -R free_` grün;
  - `./build/src/weiler-headless --data build/freedata/free/S2 --map DATA/MAPS4/SP4WIND.WLD --ais 3 --minutes 10 --hash` läuft;
  - `SDL_VIDEO_DRIVER=offscreen WEILER_USERDATA=$PWD/u ./build/src/weiler --data build/freedata/free/S2 --size 1080x2400 --scale 3 --script tests/ui/free_smoke.txt --map DATA/MAPS4/SP4WIND.WLD --ais 1` ohne `[script] FAIL`, Screenshot zeigt Welt, Figuren, Bauring;
  - `dpkg-buildpackage -b -us -uc` enthält `usr/share/games/weiler/free/S2/DATA/RESOURCE.DAT`.
- **Abhängigkeiten:** AP1, AP2.

### AP4: App-Integration: Auswahl, Umschalten, Spielstände
- **Dateien:** `src/engine/DataPaths.{h,cpp}`, `src/engine/Campaign.{h,cpp}`, `src/app/App.{h,cpp}`, `src/app/menu/{DataSetup.cpp,Menus.{h,cpp},StartScreen.cpp,MenuBackdrop.{h,cpp}}`, `src/app/game/{GameScreen.cpp,Sheets.cpp}`, `src/tools/HeadlessMain.cpp` (`--free`), `tests/ui/{datasetup4.txt,free_switch.txt,DataSetup.cmake}`, `tests/CMakeLists.txt`.
  [AP4: erledigt, siehe PROGRESS.md. Zusätzlich `GameScreen.h`, `gfx/SpriteAtlas.h`, `tests/ui/{datasetup5.txt,FreeSwitch.cmake}`, `third_party/rttr/libs/s25main/Loader.cpp` (Caches nicht geladener Völker leeren).]
- **Schritte:** wie in 3.3: `DataSet`, Marker, `detect`, DataSetup-Knopf, Einstellungen, `switchDataSet`, Reload, Spielmenü-Wechsel über Speichern/Laden, Römer erzwingen, `scanMaps`-Filter, Backdrop-Fallback, Kampagnenordner, Sidecar-`.sav.ini` mit Badge.
- **Abnahme:**
  - ohne Originaldaten (`HOME` leer, kein `--data`): DataSetup zeigt "Freie Spielwelt", Tippen führt ins Hauptmenü, Neustart startet direkt frei;
  - mit beiden Datensätzen: Umschalten in den Einstellungen ändert die Grafik (Screenshot) ohne Neustart; Wechsel im laufenden Spiel behält Spielzeit und Gebäudezahl;
  - `ui_datasetup` (alt) und `ui_datasetup_free` (neu) grün lokal.
- **Abhängigkeiten:** AP3.

### AP5: Theme-Texte, Namen, Übersetzungen
- **Dateien:** `data/free/theme/names.tsv`, `src/engine/Names.{h,cpp}`, `data/free/lang/spandorf-de.po`, `data/free/CMakeLists.txt` (msgcat/msgfmt), `src/app/App.cpp` (Domain-Rebind), `src/app/game/{Tutorial.cpp,EconomySheets.cpp}`, `src/app/menu/{Menus.cpp,DataSetup.cpp}`, `tests/FreeNames.cmake`.
- **Schritte:** [AP4-Hinweis: Domain-Rebind ist fertig (`App::applyLanguage`, Katalog unter `<freeRoot>/languages/rttr-de.mo`, also `build/freedata/free/languages/` bzw. installiert `<datadir>/free/languages/`); Namensthema in `App::switchDataSet` und `App::run` setzen. Fußzeile, DataSetup und Einstellungen nutzen schon `paths.freeName`.]
  1. Tabelle aus 2.5 eintragen.
  2. Theme-Schicht in `Names.cpp`.
  3. Literale ersetzen.
  4. `rttr-de.po` nach Originalnamen durchsuchen (Waren-, Gebäude-, Berufsbegriffe) und Overrides schreiben.
  5. Rebind beim Umschalten (falls `mygettext` nicht neu lädt: eigener Reload).
  [AP5: erledigt, siehe PROGRESS.md. Test heißt `free_names` (`tests/FreeNames.cmake`); `Menus.cpp`/`DataSetup.cpp` brauchten keine Änderung; zusätzlich `DataPaths::nameThemeFile`, `src/tools/datatool/NamesPo.{h,cpp}`, `Hud.cpp`, `Sheets.cpp`, `tests/ui/{free_smoke,free_switch}.txt`.]
- **Abnahme:**
  - CMake-Test: jede Original-Enum hat einen nicht leeren `de`- und `en`-Eintrag;
  - `msgfmt -c` ok;
  - Screenshot im freien Modus zeigt "Fällerhütte" im Bauring-Tooltip bzw. -Namen und "Stämme" im Lager;
  - mit Originaldaten bleiben die alten Namen (Screenshot-Gegenprobe).
- **Abhängigkeiten:** AP4.

### AP6: Karten-Werkzeug und Karten
- **Dateien:** `tools/freedata/{mapgen.py,mappreview.py}`, `tools/freedata/freedata/maps.py`, `src/tools/datatool/MapWrite.cpp`, `data/free/maps/{sp01,sp02,vierwinde,lichtung}.json`, `data/free/CMakeLists.txt`; Testkarte in den `free_*`-Tests von `SP4WIND` (Zufall) auf `vierwinde` umstellen. [AP3-Hinweis] Die Karte entsteht in `data/free/BuildFreeData.cmake`, die Testkarte steht in `tests/CMakeLists.txt` (`_free_map`). `ForeignFigures.cmake` verlangt einen arbeitenden Steinmetz von Spieler 0 (Steine nahe HQ 0), `Replay.cmake` nutzt `MAP` und `MAP2`.
- **Schritte:**
  1. DSL (Feature-Liste, Seed) → Knotenlayer mit S2-Terrain-IDs aus `greenland.lua` (`s2Id`), Objekte über `libsiedler2/archives.h` (`OT_*`, `OI_*`, `R_*`, `Animal`), Hafenbits.
  2. `map`-Writer.
  3. Vorschau-PNG und Ressourcenbericht je HQ-Umkreis.
- **Abnahme:**
  - alle Karten laufen 30 Minuten headless mit maximaler Spielerzahl deterministisch;
  - Ressourcen je Spieler bei "Vier Winde" innerhalb ±10 %;
  - Vorschau-PNGs gesichtet;
  - SP02: Hafen baubar und Expedition möglich (`game seafaring`-Hook oder headless mit KI, Expeditionsereignis im Log);
  - Karten erscheinen in "Neues Spiel".
- **Abhängigkeiten:** AP3 (AP5 für Kartentitel optional).
  [AP6: erledigt, siehe PROGRESS.md. Dateien abweichend: `tools/freedata/mapkit/` statt `freedata/maps.py`, `data/free/BuildFreeMaps.cmake`, `data/free/maps/README.md`, Test `free_maps` (`tests/FreeMaps.cmake`), `weiler-headless --map-report/--sea/--objective/--level`.]

### AP7: Render-Toolkit und finale Palette
- **Dateien:** `tools/freedata/freedata/{palette,mesh,iso,raster,outline,shadow,puppet(Grundgerüst)}.py`, `tools/freedata/sheet.py`, `tools/freedata/tests/*`, Demo-Modul `modules/demo.py` (je ein Baum, ein Haus, eine Figur über die echte Pipeline), `tests/CMakeLists.txt` (`free_py_tests`).
- **Schritte:**
  1. Finale Palette nach 2.3.
  2. Rasterizer mit Supersampling.
  3. Spielerfarbmaske, Kontur, Schattenprojektion (Richtung aus den Inventar-bboxen der Original-Schatten ableiten und dokumentieren).
  4. Spiegelregeln.
  5. Kontaktbögen.
- **Abnahme:** Unittests; zwei Läufe sind byte-gleich; Kontaktbogen der Demo gesichtet; `check` bestätigt die Palettenregeln; Demo-Sprites im Spiel-Screenshot korrekt verankert (Haus steht auf dem Bauplatz, Schatten fällt plausibel).
- **Abhängigkeiten:** AP3.
  [AP7: erledigt, siehe PROGRESS.md. Zusätzlich `freedata/{material,render,sprite}.py`; `check` prüft im freien Modus jetzt auch 0 = Schwarz, 253 = Weiß, alle Paletten-Kopien gleich PAL5 und Spielerfarb-Indizes in Bitmaps ohne Spielerschicht (Warnung). Demo: Eiche (Baumtyp 2), Fällerhütte (ROM_Z 335-339), Zimmerer bei der Arbeit (ROM_BOBS 279-290, 353-356); AP9/AP10/AP13 übernehmen diese Einträge.]

### AP8: Terrain, Kanten, Straßen
- **Dateien:** `tools/freedata/freedata/terrain.py`, `tools/freedata/modules/terrain.py`.
- **Schritte:**
  1. Kacheln je Grünland-Terrain an den Lua-Positionen (Parser: `freedata/world.py`); Wasser und Lava mit CRNG an Archivindex 10/11. [AP3-Hinweis] Transparent ist in LBM-Texturen Index 0, nicht 254 (`LoadLBM`); Kanten und Straßen brauchen Index 0 für ihre durchsichtigen Teile, Schwarz ist im Atlas nicht deckend nutzbar. [AP2-Hinweis] Der Loader macht jeden Zyklus mit Rate > 0 aktiv und vorwärts (wie S2); inaktiv heißt Rate 0, "backwards" geht nicht.
  2. Kanten 64x16 und Straßen 64x16.
  3. TEX6/TEX7 als Materialvarianten.
  4. Farben mit den Minimap-Farben (`minimapColor` aus Lua) abstimmen oder Abweichung dokumentieren.
- **Abnahme:** `build.py --report` meldet 0 Platzhalter in `terrain`; Screenshots Hoch und Quer zeigen nahtlose Kacheln, animiertes Wasser (zwei Screenshots mit Zeitabstand), lesbare Straßentypen; die Winterkarte aus dem Generator lädt.
- **Abhängigkeiten:** AP7.
  [AP8: erledigt, siehe PROGRESS.md. Zusätzlich `tools/freedata/tests/test_terrain.py`, `freedata/world.py` (`texType`, `edgePriority`, `color`), `freedata/palette.py` (Wasserzyklus), Weiler-Option `--reveal` (`src/app/main.cpp`, `src/app/menu/StartScreen.cpp`, `tests/ui/README.md`). Minimap-Farben bleiben die der Lua-Dateien (Abweichung dokumentiert).]

### AP9: Natur und Kartenobjekte (MAP_0_Z ohne Figuren, Gebäudeanimationen und Icons)
- **Inhalt:** Bäume `200-334` mit Schatten `350-484` (9 Typen: Wind und Wachstum), Granit, Getreide, Tiere `1600-2073` mit Schatten, Deko `MIS0-5BOBS`, Feuer `2500-2545`, Schilder `700`, Skelette `547+`, Tor `561/661`.
- **Abnahme:** 0 Platzhalter in den Gruppen `tree`, `stone`, `field`, `animal`, `deco`, `fire`, `sign`; Kontaktbögen gesichtet; Spielszene nach 20 Spielminuten (`--warmup`) mit Waldarbeit und Feldern als Screenshot; Tierbewegung in 6 Richtungen ohne Springen am Anker.
- **Abhängigkeiten:** AP7, AP8.
  [AP9: erledigt, siehe PROGRESS.md. Modul `tools/freedata/modules/nature/` (Paket: `trees`, `ground`, `animals`, `objects`), Test `tools/freedata/tests/test_nature.py`; Eiche aus `modules/demo.py` übernommen. Schilder liegen an 680-695 (nicht 700; 700 ist der Rauch, den `noSign` als Schildschatten nutzt, AP10). Die "Schatten" des Feuers (2530+) sind der Rauch darüber. Zusätzlich Deko-Objekte im Kartengenerator (`deco` in den Kartenbeschreibungen, `mapkit/s2.py` `DECO`).]

### AP10: Gebäude, Flaggen, Grenzsteine, Schiffe
- **Inhalt:** ROM_Z (31 Gebäude x Gebäude, Schatten, Rohbau, Rohbauschatten, Tür; Flaggen `100+20*type`; Grenzstein; Baustellenschilder), Kopien für VIK/AFR/JAP/W*, MAP_0_Z-Gebäudeanimationen (Rauch `692+`, Schweine `2100-2161`, `2180+`, `740+`, Katapultstein `3100-3105`, Grenzflaggen `3150-3169`, HQ-Flagge `3162+`), `BOOT_Z.LST`.
- **Pflichtbezug:** Römer-Werte aus `DOOR_CONSTS`, `TROOPS_FLAG_OFFSET`, `BORDER_FLAG_OFFSET`, `BUILDING_SMOKE_CONSTS` und die `offsets[Romans]` in `nof*.cpp`. Türen und Arbeitspositionen müssen dazu passen.
- **Abnahme:** 0 Platzhalter in `building`, `flag`, `ship`, `bldanim`; Screenshot einer Siedlung mit allen Gebäudegrößen (Größenzeichen erkennbar); Figuren verschwinden an der Tür (Sichtprüfung per Script-Sequenz); Schiff fährt (Hook `game seafaring`).
- **Abhängigkeiten:** AP9.
  [AP10: erledigt, siehe PROGRESS.md. Modul `tools/freedata/modules/buildings/` (Paket: `kit`, `houses`, `props`, `extras`, `ships`, `consts`), Test `tools/freedata/tests/test_buildings.py`; Fällerhütte aus `modules/demo.py` übernommen. Zusätzlich Test-Hook `game place <Name> [site]` (`src/app/game/GameScreen.cpp`) und ui-Test `free_ui_buildings` (`tests/ui/free_buildings.txt`). Rollenkarte korrigiert: MAP_0_Z 536/541 (+100) sind das abgeerntete Feld (`noGrainfield::getHarvestMapLstID`), Gruppe `field` statt `unused`; das Natur-Modul zeichnet sie (Stoppeln).]

### AP11: UI-Symbole
- **Inhalt:** `ROM_ICON` (31x 32x32, Kopien für die anderen Völker), Waren-Icons 2250+, Stapel 2200+, Eselwaren 2350+, Berufs-Icons 2300+. Ein Warenmodell, drei Renderings.
- **Abnahme:** 0 Platzhalter in `icon`, `ware`, `job`; Screenshots von Bauring, Lager-, Inventar- und Werkzeug-Raster bei 1080x2400 `--scale 3`: jedes Symbol unterscheidbar (Sichtprüfung gegen die Namensliste, Bericht als Tabelle "Icon ok/unklar"); Kontrast gegen dunkle UI geprüft.
- **Abhängigkeiten:** AP10 (Gebäudemodelle als Icon-Basis).
  [AP11: erledigt, siehe PROGRESS.md. Modul `tools/freedata/modules/icons/` (`common`, `wares`, `people`, `buildings`), Test `tools/freedata/tests/test_icons.py`. [AP11-Korrektur] Die UI-Symbole (2250+, 2300+, ROM_ICON) sind größer als die Originale (40 bzw. 60 px statt 24/32), weil Weiler sie in ihre Zellen skaliert (`Ui::sprite`); `roles.json` markiert sie mit `"box": "free"`, `check` warnt dort nicht. Jedes UI-Symbol hat einen 1-px-Halo (Kontrast auf dunklem Glas). Stapel und Esellasten behalten die Originalgrößen.]

### AP12: Figuren (BOBs) und Fortbewegung
- **Inhalt:** `puppet.py` fertigstellen; `JOBS.BOB` (96 Körper, Overlays je Beruf, Richtung und dick/dünn, alle 93 bobIds verlinkt, Volks-bobIds auf dieselben Overlays), `CARRIER.BOB` (34 Waren-bobIds), Figurenschatten 900-947, Esel 2000-2050, `BOAT.LST`.
- **Abnahme:** 0 Platzhalter in `figure`, `carrier`, `donkey`, `boat`; Kontaktbogen aller Berufe in 6 Richtungen; In-Game-Sequenz (Straße mit Trägern, Eselstraße, Bootsstraße) ohne Ankersprung; Soldatenränge per Helmbusch unterscheidbar.
- **Abhängigkeiten:** AP11.
  [AP12: erledigt, siehe PROGRESS.md. Modul `tools/freedata/modules/figures/` (`looks`, `walk`, `carts`, `idle`), Test `tools/freedata/tests/test_figures.py`; `puppet.py` zweiteilige Figur, Gesicht, `WALK`, `hold()`; `render.sprite(keep=...)`. Zusätzlich die Leerlauf-Animationen der Träger ROM_BOBS 1726-1773 (Gruppe `figure`), Test-Hooks `game stock|donkeyroads|boatroad` (`GameScreen.cpp`), `USES` in Modulen (build.py hasht genutzte Module mit).]

### AP13: Arbeits- und Kampfanimationen (ROM_BOBS)
- **Inhalt:** alle 1803 Indizes nach `roles.json`: Arbeitsanimationen der `nof*.cpp` (Positionen über `offsets[Romans]`), Geologe, Bauarbeiter und Planierer, Schiffbau, Katapult; Kämpfe für ein Volk, die drei anderen über Kopierregeln.
- **Abnahme:** 0 Platzhalter in `work`, `fight`; Screenshot-Serien für 6 ausgewählte Betriebe und einen Kampf (`attack.txt`-Variante mit freien Daten); `free_ui_smoke` grün.
- **Abhängigkeiten:** AP12.
- [AP13: erledigt, siehe PROGRESS.md. Modul `modules/work/` (kit, field, crafts, fight; Katapult als `buildings/extras.catapult`, auch im Schleuderturm-Symbol), Demo-Modul entfernt; zusätzlich Missionsbilder (Gruppe `ui`, `modules/portraits.py`). Statt der `attack.txt`-Variante neuer ui-Test `free_ui_work` mit Test-Hook `game seek` (Betriebe, Feldarbeiter, Baustelle, Kampf, Katapult). Arbeits-, Kampf- und Missionsbilder in `roles.json` mit `"box": "free"`.]

### AP14: Sounds
- **Dateien:** `tools/freedata/freedata/sound.py`, `tools/freedata/modules/sounds.py`.
- **Inhalt:** 53 Pflichtindizes plus die übrigen 2 Einträge nach Rollen (Ereignis aus `roles.json`), Vogel- und Meer-Loop.
- **Abnahme:** 0 Platzhalter in `sound`; `WEILER_AUDIO_WAV=mix.wav` im Testmodus erzeugt einen Mix ohne Clipping (Peak unter 0 dBFS, per Python-Analyse); Hörprobe-Bericht mit Ereignisliste; Laden übersteht `convertSounds`.
- **Abhängigkeiten:** AP3 (unabhängig von den Grafik-APs, nur der Reihenfolge halber hier).
  [AP14: erledigt, siehe PROGRESS.md. Zusätzlich `tools/freedata/soundreport.py` (Tabelle und Mixanalyse), `tools/freedata/tests/test_sounds.py`, ui-Test `free_ui_audio` (`tests/ui/{free_audio.txt,FreeAudio.cmake}`), Ereignisliste `<mix.wav>.events` im WAV-Modus (`src/app/Audio.{h,cpp}`), Meldungston höchstens alle 0,4 s und ohne Abschwächung (`src/app/game/{Hud.cpp,HudImpl.h}`). Das Modul belegt die ganze `SOUND.LST`, auch die nie gelesenen Einträge (XMIDI 0, 108 Stille).]

### AP15: Kampagne, Missionen, Abschluss
- **Dateien:** `data/free/campaign/spandorf/{campaign.lua,SP01.lua,SP02.lua}`, `src/tools/HeadlessMain.cpp` (`--mission`), `tests/CMakeLists.txt` (`free_missions`), `README.md`, `THIRD_PARTY.md`, `debian/copyright` (Stanza CC0 für `data/free`), `debian/control` (Beschreibung), `data/desktop/*.metainfo.xml`, `data/man/weiler.6`, `src/tools/datatool/Compare.cpp`.
  [AP15a: Kampagne und Missionen erledigt, siehe PROGRESS.md. Quelle `data/free/campaigns/spandorf/` (wie der installierte Ordner), zusätzlich `data/free/CMakeLists.txt` (Kopierschritt), `src/engine/Campaign.{h,cpp}` (`loadCampaign`), `tests/FreeMissions.cmake`, ui-Test `free_ui_campaign` (`tests/ui/free_campaign.txt`), Test-Hooks in `GameScreen.cpp`, Werft-Hinweis in `Sheets.cpp`. Doku, `compare`, Paketbau, Abschluss-QA: AP15b.]
  [AP15b: erledigt, siehe PROGRESS.md. `src/tools/datatool/Compare.{h,cpp}` (`compare --orig --free --out`, verweigert Ausgaben in einem git-Arbeitsbaum, `--baseline` zur Kalibrierung, Platzhalter über `provenance.json` erkannt), Schiffsnamen im freien Modus aus `names.tsv` (`kind=ship`, `shipName()` in `Names.cpp`), SP01-Lagerstätten am Südrand der Nordberge (`deposit`-Features), Doku (README, THIRD_PARTY, debian/copyright und control, metainfo, `weiler.6`, `data/free/README.md`).]
- **Schritte:**
  1. Missionen nach Abschnitt 5 schreiben, Texte de/en, Ziele über die Lua-API (`MissionStatement`, `EnableBuilding`, `AddWares`, `GetWareCount`, `onOccupied`, `SetCampaignChapterCompleted`).
  2. `compare` gegen die lokalen Originale laufen lassen und Befunde sichten.
  3. Dokumentation anpassen: freie Welt, Lizenz, Generator, KI-Hinweis.
  4. Abschluss-QA mit Screenshot-Satz Hoch und Quer.
- **Abnahme:**
  - beide Missionen erscheinen im freien Modus unter "Kampagne";
  - `free_missions` grün;
  - eine manuelle oder skriptgesteuerte Partie SP01 erreicht mindestens Ziel 3;
  - `compare` ohne ungeklärte Befunde;
  - `dpkg-buildpackage` und `lintian --fail-on error` grün;
  - (lokal statt CI) `dpkg-buildpackage -b -us -uc` grün; CI wird erst nach dem Push durch den Nutzer geprüft.
- **Abhängigkeiten:** AP6, AP13, AP14.

**Reihenfolge:** AP1 → AP2 → AP3 (ab hier lauffähig) → AP4 → AP5 → AP6 → AP7 → AP8 → AP9 → AP10 → AP11 → AP12 → AP13 → AP14 → AP15.

### Critical Files for Implementation
- /home/masterq/Projekte/weiler/third_party/rttr/libs/s25main/Loader.cpp
- /home/masterq/Projekte/weiler/src/engine/DataPaths.cpp
- /home/masterq/Projekte/weiler/src/app/menu/DataSetup.cpp
- /home/masterq/Projekte/weiler/third_party/rttr/external/libsiedler2/src/ArchivItem_Bob.cpp
- /home/masterq/Projekte/weiler/third_party/rttr/data/RTTR/gamedata/world/greenland.lua
- Weitere zentrale Dateien: `/home/masterq/Projekte/weiler/src/engine/Names.cpp`, `/home/masterq/Projekte/weiler/src/engine/Campaign.cpp`, `/home/masterq/Projekte/weiler/src/app/menu/Menus.cpp`, `/home/masterq/Projekte/weiler/third_party/rttr/external/libsiedler2/src/libsiedler2.cpp` (`readFolderInfo`/`loadFolder`), `/home/masterq/Projekte/weiler/third_party/rttr/libs/s25main/mapGenerator/Map.cpp`, `/home/masterq/Projekte/weiler/tests/CMakeLists.txt`.