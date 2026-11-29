# Fortschritt freie Spielwelt "Spandorf"

Plan: `tools/freedata/PLAN.md`. Jedes Arbeitspaket (AP) wird von genau einem Agenten umgesetzt, strikt nacheinander.
Jeder Agent hängt hier einen Abschnitt an: erledigt, Abweichungen vom Plan (mit Grund), Ergebnisse der Abnahme,
offene Punkte und Hinweise für die folgenden APs.

## AP1: Inventar, Abdeckungsprüfung, Rollenkarte

**Erledigt**
- Neues Werkzeug `weiler-datatool` (`src/tools/datatool/`, Ziel in `src/CMakeLists.txt`, wird nicht installiert) mit den Unterbefehlen
  - `inventory <S2> [-o datei]`: Strukturinventar als JSON (38 Archive aus PLAN 1.1, PAL5 zuerst geladen und an jeden Load übergeben). Pro Eintrag Typ, w/h, nx/ny, sichtbare Box relativ zum Anker, Spielerpixel ja/nein; CRNG first/last/rate/aktiv/Richtung; Sounds Art/Kanäle/Bits/Samples; BOB: 96 Körper und alle Overlays (h, ny, Box), Linkzahl, je bobId Zahl der Overlays und nyOffset-Spanne. Keine Pixel, Farben, Namen, Samples. Deterministisch, ein Eintrag pro Zeile.
  - `check [<S2>] [--inventory] [--roles] [--rttr] [--free] [-v]`: Pflichtregeln aus PLAN 1.4 (Pflichtdateien über `DataPaths::isGameData`, alle Archive ladbar, jeder Referenz-Index mit gleichem Typ bzw. gleicher Soundart, BOB mit 96 Körpern und mindestens so vielen Links, Mono-WAV an allen `sound.scs`-Indizes, Weltbeschreibung über den echten `GameDataLoader`: Texturpositionen im Bild, `palAnimIdx` zeigt auf eine aktive Palettenanimation, `mapGfx` vorhanden; Paletten, IO/RESOURCE nicht leer). bbox-Abweichung > 50 % und abweichende CRNG-Bereiche nur als Warnung. Freier Modus (Marker `FREEDATA.INI` oder `--free`): PAL5 ohne doppelte Farben, Index 254 = (255,0,143). Mit `--roles`: Abdeckung der Rollenkarte. Exit 0/1, Zusammenfassungszeile `check: N errors, M warnings`.
  - `copies --inventory --roles [-o]`: Kopierregeln als Indexpaare (Eingabe für den Packer in AP2).
- `data/free/reference/inventory.json` (Strukturzahlen der Originale), `roles.json` (460 Rollen, 18 Kopierregeln, 25 Gruppen), `README.md` (Formate, Vorrangregel, Regeneration, rechtlicher Hinweis).
- Tests: `datatool_roles` (ohne Originaldaten, läuft in CI) und `datatool_inventory_original` (`tests/DatatoolInventory.cmake`, nur mit `WEILER_TEST_DATA`: zwei Läufe gleich, gleich der Referenz, kein `"colors"/"pixels"/"name"/"data"` im JSON, Originale bestehen `check` mit Rollen, Negativtest mit fehlender `MAP_2_Z.LST` und TEX6 als TEX5 muss scheitern).
- Rollenrecherche (Code-Referenzen aus `Loader::fillCaches`, `nof*.cpp`, `MilitaryConsts`, `JobConsts`, `MapLoader`, `noSign`, `nobUsual`, Weiler `src/app` usw.) in vier parallelen Teilrecherchen, zusammengeführt und mit `check --roles` geprüft.

**Abweichungen vom Plan (mit Grund)**
- Zusätzliche Dateien `Json.{h,cpp}` (kleiner JSON-Leser/-Schreiber; Boost.JSON gibt es erst ab Boost 1.75, das Projekt verlangt 1.74) und `Roles.{h,cpp}`.
- Weltbeschreibung nicht per Regex, sondern mit dem echten `GameDataLoader` gelesen (prüft exakt, was das Spiel lädt). `sound.scs` über `libsiedler2::loadMapping` wie `convertSounds`.
- Kampf-Kopien: Die Völkerbereiche in ROM_BOBS sind nicht deckungsgleich (andere Frame-Zahlen/Wiederholungen, nur 402 von 857 Indizes als Bereich kopierbar). Statt Bereichs-Kopien gibt es die Tabellen-Kopierregel `"table": "fights"`, die die Paare aus `FIGHT_ANIMATIONS`/`HIT_SOLDIERS` berechnet (Römer-Frame an gleicher Position). `Loader::fillCaches` fällt nur für nicht native Völker auf die Römer zurück, Kopien sind also nötig (oder später eine Änderung in third_party/rttr, bewusst nicht gemacht).
- Winterdateien: `WROM_Z` hat Indizes, die `ROM_Z` fehlen (Minentüren 304/309/314/319, Katapult-Rohbauschatten 333). Daher Kopie `WROM_Z <- ROM_Z` plus eigene Rollen dafür, und `WVIK/WAFR/WJAP_Z <- WROM_Z` (WAFR/WJAP haben 324, das WROM im Original fehlt; die Auflösung läuft über die Kopierkette).
- TEX6/TEX7 sind keine Kopien von TEX5 (TEX6 nutzt `palAnimIdx` 7 für Lava), sondern haben eigene Rollen (`terrain`).
- Neue Gruppe `unused` für belegte, aber nie gelesene Indizes (müssen mit gleichem Typ existieren, Platzhalter darf bleiben) und `ui` für die Missionsbilder.
- `check` meldet eine referenzierte, aber inaktive Palettenanimation als Fehler (im Plan nicht festgelegt; im Original sind alle referenzierten aktiv).
- PLAN.md korrigiert (markiert mit `[AP1-Korrektur]`/`[AP1: geprüft]`): MAP_0_Z 1124 Einträge, Abtastraten aus `sound.scs`, TEX-Reihenfolge, IO/RESOURCE-Nutzung, Kampf-Kopierregel, Dateiliste, Test `datatool_roles`, Hinweis in AP2.

**Abnahme**
- `./build/src/weiler-datatool inventory $S2 -o a.json` zweimal: `cmp` gleich, gleich `data/free/reference/inventory.json` (auch per ctest).
- `./build/src/weiler-datatool check $S2 --inventory data/free/reference/inventory.json --roles data/free/reference/roles.json`:
  `inventory: 38 archives, 7755 indices compared` / `sound.scs: 53 indices checked` / `world: 3 landscapes, 14 edges, 70 terrains, 23 palette animations checked` / `roles: 8074 indices, 3229 by role, 4845 by copy rule, 0 unassigned; 460 roles, 18 copy rules` / `check: 0 errors, 0 warnings`.
- `grep -c '"colors"\|"pixels"' data/free/reference/inventory.json` = 0; Review: nur Strukturzahlen. Porträtnamen aus `PortraitConsts.h` wurden aus `roles.json` entfernt.
- `cmake -S . -B build -G Ninja && ninja -C build`: grün. `ctest --test-dir build -LE ui --output-on-failure`: 7/7 bestanden (inkl. `datatool_roles`, `datatool_inventory_original`).

**Offene Punkte**
- Einige `unused`-Bedeutungen sind nur aus Größen geschätzt (MAP_0_Z 20-67, 2051-2056, 2298/2299, 2349; ROM_Z 2/3, 180-187; ROM_BOBS 213-218, 1774; IO/RESOURCE). Für die Funktion egal, sie bleiben Platzhalter.
- Rechtliche Einschätzung, dass Strukturzahlen und Rollenbeschreibungen unbedenklich sind: Entwurf, vor Veröffentlichung von einem Menschen zu bestätigen.
- `inventory` liest BOB-Overlays ohne Link nicht (libsiedler2 lädt sie nicht); im Original sind alle 2269/602 verlinkt.

**Hinweise für AP2 ff.**
- AP2: Kopien über `weiler-datatool copies` beziehen. Vorrang: Index-Kopie (Bereich/Tabelle) > eigene Rolle > Archivkopie (README). LST-Anzahl wie im Original schreiben (z.B. WROM_Z 600, ROM_BOBS 2600, BOAT 50), damit nichts verrutscht. BOB: Links für alle bobIds (JOBS 93, CARRIER 34), Overlays aller Links müssen existieren.
- AP3: `check <free/S2> --inventory ... --roles ...` als Build-Gate; die Gruppenstatistik (`check -v`) ist die Basis für `build.py --report`. Platzhalter-Töne an den `sound.scs`-Indizes mono; Abtastrate je Index wie in `sound.scs` (6000-11025 Hz), sonst klingen sie falsch.
- Pflicht ohne Nullprüfung im Code (Absturz bei Fehlen): ROM_Z 450/451/455/456, Mühlenflügel 460-496, Hafenfeuer 500-535 (Römer/Japaner). Sie sind im Inventar, die Typprüfung deckt sie ab.
- Indizes, die der Code liest, die aber im Original fehlen (bleiben leer, Code toleriert null): MAP_0_Z 283-289/433-439 (Baumtyp 5, Frames 8-14), 651, 693/694/696/697, 2330; ROM_Z 449 und die Addon-Slots.
- AP10: Der Code liest Türen (250+5*type+4) auch für Minen im Sommer; im Original nur im Winter belegt. Nichtrömische Völker nutzen fürs Hafenfeuer MAP_0_Z 740-747.
- AP12: JOBS.BOB-bobIds 54-92 sind "Arbeiter trägt Ware heim" (`getCarryID`), nicht `JOB_SPRITE_CONSTS`; CARRIER.BOB-bobId = `GoodType`.
- AP14: Vogel-/Meeresgeräusche (87-91, 98-100) und Index 0 (XMIDI), 108 werden in Weiler nicht abgespielt; 16 Bit mono ist ok (SDL konvertiert), der `fmt `-Chunk muss direkt nach dem RIFF-Header stehen (libsiedler2 liest 44 Byte fest).

## AP2: Packer mit BOB- und DAT/IDX-Writer

**Erledigt**
- `src/tools/datatool/BobWriter.{h,cpp}`: `encodeBob` (Header 0x01F6, Körper-Farbblock, 96 Bildheader, 6 Richtungsblöcke, Overlays, Links), Zeilenkodierung `encodePlayerRow` exakt invers zu `ArchivItem_Bitmap_Player::load(..., absolute=true)`. Gleiche Zeilen werden je Block nur einmal gespeichert; Overlay landet im Block der Richtung des ersten Links, der es nutzt (so liest es `ArchivItem_Bob::load`). Grenzen (Breite 32, nx 16, Höhe/ny 0-255, Block <= 65535 Byte, Links Vielfaches von 96) werden mit Meldung abgewiesen.
- `src/tools/datatool/DatIdxWriter.{h,cpp}`: `writeArchiveItem` (gemeinsam für LST und DAT), eigener `writeLst`, `writeDatIdx` (IDX: Anzahl, je 16 Byte Name, Offset, 6 Nullbytes, Typ; DAT: Typ + Daten; leere Einträge Typ 0).
- `src/tools/datatool/Pack.{h,cpp}`, Unterbefehl `pack <src> <out> [--inventory] [--roles | --copies] [--no-trim] [-v]`: Archivordner (`*.LST/.DAT/.BBM/.LBM/.BOB`) im Quellbaum, Namen über `readFolderInfo`, BMP über `loader::loadBMP`, nur palettiert, BMP-Palette muss an jedem benutzten Index PAL5 gleichen (keine Farbsuche), Items über den palettierten `create`-Pfad, Randtrimmen mit nx/ny-Korrektur (RLE, Schatten, Player), WAV-Normalisierung (beliebige Chunk-Reihenfolge -> kanonischer 44-Byte-Header), XMIDI/MIDI, Fonts (Ordner), `.empty`, `paletteanims.txt`, `FREEDATA.INI` wird kopiert. Kopierregeln aus `--roles` (+`--inventory`, intern über `writeExpandedCopies`), `--copies` oder `<src>/copies.json`; Vorrang Index-Kopie > eigener Eintrag > Archivkopie, Ketten und Zyklenerkennung; Eintragszahl = max(höchster Index + 1, Inventar). Deterministische Ausgabe.
- `src/tools/datatool/SelfTest.{h,cpp}`, Unterbefehl `selftest [--work] [--keep] [--original <S2>]`: synthetischer Quellbaum (eigene Palette, alle Typen, lange Läufe > 63/127/255, Trim, top-down-BMP, Raw mit 0/254, WAV mit Zusatz-Chunk und ungerader Länge, XMIDI, Font, DAT-Name, Leereintrag, LBM mit Lücken in den Zyklen, BOB mit 96 Körpern, 7 Overlays, 2 bobIds und y-Versätzen, Kopierregeln aller Arten), zweimal packen (Bytegleichheit), Laden mit libsiedler2, pixelgenauer Vergleich relativ zum Anker inkl. Spielerschicht, BOB über `getBody`/`getOverlay`, 8 Negativfälle. Mit `--original`: jedes Original-Archiv mit den Writern neu schreiben, laden, vergleichen, danach löschen.
- `data/free/reference/FORMAT.md` (verbindliche Quellbaum-Beschreibung), Verweis in `README.md`.
- Tests: `datatool_selftest` (CI, `tests/DatatoolSelftest.cmake`: Selbsttest plus CLI-`pack` auf denselben Baum, alle Dateien bytegleich), `datatool_roundtrip_original` (nur mit `WEILER_TEST_DATA`).
- `check` (freier Modus) prüft zusätzlich: PAL5 enthält Weiß.

**Abweichungen vom Plan (mit Grund)**
- LST wird nicht über `libsiedler2::write` geschrieben, sondern mit eigenem `writeLst` (gleiches Format), weil die Palette je Eintragstyp gewählt werden muss: unkomprimierte Bitmaps (`bitmap`) werden mit einer Palette ohne Transparenz geschrieben, sonst macht `print()` aus Index 254 eine 0. Fonts brauchen eine Palette, die libsiedler2-LST-Writer reicht nur eine durch.
- Paletten liegen als Archivordner vor (`GFX/PALETTE/PAL5.BBM/0000.palette.act`), nicht als `GFX/PALETTE/PAL5.act` (einheitliche Regel; PLAN 3.1 korrigiert).
- Farbzyklen: libsiedler2 macht beim Laden jeden Zyklus mit Rate > 0 aktiv und vorwärts (`if(rate) isActive = moveUp = true`). Der Packer schreibt inaktive Zyklen daher mit Rate 0 (Warnung, falls eine Rate angegeben war), füllt Lücken mit inaktiven Zyklen, weist aktive Zyklen mit Rate 0 ab. Die LBM-CMAP ist PAL5 ohne Tausch von Index 0/254 (libsiedler2 tauscht sonst bei Paletten mit Transparenz).
- Zusätzliche Prüfungen vor dem Schreiben (in libsiedler2 still fehlerhaft): Player-Bitmaps > 65535 Byte (16-Bit-Offsets laufen über), Schattenläufe > 255 Pixel (8-Bit-Zähler laufen über).
- Zusätzlicher Test `datatool_roundtrip_original` (Writer gegen alle 38 Originalarchive; lokal, nichts bleibt liegen). Kein `unpack`-Befehl, damit keine einfache Extraktion von Originalgrafik entsteht.
- Kein Änderungsbedarf an `third_party/rttr`.

**Abnahme**
- `ctest --test-dir build -R datatool_selftest`: bestanden (`selftest: 495 checks, 0 failed`, `command line pack: 11 files identical`).
- Synthetische BOB: `getBody` liefert alle 96 Körper, `getOverlay` für alle 192 Links Overlay und y-Versatz pixelgleich inkl. Spielerschicht (Teil des Selbsttests).
- Mini-LST aus `weiler-datatool pack` lädt mit `libsiedler2::load` fehlerfrei (alle Einträge verglichen, auch `scanArchive` des Inventars).
- `datatool_roundtrip_original`: `original round trip: 10818 items compared`, 0 Abweichungen; JOBS.BOB (2269 Overlays) passt mit Zeilen-Deduplikation in die 65535-Byte-Blöcke (254244 Byte gesamt), CARRIER.BOB ebenso.
- Integrationsprobe (nur lokal im Scratchpad, nicht im Repo): Wegwerf-Platzhalterbaum aus `inventory.json` (11118 Dateien) -> `pack --inventory --roles` (38 Archive, 7810 Einträge, 0 Fehler, 0,2 s) -> `check ... --inventory --roles`: `check: 0 errors` (nur Box-Warnungen der vollflächigen BOB-Körper); `weiler` offscreen mit diesen Daten (Karte nur temporär lokal kopiert) startet ein Spiel, Screenshot zeigt Terrain, Objekte, Schatten und Spielerfarbe, kein Fehler im Log.
- `ninja -C build`: grün. `ctest --test-dir build -LE ui --output-on-failure`: 9/9 bestanden.

**Offene Punkte**
- `pack` löscht keine veralteten Dateien im Ausgabeordner; die Build-Regel (AP3) sollte den Ordner vorher leeren.
- Overlays ohne Link werden gespeichert, aber von libsiedler2 nie geladen (wie im Original keine vorhanden).
- Keine Prüfung, dass Player-Bitmaps nur Spielerfarben 128-131 als Spielerschicht nutzen sollen: Indizes 128-131 in RLE-Bildern bleiben normale Farben (im Spiel dann nicht eingefärbt).

**Hinweise für AP3 ff.**
- Quellbaum nach `data/free/reference/FORMAT.md`; Packen mit `weiler-datatool pack <src> <out> --inventory data/free/reference/inventory.json --roles data/free/reference/roles.json`. Platzhalter für Indizes, die per Index-Kopie gefüllt werden (Kampfframes ROM_BOBS), sind unnötig (sonst Warnung "own entries replaced").
- PAL5 braucht Weiß (255,255,255) und Pink (255,0,143) an 254; PLAN 2.3 korrigiert (253 = Weiß).
- Platzhalter nur in der Inventar-`box` zeichnen, Rest Index 254: volle 320x200-Player-Leinwände sprengen das Format; getrimmt wird automatisch.
- `SOUND.LST` 0 ist XMIDI (Weiler spielt es nicht): minimales XMIDI wie `makeXMidi` in `SelfTest.cpp` genügt. `RESOURCE.DAT` enthält 3 Fonts und eine Palette, `IO.DAT` unkomprimierte Bitmaps (`<i>.bmp` ohne Typwort).
- Body-Dateinamen `f<fat>_d<dir>_s<step>.ny<y>.bmp`, Richtungen nach `ImgDir` (0 E, 1 SE, 2 SW, 3 W, 4 NW, 5 NE); Links `links.txt` im `writeLinks`-Format.
- Für Python: BMP mit `putpalette(PAL5)` schreiben und nicht neu quantisieren lassen (`Image.save` mit Modus "P"); der Packer weist abweichende Paletten an benutzten Indizes ab.

## AP3: Platzhalter-Datensatz, Build-Integration, erste Karte, freie Headless-Tests

**Erledigt**
- Generator `tools/freedata/build.py` (Orchestrator) mit Toolkit `tools/freedata/freedata/` (`manifest.py`: benötigte Einträge aus Inventar, Rollen und expandierten Kopierregeln, `Job`; `roles.py`; `palette.py`: vorläufige PAL5 nach PLAN 2.3, alle Bereiche reserviert, 256 eindeutige Farben, 253 Weiß, 254 Pink; `bmpio.py`: 8-Bit-BMP mit voller PAL5 und RTTR-Dateinamen; `world.py`: Regex-Parser der Atlas-Positionen aus `RTTR/gamedata/world/*.lua`; `wav.py`: 16-Bit-Mono-WAV, minimales XMIDI, Raten aus `sound.scs`, Holz-Klack).
- Module `tools/freedata/modules/`: Registry `__init__.py` (Schnittstelle dokumentiert), `palette.py` (echtes Modul: PAL5.BBM und die Paletteneinträge in MAP_0_Z 0 und RESOURCE.DAT 1), `placeholder.py` (alle übrigen Einträge: Formen je Rollengruppe in der Inventar-box, Spielerfarbband, Ellipsenschatten, Terrain-Atlas je Terrainart mit Wasser/Lava auf den Farbzyklen, Kanten mit ausgefranstem Rand, Straßen, Töne je Index in der `sound.scs`-Rate, XMIDI an 0, 3 Fonts, BOBs mit Kegelkörpern und je bobId/Richtung einem Kopf-Overlay, Links mit Wipp-Versatz).
- `provenance.json` im Quellbaum (Eintrag -> Modul, Modul -> placeholder ja/nein, Code-Hash); `build.py --report [--groups a,b]` gibt den Platzhalteranteil je Rollengruppe aus (Exit 1, wenn in den genannten Gruppen Platzhalter bleiben).
- `weiler-datatool randommap` (`src/tools/datatool/RandomMap.{h,cpp}`): `rttr::mapGenerator` mit `RandomUtility(seed)`, nur quadratisch, Name/Autor im Header gesetzt (Karte wird mit neuem Header umkopiert, weil `Map::name` konstant "Random" ist), Name höchstens 19 Zeichen.
- Build: Option `WEILER_FREE_DATA` (Default ON, `CMakeLists.txt`), `data/free/CMakeLists.txt` (Python-Prüfung numpy+PIL, sonst Warnung und keine freie Welt; Schritte copies -> build.py -> `BuildFreeData.cmake`: Ausgabeordner leeren, pack, randommap `--seed 4711 --players 4 --size 96` -> `DATA/MAPS4/SP4WIND.WLD` "Vier Winde", check als Build-Gate, LICENSE/README kopieren), Ziel `weiler_free_data` (ALL), Installation nach `${WEILER_INSTALL_DATADIR}/free`, Compile-Definition `WEILER_FREE_DATA_DIR=<build>/freedata/free` am `weiler_engine` (nur Entwicklungsbuild, noch ungenutzt bis AP4).
- `data/free/{FREEDATA.INI,LICENSE (CC0-1.0, Text aus /usr/share/common-licenses),README.md}`; `debian/control` Build-Depends `python3, python3-numpy, python3-pil`.
- Tests (`tests/CMakeLists.txt`, nur registriert, wenn die freie Welt gebaut wird): `free_check`, `free_headless_determinism` (30 min), `free_damaged_files`, `free_foreign_figures`, `free_replay`, `free_ui_smoke` (Label `ui`, `tests/ui/free_smoke.txt`: Welt-, Bauring- und Figuren-Screenshot, Holzfäller setzen, Straße zum HQ, `game expect connected`). `DamagedFiles.cmake`, `ForeignFigures.cmake` und `Replay.cmake` haben dafür die Variablen `MAP` (und `MAP2`) mit dem bisherigen Default.
- `FORMAT.md` ergänzt (provenance.json, Transparenz in LBM).

**Abweichungen vom Plan (mit Grund)**
- Transparenz im Terrain-Atlas ist Index 0, nicht 254: `LoadLBM` setzt für S2-LBMs ohne Maske Index 0 transparent. Der erste Screenshot zeigte pinke Kanten; Kanten/Straßen nutzen jetzt 0. In FORMAT.md und PLAN AP8 vermerkt.
- `copies.json` liegt nicht im Quellbaum: der Packer liest die Regeln mit `--inventory --roles`. build.py bekommt die expandierten Regeln (`weiler-datatool copies`) nur, um die per Index-Kopie gefüllten Kampfframes nicht zu erzeugen.
- Platzhalter werden nur für Schlüssel erzeugt, die kein echtes Modul beansprucht (statt "alles Platzhalter, dann überschreiben"): spart Zeit, `provenance.json` bleibt eindeutig. Ein Schlüssel darf nur einem echten Modul gehören (sonst Abbruch).
- BOB- und LBM-Dateien sind je eine Einheit (Schlüssel `<archiv>:*`), weil Overlays/Links bzw. Atlas/Farbzyklen zusammengehören; im Report werden sie in Körper, bobIds bzw. Einträge aufgeteilt.
- Zusätzliches echtes Modul `palette` und Toolkit-Dateien `world.py`, `wav.py` (Grundlage für AP8/AP14).
- Pack/Karte/Check in einem CMake-Skript (`data/free/BuildFreeData.cmake`), damit das Build-Log nur die Zusammenfassungszeilen zeigt (volle Ausgabe bei Fehler). Python läuft mit `-B` (kein `__pycache__` im Quellbaum).
- Die 322 Warnungen von `check` sind ausschließlich Box-Abweichungen kopierter Archive (andere Völker, Winter, MAP_1_Z, Kampfkopien); die eigenen Archive haben keine.
- dpkg-buildpackage lief in einer Kopie des Quellbaums im Scratchpad (kein Schreiben ins Repo oder dessen Elternordner), mit `DEB_BUILD_OPTIONS=nocheck`.

**Abnahme**
- Frischer Build der freien Daten (`rm -rf build/freedata; ninja -C build weiler_free_data`): 0,55 s gesamt (build.py 0,3 s für 268 Jobs/4163 Dateien auf 12 Kernen, pack 0,1 s). Ergebnis 12 MB. Zwei Läufe ohne Cache: alle 44 Dateien von `build/freedata/free` bytegleich. Inkrementell: Änderung an `modules/palette.py` -> `1 jobs run, 267 cached`.
- `build.py`: `2864 keys, 4163 files ... placeholders 3226 of 3229 units`; `pack: 38 archives, 7810 items (2912 own, 4898 copied), 0 errors, 0 warnings`; `check: 0 errors, 322 warnings`.
- `ctest --test-dir build -R free_`: 6/6 bestanden (free_check, free_headless_determinism 5,3 s, free_damaged_files, free_foreign_figures, free_replay, free_ui_smoke). Ausgaben echt, kein Überspringen (z.B. `damage test SP4WIND.WLD: 60 copies, 15 rejected, 45 played`, `new game: playback equal`, Steinmetz arbeitet).
- `weiler-headless --data build/freedata/free/S2 --map DATA/MAPS4/SP4WIND.WLD --ais 3 --minutes 10 --hash`: `Simulated 12000 GF in 0.2 s`, `statehash 8cd2cb5702b6c028`.
- `weiler --data build/freedata/free/S2 --size 1080x2400 --scale 3 --script tests/ui/free_smoke.txt --map DATA/MAPS4/SP4WIND.WLD --ais 1` (offscreen): kein `[script] FAIL`, `expect connected : ok`. Screenshots zeigen Terrain (Wiese, Sand, Wasser), Bäume, Steine, Tiere, HQ, Grenzflaggen, Träger auf der Straße, Bauring mit Icons.
- `cmake -S . -B build -G Ninja && ninja -C build`: grün. `ctest --test-dir build -LE ui --output-on-failure`: 14/14 bestanden.
- Konfiguration mit `-DWEILER_FREE_DATA=OFF`: fehlerfrei, keine `free_`-Tests registriert.
- `DESTDIR=... ninja -C build install`: enthält `usr/local/share/weiler/free/{LICENSE,README.md,S2/...}` inkl. `S2/DATA/RESOURCE.DAT`.
- `dpkg-buildpackage -b -us -uc` (ohne root, Build-Abhängigkeiten laut `dpkg-checkbuilddeps` vorhanden; in einer Kopie des Quellbaums im Scratchpad, `DEB_BUILD_OPTIONS="parallel=12 nocheck"`): erfolgreich, `weiler_0.1.0_amd64.deb` enthält `usr/share/games/weiler/free/S2/DATA/RESOURCE.DAT` (und LICENSE, README, alle 44 Dateien); `weiler-datatool` wird nicht installiert.
- Screenshots (lokal, Scratchpad): `free_world.png`, `free_ring.png`, `free_figures.png` (1080x2400), `free_zoomout.png` (2400x1080, Insel mit Wasser).

**Offene Punkte**
- `debian/copyright` hat noch keine CC0-Stanza für `data/free` und die erzeugten Daten (AP15); vor einer Veröffentlichung nachziehen, Lizenzwahl [A3] menschlich bestätigen.
- `WEILER_FREE_DATA_DIR` ist definiert, aber noch nicht im Code benutzt (AP4: `DataPaths`).
- Die Zufallskarte ist ein Platzhalter für "Vier Winde" (AP6). Ihr Inhalt hängt vom Kartengenerator des Kerns ab; der Test `free_foreign_figures` besteht nur, weil Spieler 0 Steine in Reichweite hat.
- Lintian wurde nicht ausgeführt (Abnahme erst in AP15).
- `free_ui_smoke` im Debian-Container ohne GPU ungeprüft (wie alle `ui`-Tests).

**Hinweise für folgende APs**
- **Neues Grafikmodul** = Datei `tools/freedata/modules/<name>.py` (oder Paket `modules/<name>/`) mit `NAME = '<name>'`, `PLACEHOLDER = False`, `plan(ctx)` und `run(params, out)`; danach den Namen in `MODULES` in `modules/__init__.py` eintragen. Mehr ist nicht nötig, alles Nicht-Beanspruchte bleibt Platzhalter. Minimalbeispiel: `modules/palette.py`.
  - `plan(ctx)` (Hauptprozess) gibt `freedata.manifest.Job(name, keys, params)` zurück. `ctx.manifest.required` ist `{(archiv, index): inventar-item}` aller nötigen Einträge (Schlüssel `(archiv, None)` für ganze BOB/LBM-Dateien), `ctx.manifest.roles.find(archiv, index)` liefert die Rolle (Gruppe, Formel), `ctx.manifest.roles.in_group('tree')` alle Rollen einer Gruppe, `ctx.world` den Atlas aus den Lua-Dateien, `ctx.sound_rates` die Raten aus `sound.scs`. Jobs klein schneiden (z.B. je Rolle), damit Änderungen nur Teile neu rechnen und die 12 Kerne genutzt werden.
  - `run(params, out)` (Worker) schreibt genau die Dateien der Job-Schlüssel nach `out/<archivpfad>/` im FORMAT.md-Schema (`bmpio.write_entry(ordner, index, 'rle', pixel, nx, ny)`). build.py prüft, dass genau die geplanten Schlüssel entstehen.
  - Alles, wovon ein Job abhängt (außer dem Code des Moduls und des Toolkits `freedata/`), muss in `params` stehen; sonst greift der Cache nicht. Zusätzliche Eingabedateien also einlesen und in `params` legen. Eine Änderung in `freedata/` rechnet alle Jobs neu (gewollt: z.B. Palette).
  - Ein Schlüssel gehört genau einem echten Modul (Konflikt = Abbruch). Abnahme "0 Platzhalter in Gruppe X": `python3 tools/freedata/build.py --report --out build/freedata/src --groups X,Y` (Exit 1 bei Rest).
  - BOB (AP12) und LBM (AP8) werden als Ganzes beansprucht (`(archiv, None)`); der Platzhalter-Code für BOB/Atlas in `modules/placeholder.py` (`_bob`, `_atlas`) zeigt das erwartete Dateilayout.
- Bitmaps nur mit `freedata.bmpio` schreiben (volle PAL5); Indizes aus `freedata.palette` (`shade`, `indices`, `PLAYER`, `SHADOW`), nie Farben suchen. AP7 darf die Farbwerte in `palette.py` ändern, aber nicht die Bereiche und nicht 0/253/254.
- AP4: Daten-Ordner im Build `build/freedata/free` (`WEILER_FREE_DATA_DIR`), installiert `<appData>/free`. Marker `S2/FREEDATA.INI` (`[freedata] name=Spandorf`).
- AP5: `tests/ui/free_smoke.txt` tippt den Ring-Eintrag über den Anzeigenamen (`ui:ring:Holzfäller`); bei der Umbenennung auf "Fällerhütte" anpassen.
- AP6: Karte in `data/free/BuildFreeData.cmake` erzeugt, Testkarte `_free_map` in `tests/CMakeLists.txt`; `randommap` bleibt als Werkzeug.
- AP8: In LBM ist Index 0 transparent (nicht 254), siehe FORMAT.md; `freedata/world.py` liefert Positionen, Art und `palAnimIdx` aller Terrains, Kanten und Straßen.
- AP14: `freedata/wav.py` (`write_wav`, `sound_rates`) ist die Basis; Raten je Index unbedingt aus `ctx.sound_rates`.

## AP4: App-Integration: Auswahl, Umschalten, Spielstände

**Erledigt**
- `DataPaths`: `enum class DataSet {Original, Free}`, Felder `originalData`, `freeRoot`, `freeGameData`, `freeName` (aus `FREEDATA.INI`, `name=`), `dataSet`, `baseLangDir`; `gameData` bleibt der aktive Ordner. Neu `isFreeData` (Marker + `isGameData`), `hasOriginalData` (ein freier Ordner zählt nie als Original), `hasFreeData`, `has(set)`, `selectDataSet`, `dataSetKey`, `campaignDirs()`, `applyGameData()` (nur GAME-Mapping). Suche der freien Welt: `$WEILER_FREE_DATA` (allein, Wurzel oder `S2`), `<appData>/free`, `WEILER_FREE_DATA_DIR` (Entwicklungsbuild). `detect(arg, remembered, dataSetSetting)`: ein freier Ordner per `--data`/`WEILER_DATA` startet frei (Original wird dann wie ohne Argument gesucht), ein explizites Original-Argument gewinnt, sonst entscheidet `data.set=free|original`, solange die freie Welt existiert.
- `App::switchDataSet(set)`: Einstellung speichern, Menühintergrund freigeben, `SpriteAtlas::clear()`, Effekte stoppen (`Audio::stopAll`), GAME ummappen, Start-Dateien neu laden, Textdomain neu binden; bei Fehler zurück auf den alten Datensatz. `App::run` ruft `apply()` jetzt einmal direkt nach `detect`.
- `ensureStartFilesLoaded()` merkt sich den geladenen `<RTTR_GAME>`-Ordner statt eines statischen Flags und lädt bei einem anderen Ordner neu.
- DataSetup: Primärknopf "Freie Spielwelt Spandorf spielen" (Missing, Text angepasst), im Modus Unreachable als dritter Knopf; "Ordner wählen" wird Sekundärknopf. Querformat: langer Knopf in eigener Zeile. Aufruf aus den Einstellungen (`createDataSetupScreen(app, true)`, "Gold Edition einrichten"): kein Freiwelt-Knopf, "Zurück" statt "Beenden". Test-Hooks `expect free|nofree`.
- Einstellungen: Abschnitt "Spielwelt" ganz oben mit zwei Knöpfen "Gold Edition" / "Spandorf (frei)" (aktiver = Primär, fehlender deaktiviert) plus Hinweiszeile; ohne Originaldaten Knopf "Gold Edition einrichten".
- Spielmenü: Kachel "Spielwelt" (nur wenn beide Datensätze da sind) mit Rückfrage. `GameScreen::switchDataSet`: synchron nach `SAVE/datasetswitch.sav` speichern, über `startGame` schließen, umschalten, laden; Kamera, Zoom, Tempo und Pause bleiben. Eine neue Spielaufzeichnung beginnt (wie beim Laden).
- Völker: im freien Modus keine Volkswahl in "Neues Spiel", alle Spieler Römer (`makeSkirmishSetup(..., sameNation)`; auch `--map` und Menühintergrund).
- Karten: `scanMaps`/`MapEntry` exportiert (`Menus.h`), Karten ohne `DATA/MAP_<gfx>_Z.LST` im aktiven Datensatz fallen weg. Menühintergrund: Fallback auf Grünlandkarten des aktiven Datensatzes (freie Welt: "Vier Winde").
- Kampagnen: `loadCampaigns(extraDirs)`, im freien Modus zusätzlich `<freeRoot>/campaigns` (`DataPaths::campaignDirs()`); Text bei leerer Liste im freien Modus angepasst.
- Spielstände: Sidecar `<datei>.sav.ini` (`dataset=…`, `version=…`, `WEILER_VERSION` aus `PROJECT_VERSION`) bei jedem `saveTo` und beim Weltwechsel; Badge (Name der anderen Welt) in beiden Laden-Listen, nur bei Spielständen der jeweils anderen Welt. `datasetswitch.sav` heißt in der Liste "Vor dem Wechsel der Spielwelt".
- Fußzeile des Hauptmenüs im freien Modus "Freie Spielwelt Spandorf · GPL".
- `weiler-headless --free`.
- Tests: `ui_datasetup_free` (Label ui, ohne Originaldaten: `datasetup4.txt`, `datasetup5.txt` über `DataSetup.cmake -DFREE=…`), `ui_free_switch` (Label ui, braucht Originaldaten: `free_switch.txt`, `FreeSwitch.cmake` vergleicht drei `game dump`-Blöcke), `free_headless_option` (CI). Test-Hooks: Menüs `game expect dataset original|free`, Punkt `backdrop:` (Menühintergrund geladen). `ui_datasetup` setzt `WEILER_FREE_DATA` auf einen leeren Pfad, damit das alte Verhalten geprüft bleibt.
- README.md (Game data), `tests/ui/README.md`.

**Am Code geprüfte Annahmen**
- Loader-Neuladen: `Loader::loadImpl` lädt neu, wenn sich die aufgelöste Datei ändert (Schlüssel `ResourceId` = Dateistamm). Start-Dateien werden beim Umschalten neu geladen, `convertSounds` ist idempotent, `colors` (RTTR-Asset) bleibt. Spielarchive werden erst beim nächsten `GameLoader::load` ersetzt.
- **Fehlerfall gefunden:** `Loader::fillCaches` überspringt nicht geladene Völker, deren Caches zeigten danach in freigegebene Archive des alten Datensatzes (JOBS.BOB, ROM_BOBS). `SpriteAtlas::preloadGameSprites` liest alle Völker-Caches: Absturz nach Gold (4 Völker) -> frei (nur Römer). Behoben in `third_party/rttr/libs/s25main/Loader.cpp` (Caches nicht geladener Völker werden geleert), vermerkt in THIRD_PARTY.md.
- GL-Ressourcen: RTTR legt keine GL-Texturen an; einzig der Sprite-Atlas (Handles mit Generation, `clear()`) und der `TerrainLayer` (gehört zur `WorldView` des geschlossenen Spiels bzw. Hintergrunds) halten GPU-Daten. Sounds: `Audio::loadSound` je Archiv-Item, neue Items laden neu.
- gettext: `mygettext::bindtextdomain` verwirft den aktiven Katalog, der nächste `gettext` lädt neu. Rebind läuft in `App::applyLanguage()`, sobald `langDir` wechselt; ein freier Katalog wird unter `<freeRoot>/languages/rttr-de.mo` erwartet (gibt es noch nicht, AP5).
- `DataPaths::apply()` darf nicht zweimal laufen (`LOG.setLogFilepath` wirft, sobald das Log offen ist).

**Abweichungen vom Plan (mit Grund)**
- Statt `reloadStartFiles()` ein `ensureStartFilesLoaded()` mit Ordner-Schlüssel: jeder Pfad (Start, DataSetup, Umschalten, Hintergrund) lädt automatisch passend.
- Änderung an `third_party/rttr` (`fillCaches`), siehe oben; ohne sie stürzt das Umschalten ab.
- Wahl in den Einstellungen als zwei Knöpfe statt Segmentsteuerung (deaktivierbar). Zusätzlich "Gold Edition einrichten" (DataSetup aus dem Menü), sonst käme man im freien Modus ohne Neustart nicht zu den Originaldaten.
- Spielmenü-Wechsel speichert synchron (`Session::save`), damit ein Fehler vor dem Umschalten erkannt wird; Kamera/Tempo/Pause werden übernommen (sonst wäre "Spielzeit gleich" im Test nicht exakt prüfbar).
- Badge nur für Spielstände der anderen Welt (weniger Rauschen; [A6] bleibt: kein automatisches Umschalten).
- `weiler-headless --free` ändert nichts an den Völkern (Logiktests, Hashes bleiben vergleichbar).
- Testnamen: `ui_free_switch` statt `free_ui_switch`; zusätzlich `datasetup5.txt`, `FreeSwitch.cmake`, `free_headless_option`.

**Abnahme**
- Ohne Originaldaten (`HOME`, `XDG_DATA_HOME` leer, kein `--data`, `WEILER_PACKAGE_DATA` leer): DataSetup zeigt "Freie Spielwelt Spandorf spielen" (`expect free`), Tippen führt ins Hauptmenü (`expect dataset free`), `settings.ini` enthält `data.set=free`, der zweite Start geht direkt ins Hauptmenü der freien Welt (`ui_datasetup_free`): erfüllt.
- Beide Datensätze: Umschalten in den Einstellungen ändert den Menühintergrund ohne Neustart (Gold-Karte -> "Vier Winde" mit Platzhaltergrafik); Wechsel im laufenden Spiel frei -> Gold -> frei: alle drei Dumps gleich (`GF 3021`, Spieler 0: 1 Gebäude, Spieler 1/2: je 5 Gebäude, Lager, 52 Soldaten), Grafik wechselt sichtbar (`ui_free_switch`): erfüllt.
- `ui_datasetup` (alt) und `ui_datasetup_free` (neu) lokal grün: erfüllt.
- `cmake -S . -B build -G Ninja && ninja -C build`: grün, ohne Warnungen in den geänderten Dateien. `ctest --test-dir build -LE ui --output-on-failure`: 15/15. `ctest --test-dir build -L ui --output-on-failure`: 23/23 (alle bisherigen plus `ui_datasetup_free`, `ui_free_switch`). `weiler-datatool check`: 0 Fehler.
- Screenshots (lokal, Scratchpad `shots/`): `d4_free.png` (DataSetup hoch), `land_free.png`, `unreachable_free.png`, `unreachable_free_land.png`, `d4_settings.png` (Einstellungen, Gold deaktiviert), `fs_settings_free.png` (beide da), `fs_menu_gold.png`/`fs_menu_free.png`, `fs_game_free.png`/`fs_game_gold.png`/`fs_game_free2.png` (gleiches Spiel, andere Grafik), `fs_gamemenu.png`, `fs_confirm.png`, `fs_load_badge.png`, `d5_newgame.png` (keine Volkswahl).

**Offene Punkte**
- Spielarchive des alten Datensatzes bleiben bis zum nächsten Spielstart im Speicher (nur RAM, keine GPU-Daten, nicht mehr gezeichnet); ein vollständiges Entladen bräuchte eine weitere RTTR-Änderung (`Loader` hat kein Entladen). Bewusst gelassen.
- `gateway_cache` (Tor 561/661) wird in `fillCaches` nur gefüllt, wenn beide Bilder existieren; fehlen sie in einem Datensatz, bliebe der alte Inhalt. In beiden Datensätzen vorhanden, daher nicht angefasst.
- Im Querformat bei 1080 px Höhe und Skala 3 scrollt das DataSetup-Panel (wie schon zuvor beim Modus "nicht erreichbar").
- `ui_free_switch` braucht Originaldaten, läuft also nicht in CI; `ui_datasetup_free` braucht keine, ist aber wie alle `ui`-Tests in CI ungeprüft (GL offscreen).
- Fremde Spielstände mit nichtrömischen Völkern im freien Modus: laden dank Kopien, Versätze ggf. falsch (bekannt, PLAN 7.4).

**Hinweise für folgende APs**
- AP5: Namensthema in `App::switchDataSet` (nach `applyLanguage`) und in `App::run` nach dem `detect` setzen; `paths().dataSet`/`freeWorld(app)` (`Menus.h`) unterscheiden die Welten. Der Katalog muss nach `build/freedata/free/languages/rttr-de.mo` (installiert `<datadir>/free/languages/`), dann bindet `selectDataSet(Free)` ihn automatisch. Beim Rebind werden alte `gettext`-Zeiger ungültig: keine `const char*` aus `_()` dauerhaft speichern. Literale mit "Gold Edition" in DataSetup/Einstellungen sind gewollt (beschreibend).
- AP6: Testkarten im freien Modus kommen aus `scanMaps` (aktiver Datensatz); der Menühintergrund nimmt die erste Grünlandkarte mit mindestens 2 Spielern (Testmodus: die erste). `startTutorialGame` nimmt die kleinste Grünlandkarte, "Lichtung" wird also automatisch das Tutorial.
- AP15: Kampagnen gehören nach `<freeRoot>/campaigns/<id>/campaign.lua` (`build/freedata/free/campaigns`), sie erscheinen nur im freien Modus.
- Tests mit freien Daten: `WEILER_FREE_DATA=<…/free/S2>` setzt die freie Welt; `--data <…/free/S2>` startet direkt frei. Neue Hooks: `game expect dataset free`, `waitfor backdrop: <frames>`.

## AP5: Theme-Texte, Namen, Übersetzungen

**Erledigt**
- `data/free/theme/names.tsv` (CC0): Spalten `kind enum de en`; alle 39 Gebäude (ohne `Nothing9`), 40 Waren, 38 Berufe des Kerns inkl. Addon-Typen, dazu 7 Texte (`kind=text`, Schlüssel = `ThemeText`). Kopfkommentar mit Regeln (kurz, eindeutig, keine Originalnamen).
- `src/engine/Names.{h,cpp}`: `NameTheme::load` (Prüfung: Kopfzeile, 4 Spalten, unbekannte/doppelte Schlüssel, fehlende Einträge, leeres `de`/`en`), `setNameTheme(path)`, `resetNameTheme()`, `hasNameTheme()`, `themeText(ThemeText)`, `enumId(...)`. Ohne Thema liefern `buildingName/wareName/jobName/themeText` exakt die bisherigen Gold-Texte (die alten Literale stehen jetzt in `Names.cpp`).
- `DataPaths::nameThemeFile()` (`<freeRoot>/theme/names.tsv` im freien Modus), `App::applyNameTheme()` direkt nach `applyLanguage()` in `App::run` und `App::switchDataSet`. Ein unbrauchbares `names.tsv` führt zu einer Logzeile und den Gold-Namen (kein Abbruch).
- Literale ersetzt: `Tutorial.cpp` (Schritt "Bauen"), `Sheets.cpp` (Hilfe: Bauplätze, Meldungen, Tastatur; Baustelle "Bretter/Steine"; Militärgebäude "Gold x/y" und "Gold zur Beförderung"; Postfilter "Geologe"), `Hud.cpp` (Flaggenring "Geologe/Späher", Toasts "Kein Geologe und kein Hammer im Lager", "Ein Geologe ist unterwegs"; Langdruck "Granit", Bauplatzgüte "Mine"), `EconomySheets.cpp` (Statistik-Warengruppen über `wareName`, Gruppen "Nahrung/Werkzeuge/Waffen/Boote" bleiben allgemein; Vergleich "Gold" = geprägte Münzen -> `ThemeText::Coins`). Statische Zwischenspeicher der Texte entfernt (Zeiger werden beim Umschalten ungültig).
- `weiler-datatool names <tsv> [--po file]` (`src/tools/datatool/NamesPo.{h,cpp}`): prüft wie `NameTheme::load` und schreibt die deutschen Namen als PO mit den msgids des Kerns (`BUILDING_NAMES`, `WARE_NAMES`, `JOB_NAMES`, 111 Einträge). Bei gleicher msgid gewinnt das Gebäude vor Ware/Beruf (nur Addons, z.B. "Skinner"), bei "Water" das volle Wasser.
- `data/free/lang/spandorf-de.po` (CC0, Du-Form): 10 Kernmeldungen, deren RTTR-Übersetzung Originalbegriffe nennt (Hafengebäude, Hauptquartier, Lager(haus), Katapult, Spähturm, Eisen(erz), Granit, Bergwerk, Steinbestände). Vollständige Kopfzeile, `msgfmt -c` ohne Warnung.
- Build (`data/free/CMakeLists.txt`): Schritt 4 `names` (Build-Gate, kopiert nach `free/theme/names.tsv`), Schritt 5 `msgfmt -c` auf beide PO, `msgcat --use-first spandorf-de.po names-de.po weiler-de.po rttr-de.po`, `msgfmt` nach `free/languages/rttr-de.mo` (ohne gettext: Warnung, Kernmeldungen dann mit Gold-Namen). `BuildFreeData.cmake` leert nur noch `free/S2` statt `free/`. Installation über das vorhandene `install(DIRECTORY free/)`.
- Tests: `free_names` (`tests/FreeNames.cmake`, CI): gute Datei 0 Probleme; vier kaputte Kopien (fehlender Eintrag, leeres `en`, unbekannter Beruf, doppelter Text) müssen scheitern; `msgfmt -c` ohne Ausgabe; jede Override-msgid existiert in `rttr-de.po`/`weiler-de.po` und kollidiert nicht mit einem generierten Namen; gebautes `theme/names.tsv` gleich Quelle; `msgunfmt` des gebauten Katalogs liefert Name, Override, Weiler- und RTTR-Text in der richtigen Rangfolge. `free_smoke.txt`: Ring `Fällerhütte`, Stammhaus/Lager `Stämme`, Inventar `Bausteine`, Werkzeuge `Hacke` (je per `tap ui:<Name>`, fehlt der Name: FAIL). `free_switch.txt`: Ring `Fällerhütte` im freien Teil, nach dem Wechsel zur Gold Edition `Holzfäller`, nach dem Rückwechsel wieder `Fällerhütte`.
- `data/free/README.md`, `tests/ui/README.md` ergänzt.

**Namensliste: Abweichungen vom Vorschlag (PLAN 2.5, dort markiert)**
- Metalworks "Werkstatt" -> **Werkzeugstube**: "Werkstatt" ist schon ein Reiter im Bau-Menü (Alle/Rohstoffe/Nahrung/Werkstatt/Militär), das Gebäude stünde im gleichnamigen Reiter.
- Storehouse "Speicher" -> **Vorratshaus**: "Speicher(n)" kollidiert mit Spielstand speichern (Menü "Speichern", Hilfe "zu Stammhaus und Speichern" wäre doppeldeutig).
- DonkeyBreeder-Beruf "Eselwirt" -> **Eselhirt** (parallel zu Schweinehirt; "Wirt" passt nicht).
- Englische Namen: "Donkey Herd" statt "Donkey Keeper"; Addon-Namen ergänzt (en: Skinnery, Press House, Saddlery, Charcoal Pile, Juice, Furs, Armour, Charcoal Burner, Vine Grower, Presser, Temple Keeper, Saddler).
- Alles andere wie vorgeschlagen. Geprüft: keine doppelten Namen über alle Arten (außer den vier Schilden, gewollt), längste Gebäudenamen "Waffenschmiede" (14 Zeichen), "Schleuderturm", "Werkzeugstube" passen in Ring und Bau-Menü; "Säbel"/"Säge" und "Hacke"/"Hackmesser" ähnlich, aber eindeutig. Allgemeine Wörter (Steinbruch, Brunnen, Träger, Steinmetz, Jäger, Bauer, Müller, Bäcker, Metzger, Schmelzer, Packesel, Gold, Kohle, Eisen ...) bleiben bewusst; sie sind keine Marken- oder Figurennamen.

**Weitere Abweichungen (mit Grund)**
- Statt der geplanten Kernmeldungs-Overrides für Namen per Hand: Namen werden aus `names.tsv` generiert (eine Quelle, kein Auseinanderlaufen); `spandorf-de.po` enthält nur Sätze.
- Texte mit Namen mitten im Satz (Grammatik/Artikel: "den Holzfäller" vs. "die Fällerhütte", Plural "Lagerhäusern") stehen als ganze Sätze in `names.tsv` (`kind=text`), nicht zusammengesetzt; so bleibt der Gold-Text Wort für Wort gleich.
- `Menus.cpp`/`DataSetup.cpp`: keine Änderung nötig (Fußzeile, Einstellungen, DataSetup nutzen seit AP4 `paths.freeName`; "Gold Edition" ist beschreibend gewollt). Volksnamen sind im freien Modus ausgeblendet (AP4).
- `weiler-headless` und `ForeignEntryLog` bleiben bei den Gold-Namen (Diagnoseausgaben, Testlogs bleiben vergleichbar); `weiler-headless --free` setzt kein Namensthema.
- Testname `free_names` statt `FreeNames` (wie die übrigen `free_*`-Tests).

**Abnahme**
- CMake-Test jede Enum hat `de` und `en`: `free_names` grün (`names: 39 buildings, 40 wares, 38 jobs, 7 texts, 0 problems`, Negativfälle scheitern wie erwartet). Erfüllt.
- `msgfmt -c`: `spandorf-de.po` und `names-de.po` ohne Fehler und Warnung (im Build und im Test). Erfüllt.
- Screenshot freier Modus "Fällerhütte" im Bauring und "Stämme" im Lager: `free_smoke` (Ring, Stammhaus-Lager "Stämme · 24 im Lager", Inventar "Bausteine", Werkzeuge "Hacke"). Erfüllt.
- Gegenprobe Gold: dieselben Ansichten zeigen die alten Namen (Holzfäller, Hauptquartier, Geologe/Späher, "Gold zur Beförderung", "Bretter · Steine", alte Hilfe- und Einführungstexte); die Gold-UI-Tests (`grids.txt`, `sheets.txt`, `build.txt`, `tut.txt` mit `Holzfäller`, `Holz`, `Bretter`, `Bergmann`, `Axt`) laufen unverändert. Erfüllt.
- Meldung: im freien Modus erscheint "Neuer Hafen fertiggestellt" (Override), Gold "Ein Lager ist fertig"/"Keine weiteren Steinbestände"; Postfilter "Schürfer" bzw. "Geologe".
- `cmake -S . -B build -G Ninja && ninja -C build`: grün (auch nach `rm -rf build/freedata`), keine neuen Warnungen. `ctest -LE ui`: 16/16. `ctest -L ui`: 23/23. `check`: 0 Fehler. Installation enthält `free/theme/names.tsv` und `free/languages/rttr-de.mo`.
- Screenshots (Scratchpad `ap5/`, `cmp_*` = links frei, rechts Gold): `free_ring.png`, `free_store.png`, `free_inv.png`, `free_tools.png`, `cmp_build_all.png`, `cmp_build_tab.png`, `cmp_flag_ring.png`, `cmp_mil.png`, `cmp_site.png`, `cmp_names.png`, `cmp_stats.png`, `cmp_stats_wares.png`, `cmp_store_people.png`, `cmp_help_end.png`, `cmp_tut.png`, `cmp_msg.png`, `cmp_msg_eco.png`, `cmp_msg_geo.png`, `free_mine.png`.

**Offene Punkte**
- Langdruck-Info ("Steinklotz", Bauplatzgüte "Stollen") nur im Code geprüft: im Testskript traf `longpress found:` auf einem Berg einen Nachbarknoten (zeigte "kleines Gebäude"), unabhängig von AP5.
- Zusammengesetzte Toasts "Kein <Beruf> und kein <Ware> im Lager", "Ein <Beruf> ist unterwegs" setzen männliche Namen voraus (Schürfer, Kundschafter, Hammer, Bogen passen). Bei Umbenennungen beachten.
- Postfilter-Knopf "Wirtschaft" ist im Hochformat knapp abgeschnitten (in beiden Welten, schon vorher); "Waffenschmiede" passt im Bau-Menü gerade noch.
- Fremde Kernmeldungen außerhalb der genutzten (Addons, RTTR-Desktop-Texte) sind nicht überschrieben; Weiler zeigt sie nicht.
- Die Rechtsfrage (allgemeine Wörter gleich, keine Originaltexte) ist eine Einschätzung, keine Rechtsberatung; vor Veröffentlichung menschlich prüfen.

**Hinweise für folgende APs**
- Namen nur aus `data/free/theme/names.tsv` nehmen; neue UI-Texte mit Namen über `buildingName/wareName/jobName` oder, bei Sätzen, einen neuen `ThemeText`-Schlüssel (Enum in `Names.h`, Gold-Text in `Names.cpp`, Schlüssel in `TEXT_IDS`, Zeile in `names.tsv`; `free_names` meldet fehlende Einträge). Keine `const char*` aus diesen Funktionen in `static`-Variablen halten.
- AP6 Kartentitel (höchstens 19 Zeichen): "Vier Winde", "Lichtung", "Erste Späne", "Zwei Ufer" passen. Testskripte im freien Modus tippen Gebäude über die Spandorf-Namen (`ui:ring:Fällerhütte`, `bld:Stammhaus`).
- AP15 Missionen: `EnableBuilding` zeigt "Neuer Gebäudetyp: <Name>" automatisch mit Spandorf-Namen (generierter Katalog). Missionstexte mit `rttr:RegisterTranslations{de=…, en=…}` und den Namen aus `names.tsv` (de/en); Ziele in PLAN 5 sind auf die Liste abgestimmt (Ziel 6 jetzt "Werkzeugstube"). Eigene Lua-Texte brauchen keine Einträge in `spandorf-de.po`.
- Neue Kernmeldungen, die Weiler anzeigt und deren RTTR-Übersetzung Originalbegriffe enthält, gehören in `data/free/lang/spandorf-de.po` (msgid muss in `rttr-de.po` oder `weiler-de.po` existieren, sonst schlägt `free_names` fehl).
- Testskripte: `waitfor` wartet nur, wenn danach ein wartender Befehl (`wait`, `shot`) folgt; sonst laufen die nächsten Befehle im selben Frame (in `tests/ui/README.md` vermerkt).

## AP6: Kartenwerkzeug und Karten

**Erledigt**
- Kartenwerkzeug `tools/freedata/mapkit/` (Python, numpy/PIL): `geom` (Knotengitter mit versetzten Zeilen, Dreiecke t1/t2 wie `World::getTerrainsAround`, Nachbarn mit Umlauf, Distanzen, Symmetrien `mirror2x/mirror2y/mirror4/rotate2` über gefaltete Positionen und gleiche Zufallszahlen für Spiegelbilder), `noise` (Wertrauschen, fraktal, geseedet), `s2` (Grünland-Terrains aus `greenland.lua`, Objekt-/Ressourcen-/Tiercodes), `gen` (Beschreibung -> Layer), `analyze` (Bauqualität nach den Regeln von `BQCalculator`, Ressourcenbericht je HQ), `preview` (PNG: Landschaft mit Relief, Objekten, Lagerstätten, HQs, Häfen, Namen; daneben Bauqualität), `layers` (Layerordner). CLIs `tools/freedata/mapgen.py` (Beschreibungen -> Layerordner + `maps.txt`, Bericht, `--preview`, `--only`) und `tools/freedata/mappreview.py`.
- Generator: Land/Wasser/Berg als Formfelder (Ellipsen oder Pfade mit Rauschrand), Wiesenvarianten in Flecken, Strand (Steppe), Bergwiese als Ring um Berge, Schnee auf hohen Gipfeln, Patches; Höhe = Grundhöhe + flache Hügel, Küstenrampe, Berge mit Graten, ebene Plateaus an HQ (Radius 2, Übergang bis 6) und Häfen, Steigung je Schritt höchstens 3 (Minen); Steinhaufen (keiner mit 4+ Haufen ringsum, Durchgänge bleiben offen), Wälder (Arten je Wald), Streubäume, Tannen auf Bergwiese; Lagerstätten als Cluster (Voronoi, Typen nach Flächenanteil, Menge zur Mitte hin höher, ~8 % leer), Grundwasser auf Ebene, Fische bis 4 Knoten vor der Küste, Tiere und Enten; offene See am Kartenrand (Umlauf). Hafenplätze: Suche nach den Regeln von `MapLoader`/`World` (alle 6 Dreiecke bebaubar, Küstenpunkt eines Meeres > 20 Punkte nicht im NW, Fahne möglich, Abstand zu HQ und anderen Häfen), dann eingeebnet und frei gehalten. Prüfungen: HQ braucht 2 Knoten bebaubares Land und 3 Knoten Abstand zum Wasser (Meldung nennt den nächsten guten Knoten), jeder Hafen muss gefunden werden, Titel <= 19 Zeichen Latin-1.
- `weiler-datatool map <layers> <out.WLD> [--rttr]` (`src/tools/datatool/MapWrite.{h,cpp}`): quadratisch und gerade, Titel/Autor UTF-8 -> Windows-1252 (<= 19), Terrain-IDs gegen die Weltbeschreibung (`GameDataLoader`), Hafenbit nur in t1, bekannte Objekt- und Tiercodes, HQs (Layer und Kopf), Rücklesen und Vergleich aller Layer.
- Kartenbeschreibungen `data/free/maps/{lichtung,sp01,sp02,vierwinde}.json` (CC0) mit `README.md` (Format, Werkzeuge). Karten:
  - `S2/DATA/MAPS4/LICHTUNG.WLD` "Lichtung" 48x48, 2 HQ, drehsymmetrisch: zwei Lichtungen, Waldgürtel und Teich in der Mitte, je ein Hügel (Kohle/Erz/Granit/etwas Gold). Kleinste Grünlandkarte -> Tutorial (Spieler 0).
  - `campaigns/spandorf/SP01.WLD` "Erste Späne" 64x64, 1 HQ; `S2/DATA/MAPS4/SPAENE.WLD` "Erste Späne (frei)", 2 HQ (+ Steinfeld West, Hügel Südost nur in der Variante).
  - `campaigns/spandorf/SP02.WLD` "Zwei Ufer" 96x96, 2 HQ; `S2/DATA/MAPS4/ZWEIUFER.WLD` "Zwei Ufer (frei)", 4 HQ; 6 Hafenplätze.
  - `S2/DATA/MAPS4/VIERWIND.WLD` "Vier Winde" 96x96, 4 HQ, spiegelsymmetrisch (Kleeblatt-Kontinent, Goldberg mit Schneegipfel in der Mitte, je Spieler Hausberg, Granithügel, Wälder, Steine, Weiher).
- Build: `data/free/BuildFreeMaps.cmake` (eigener Schritt `maps.stamp`: mapgen -> `weiler-datatool map` -> `build/freedata/maps/out`), `BuildFreeData.cmake` kopiert die Karten nach `free/S2/DATA/MAPS4` und `free/campaigns/spandorf` (statt `randommap`); mapkit gehört nicht mehr zu den Eingaben der Grafik (`list(FILTER _generators ...)`). `randommap` bleibt als Werkzeug.
- `weiler-headless`: `--map-report N` (Hafenplätze mit ID, Meere, je Spieler Bauplätze im Startgebiet nach `World::getBQ`, Bäume/Steinhaufen/Tiere im Radius N, Lagerstätten/Fisch/Wasser in 2N, nächste Lagerstätte), `--sea` (Schiff gebaut, Expedition wartet, Kolonie gegründet; Häfen/Schiffe am Ende), `--objective domination|none` (Default wie bisher), `--level easy|medium|hard` (Default hard).
- Menühintergrund: Spielerzahl je gewählter Karte (bisher Minimum aller Karten, "Vier Winde" wäre mit 2 Spielern gelaufen).
- Tests: `_free_map` = `DATA/MAPS4/VIERWIND.WLD` (alle `free_*`-Tests, `free_smoke.txt`, `tests/ui/README.md`); neu `free_maps` (`tests/FreeMaps.cmake`, CI): alle 6 Karten 30 min mit KI auf allen Plätzen (`--objective none`), zweimal gleicher Hash, jede KI >= 10 Gebäude; "Vier Winde" Bauplätze, Bäume, Steinhaufen, Kohle, Erz, Gold, Granit, Fisch je Spieler innerhalb ±10 %; "Zwei Ufer" 6 Hafenplätze und eine Kolonie per Expedition in 100 min.
- Doku: `data/free/README.md`, `data/free/maps/README.md`, PLAN.md (markiert `[AP6]`).

**Abweichungen (mit Grund)**
- `tools/freedata/mapkit/` statt `freedata/maps.py`: `build.py` hasht `freedata/` in jeden Grafikjob, jede Kartenänderung hätte alle Grafiken neu gerechnet.
- Keine Flüsse (Wasser ohne Brücken trennt Land), Pfad-Formen statt eigener Flussfeatures.
- Faire Mehrspielerkarten über exakte Symmetrie (Vier Winde Spiegelung, Lichtung Halbdrehung) statt Ausgleich per Hand; dadurch sind Ressourcen je Spieler identisch, nur die Bauplätze weichen durch richtungsabhängige Regeln (Fahne im SO) ab (119-131, < 6 %).
- "Lichtung" hat 2 HQ in zwei Lichtungen (mit 1 HQ in der Mitte wäre der Abstand für 2 Spieler zu klein: Harte KI eroberte das Nachbar-HQ in 11 Minuten).
- Freispielvarianten haben teils eigene Features (`"only"`), die Kampagnenkarten bleiben davon unberührt.
- Dateinamen `LICHTUNG/SPAENE/VIERWIND/ZWEIUFER.WLD` statt `SP4WIND.WLD` (Test-Hooks und Doku umgestellt).
- Zusätzliche Optionen in `weiler-headless` (Bericht, Seefahrt, Ziel, KI-Stufe), weil Einspielerkarten mit "Alles erobern" sofort enden und der Bericht die echte Bauqualität braucht.

**Abnahme**
- `ninja -C build` grün (auch frischer Kartenschritt: 6 Karten, `check: 0 errors`); `ctest -LE ui`: 17/17 (inkl. `free_maps` 8 s); `ctest -L ui`: 23/23 (inkl. `free_ui_smoke` auf Vier Winde, `ui_free_switch`, `ui_datasetup_free`).
- 30 min headless, maximale Spielerzahl, deterministisch: alle 6 Karten (Test `free_maps`). Gebäudezahl nach 30 min (Seed 3, harte KI): Lichtung 50/14, Erste Späne (frei) 50/37, Vier Winde 56/45/47/55, Zwei Ufer (frei) 49/51/48/50, SP01 48, SP02 57/63. Nach 60 min (Seed 1, mittlere KI) wachsen die Sieger auf 70-106 Gebäude; auf den 2-Spieler-Karten verliert meist ein Spieler gegen 60 min (Kriege der KI, nicht der Karte: Lichtung ist symmetrisch).
- Vier Winde ±10 %: Ressourcen je Spieler identisch (Kohle 284, Erz 281, Gold 26, Granit 235 in r20; 8 Steinhaufen, 15 Bäume in r10), Bauplätze groß 131/126/119/121.
- SP02 Seefahrt: ohne Addon; KI P1 baut Häfen, Schiffe, Expeditionen, Kolonien u.a. auf der Goldinsel (GF 64028 bei (54,60), GF 72672 bei (42,59)); Mensch-Seite P0 baut Schiffe erst nach ~2 h (KI-Verhalten).
- Vorschau-PNGs gesichtet, Karten erscheinen in "Neues Spiel" (Screenshot), Umlaute im Titel korrekt.

**Ressourcenberichte (Spiel, `--map-report 10`: Bauplätze groß im Startgebiet | Bäume, Steinhaufen r10 | Kohle/Erz/Gold/Granit r20 | nächste Lagerstätte)**
- Lichtung P0/P1: 92/100 | 32, 6 | 107/84/30/85 | 9.
- Erste Späne (SP01) P0: 135 | 9, 2 (+ Steinfeld Ost in 16) | 247/180/20/227 | 14 (Berg absichtlich außerhalb des Startgebiets, Ziel 4).
- Erste Späne (frei) P0/P1: 57/62 | 44/29, 9/1 (Steinfelder in 12-14) | 191/156/0/56 bzw. 83/101/0/37 | 12/7.
- Zwei Ufer (SP02) P0/P1: 106/136 | 28/31, 4/6 | 109/113/0/155 bzw. 175/81/0/21 | 8/13; Gold nur auf der Goldinsel.
- Zwei Ufer (frei): 69/76/85/64 große Bauplätze, Lagerstätten in 4-8.
- Vier Winde: s. o.

**Offene Punkte**
- Harte KI-Spieler bekriegen sich auf den kleinen 2-Spieler-Karten früh (30-60 min); für Menschen ist "Mittel" Default. Nationen im Headless sind gemischt (i%4), im Spiel sind im freien Modus alle Römer.
- Auf "Zwei Ufer" baut die KI auf der Westseite spät Häfen; die Mission (AP15) sollte das Ziel "Hafen" nicht an die KI binden.
- `free_maps` prüft auch Seefahrt per KI über 100 min; Änderungen an KI oder Kern können den Zeitpunkt verschieben (Test dann anpassen, nicht die Karte).
- Die Karten sind mit Platzhaltergrafik gesichtet; Farben von Savanne/Steppe wirken im Spiel kräftig (AP8 zeichnet sie neu, ggf. `dry`/`beach` in den Beschreibungen nachstellen).
- Deko-Objekte (Büsche, Pilze, `OT 0xC8`) setzt der Generator noch nicht; möglich nach AP9.

**Hinweise für AP15 (Koordinaten: Knoten x,y; Hafen-IDs in der Reihenfolge des Spiels = Zeilenscan, `--map-report`)**
- SP01 (64x64): HQ (31,34). Nordberge Mitte (31,15), Fuß etwa Zeile 20, außerhalb des Startgebiets (Radius 9): Ziel 4 "Gebiet bis zum Berg" z. B. per `onOccupied` an (31,21) oder Besitz eines Bergknotens. Steinklötze (50,29), kleines Steinfeld (39,29) im Startgebiet; See (30,47) mit Fischen im/am Startgebiet, Nordwald (16,23), Gold nur im Ostteil der Nordberge.
- SP02 (96x96): HQ Mensch P0 (19,52), KI P1 (77,46). Hafenplätze: 1 (63,51) Ostufer gegenüber der Goldinsel, 2 (32,56) Westinsel ("Hafen West"), 3 (42,59) Goldinsel West, 4 (54,60) Goldinsel Ost, 5 (26,86) Westinsel Süd, 6 (72,86) Ostufer Süd. Goldinsel Mitte (48,57), Goldberg (48,55) (Gold 5 : Kohle 3); Ziel 2 `onOccupied` z. B. an (48,57) oder (42,59). Landbrücke Pfad (30,13)-(40,11)-(48,10)-(56,11)-(66,13), Mitte (48,10), Breite ~5 Knoten (kleine Militärgebäude), Steinhaufen an (40,13) und (56,13) flankieren sie; KI-Vorposten etwa (60,14). Westberge (13,22) und Südberg (12,63) für P0, Ostberge (85,24) und (84,70) für P1.
- Seefahrt braucht kein `SetAddon`. Eigene Lua-Ziele nicht an die KI-Seefahrt binden.
- Kampagnenordner `build/freedata/free/campaigns/spandorf/` enthält schon `SP01.WLD`, `SP02.WLD`; `campaign.lua` mit `mapFolder = ""`, Lua-Dateien `SP01.lua`/`SP02.lua` daneben (Name wie die Karte). Ordner ohne `campaign.lua` wird ignoriert.
- Die Kartenquelle bestimmt die Koordinaten: bei Änderungen an `sp01.json`/`sp02.json` die Werte mit `mapgen.py --preview` (Namen in der Vorschau) bzw. `weiler-headless --map-report` neu lesen.

## AP7: Render-Toolkit und finale Palette

**Erledigt**
- Finale PAL5 (`freedata/palette.py`): eigene Werte, Rampen dunkel → hell mit Farbtonverschiebung (Schatten Richtung Violett/Blau, Lichter warm), Bereiche aus PLAN 2.3 unverändert, neu unterteilt in `blue`/`sky` (96-111/112-127), `stone`/`slate` (160-175/176-191), `plum`/`teal` (200-203/204-207, Vereinigung `paint` bleibt). `check()` prüft beim Import: 256 eindeutige Farben, 0 Schwarz, 253 Weiß, 254 Pink, Bereiche decken jeden Index genau einmal, Rampen nach Helligkeit sortiert. Dazu `OPAQUE` (ohne Spielerfarbe, Zyklen, Transparenz) und `nearest()` (nur für Definitionen, nie je Pixel).
- Render-Toolkit (`freedata/`): `mesh.py` (Primitive box mit Fase, gable, lathe = Drechselteil, cylinder/cone/frustum, sphere/ellipsoid, disc, extrude mit Ear-Clipping, tube, plank; Transformationen; `Model` aus `Part`s mit Material und Flags `edge`/`shadow`/`thin`), `material.py` (Material = Paletten-Rampe + Licht/Glanz/Maserung/Kontaktschatten, 26 vordefinierte Materialien, Konturfarbe je Material aus Tinte #2A1E16), `iso.py` (Kamera passend zum Knotengitter, Sonne/Schatten aus dem Inventar abgeleitet, `LIGHT_SYMMETRIC`, Richtungen, Spiegelregeln, `neighbor()`, `door_point()`), `raster.py` (vektorisierter z-Buffer-Rasterizer über exakte Zeilenspannen, in Blöcken; Wertrauschen, Maserung), `outline.py` (äußere Kontur, innere Konturlinien an Tiefensprüngen), `shadow.py` (Silhouette entlang der Sonne, binär), `sprite.py` (`Sprite`: Indizes + Anker, trimmen, spiegeln, auf feste Leinwand, übereinander, schreiben, Vorschau mit Spielerfarbe), `render.py` (`sprite()`, `shadow()`, `directions()`, `timing()`), `puppet.py` (Grundgerüst Kegelfigur: Look, Pose, Arm, Gelenke, Hüte, Augen, dick/dünn, Knien, Hüpf-Zyklus `walk_poses()`, Handrahmen für Werkzeuge, `hammer()`).
- `tools/freedata/sheet.py`: Kontaktbogen aus dem Quellbaum (Filzgrund, Schatten wie im Spiel zusammengesetzt, Spielerfarbe wählbar, Ankerkreuz, mit `--grid` Knoten, sechs Nachbarn und Fahnenplatz SE) und als Bibliothek `contact_sheet()`.
- Demo-Modul `modules/demo.py` (in `MODULES`), echte Einträge im Spiel: Eiche (Baumtyp 2, häufigster Baum der freien Karten) MAP_0_Z 230-244 + Schatten 380-394 (Wind 0-7, Wachstum 8-10, Fallen 11-13, liegend 14); Fällerhütte ROM_Z 335-339 (Blockhaus mit Schindeldach in Ocker, Giebel zur Fahne, Tür auf dem Weg zur Fahne nach `DOOR_CONSTS[Römer][Woodcutter]` = 12, Holzstapel, Hackklotz; Rohbau als Fachwerk; offene Tür); Zimmerer ROM_BOBS 279-290 und 353-356 (Hämmern von rechts = gespiegelt, von links, kniend, mit den Händen).
- `weiler-datatool check` (freier Modus) prüft zusätzlich: 0 = Schwarz, 253 = Weiß (bisher nur "Weiß vorhanden"), jede Palette (PAL6/7, PALETTI*, Paletteneinträge in MAP_0_Z/RESOURCE.DAT) gleich PAL5 (Fehler), Spielerfarb-Indizes 128-131 in Bitmaps ohne Spielerschicht (Warnung). Zusammenfassungszeile `palette: PAL5 rules, 10 palette copies, 3666 bitmaps checked ...`.
- Unittests `tools/freedata/tests/` (31 Tests: Palette, Materialien, Kamera/Schatten/Spiegelregeln, Primitive, Rasterizer inkl. Blockgrenzen, Rendern: Anker, Größe, Kontur, Skalierung, Indizes nur aus den Materialrampen, Lichtseite, Spiegelregel, Schatten, dünne Teile; Puppe; Demo-Modul zweimal byte-gleich und Eintragstypen wie im Inventar), ctest `free_py_tests` (CI, nur wenn die freie Welt gebaut wird). `data/free/CMakeLists.txt`: Tests und `sheet.py` sind keine Eingaben der Grafik mehr.

**Abweichungen (mit Grund)**
- Zusätzliche Dateien `material.py`, `render.py`, `sprite.py`: klare Trennung Modell / Material / Ausgabe; `render.py` ist der eine Einstieg für die Folge-APs.
- Kein Flat-Shading nur: Rundteile (lathe, sphere, tube) werden glatt schattiert, Kanten über Knickwinkel (`crease`) hart. Gedrechseltes Holzspielzeug ist rund; flache Facetten wirkten bei Probeläufen kantig und billig. Quader bleiben flach (Fase für Lichtkanten).
- Quantisierung ohne Farbsuche: jedes Material ist eine Rampe von Indizes; je Ausgabepixel zählt der Teil mit den meisten Samples und die mittlere Helligkeit seiner Samples (kein RGB-Mischen über Materialgrenzen). Ergebnis: saubere Rampen, keine Fremdfarben, Spielerfarbe nur aus dem Material `player`, bytegleiche Läufe.
- Projektion nicht exakt 2:1, sondern aus dem Knotengitter abgeleitet (Bodentiefe 0,577, Höhe 0,816; PLAN 1.3 korrigiert): nur so liegen die sechs Nachbarknoten auf einem regelmäßigen Sechseck und `door_point`/`neighbor` treffen genau.
- Licht: Sonne aus Südwest passend zum Schatten statt "oben links"; für gespiegelte Sprites symmetrisches Licht von vorn (PLAN 2.2 ergänzt).
- Schatten sind die volle Silhouette (auch unter dem Objekt): `glSmartBitmap::drawTo` setzt Schattenpixel nur, wo das Bild transparent ist; Schneiden ist unnötig.
- Kontur außen (1 px, Bild wird je Seite 1 px größer) plus innere Linien an Tiefensprüngen über 2,5 Einheiten zwischen Teilen mit `edge=True`; Linienfarbe je Material (dunkles Rot am Dach, dunkles Grün an Kronen) statt einheitlich Schwarz.
- Demo-Figur ist eine Arbeitsanimation (ROM_BOBS) statt einer Laufposition in JOBS.BOB: JOBS.BOB ist eine Einheit (`<archiv>:*`) und gehört AP12. Kniende Bilder sind 19-21 px hoch (Original 11-16): der Kopf mit Mütze ist der größte Teil der Figur; AP13 entscheidet.
- Die Demo-Einträge erzeugen 11 zusätzliche bbox-Warnungen in `check` (anders geformte Grafik, gewollt): 333 Warnungen statt 322.

**Abnahme**
- Unittests: `ctest -R free_py_tests` grün (31 Tests, 1,4 s).
- Zwei Läufe byte-gleich: `build.py --force` zweimal in getrennte Ordner, Quellbäume und gepackte Daten (`pack`) mit `diff -r` identisch; zusätzlich Unittest des Demo-Moduls. Nach der Rasterizer-Beschleunigung ist die Ausgabe bytegleich zur Version davor.
- Kontaktbögen gesichtet (Eiche alle 15 Bilder mit Schatten und Knotengitter, Hütte/Rohbau/Tür mit Gitter, Zimmerer 16 Bilder).
- `check` bestätigt die Palettenregeln: `check: 0 errors, 333 warnings`, `palette: PAL5 rules, 10 palette copies, 3666 bitmaps checked`; Gegenprobe mit verändertem PAL6 meldet `PAL6.BBM #0: palette differs from PAL5` (Fehler).
- Spiel-Screenshots (offscreen, Testskript, Vier Winde, Fällerhütte neben dem Stammhaus, Hoch 1080x2400 und Quer 2400x1080, Standardzoom und Zoom 7): Hütte steht auf dem Bauplatz, Rohbau wird vom Haus von unten überdeckt (Bauablauf des Spiels), Tür liegt auf dem Weg zur Fahne, Zimmerer hämmert davor, Eichen mit Schatten nach Nordost, gefällte Eiche liegt nach Osten. Schatten der Hütte fällt größtenteils unter das Haus und hinter die Fahne (plausibel, das Original hat hier ebenfalls nur einen kleinen sichtbaren Schatten, Box x 36..54).
- `ninja -C build` grün; `ctest -LE ui`: 18/18; `ctest -L ui`: 23/23.

**Renderzeiten** (ein Kern, Python 3.14, numpy 2.4, 4x4 Supersampling)

| Modell | Dreiecke | Bild | Sprite | Schatten |
|---|---|---|---|---|
| Figur (Zimmerer mit Hammer) | 880 | 17x22 | 2,8 ms | 0,8 ms |
| Eiche | 1560 | 42x56 | 11,6 ms | 2,8 ms |
| Fällerhütte | 1600 | 57x58 | 27 ms | 5,8 ms |
| Rohbau | 512 | 48x51 | 13,5 ms | 1,2 ms |

12 Prozesse: 1200 Figurenbilder mit Schatten in 0,72 s (0,6 ms je Bild, Wanduhr). Ganzer Quellbaum (`build.py --force`, 267 Jobs, davon 3 Demo-Jobs mit 30 Bildern und 17 Schatten) 0,5 s. Die exakten Zeilenspannen im Rasterizer brachten bei langen schrägen Dreiecken (Balken, Bretter) Faktor 4 (Hütte vorher 111 ms, Schatten 83 ms). Hochrechnung AP12/13 (~3000 Figurenbilder): unter 5 s auf 12 Kernen.

**API-Kurzanleitung für die Folge-APs**

```python
from freedata import iso, mesh as M, material, puppet as P, render

# 1. Modell aus Primitiven (Einheiten = Spielpixel, z oben, y nach Süden, Ursprung = Knoten = Anker)
house = M.Model()
house.add(M.box(26, 30, 2, bevel=0.6), 'stone', 'plinth', shadow=False)      # flache Bodenplatte: kein Schatten
house.add(M.box(24, 28, 16, bevel=0.8), 'plaster', 'walls')
house.add(M.gable(28, 24, 14, overhang=3, thickness=1.5).rotate('z', 90).translate(0, 0, 16), 'tile', 'roof')
house.add(M.tube((0, 0, 0), (0, 0, 30), 0.4), 'nut', 'mast', thin=True)       # dünn: bleibt sichtbar
house = house.translate(0, 8, 0).rotate('z', -30)        # Front (+y) zur Fahne (SE) drehen; Tür: iso.door_point(y)

# 2. Rendern: Bild + Schatten, beide mit Anker im Ursprung
img = render.sprite(house)                    # 'rle', oder 'player' wenn ein Teil das Material 'player' hat
shd = render.shadow(house)
img.write(folder, 250 + 5 * t, 'rle')         # Typ aus dem Inventar übergeben
shd.write(folder, 251 + 5 * t)

# 3. Größen, Varianten, Richtungen
small = render.sprite(house, scale=0.5)       # Wachstum, Icons
dark_oak = material.get('oak').variant(lo=0.0, hi=0.7)
fig = lambda d: P.figure(P.Look(coat='green', hat='brim'), P.walk_poses()[0]).turn(iso.DIR_YAW[d])
imgs, shds = render.directions(fig, with_shadow=True)   # E, SE, NE gerendert; W, SW, NW gespiegelt
body = imgs[iso.SE].placed(32, 40, 16, 30)              # feste BOB-Leinwand (Breite 32, nx 16)
```
Vorschau: `python3 tools/freedata/sheet.py --src build/freedata/src DATA/MAP_0_Z.LST 230-244 --shadow +150 --grid -o x.png`. Zeiten: `render.timing()`.

**Verbindliche Stilregeln**
1. Nur `render.sprite()`/`render.shadow()` erzeugen Grafik von Objekten; keine handgemalten Pixel, keine Farbsuche, Farben nur über Materialien.
2. Licht: nicht gespiegelte Objekte `iso.SUN`, gespiegelte Sprites `iso.LIGHT_SYMMETRIC`; Schatten immer `render.shadow()` des (gespiegelten) Modells, nie ein gespiegeltes Schattenbild.
3. Holz hat immer Maserung (Materialien `birch`, `oak`, `nut`, `beam`, `straw`); bemalte Spielzeugteile sind Lack mit Glanz (`red`, `blue`, `green`, `yellow`, `orange`, `plum`, `teal`, `cream`, `black`); Filz, Stein, Putz bleiben matt.
4. Gebäude nach Gruppe (PLAN 2.2): Holzwirtschaft Dach ocker (`yellow`), Nahrung rot (`red`/`tile`), Bergbau/Metall `slate`, Militär mit Spielerfarbe (Fahne, Teile im Material `player`); Front mit Tür zur Fahne (SE), Tür auf `iso.door_point(DOOR_CONSTS[Römer])`.
5. Kontur: äußere Linie immer an; innere Linien für Teile, die sich vor andere schieben; großflächige Teile ohne eigene Form (Kern hinter Balken, Füllkörper) mit `edge=False`.
6. Dünne Teile (Stiele, Masten, Seile, Augen) mit `thin=True`; flache Bodenteile mit `shadow=False`.
7. Größen am Inventar ausrichten (Box der Originale ±30 %), Figuren 18-24 px (Look-Standard, `scale` 1.0-1.15), Bäume 50-70 px, kleine Gebäude ~55-80 px breit.
8. Rundteile (Drechselware) als `lathe`/`sphere`/`tube` mit 12-18 Segmenten, Quader mit Fase; Silhouetten nicht steril: Teile leicht versetzt oder geneigt, Wiederholungen (Schindeln, Stämme) mit Tonwechsel (`variant`).
9. Spielerfarbe nur in Einträgen, die im Inventar `player` sind (`check` warnt sonst).

**Offene Punkte**
- Die Demo-Einträge sind Übergangsgrafik: AP9 (Bäume), AP10 (Gebäude) und AP13 (Arbeitsanimationen) übernehmen die Schlüssel und entfernen sie aus `modules/demo.py` (sonst Abbruch "key claimed by two modules"); `oak_model`/`woodcutter_model` können als Vorlage dienen.
- Puppe ist ein Grundgerüst: Gesichter sind nur bei Blick nach vorn sichtbar, Werkzeuge außer dem Hammer fehlen, Knien ist nur eine kürzere Figur.
- Die Hütte wirkt von oben etwas dachlastig (Kamera 35°); AP10 sollte Wände höher und Dächer steiler halten und Details an der Front setzen.
- Rasterizer: Teile unter z = 0 werden gezeichnet (kein Bodenschnitt); Modelle müssen auf dem Boden stehen.
- Palette: Wasser-/Glutzyklus (240-251) sind noch die Werte aus AP3 (AP8 stimmt sie mit dem Terrain ab); 252 ist frei.
- Kontaktbögen und Screenshots liegen nur lokal im Scratchpad.

**Hinweise für folgende APs**
- AP8: `palette.indices('felt'|'sand'|'stone'|...)` für Kacheln; Rauschen `raster.value_noise`. In LBM ist 0 transparent (nicht 254).
- AP9: Baumframes wie `modules/demo.py::_oak` (Wind über kleine Neigung, Wachstum über `scale`, Fallen nach Osten über `rotate('y', a)` und Anheben über den Boden). Schattenindizes = Bild + 150.
- AP10: `iso.door_point`, `iso.neighbor(iso.SE)` (Fahne); Haus in eigenem Raum bauen (Front +y) und mit `rotate('z', -30)` zur Fahne drehen (`demo._place`). Gebäudeschatten fallen größtenteils unter das Haus; Rohbau als eigenes Modell (Index +2/+3), offene Tür als eigenes Modell ohne Kontur (+4).
- AP11: Icons über `render.sprite(model, scale=...)` und `Sprite.placed()`; für Icons ggf. eigenes Licht `iso.LIGHT_SYMMETRIC`.
- AP12/AP13: `render.directions()`; Körper und Overlays über `Sprite.placed(32, h, 16, ny)`; Schatten 900-947 aus dem Modell je Richtung. Figurenhöhe über `Look.height`/`head_r` und `scale`.

## AP8: Terrain, Kanten, Straßen

**Erledigt**
- Toolkit `freedata/terrain.py`: Abbildung Bildschirm <-> Kachel genau wie `TerrainDesc::getRSUTriangle/getUSDTriangle` und `TerrainLayer` (alle drei `texType`), daraus das Gitter, auf dem eine Kachel periodisch sein muss, damit sie auf der Karte nahtlos ist (overlapped: 28 x 28 px, rotated/stacked: Knotengitter (56,0)/(28,28)). `Surface`: periodisches Bandpass-Rauschen (FFT auf dem Gitter), periodische Punkte und Voronoi-Zellen (auch flachgedrückt), Wellen auf dem dualen Gitter. `Paint`: je Abtastwert Rampe + Helligkeit (Farbzyklen: Phase), je Texel Mehrheitsrampe und Mittelwert (Zyklen: Kreismittel), 4x4-Supersampling, keine Farbsuche. `render_tile`, `render_edge` (Saum in der Farbe der höheren Fläche, weiche Wellenlinie, körniger Rand, nur das sichtbare Dreieck), `render_road`; Prüfhilfen `seam_error` (vergleicht die drei gemeinsamen Dreieckskanten bilinear wie die GPU), `to_rgb` (Farbzyklus vorspulen).
- Modul `modules/terrain.py` (in `MODULES`): beansprucht `TEX5/6/7.LBM` ganz (Atlas + `paletteanims.txt` mit den Raten aus dem Inventar), Rezepte je Terrainname der drei Lua-Dateien (erste Fläche je Atlasposition zeichnet), Kanten je Kantenname, Straßen je Landschaft (`ROAD_STYLE`). 3 Jobs à ~0,8 s, parallel.
  - Grünland: Wiese grüner Filz (Varianten 1-3 nur ±1 Palettenstufe, 3 etwas Strohfasern, 1 etwas Lackgrün), Blumenwiese mit kleinen Filzblüten, Savanne gedämpftes Oliv (Filz + Sand in groben Körnern), Steppe (Strand der freien Karten) heller Sandfilz, Wüste Kork mit Poren, Sumpf dunkler Filz mit Pfützen, Berg 1-4 runde graue Steine dicht an dicht (Licht oben links, Fugen), Bergwiese felsige Wiese (Bindeglied zum Berg), Schnee weiße Wolle mit kühlem Schatten, Wasser Blaulack mit Wellenstrichen, Lava Kruste mit glühenden Rissen.
  - Ödland (TEX6): Weiden oliv-brauner Korkfilz, dunkle Steppe, helle Steppe, Ödland = Kork, Berge Schiefersteine, Almweide mit Schiefer, `wl_lavaManyStone` Kohlebrocken (statisch), `wl_lavaFewStone` Asche mit Glutpunkten (Zyklus an 7), Moor graublaues Wasser mit Wellenstrichen.
  - Winter (TEX7): Tundra/Taiga Wolle mit hellen Filzflecken (beige/grün/blau, gleiche Helligkeit), Schnee Wolle, Berge Schiefersteine mit Schneekappen, Eis hellblau mit Glanz und Rissen, Eisschollen auf Wasser, Wasser wie Grünland etwas dunkler.
  - Kanten: Wiese/Sand/Schnee/Wolle/Eis/Moor als körnige Säume (Tiefe 50-72 % bis zur Dreiecksmitte, keine Kontur, keine dunklen Zacken); Bergkante (`gl_mountain`, `ww_mountain`) nur lose Steine ohne Fläche, weil sie sowohl zwischen den Bergvarianten als auch (von der Bergwiese aus, Priorität 70) auf Wiesen liegt; Wasserkante statischer Lack.
  - Straßen: normal getupfter Sandpfad mit dunklerem Rand (Winter: dunkler Trampelpfad auf Wolle), Esel Bohlenweg (8 Bohlen, Fugen, Licht an der Bohlenkante), Boot hell gestrichelte Linie mit dunklem Rand, Berg Steinstufen (Tritt hell, Setzstufe dunkel). Enden passen zum nächsten Segment, Ränder durchsichtig.
- Palette: Wasserzyklus 240-247 neu (zwei Stufen über dem Lack, heller Glanz, zurück); die Wasserfläche ist statischer Lack, nur die Wellenstriche liegen auf dem Zyklus, der Glanz läuft in 8 Bildern (120 ms) von links nach rechts über jeden Strich. Glutzyklus 248-251 unverändert (passt zur Lava).
- `freedata/world.py` liest zusätzlich `texType`, `edgePriority`, `color` (Minimap).
- Tests `tools/freedata/tests/test_terrain.py` (ctest `free_py_tests`): Gitterflächen, Periodizität, Nahtfehler jeder Kachel aller drei Atlanten < 0,8 (eine Zufallskachel > 0,6), Index 0 nie in Terrainkacheln, Zyklusindizes nur in Wasser/Lava und dort vorhanden, keine Spielerfarbe, Kanten/Straßen 64x16 mit Transparenz und nichts außerhalb des sichtbaren Dreiecks, Straßenenden passen, deterministisch, `paletteanims.txt`, Wasser: Bilder verschieden, statischer Lack bleibt.
- Weiler: Option `--reveal` (ganze Karte sichtbar bei `--map`, `Exploration::Disabled`; `src/app/main.cpp`, `src/app/menu/StartScreen.cpp`), dokumentiert in `tests/ui/README.md`. Für Landschafts-Screenshots; mit Originaldaten gegengeprüft.

**Abweichungen (mit Grund)**
- Berg nicht "Stein mit Blockfugen" (Mauerwerk), sondern runde Steine dicht an dicht: jede Terrainkachel wiederholt sich auf der Karte alle 28 px (Abbildung des Spiels, nicht änderbar ohne Renderer-Änderung, die auch die Originaldaten träfe). Mauerwerk-Reihen wirkten am Hang wie eine Burgmauer, Rauschen-Fels wie ein Teppich mit sichtbarem Raster, Filz mit Felsbrocken wie gelochte Platten; die Steine lesen sich klar als Berg und unterscheiden sich deutlich vom Bauland (PLAN 2.2 markiert).
- Bootsstraße hell (fast weiß) gestrichelt mit blauem Rand statt "gestrichelt blau": blau auf Wasser war nicht lesbar.
- Ödland-Moor graublau statt dunkelgrün: dunkler Filz wirkte als große Fläche schwarz.
- Minimap-Farben (Lua `color`, GPL, in `third_party`) nicht angepasst; Abweichung der mittleren Kachelfarbe: Wiese/Wasser/Wüste/Winter-Tundra im selben Farbton, aber Steppe (Strand) Sand statt Lua-Gelbgrün `#88b028`, Berge grau statt Lua-Braun `#9c8058`, Ödland-Berge blaugrau statt braun, Lava dunkler (Kruste) als Lua-Rot. Die Minimap bleibt damit lesbar (Land/Wasser/Berg unterscheidbar); eine Ableitung aus den Texturen würde auch die Originaldaten-Minimap ändern.
- Karten aus AP6 (`dry`/`beach`) nicht nachgestellt: Savanne ist jetzt gedämpftes Oliv, die Strand-Steppe heller Sand; beides wirkt auf allen 6 Karten stimmig.
- Keine Änderung an `src/app/gfx` und `third_party`.

**Abnahme**
- `build.py --report --groups terrain`: `terrain 9 units, 0 placeholder` (Exit 0).
- Screenshots Hoch (1080x2400) und Quer (2400x1080), `--scale 3`, nah (Zoom 3) und weit (Zoom 0,8-1): nahtlose Kacheln (auch Seam-Test), Wasser animiert (`vw_pond_a/b.png`, Abstand 4 Bilder, 17 319 Pixel im Teich verschieden), Straßentypen normal/Esel/Berg (`rd_hq*.png`, Vier Winde nach 50 min Autoplay) und Boot (`l2L_far.png`, Winterkarte) unterscheidbar; Winter- und Ödlandkarte aus `weiler-datatool randommap --landscape 1|2` laden und laufen 20 min.
- Alle Freispiel- und Kampagnenkarten gesichtet (Lichtung, Erste Späne, Vier Winde, Zwei Ufer, SP01, SP02; je Hoch/Quer, nah/weit).
- Zwei Läufe `build.py --force` bytegleich; frischer Quellbaum 0,9 s (12 Kerne), 2,9 s mit `-j 1`.
- `ninja -C build` grün, `check: 0 errors, 333 warnings` (unverändert); `ctest -LE ui`: 18/18; `ctest -L ui`: 23/23. `free_py_tests` 40 Tests (5,7 s statt 1,4 s, Atlanten werden mehrfach gebaut).

**Offene Punkte**
- Grenze Bergwiese -> Berg bleibt eine harte Dreieckstreppe: die Bergwiese (Priorität 70) liegt über dem Berg und benutzt dieselbe Kante `gl_mountain` wie die Bergvarianten untereinander; die Kante kann daher nur lose Steine zeigen. Abhilfe nur über die Weltbeschreibung (eigene Kante, `third_party`) oder die Karte (breiterer Übergang).
- Wiederholung alle 28 px ist bei Blumen, Steinen und Wellenstrichen als ruhiges Muster sichtbar (gewollt dekorativ, aber nicht völlig unsichtbar). Schneegipfel auf sehr steilen Bergen zeigen die Dreiecksform deutlich (Geometrie).
- Ödland-Weiden noch etwas gesprenkelt (Mischung zweier Rampen mit verschiedenem Farbton); Ödland-Lava-/Glutflächen auf keiner Karte gesichtet (nur in einer Python-Vorschau der Kacheln).
- Minimap-Farben siehe Abweichungen.

**Hinweise für folgende APs**
- Bodenfarben zum Abheben: Wiese Filz Stufe ~9/16 (`#5e9c4a`), Berg `stone` ~8, Strand `sand` ~10, Schnee/Wolle `ink` 13-14. Gebäude, Bäume und Figuren mit Kontur heben sich gut ab; graue Objekte (Granit, AP9) liegen auf dem Berg-Grau, auf Wiesen kein Problem.
- Index 252 ist weiterhin frei. Das Tor (MAP_0_Z 561/661, AP9) läuft über den Glutzyklus 248-251 (`#a01808` -> `#ffd050`).
- Terrain-Screenshots: `weiler ... --map <Karte> --reveal` plus `game center x,y`/`game zoom z`; Winter/Ödland: `weiler-datatool randommap out.WLD --landscape 2|1` und `--map <absoluter Pfad>`. Einspielerkarten (SP01) mit `--ais 0`.
- Neue Terrain-Rezepte: Funktionen in `modules/terrain.py` (`felt`, `wool`, `cork`, `cobbles`, `water`, `lava`, Zusätze `dots`, `boulders`, `mottle`, `puddles`, ...), Wellenlängen unter ~3,6 px vermeiden (Texel sind 1,8 px breit, sonst Streifen), Kontrast klein halten; `freedata.terrain.seam_error` < 0,8 prüfen (Test tut das).

## AP9: Natur und Kartenobjekte

**Erledigt**
- Neues Modul `tools/freedata/modules/nature/` (Paket, in `MODULES`): `__init__.py` (Jobs je Baumart, Granittyp, Tierart, Objektfamilie; Einträge mit den Typen des Inventars), `trees.py`, `ground.py`, `animals.py`, `objects.py`. 756 Schlüssel, alle Rollen der Gruppen `tree`, `stone`, `field`, `animal`, `deco`, `fire`, `sign`.
  - **Bäume** (200-334, Schatten 350-484): neun gedrechselte Spielzeugbäume mit eigener Silhouette und Farbe: Kiefer (Schirmkiefer, hoher Stamm, zwei türkise Teller), Birke (cremefarbener Stamm mit schwarzen Ringen, schlankes hellgrünes Ei), Eiche (Kugelkrone, aus der Demo übernommen), Palme 1 (geneigter Ringstamm, hängende Wedel, Kokosnüsse), Palme 2 (kurzer Ringstamm, Stachelkrone), Ananas (Goldfrucht mit Blattschopf), Zypresse (schmale gedrechselte Spindel, mattes Dunkelgrün), Kirsche (runde Blütenkrone in Rosé mit cremefarbenen Blüten und Kirschen), Tanne (Kegelstapel mit goldener Spitze). Wind: 8 Frames, Krone pendelt je Art verschieden stark; Wachstum 8-10 über `scale` 0,2/0,42/0,7; Fällen 11-13 und liegend 14 nach Osten, alles unter dem Boden wird auf z=0 gestaucht (`trees.flatten_ground`), damit die Krone aufliegt statt zu schweben. Stumpf 531/631 mit Spänen und liegendem Stammstück.
  - **Granit** (516-527/616-627): Haufen aus Spielzeug-Bauklötzen (Würfel, Bögen, Stäbe, Platten), Typ 0 hellgrauer Granit, Typ 1 rundlicher mit Sandstein und Kieseln. Größe 5 = voller Haufen, kleinere Größen haben weniger Klötze und sind schmaler.
  - **Getreide** (532-535, 537-540 und Schatten): Rautenbeet aus brauner Erde mit Furchen und gedrechselten Halmen; Größe 0 Saat, 1 grüne Spitzen, 2 grün-gelbe Ähren, 3 reif; Typ 0 Weizen (gold, gerade Reihen), Typ 1 Gerste (orange, versetzte Reihen).
  - **Tiere** (1600-2073): Rolltiere auf einem Brett mit vier roten Rädern: Eisbär, Fuchs (orange, Buschschwanz mit weißer Spitze, kleiner skaliert), Hirsch (dunkelbraun, helles Geweih), Reh (hellbraun, große Ohren, weißer Spiegel), Schaf (Wollkugeln, schwarzer Kopf); Hasen (weiß und grau) als hüpfende Figuren ohne Brett; Ente als gelbe Badeente. Laufen = Schaukeln, Nicken, Räder drehen (bzw. Hüpfen); E/SE/NE gerendert, W/SW/NW gespiegelt (`render.directions`, symmetrisches Licht). Tot = umgekipptes Spielzeug. Schatten genau wie gelesen (je Richtung, Ente einer, tote nur wo vorhanden).
  - **Schilder**: Geologe 680-695 (Pfosten, Brett, Knauf in Rohstofffarbe; ein Klumpen klein/mittel/groß je Menge): Erz rostrot, Gold auf dunklem Brett, Kohle schwarz, Granit grauer Block auf dunklem Brett, Wasser blauer Tropfen, nichts rotes Kreuz. 46 "Produktion gestoppt": rote Scheibe mit cremefarbenem Balken.
  - **Feuer** (2500-2515): lackierte Holzflammen (orange, gelber Kern) über verkohlten Balken, flackern in 8 Frames; Reste 2524/2525 (verkohlte Balken, Asche, Glut); 2530-2545 dunkler Rauch, der aufsteigt (siehe Abweichungen).
  - **Deko** (500-515, 542-546, 550-559 und Schatten +100): Kiesel, Pilze, Fliegenpilz, Blumenbeet, Büsche, liegender grauer Stamm, Felsen, "Wasserstein" (511, Kieselgruppe), Kakteen, Agave, dürrer Busch, Farn, Steinplatten, Sonnenblumen, Schilf, Blumen, Gras, Moossteine, alter Stumpf, Ast, Laub. Tor 560 (gedrechselte Säulen, Bogen rot/creme, Holztür) und 561 offen: konzentrische Ringe auf den Indizes 248-251, die `fillCaches` zyklisiert (laufendes Portal). Skelette 547/548: umgekippte Kegelfigur, verwittert grau ohne Spielerfarbe.
  - **MIS0-5BOBS** (ohne HQ-Zelt MIS0 6/7 = AP10 und unbenutztes MIS5 6/7): gestrandetes Spielzeugboot, 7 Tropfsteingruppen, 2 tote Bäume, Knochen, gestreiftes Zelt, Ruinen (Wachhaus, Turm, Burg aus Mauersteinen mit abgebrochener Krone), Holzkreuz, Angler mit Boot, Holzstapel, Walknochen (rechts/links gespiegelt), Höhle.
- Demo-Eiche aus `modules/demo.py` entfernt (Hütte und Zimmerer bleiben bis AP10/AP13), Demo-Test erwartet 21 Schlüssel.
- Test `tools/freedata/tests/test_nature.py` (Teil von `free_py_tests`): Plan deckt die Gruppen genau ab, alle Einträge mit Inventartyp, Läufe bytegleich (4 Jobs), Tiere: Unterkante und Mitte bewegen sich über alle Frames je Richtung höchstens 1 bzw. 1,5 px, W/SW/NW exakt gespiegelt; alle 14 Geologenschilder verschieden; Silhouetten der 9 Baumarten paarweise IoU < 0,8.
- Optional erledigt: **Deko im Kartengenerator** (`mapkit/gen.py` Schritt `decoration`, `mapkit/s2.py` `OT_DECO`, `DECO`, `DECO_ZONES`): Objekttyp 0xC8 auf freiem, ebenem Land, Art nach Umgebung (Wiese, Waldrand, trocken, felsig am Berg, Ufer), Dichte `deco.density` (Default 0,06). Läuft als letzter Schritt, alle anderen Layer bleiben bytegleich (geprüft: nur `objtype`/`objinfo` ändern sich). Vorschau zeigt Deko als hellgrüne Punkte, Bericht zählt sie. Doku `data/free/maps/README.md`. Im Spiel nicht blockierend; Straßen, Fahnen und Gebäude entfernen sie (`GameWorld`), Förster und Bauern pflanzen darauf.

**Abweichungen (mit Grund)**
- Modul als Paket `modules/nature/` statt einer Datei (PLAN 3.2 nannte `nature`): rund 1500 Zeilen Modelle, getrennt nach Familien. Eine Änderung rechnet alle 33 Nature-Jobs neu (1,2 s, gewollt einfach).
- Fallende Bäume: statt Anheben über den Boden (Demo) Stauchen auf z=0; sonst schwebte der Stamm.
- Feuer 2530-2545 sind Rauchwolken über dem Feuer, keine Bodenschatten: `noFire` zeichnet sie mit 0xC0101010 (dunkel, 75 %) und die Boxen des Inventars liegen über dem Haus. Erzeugt als Silhouette eines Wolkenmodells (`as_shadow`), nicht über `render.shadow()` (Ausnahme zur Stilregel 2).
- Tor 561: Ringe mit Ein-Index-Materialien auf dem Glutzyklus (kein Licht), sonst wäre die Animation nur ein Flackern.
- Hasen sind größer als im Original (11x10 statt 9x5), damit Ohren und Farbe auf dem Phone lesbar sind; Polarbär und einige Richtungen ebenso: Box-Warnungen in `check` (804 statt 333, alle `box`, davon je ein Drittel MAP_0/1/2, kein Fehler).
- Schildmenge über die Klumpengröße statt Anzahl: drei Klumpen nebeneinander verschmolzen bei 12 px Breite zu einem Balken.
- Wasserstein 511 ist eine Kieselgruppe ohne Wasserdarstellung (das Spiel setzt ihn ins Wasser).
- Spielerfarbe in den Schildern (Typ `player`) nicht genutzt (Original ebenfalls ohne Spielerpixel).

**Abnahme**
- `build.py --report --groups tree,stone,field,animal,deco,fire,sign`: alle sieben Gruppen 0 Platzhalter (tree 258, stone 24, field 16, animal 300, deco 109, fire 34, sign 15 Einheiten), Exit 0. Gesamt Platzhalter 2398 von 3229.
- Kontaktbögen gesichtet (Scratchpad `ap9/sheets/`, aus dem Quellbaum mit `sheet.py`): `c_trees.png`, `c_ground.png`, `c_animals1.png`, `c_animals2.png`, `c_signs.png`, `c_fire.png`, `c_smoke.png`, `c_deco.png`, `c_mis0..5.png`; Vorschauen `trees_full.png`, `trees_fall.png`, `animals.png` (alle 6 Richtungen, Frames, tot), `signs.png`, `gate.png`, `env.png`, `mis.png`.
- Spielszenen (offscreen, `--reveal`, `--autoplay`): Vier Winde nach 25/30 min (Hochformat `ap9/game/shots/woodcutter.png`, `quarry_c.png`, `far.png`; Querformat Zoom 3 `l_coal.png`), Vier Winde nach 22,5 min Hoch Zoom 2,5 (`ap9/final/p_*.png`, `pair_farm_quarry.png`), Zwei Ufer 22,5 min Quer (`ap9/final/l_*.png`: brennendes Gebäude mit Rauch, Deko, Reh, Ente, gemischter Wald). Geologenschilder im Spiel: Kohlestollen gesetzt, zwei Schürfer geschickt (`ap9/game/geo.txt`, `shots/g_signs_c.png`): Erz, Kohle, Wasser, nichts klar unterscheidbar.
- Tierbewegung ohne Ankersprung: Unittest (s. o.); im Spiel laufen die Tiere ohne Versatz.
- Zwei Läufe `build.py --force` in getrennte Ordner: bytegleich. Frischer Quellbaum 1,5 s (12 Kerne), 6,8 s mit `-j 1` (Nature seriell 4,3 s).
- `ninja -C build` grün; `check: 0 errors, 804 warnings`; `ctest -LE ui`: 18/18 (inkl. `free_maps` mit Deko-Karten, `free_py_tests`); `ctest -L ui`: 23/23.

**Offene Punkte**
- Box-Warnungen (Größenabweichung > 50 %) für Hasen, manche Tierrichtungen, Deko-Schatten; gewollt, aber `check` wird dadurch lauter.
- Platzhalter in sichtbaren Nachbargruppen stören das Bild noch: Baustellen-Raster, Mühlenflügel-Ellipsen, Rauch 700+ (auch Schildschatten), Figuren (AP10-AP13).
- Unbenutzte Einträge 536/541/636/641 (Stoppelfeld?), 699 (wahrscheinlich Schildschatten), MIS5 6/7 bleiben Platzhalter (Gruppe `unused`).
- Winter/Ödland: Bäume und Tiere sind Kopien (MAP_1/2_Z); Eisbär gibt es nur auf Winterkarten (nicht im Spiel gesichtet, nur Kontaktbogen).
- Die Kiefer (türkise Teller) wirkt bewusst spielzeughaft; bei Bedarf Farbe in `trees.PINE_PAD` nachstellen.

**Hinweise für folgende APs**
- AP10: `noSign` zeichnet als Schildschatten MAP_0_Z 700 (erster Rauchframe, Typ Schatten); ein großer Rauchframe 700 läge dann unter jedem Schild. Rauch klein halten oder bewusst so lassen. Brennende Gebäude zeigen Feuer 2500+ über der Baustelle; Gebäudegrößen passen zu den Flammenflächen (klein ~55 px, groß ~75 px breit).
- Bausteine (Ware) sollten zu den Granit-Bauklötzen passen (helles Grau/Sandstein, Fase).
- Modelle zum Wiederverwenden: `objects._boat` (Spielzeugboot mit Kiel), `objects._log`, `objects._wall` (Mauersteine), `trees.flatten_ground`, `ground._block` (Bauklötze), `animals._cart` (Brett mit Rädern, z.B. Esel in AP12 als Rolltier).
- Karten: Deko-Dichte je Karte über `"deco": {"density": ...}`; `0` schaltet sie ab. Die Koordinaten der AP6-Hinweise (AP15) bleiben gültig, Terrain/Höhen/Ressourcen/Tiere unverändert.

## AP10: Gebäude, Flaggen, Grenzsteine, Schiffe

**Erledigt**
- Neues Modul `tools/freedata/modules/buildings/` (Paket, in `MODULES`), 414 Schlüssel, alle Rollen der Gruppen `building`, `flag`, `ship`, `bldanim`:
  - `kit.py`: *house space* (x entlang der Front, y zur Fahne, z hoch; Ursprung = Knoten; Tür auf (0, 2·d) mit d = `DOOR_CONSTS[Römer]`, denn der Türpunkt (d, d) liegt auf der Linie Knoten → Fahne im Abstand 2d), alle Gebäude mit `TURN = -30°` in die Welt gedreht (eine Kameraausrichtung, Front zur Fahne). `House` sammelt drei Modelle zugleich: fertiges Gebäude, Rohbau (Stabgerüst, aus denselben Blöcken/Dächern/Türmen abgeleitet: Eckpfosten, Schwellen, Rähm, Streben, Sparren, Firstbalken, Pfostenring bei Türmen) und offene Tür (dunkle Öffnung + nach außen gedrehtes Türblatt). Bausteine: `plinth`, `ground`, `block`, `gable` (Satteldach aus Lackbrettern in Reihen mit Tonwechsel, Giebeldreieck in Wandfarbe, Ortgang- und Firstleiste creme), `shed`, `pyramid`, `tower`, `cone`, `battlements`, `round_battlements`, `window` (Rahmen, dunkle Scheibe, Sprossen, Läden in Gruppenfarbe), `round_window`, `timber` (Fachwerk), `door`, `gate` (Doppeltor), `opening` (Stollenmund), `emblem`, `chimney_at`/`pole_at` (Spitze genau auf einem Bildschirmversatz in gegebener Höhe), `house_point`/`screen_point`.
  - `houses.py`: 32 Gebäude (31 + Stammhaus). Gruppenfarben der Dächer: Holz/Stein ocker, Nahrung rot, Bergbau/Metall schiefer, Militär blau (+ Spielerfarb-Wimpel), Logistik grün, Stammhaus pflaume. Je Gebäude ein Merkmal: Fällerhütte Holzstapel + Hackklotz mit Axt; Baumschule Setzlingsbeet + Gießkanne; Steinbruch Pultdach-Schuppen mit Bauklötzen; Sägerei Kreissägeblatt am Giebel + Bretterstapel; Anglerhütte blaue Bretterwand, Fischschild, Trockengestell, Angel; Jagdhütte dunkles Holz, Geweih, Zielscheibe; Brunnen Pumpenhäuschen + runder Brunnen mit Dach und Kurbelrad (links, wo der Arbeiter kurbelt); Metzgerei rot-weiße Markise über der Theke rechts; Brauserei hoher Ziegelschornstein (Rauchanker) + liegendes Fass; Windmühle achteckiger Turm, rote Kappe, Flügel separat; Backstube Kuppelofen mit Schornstein, Brezelschild; Schweinestall rote Scheune + Suhle mit Zaun (Schweinepositionen); Kornhof große Scheune, runder Getreidespeicher, Garben, Doppeltor (Tür -13); Eselhof Stall + Stallzeile mit drei Halbtüren (in Bildschirmachse ausgerichtet, damit die drei Eselköpfe der Spiel-Offsets in den Öffnungen sitzen); Stollen (4) Portalhaus mit Schieferdach über dem dunklen Stollenmund (= Türpunkt), Förderturm mit rotem Rad, Haufen und Lore in der Rohstofffarbe, Schild; Schmelzhütte Ziegel-Kegelofen mit Glutmaul (Rauchanker); Waffenschmiede Steinhaus, Schmiede-Anbau mit Schornstein, Schild am Giebel, Säbelständer; Werkzeugstube Werkzeugschild, Werkbank-Anbau rechts; Talerpresse großer Goldtaler am Giebel, hoher Schornstein rechts; Vorratshaus breite Scheune, Tor, Ladeluke mit Kranbalken, Kisten/Fässer; Bootswerft Schuppen + halb beplankter Rumpf auf der Helling; Schilderhaus gestreiftes Wachhäuschen mit Pyramidendach und Mast; Torhaus Zinnenhaus + Rundturm mit Mast; Ausguck Stelzenturm mit Leiter und Kabine; Wehrturm hoher Zinnenturm + Eingangshaus; Burg Ringmauer, Bergfried, zwei Rundtürme (Wimpel-Mast, Grenzfahne); Schleuderturm flache Bastion mit Plattform (Katapult des Spiels steht bei (-7,-19) darauf); Stammhaus Halle + Flügel mit Fachwerk, hoher Turm mit Wimpel-Mast (-18,-112); Hafen Speicher + rot-weißer Leuchtturm (Laterne, Feuerkorb bei (8,-115)).
  - `extras.py`: Straßenflaggen normal/groß (Eselstraße: größer, Goldknauf, Saum)/Wasser (auf Boje), 8 Frames + Schatten; Grenzstein (gedrechselt, Kappe in Spielerfarbe); Baustellenschild (Plan mit Haus) und Grundstein mit Pflöcken und Schnur; Schornsteinrauch 700-731 (4 Typen, Puffs steigen und vergehen; 700 = nur der kleinste Puff, weil `noSign` ihn als Schildschatten zeichnet); Mühlenflügel 460-496 (8 Frames à 11,25°, 495 = Ruhestellung) + Schatten; Hafenfeuer 500-535 (Flamme in der Laterne) und 740-747 (kleines Feuer, Feuerkorb des Leuchtturms; auch Volks-Feuer der Kopien); Schweine 2100-2160 (Rolltier-Ferkel, groß 12 Frames, klein 4 Animationen × 12, Schatten); Eselköpfe 2180-2187; Katapultstein 3100-3105 (Stein, Schatten, Einschlag mit Staub); Grenzfahnen 3150-3161 (weiß/gelb/rot = fern/mittel/nah); Truppenwimpel 3162-3169 (Spielerfarbe); HQ-Zelt MIS0BOBS 6/7 (gestreiftes Zelt).
  - `ships.py`: Spielzeug-Segelboot (blauer Rumpf, cremefarbener Streifen, rote Reling, Kajüte, Bugspriet, Gaffelsegel creme/rot, gerefft im Stand), 6 Richtungen stehend/fahrend mit Sonne (nicht gespiegelt); der Mast steht je Richtung so, dass der Wimpel von `SHIPS_FLAG_POS` an der Mastspitze hängt; Waren an Deck 30-35; Wimpel 40-45; Schiffbaustufen 24-29 (Kiel/Spanten auf Helling, beplankter Rumpf mit Deck, Aufbauten/Mast).
  - `consts.py`: Römer-Werte (Türen, Größen, Rauch, Stopp-Schild, Truppen-/Grenzfahnen, Hafenfeuer, Katapult, Schweine, Esel, Arbeitspositionen) mit Code-Verweis.
- Winter: WROM_Z 304/309/314/319 (Stollentüren = dunkler Stollenmund) und 333 (Rohbauschatten Schleuderturm) eigene Einträge; alle übrigen Völker/Winter über die Kopierregeln. Winterdächer nicht gemacht (optional).
- Demo-Fällerhütte aus `modules/demo.py` entfernt (Demo-Test: 16 Schlüssel).
- Test `tools/freedata/tests/test_buildings.py` (Teil von `free_py_tests`): Plan deckt die vier Gruppen exakt, Eintragstypen wie Inventar, bytegleiche Läufe, offene Tür endet auf dem Türpunkt (±2 px), Schornsteinspitzen auf `BUILDING_SMOKE_CONSTS`, Wimpelmasten auf `TROOPS_FLAG_OFFSET`, Schiffsmast auf `SHIPS_FLAG_POS` in allen Richtungen, Breiten Hütte < Haus < Burg.
- Test-Hook `game place <Name> [site]` (`src/app/game/GameScreen.cpp`): fertiges Gebäude (oder Baustelle) mit Fahne auf `found:`, Straße zur nächsten eigenen Fahne (Pfadsuche `findPathForRoad`); ui-Test `free_ui_buildings` (`tests/ui/free_buildings.txt`, alle Typen außer Wasser-Gebäuden auf Vier Winde, drei Baustellen, Dorf und Nahaufnahmen); `tests/ui/README.md`.
- Rollenkarte korrigiert (Fund aus den Screenshots: graue Schachbrett-Rechtecke neben Feldern): MAP_0_Z 536/541 (+ Schatten 636/641) sind das abgeerntete Feld (`noGrainfield::getHarvestMapLstID`, als `noEnvObject` gesetzt), nicht `unused`. Jetzt Gruppe `field`; `modules/nature` zeichnet Stoppeln (Größe 4 in `ground.grain`).

**Abweichungen (mit Grund)**
- Spielerfarbe der Militärgebäude nur über die Wimpel/Grenzfahnen: Die Gebäudebilder sind im Original `rle` (`check` verlangt denselben Typ) und `drawBaseBuilding` übergibt keine Spielerfarbe. Militär hat dafür blaue Dächer und gut sichtbare Masten an `TROOPS_FLAG_OFFSET`; die Wimpel sind 10x5 statt 9x5 (PLAN 2.2 korrigiert).
- Stollen haben im Sommer weiterhin kein Türbild (nicht im Inventar); der Stollenmund ist dauerhaft dunkel und liegt auf dem Türpunkt, Figuren verschwinden darin.
- Stallzeile des Eselhofs und Rauchpuffs stehen bewusst in Bildschirmachse (die Spiel-Offsets der drei Eselköpfe liegen auf einer Bildschirmzeile).
- Die Stoppeln (Gruppe `field`, AP9-Modul) sind eine Korrektur außerhalb des AP-Umfangs, weil der Platzhalter in jedem Spiel mit Bauernhof sichtbar war.
- Test-Hook `game place` und Test `free_ui_buildings` zusätzlich (Screenshots aller Gebäude ohne langes Spiel; nützlich für AP11-AP13).
- Keine Änderung an `third_party/rttr`.

**Abnahme**
- `build.py --report --groups building,flag,ship,bldanim`: building 163, flag 50, ship 42, bldanim 159 Einheiten, je 0 Platzhalter (Exit 0). Gesamt 1985 von 3229 Platzhalter.
- Siedlung mit allen Gebäudegrößen (Größenzeichen erkennbar): Hütten ~50-60 px, Häuser ~63-80 px, Burgen ~95-130 px breit; Screenshots Vier Winde Hoch und Quer (alle Typen per `game place`, Baustellen in drei Stufen) und Zwei Ufer (Hafen mit Leuchtturm, Schiff, Werft, Anglerhütte).
- Figuren verschwinden an der Tür: Bildfolge (Fällerhütte, `game ff 8` je Bild): Arbeiter läuft von der Fahne in die offene Tür, steht im Türrahmen, verschwindet, Tür schließt; kein Ankersprung. Geometrisch für alle Typen per Unittest.
- Schiff: `game seafaring` auf Zwei Ufer setzt Hafen und Schiff; stehendes Schiff mit Wimpel an der Mastspitze im Spiel gesichtet, fahrende Richtungen im Kontaktbogen (Mast/Wimpel per Unittest).
- KI-Spiel 45 min (`--autoplay --warmup 54000`, Vier Winde, 4 Spieler) Hoch und Quer gesichtet: Burgen, Wehrtürme, Brände (AP9-Feuer über den Gebäuden), Felder mit Stoppeln.
- Zwei Läufe `build.py --force` bytegleich; frischer Quellbaum 2,0 s (12 Kerne), 10,7 s mit `-j 1` (Gebäude-Jobs zusammen ~4 s seriell).
- `ninja -C build` grün; `check: 0 errors, 999 warnings` (Box-Warnungen der eigenen Formen und ihrer Kopien); `ctest -LE ui`: 18/18; `ctest -L ui`: 24/24 (inkl. neuem `free_ui_buildings`).

**Screenshots/Kontaktbögen** (Scratchpad `ap10/`, lokal): `game/s5/v_hq.png` (Dorf quer), `game/s4/v_hq.png` (hoch), `game/s3/harbor.png`, `game/s3/shipyard.png`, `game/s3/fishery.png`, `game/q8.png` (Tür-Folge), `game/q4.png` (Baustellen, Stollen), `game/s8/ai_L.png`/`ai_P.png` (KI 45 min), `comp.png` (Gebäude mit Wimpeln, Grenzfahnen, Eselköpfen, Schweinen, Flügeln, Hafenfeuer, Rauch an den Spiel-Offsets), `ships.png`, `frames.png`, `doors.png`, `c_flags.png`, `c_misc.png`, `c_smoke.png`, `c_sails.png`.

**Offene Punkte**
- Arbeitsfiguren (ROM_BOBS, AP13) sind noch Platzhalter; die Stellen in `consts.WORK` sind frei gelassen (Werkbank rechts der Werkzeugstube, Theke der Metzgerei, Brunnenkurbel, Ofen der Backstube, Plattform des Schleuderturms). Werkzeuge wie Amboss/Presse sollte AP13 in die Animation zeichnen, die Gebäude haben dort keine.
- Stoppschild (MAP_0_Z 46) und Rüstungsschilder hängen an den Original-Offsets (`BUILDING_SIGN_CONSTS`); nicht bei jedem Gebäude genau an einer Wand.
- Kleinere Häuser einer Gruppe ähneln sich in der Silhouette (Satteldach-Grundform); unterscheidbar über Wandfarbe und Merkmal, aus großer Entfernung weniger.
- Winterdächer fehlen (Kopien der Sommerbilder).
- Box-Warnungen in `check` sind um ~200 gestiegen (eigene Formen, z. B. Leuchtturm, Mühlenflügel, Schiffe).

**Hinweise für AP11 (Icons aus den Gebäudemodellen)**
- `houses.make(type)` liefert ein `House`; `house.placed('model')` ist das fertige Modell in Weltkoordinaten (Kameraausrichtung des Spiels). Für Icons: `render.sprite(house.placed('model'), scale=s, light=iso.LIGHT_SYMMETRIC)` und `Sprite.placed(32, 32, nx, ny)`; `s` aus der Breite (z. B. 28 / Breite bei Skala 1). Großflächige Bodenteile weglassen: `Model.without('plinth', 'ground', 'step')`; Requisiten (Holzstapel, Fässer) helfen der Lesbarkeit, ggf. behalten.
- Gruppenfarben der Dächer (`houses.WOOD/FOOD/METAL/MILITARY/LOGISTIC`) als Farbcode der Icons übernehmen; Militär-Icons können zusätzlich einen Wimpel im Material `player` bekommen (ROM_ICON ist `rle`: dann Blau statt Spielerfarbe).
- Waren-Modelle: `props.py` hat Fass, Kiste, Sack, Stämme (`log_pile`), Werkzeuge (`tool`), Lore mit Ladung, Rad; `houses.RESOURCE` die Rohstoff-Materialien (Granit, Kohle, Erz, Gold) der Stollen-Haufen; `_disc_sign` Symbole (Taler, Brezel, Schinken, Fisch, Flasche, Schild, Garbe ...).
- Esellasten/Warenstapel (2200+) sollten zu den Kisten/Säcken der Gebäude passen (birch/oak mit Fase).

**Hinweise für AP12/AP13**
- Arbeitspositionen (Römer) in `modules/buildings/consts.py` `WORK`; Türpunkte `DOOR`; Eselzüchter läuft von (-7,-7) nach (16,-3) vor die Stallzeile; Müller sitzt bei (23,8) rechts vor der Mühle; Brunnenkurbel links bei (-20,13); Katapult auf der Plattform bei (-7,-19) (Höhe `houses.CATAPULT_PLATFORM`).
- Figuren sind ~20 px hoch, Türen ~11 px (13 Einheiten): Figuren stehen im Türrahmen vor der Öffnung und verschwinden dort; Kopf ragt über den Rahmen (gewollt, Spielzeugmaßstab).
- Bootsträger (BOAT.LST, AP12) und Schiffbauer (AP13) arbeiten an der Schiffbaustelle `ships.stage(k)` (Rumpf 60 lang, Deck auf Höhe 14).
- `game place <Name> [site]` + `game ff` für Screenshot-Serien von Betrieben; `game seafaring` für Hafen/Schiff.

## AP11: UI-Symbole

**Erledigt**
- Neues Modul `tools/freedata/modules/icons/` (Paket, in `MODULES`), 166 Schlüssel, alle Rollen der Gruppen `icon`, `ware`, `job` (16 Jobs: 7 Warengruppen, 5 Berufsgruppen, 4 Gebäudegruppen):
  - `common.py`: `facing()` (im Bildrahmen gebautes Modell zur Kamera drehen und um die Kamerahöhe kippen), `fit()` (auf eine Pixelgröße rendern, mit Korrekturschritten für Kontur und Rundung), `halo()` (1 px heller Rand, `HALO` = PAL5 ink[9]), `ui_icon()` (Größe, Halo, Anker Mitte, innere Konturlinien schon ab 0,1 Einheiten Tiefensprung: Teile eines Icons berühren sich), `recolor()`, `centered()`.
  - `wares.py`: ein Spielzeugmodell je Ware im *Bildrahmen* (x rechts, z oben, Front +y, ~10-14 Einheiten = Tragegröße), dazu `icon(gt)` (zur Kamera gedreht, Werkzeuge 25-50° schräg) und `ground(gt)` (wie die Ware auf dem Boden liegt: Werkzeuge, Säbel, Schilde flach, Rest stehend). Werkzeuge mit eigener Kopfform *und* eigener Griff-/Akzentfarbe (Zange rote Griffe, Hackmesser roter Griff, Säge roter Griff, Schaufel schwarzer T-Griff, Nudelholz rote Griffe, Bogen rot, Angel Bambus mit rot-weißem Schwimmer, Sense mit Sichelklinge, Tiegel mit Glut). Rohstoffe nach Farbe *und* Form: Erz rostorange Brocken mit grauen Körnern, Kohle schwarze kantige Brocken mit Glanz, Gold facettierte Nuggets mit Funkelstern, Bausteine Würfel/Bogenstein/Rundturm, Eisen Barren (zwei längs, einer quer). Mehl = Sack mit Mehl, Korn = Ährengarbe, Brot = Laib; Eimer leer (dunkel innen), Wasser = voller Eimer + großer Tropfen; Fleisch = Keule, Schwein = Spielzeugschwein aus `buildings.extras.pig`, Fisch blau. Brause = grüne Bügelflasche, Boot = Jolle mit Segel, Taler = Münzstapel mit "T", Schild = blaues Wappenschild (alle vier Völker gleich).
  - `people.py`: Berufe als Kegelfigur (`puppet.figure`) mit Kittel, Hut und Merkmal; Werkzeuge sind die Warenmodelle (`place()` setzt ein Modell im Bildrahmen in eine Hand), Getragenes vor dem Körper rechts. Soldaten: schwarzer Helm, Busch grün/blau/rot/silber/gold, Busch wächst mit dem Rang (×1,6 … ×2,08), Epauletten ab Hauptmann. Schärpe fest `cream`/`red` (Icons sind `rle`). Packesel = Spielzeugesel mit Packtaschen (`small_donkey()`).
  - `buildings.py`: Gebäudeicons = AP10-Modell (`houses.make(t).placed('model')` ohne `plinth/ground/step/sleeper/rail`), Kamera und Sonne der Karte; ergänzt um Mühlenflügel (Ruhestellung), rote Wimpel an `TROOPS_FLAG_OFFSET`, Schweine im Pferch, Esel vor der Stallzeile (plus Köpfe), Laternenfeuer des Hafens, eine Schleuder auf dem Schleuderturm. Unterscheidende Merkmale vergrößert (`FEATURES`: Stammstapel, Steinbruch-Klötze, Sägeblatt, Geweih, Setzlinge; Halden der Stollen ×1,8; Rundschilder ×1,5).
  - `__init__.py`: Icons 2250+/2300+/ROM_ICON über `ui_icon`; Stapel 2200+ = `ground()` mit Spielkamera/Sonne, Größe = größere Seite der Original-Box (auf 11-20 px begrenzt), Anker Mitte; Esellasten 2350+ = dasselbe Modell, 7-11 px, Anker unten an der relativen x-Lage des Originals.
- Kopien für VIK/AFR/JAP_ICON und MAP_1/2_Z über die vorhandenen Kopierregeln.
- `weiler-datatool check`: neue Rolleneigenschaft `"box": "free"` (`Role::freeBox`, `freeBoxIndices()` in `Roles.cpp`, inkl. Ziele von Kopierregeln); für diese Einträge keine Box-Warnung. In `roles.json` gesetzt für Waren-Icons, Berufs-Icons, ROM_ICON; dokumentiert in `data/free/reference/README.md`.
- Test `tools/freedata/tests/test_icons.py` (Teil von `free_py_tests`): Plan deckt die drei Gruppen genau, Eintragstypen wie Inventar, bytegleiche Läufe, Größen, Halo am Rand, ähnliche Waren unterscheiden sich als 16-px-Vorschau auf dunklem Grund (Werkzeuge paarweise, Erz/Kohle/Gold/Bausteine/Eisen, Mehl/Korn/Brot, Wasser/Eimer, Fleisch/Schwein/Fisch, Taler/Gold, Stämme/Bretter; dazu alle Waren paarweise), jeder Soldatenrang hat deutlich mehr Pixel seiner Buschfarbe als die anderen, alle Berufe paarweise verschieden.

**Abweichungen (mit Grund)**
- UI-Symbole größer als die Originale (Waren/Berufe 40 px, Gebäude 60 px statt 24/32): Weiler zeichnet sie nur in der eigenen UI, und `Ui::sprite` skaliert jedes Bild in seine Zelle (Seitenverhältnis bleibt). Auf dem Phone (Skala 3) werden sie so 2-3× statt 4-5× vergrößert, Konturen bleiben scharf; bei Skala 1 werden sie höchstens ~1,5× verkleinert. Keine Code-Änderung nötig, mit Originaldaten unverändert (dort 24/32 px). Stapel und Esellasten werden in die Karte gezeichnet und behalten die Originalgrößen.
- Heller Halo um jedes UI-Symbol (PLAN 2.2 ergänzt): mit der dunklen Tintenkontur allein verschwanden Kohle, Förderturm, Helme im dunklen Glas der UI.
- Licht der Icons = Sonne der Karte (`iso.SUN`, links vorn oben) statt `LIGHT_SYMMETRIC` (AP10-Hinweis): Icons werden nie gespiegelt, und die Gebäudeminiaturen sehen so aus wie auf der Karte; Vergleich beider Lichter ohne nennenswerten Unterschied.
- Gebäudeicons sind keine reinen Verkleinerungen: Merkmale vergrößert und Sprites, die das Spiel separat zeichnet (Flügel, Wimpel, Tiere, Feuer), in die Miniatur übernommen; Schweine stehen im Pferch statt an `PIG_POSITIONS` (dort lägen sie in der 3D-Miniatur in der Scheune).
- Datatool-Änderung (`"box": "free"`) statt ~320 zusätzlicher Box-Warnungen. Keine Änderung an `third_party/rttr` und an der Weiler-UI.
- Ein Schild-Modell für alle vier Völker (die UI zeigt nur das Schild des eigenen Volkes).

**Abnahme**
- `build.py --report --groups icon,ware,job`: icon 31, job 30, ware 105 Einheiten, je 0 Platzhalter (Exit 0). Gesamt 1819 von 3229 Platzhalter.
- Sichtprüfung im Spiel (offscreen, Testskript, Vier Winde, 1080x2400 und 2400x1080, `--scale 3`): Bauring, Bau-Menü (alle Reiter), Lager Waren/Leute, Inventar Waren/Leute, Werkzeugproduktion, Warenverteilung, Transportreihenfolge, Statistik Waren/Gebäude/Militär, Militärgebäude mit Rängen, Meldungen (zeigen keine Spielsymbole). Tabelle "Icon ok/unklar" je Ware/Beruf/Gebäude (lokal, Scratchpad `ap11/icon_table.md`): nach drei Iterationen alles ok. Unklar waren zuvor: Boot ("Brotlaib"), Mehl ("Ei"), Korn ("Hand"), Sense, Eisen ("graue Wolke"), Bretter, Gold; Steinmetz und Müller (Merkmal in Kittelfarbe), Brausemacher, Waffenschmied (sah aus wie Soldat), Kundschafter (Fernrohr verdeckt), Soldaten (Silberbusch auf grauem Helm), Schweinestall (Schweine verdeckt), Eselhof, Schleuderturm. Knapp, aber ok: Angel (Rute dünn), Werkzeugmacher, Fällerhütte/Steinbruch/Sägerei (gleiche Grundform), die vier Stollen (nur Haldenfarbe), Bausteine (wirkt etwas wie Spielzeugburg).
- Kontrast gegen dunkle UI: Halo sichtbar in allen Rastern, auch bei gedimmten (Anzahl 0) Zellen; Unittest `test_halo`.
- Zwei Läufe `build.py --force` bytegleich; frischer Quellbaum 2,7 s (12 Kerne), 13,9 s mit `-j 1` (Icons ~3 s seriell).
- `ninja -C build` grün; `check: 0 errors, 1014 warnings` (15 neue Box-Warnungen von Stapeln/Esellasten anderer Form: Stapel Säge, Tiegel, Fisch, Schild, Esellast Bogen; je MAP_0/1/2); `ctest -LE ui`: 18/18; `ctest -L ui`: 24/24 (`ui_grids`, `ui_grids_land` mit Originaldaten als Gegenprobe unverändert grün).

**Screenshots** (Scratchpad `ap11/`, lokal): `game/p3/` und `game/l3/` (`ring.png`, `build_all.png`, `store.png`, `store_people.png`, `inv.png`, `inv_people.png`, `tools.png`, `dist.png`, `transport.png`, `stats_*.png`, `military.png`, `messages.png`), Vorschauen `wares.png`, `jobs.png`, `blds.png` (UI-Hintergrund, bilinear wie im Spiel), Kontaktbögen `c_stacks.png`, `c_donkey.png`.

**Offene Punkte**
- Esellasten (5-11 px) sind wie im Original winzig; Angel und Säbel sind als Last nur ein Strich. Im Spiel nicht gesichtet (Esel sind noch Platzhalter, AP12).
- Ware-Stapel an Flaggen im Spiel nur kurz gesichtet (Baustelle mit Brettern/Bausteinen); Lage an `WARES_POS` mit mehreren Waren erst mit echten Trägern (AP12) prüfen.
- Die Schleuder im Schleuderturm-Icon ist ein Platzhalter-Entwurf; AP13 zeichnet das Katapult (ROM_BOBS 1776) und sollte die Form angleichen.
- Gedimmte Statistik-Chips (55 %): Erz und Kohle rücken näher zusammen, bleiben aber unterscheidbar.
- Addon-Waren/-Berufe (35+) haben keine Grafik im Inventar (kommen aus Addon-Archiven) und sind nicht gezeichnet.

**Hinweise für AP12 (Träger, Esel, Boote)**
- Warenmodelle wiederverwenden: `from modules.icons import wares as W`; `W.model(gt)` (Bildrahmen, ~10-14 Einheiten, steht auf z = 0 um den Ursprung) oder `W.ground(gt)` (liegend). Für CARRIER.BOB (bobId = GoodType) die Ware mit `scale` ~0,6-0,8 über den Kopf/auf die Schulter setzen; für Esel/Boote dieselben Modelle wie die Lasten 2350+ (`icons.donkey_load`). So sieht eine Ware im Lager, an der Flagge und auf dem Rücken gleich aus.
- `people.place(item, look, arm, side, grip, roll, scale)` setzt ein Bildrahmen-Modell in eine Hand der Puppe (Werkzeuge der Berufe); `people.job_model(job)` zeigt Kittel/Hut/Merkmal je Beruf (Laufbilder in JOBS.BOB sollten dieselben Farben und Hüte tragen, die Soldatenränge dieselben Buschfarben `people.PLUMES`, Helm `black`).
- `people.small_donkey()` ist ein Spielzeugesel (graues Rolltier mit Packtaschen); Vorlage für Esel 2000-2050.
- `common.fit()`/`ui_icon()` für weitere UI-Bilder; Icons immer mit `HALO`, Kartensprites nie.

## AP12: Figuren (BOBs) und Fortbewegung

**Erledigt**
- Neues Modul `tools/freedata/modules/figures/` (Paket, in `MODULES`), Gruppen `figure`, `carrier`, `donkey`, `boat` vollständig:
  - `looks.py`: wer läuft. Jede Figur ist eine **zweiteilige Kegelfigur**: Unterteil (Rock) in Spielerfarbe mit dunklem Fußring (= BOB-Körper, von allen Berufen geteilt), darüber Kittel, Gürtel, Arme, Kugelkopf mit Gesicht, Hut und Werkzeug (= Overlay). Kittel, Hut und Werkzeug je Beruf wie die Berufssymbole aus AP11 (`people.py`); das Werkzeugarm hält still, freie Arme schwingen. Holzfäller Axt, Angler Angel, Säger Säge, Steinmetz Hammer, Gärtner Setzling, Jäger Bogen + Feder, Bauer Sense, Müller/Bäcker (dick) Mehlsack/Brot + Kochmütze, Metzger Hackmesser, Hauer Hacke + Lampe, Brausemacher (dick) Flasche, Schweinehirt Ferkel im Arm, Eselhirt Hirtenstab, Schmelzer Tiegel, Talermacher Taler, Werkzeugmacher Zange + Hammer, Waffenschmied (dick) Säbel + Hammer, Zimmerer Hammer + Brett, Ebner Schaufel, Schürfer Schild, Bootsbauer Paddel, Kundschafter Fernrohr am Auge. Soldaten: blauer Kittel, schwarzer Helm, Helmbusch grün/blau/rot/silber/gold (wächst mit dem Rang), Säbel und Schild, Epauletten ab Hauptmann. Arbeiter, die ihr Produkt heimbringen (bobIds 54-92), und Träger tragen die Ware **auf dem Kopf** (das Warensymbol-Modell `wares.icon`, auf Tragegröße skaliert).
  - `walk.py`: `JOBS.BOB` (96 Körper, 2268 Overlays, alle 93 bobIds verlinkt: 65 gezeichnete Ids, dick und dünn beim Träger; Volks-Soldaten/-Kundschafter 36-53 -> 30-35; ungenutzte Ids -> Träger; nur einseitig genutzte Dicke -> dieselben Bilder), `CARRIER.BOB` (Körper = ganzer Träger, Overlay = Ware, 34 Waren x dick/dünn), Laufschatten MAP_0_Z 900-947. Overlays aus dem ganzen Modell mit `render.sprite(keep=...)`: der Rock verdeckt, was dahinter liegt (z. B. Werkzeug beim Weggehen), wird aber nicht mitgezeichnet.
  - Laufzyklus `puppet.WALK`: ein Hüpfer je 4 Schritte (16 Schritte je Wegstück = 4 Hüpfer), Schritt 2 = Stand (das Spiel zeigt ihn für wartende Figuren), 3 Hocke (Rock 1 px kürzer), 0 oben (+2 px), 1 Landung (+1 px); Arme schwingen abwechselnd und der Körper wippt ±5° zur Seite (3 Varianten -1/0/+1). Das Hüpfen läuft über ganze Pixel im Anker (Körper und Overlay gleich verschoben), daher pixelgenau ankerstabil; Kopf dreht sich bei O/W/SO/SW bis 55° zur Kamera (Gesicht sichtbar).
  - `carts.py`: Packesel MAP_0_Z 2000-2047 (graues Rolltier auf Rädern mit Packsattel: zwei Weidenkörbe, rote Decke, Brett obenauf; Räder drehen mit Speiche) und Fährboote BOAT.LST 0-47 (Ruderboot: blauer Rumpf, breiter Streifen in Spielerfarbe, cremefarbene Reling, Träger am Ruder, ein Ruderschlag je 8 Schritte). Beide sind je Richtung so gesetzt, dass Sattelbrett bzw. Heckbank genau unter `WARE_POS_DONKEY[dir][step]` bzw. `WARE_POS_BOAT[dir]` (JobConsts.h) liegen: Das Original fährt rechts (Last nach Osten tiefer als nach Westen), deshalb alle 6 Richtungen gerendert statt gespiegelt; der Eselkörper schaukelt je Schritt entlang des Wegs und auf und ab, so folgt der Sattel der Last exakt (Unittest ±0,6 px). Eselschatten 2048-2050 (je Achse, auch von den Booten benutzt) = Vereinigung der Schatten beider Richtungen der Achse.
  - `idle.py`: Leerlauf der wartenden Träger ROM_BOBS 1726-1773 (Gruppe `figure`, im Plan nicht ausdrücklich genannt): eigene Szenen mit den Bildzahlen/-folgen von `nofCarrier::ANIMATIONS`: dick Strecken, Apfel essen, Jonglieren mit Verbeugung, Bauch klopfen; dünn Ball prellen (1750 hoch geworfen), Winken, Büchlein lesen, Flöte spielen mit Noten.
- `freedata/puppet.py` fertig: `Look.skirt/skirt_top/belt/foot/hair/face`, Gesicht (zwei Augen, Wangen, Lächeln; oberhalb der Kugelmitte, weil die Kamera von oben schaut), Haare am Hinterkopf, Kopfdrehung `Pose.head_yaw`, `ball()`, `head_top()`, `hold()` (Modell im Bildrahmen in eine Hand, aus `people.place` übernommen), `posed()`, `LOWER_PARTS`, `WALK`/`Step`, `walk_pose()`, `facing_yaw()`, `px_to_units()`, dicke Figur mit eigenem Profil (Bauch).
- `freedata/render.py`: `sprite(..., keep=names)` (nur diese Teile ausgeben, die übrigen verdecken nur; Konturen an der Grenze richtig zugeordnet). `freedata/mesh.py`: Cache für `lathe()` und `translate()` ohne Normalen-Neuberechnung (Ausgabe bytegleich, JOBS-Job 6,6 s -> 3,2 s).
- `build.py`: Module können mit `USES = [...]` andere Module nennen, deren Modelle sie nutzen; deren Code geht in den Job-Hash ein (vorher baute eine Änderung an `icons` die Figuren nicht neu; `icons` nutzt `buildings` und hat jetzt auch `USES`).
- AP11-Anpassungen für Lesbarkeit und Gleichklang mit den Laufbildern: Mütze Steinmetz schiefer, Metzger und Müller weiß (`plaster`), Bootsbauer rot (creme wirkte auf dem Kopf wie eine Glatze); Helmbusch der Soldaten etwas größer (×1,75 … ×2,23 statt ×1,6 … ×2,08, sonst trennte `test_jobs_differ` Rekrut/Wächter knapp nicht mehr). Berufssymbole bekommen dadurch auch das neue Gesicht.
- Test-Hooks (`src/app/game/GameScreen.cpp`, dokumentiert in `tests/ui/README.md`): `game stock ware|job <enum> <n>` (Waren/Leute ins Stammhaus, z. B. Soldaten aller Ränge), `game donkeyroads` (Straßen an der Stammhausfahne werden Eselstraßen, 10 Esel ins Stammhaus), `game boatroad` (Bootsstraße über Wasser nahe dem Stammhaus, Fahnen an Land angeschlossen, Boote ins Stammhaus).
- Test `tools/freedata/tests/test_figures.py` (Teil von `free_py_tests`, 8 Tests): Plan deckt die vier Gruppen, Eintragstypen wie Inventar, bytegleiche Läufe, BOB vollständig (96 Körper, alle Links, Breite 32/nx 16, Blöcke < 60000 Byte), eigene Bilder je gezeichneter bobId und richtige Verweise (36 -> 30, 19 -> 0), Fußpunkt folgt nur dem Hüpfer (±1 px Wippen), Mitte wandert ≤ 1,5 px, Spiegelrichtungen exakt gespiegelt, Ränge über Buschfarbe unterscheidbar, Spielerfarbe im Rock (> 30 % der Körperpixel), Augen und Mund im Overlay, Esel-/Bootslast an den Spiel-Offsets.

**Abweichungen (mit Grund)**
- `nyOffset` der Links immer 0 (PLAN 1.4 korrigiert): `glSmartBitmap` (Caches für Laufen) verschiebt um +offset nach unten, `glArchivItem_Bob::draw` (Arbeiter mit Ware, `drawWalking(jobs, id, fat)`) um offset nach oben. Das Hüpfen steckt im `ny` der Overlays; identische Zeilen dedupliziert der BOB-Writer, Blockgrößen JOBS 34-43 KB je Richtung (Grenze 65535), CARRIER ≤ 11 KB.
- Overlay = ganzer Oberkörper statt nur Kopf/Werkzeug: nur so tragen die Berufe ihre Kittelfarbe (größte Fläche, am Phone das stärkste Merkmal); der geteilte Körper ist der Rock in Spielerfarbe (deutliche Spielerfarbe).
- Ware auf dem Kopf statt auf der Schulter: die Arme der Kegelfigur reichen nicht über den großen Kopf; auf dem Kopf ist die Ware aus jeder Richtung voll sichtbar (auch beim Weggehen) und bewusst anders als das Original. Die Ware ist das Warensymbol-Modell in Symbolhaltung (zur Kamera gedreht), da flach liegende Werkzeuge/Schilde auf dem Kopf unlesbar waren.
- Esel und Boote in 6 Richtungen gerendert (nicht gespiegelt), weil die Last-Offsets des Spiels nicht spiegelsymmetrisch sind (Rechtsverkehr).
- Neue Test-Hooks und `USES` in build.py (nicht im Plan), siehe oben. Keine Änderung an `third_party/rttr`.
- Box-Warnungen in `check` 1014 -> 1123 (CARRIER-Körper sind ganze Träger, Boote schmaler/höher, Esel); keine Fehler.

**Abnahme**
- `build.py --report --groups figure,carrier,donkey,boat`: figure 275, carrier 130, donkey 51, boat 48 Einheiten, je 0 Platzhalter (Exit 0). Gesamt 1305 von 3229 Platzhalter (vorher 1819).
- Kontaktbogen aller Berufe in 6 Richtungen plus 8 Laufschritte (aus den gepackten Quelldateien zusammengesetzt wie im Spiel: Körper + Overlay + Schatten): gesichtet, Berufe an Kittel/Hut/Werkzeug unterscheidbar, Soldatenränge klar über Buschfarbe.
- In-Game (offscreen, Testskript, `--reveal`, nah gezoomt, Hoch und Quer): belebte Straßen um das Stammhaus auf Vier Winde (Träger mit Waren, dicke/dünne Träger, Warenstapel an der Fahne), Eselstraßen mit beladenen Eseln (Last liegt auf dem Sattelbrett), Bootsstraße auf "Zwei Ufer (frei)" (Ruderboot auf der gestrichelten Linie), Soldaten aller Ränge verlassen das Stammhaus zu Burg/Wehrturm. Bildfolgen ohne Ankersprung (Unittest dazu).
- Zwei Läufe `build.py --force` bytegleich; frischer Quellbaum 5,0 s (12 Kerne; längster Job JOBS.BOB ~3-4 s), 17,4 s mit `-j 1`.
- `ninja -C build` grün; `check: 0 errors, 1123 warnings`; `ctest -LE ui`: 18/18; `ctest -L ui`: 24/24.

**Screenshots/Kontaktbögen** (Scratchpad `ap12/`): `final/roads_portrait.png`, `final/soldiers_landscape.png`, `final/boatroad_portrait.png`, `final/donkeyroad_portrait.png`, `final/donkeys_loaded_crop.png`, `final/soldiers_crop.png`, `final/porters_crop.png`; `sheets/jobs_00..03.png` (alle gezeichneten bobIds, 6 Richtungen + 8 Schritte SO), `sheets/porters_soldiers.png`, `sheets/carrier_wares_f0/f1.png` (Träger mit allen Waren SO/NO), `sheets/carrier_walk.png`, `sheets/donkeys_boats.png`, `sheets/donkeys_boats_frames.png`, `sheets/idle.png`.

**Offene Punkte**
- Gesicht: bei Phone-Zoom zwei Augenpunkte und ein roter Mund; die Wangen erscheinen nur in Seitenansicht. Rückansicht der Helmträger (Soldaten, Hauer) zeigt den kahlen Hinterkopf.
- Arme in Kittelfarbe heben sich vor dem Kittel kaum ab (nur Hände sichtbar); Schwingen ist vor allem in O/W zu sehen.
- Werkzeuge auf dem Kopf (Werkzeugmacher bringt Werkzeug, Träger mit Werkzeug) stehen schräg wie im Symbol; wirkt spielzeughaft, ist aber lesbar.
- Esel und Träger einer Eselstraße stehen wartend auf demselben Knoten und überdecken sich (Spielverhalten).
- Die Leerlauf-Szenen sind bei Standardzoom klein; Jonglierbälle und Noten sind 1-2 px.
- Box-Warnungen (siehe oben).

**Hinweise für AP13 (Arbeits- und Kampfanimationen, ROM_BOBS)**
- Puppet-API: `P.figure(look, pose)` mit `L.walker_look(coat, hat, hat_material, fat=..., hair=...)` (zweiteilig, Rock in Spielerfarbe) bzw. die Walker in `modules/figures/looks.py` (`job_walker(job)`: Look, Arme, Werkzeug als `items(look, arm_l, arm_r)`, Kopfteile `head(look)`), damit die Arbeitsbilder dieselbe Figur zeigen. Werkzeug in die Hand: `P.hold(W.axe(), look, arm, 'r', grip, roll, scale)`; Dinge an der Figur nachträglich mit `P.posed(model, pose)` mitbewegen; Kopfteile vor dem Posen mit `rotate('z', pose.head_yaw)`. Gesicht zur Kamera: `Pose(head_yaw=P.facing_yaw(d))`. Arbeitsbewegungen: `Arm.pitch` 0 hängend, 90 vorn, 180 oben; **über 90° dreht `spread` den Arm nach innen** (für "nach außen" negatives spread, siehe `idle.arm()`). Knien/Sitzen `Pose.kneel`; Bücken `lean`, Nicken `head`.
- Kampf: `looks.soldier(rank)` liefert Look/Säbel/Schild; Helmbusch über `people._bigger_plume(m, rank)` nach dem Bauen skalieren (wie `walk.model`). Licht `iso.LIGHT_SYMMETRIC`, gespiegelte Richtungen spiegeln.
- ROM_BOBS sind volle Bilder (kein Körper/Overlay); Schatten kommen im Spiel teils aus 900+ (Laufschatten).
- Katapult (ROM_BOBS 1776 ff.): Form an die Schleuder im Schleuderturm-Symbol (`modules/icons/buildings.py`) angleichen bzw. beide gemeinsam neu zeichnen.
- Build-Zeit: ein Job je Archivbereich halten (ROM_BOBS in viele Jobs schneiden); `lathe` ist gecacht, Modelle wiederverwenden (siehe `looks._memo`).

## AP13: Arbeits- und Kampfanimationen (ROM_BOBS)

**Erledigt**
- Neues Modul `tools/freedata/modules/work/` (Paket, in `MODULES`, `USES = figures, icons, buildings, nature`), 867 Schlüssel = alle eigenen Einträge der Gruppen `work` (546) und `fight` (321, nur Römer; die übrigen Völker über die Kopierregel `"table": "fights"`), 44 Jobs (je Animation, Kämpfe je Rang):
  - `kit.py`: das Rig. Die Läufer aus AP12 (`looks.job_walker`, zweiteilige Kegelfigur mit Rock in Spielerfarbe, Kittel/Hut/Werkzeug je Beruf) bei der Arbeit. Vorwärtskinematik des Werkzeugarms, Werkzeug in der Hand entlang einer Richtung in der Schwungebene (`orient`, die Warenmodelle aus `modules/icons/wares.py`), die zweite Hand per inverser Kinematik auf den Stiel (`reach`, exakt invers zu `puppet.hand_frame`), Licht wie die Läufer (`LIGHT_SYMMETRIC`). Feine Teile (Angelschnur, Sehne, Saatkörner) ohne Kontur (`FINE`), Werkzeuge in der Hand drehen mit dem Arm (`worker(hand_items=...)`).
  - `field.py`: Fäller 24-31 (Axt, Schlag auf 27, Späne; der Baum steht 9 px rechts), Steinmetz 40-47 (vor dem Granithaufen, Schlag 45, Splitter), Gärtner 48-83 (36 Bilder: zwei Spatenstiche mit Erdwurf, Knien, Setzling ins Loch, Andrücken; Loch und Erdhaufen am Knoten), Bauer säen 132-139 (Saatbeutel, Körner im Bogen) und ernten 140-147 (Sense flach, Halme), Angler 108-131/1566-1725 (auswerfen, warten mit wippender Pose, Fisch an der Leine; W/SW/NW gespiegelt), Jäger 219-231 (Ost, 13 Bilder) und 1686-1725 (Pfeil nehmen, auflegen, spannen, Schuss im letzten Bild), Ausweiden 232-252 (Knien, Messer, das Fleisch landet auf dem Kopf wie beim Heimweg, bobId 89), Ebner 253-278 (14er Schaufelzyklus, Schaufel flach zum Festklopfen 273-278), Zimmerer 279-290/353-356 (von links/rechts, kniend, Brett über Kopf), Bootsbauer 299-313 (vor dem Rumpf: stehend/kniend hämmern, sägen auf dem Bock), Schürfer 314-329 (kniend klopfen; Spatensprung, Brocken heben und anklopfen) und Jubel 357-363.
  - `crafts.py`: Betriebe an den Arbeitsstellen `offsets[Romans]` (`consts.WORK`), jede Szene im *house space* der Gebäude gebaut und mit `kit.TURN` gedreht: Brausemacher 0-15 (rührt im Bottich mit Schaum), Waffenschmied 16-23 (Amboss, glühender Säbel in der Zange, Funken beim Schlag 21), Säger 32-39 (Sägebock, Sägemehl auf 35/39), Talermacher 84-91 (Spindelpresse mit Kugelschwengel, Taler fällt heraus), Hauer 92-99 im Stollenmund (Verdeckung durch die Portalfront), Schmelzer 100-107 (gießt aus dem Tiegel in die Form), Schweinehirt 148-159 (Futtereimer über den Zaun in einen Trog), Metzger 160-165 (hinter der Theke, Theke als Verdecker), Müller 166-181 (setzt sich, schläft mit aufsteigenden Z), Bäcker 182-189 (Schieber mit Brot in den Kuppelofen, 189 wartet), Werkzeugmacher 190-212 (Schraubstock: hämmern, sägen, neues Werkzeug ansehen), Eselhirt 291-298 (Heu mit der Gabel zur Stallzeile), Brunnen 330-352 (Träger kurbelt am Kurbelrad des Gebäudes, eigene Kurbel mit Griff in der Animation; beim Ablassen dreht sie allein), Hauer anderer Völker 1799-1802.
  - `fight.py`: Holzsoldaten der fünf Ränge (Helmbusch wie AP11/AP12, Epauletten ab Hauptmann, Säbel und halb zum Betrachter gedrehter Schild), linker Kämpfer bei x = -12, rechter = Spiegelbild bei +12 (wie `noFighting` sie auseinanderlaufen lässt). Angriff: Rekrut/Wächter Hieb von oben, Veteran/Hauptmann Ausfall, Marschall Finte und großer Hieb; Treffer auf `HIT_MOMENT` (4, Marschall 6). Abwehr: 0 Schild hoch (Aufprall auf 5), 1 ducken, 2 zurückhüpfen; `defending[0][0]` ist die Grundhaltung. Treffer 895-902 als weißes Aufblitzen, Sterben 903-914 (rangneutral ohne Busch): der Soldat kippt um und verpufft in einer Staubwolke. Die Frame-Tabellen der Römer aus `MilitaryConsts.cpp` stehen im Modul; mehrfach benutzte Indizes zeigen die Pose ihrer ersten Verwendung.
  - Katapult 1775-1798 (`modules/buildings/extras.catapult`): Spielzeugkatapult auf Drehscheibe (rotes Fahrgestell mit gelben Rädern, Pfosten, Wurfarm mit Schale, Anschlagbalken), Ruhe/geladen/Abschuss/Rückschwung je 6 Richtungen, Sonne wie das Gebäude (nicht gespiegelt), steht genau auf der Plattform bei (-7,-19). Das Schleuderturm-Symbol (`modules/icons/buildings.py`) zeigt jetzt dasselbe Katapult (der Platzhalter-Entwurf `sling()` ist entfernt).
- Zimmerer aus `modules/demo.py` übernommen; `demo.py` und `DemoModuleTest` entfernt (das Modul hatte keine Einträge mehr).
- Zusätzlich (Ziel "nur noch sound/unused"): Modul `modules/portraits.py`, Gruppe `ui` (IO.DAT 234-236, 239-250): Missionsbilder als große Spielzeugfiguren mit Halo (Marschall, lesender Träger, Träger auf Schaukelpferd, 12 Berufe).
- `roles.json`: `"box": "free"` für die ROM_BOBS-Rollen der Gruppen `work`/`fight` und die Missionsbilder (eigene Komposition, Requisiten, verschobene Figuren); `data/free/reference/README.md` ergänzt. Box-Warnungen 1123 -> 1106.
- Test-Hooks (`src/app/game/GameScreen.cpp`, `tests/ui/README.md`): `game seek job:<n>|bld:<name>|fight [maxGF]` (Spiel laufen lassen, bis ein Beruf arbeitet / ein Gebäude arbeitet bzw. das Katapult dreht / ein Kampf läuft, dann zentrieren), `game attack <n>`, `game geologist`, `game shipyards`.
- Tests: `tools/freedata/tests/test_work.py` (Plan = genau die eigenen Schlüssel, Typen, bytegleiche Läufe, Fußpunkt des Rocks bleibt je Animation stehen, Müller sitzt/schläft am selben Fleck, Kämpfer links/rechts und gespiegelt, Angler-Spiegelung, Ränge verschieden, Katapult 6 Richtungen ohne Spielerfarbe); ui-Test `free_ui_work` (`tests/ui/free_work.txt`: 13 Betriebe, Fäller, Steinmetz, Gärtner, Bauer, Jäger, Ebner, Zimmerer, ein Kampf, Katapult, je mehrere Bilder).

**Abweichungen (mit Grund)**
- Figur nicht immer genau auf dem Arbeitspunkt (Anker unverändert, nur die Lage im Bild): Talermacher vor der rechten Hausecke statt hinter dem Giebel (das Dach verdeckte ihn auf dem Bildschirm), Säger 9 px links (sonst hinter dem Fahnenmast), Werkzeugmacher am linken Ende der Werkbank (rechts verdeckte ihn der Fahnenmast), Hauer direkt hinter der Stollenöffnung und auf 72 % verkleinert (tiefer im Stollen verdeckt der Sturz ihn ganz; Stollenmund 11,5 Einheiten hoch), Steinmetz vor dem Haufen (der Haufen ist bis 71 px breit), Bootsbauer vor dem Rumpf, Jäger beim Ausweiden neben dem Tier.
- Verdeckung im Bild statt durch das Gebäude: Theke (Metzger) und Portalfront (Hauer) werden als Verdecker mitgerendert und nicht ausgegeben (`render.sprite(keep=...)`), weil das Spiel die Arbeitsbilder über das Gebäude zeichnet.
- Arbeitsbilder ohne eigene Schatten (ROM_BOBS hat keine Schatten-Einträge; Angler und Jäger bekommen im Spiel den Laufschatten).
- Kampfbilder: ein Bild je Index für alle Verwendungen (die Tabellen teilen Indizes, z. B. 795 in Abwehr 1 und 2), daher an wenigen Stellen ein kurzer Posensprung. Sterben ohne Helmbusch, weil 903-914 für alle Ränge und Völker gelten.
- Katapult mit Sonnenlicht und 6 gerenderten Richtungen (steht auf dem Gebäude, wird nie gespiegelt); `pp` 0 wie im Original.
- Missionsbilder (Gruppe `ui`) zusätzlich gezeichnet, obwohl nicht AP13 (Ziel der Aufgabe: nur noch AP14/unbenutzt als Platzhalter).
- Keine Änderung an `third_party/rttr`.

**Abnahme**
- `build.py --report --groups work,fight`: work 546, fight 321 Einheiten, je 0 Platzhalter (Exit 0). Gesamt 439 von 3229 Platzhalter (vorher 1305).
- Verbleibende Platzhalter (nur `sound` = AP14 und `unused` = bewusst ungenutzt): sound 41 (SOUND.LST 51-59, 62, 64-66, 68, 72, 74, 76-78, 81-82, 84-91, 93-96, 98-101, 103-105, 107); unused 398: ROM_BOBS 213-218, 501, 509, 569-570, 803-804, 848-849, 915-916, 923-924, 936-937, 959-960, 975, 983-984, 1005-1006, 1021-1022, 1279, 1774; IO.DAT 0-233, 237-238, 251-263; RESOURCE.DAT 0, 2-56; MAP_0_Z 20-23, 40-45, 50-55, 59-67, 699, 2051-2056, 2161, 2298-2299, 2349; ROM_Z 2-3, 180-187; MIS5BOBS 6-7; SOUND.LST 0, 61, 67, 69-70, 92, 102, 108-114.
- Kontaktbögen (Scratchpad `ap13/sheets/`) und Vorschauen mit Gebäude (`ap13/c_*.png`, `crafts_all.png`, `fight_*.png`, `cat.png`, `portraits.png`) gesichtet; In-Game (offscreen, Testskript, `--reveal`, Zoom 4, Hoch 1080x2400 und Quer 2400x1080): 13 Betriebe, Fäller, Steinmetz, Gärtner, Bauer, Jäger, Ebner, Zimmerer, Kampf, Katapult (`ap13/game/fw/shots/work_*.png`), Angler und Schürfer (`ap13/game/w2/shots/`), Bootsbauer (`ap13/game/w3/shots/werft_4.png`), Kampf und Katapult quer (`ap13/game/f1/shots/`).
- Zwei Läufe `build.py --force` bytegleich; frischer Quellbaum 5,7 s (12 Kerne, parallel zu UI-Tests gemessen).
- `ninja -C build` grün; `check: 0 errors, 1106 warnings`; `ctest -LE ui`: 18/18; `ctest -L ui`: 25/25 (inkl. neuem `free_ui_work`, `free_ui_smoke`).

**Offene Punkte**
- Der Spaten des Gärtners und die Schaufel des Ebners sind im Spiel klein und heben sich wenig ab (birkenfarbener Stiel vor ockerfarbenem/gelbem Kittel); die Bewegung liest sich vor allem über die Arme und die Erdbrocken.
- Rückansichten (Brunnen, Eselhirt, Bootsbauer, Zimmerer kniend) zeigen den Hinterkopf; die Haarfarbe "straw" des Bootsbauers wirkt von hinten wie ein Klecks.
- Granithaufen der Nachbarknoten verdecken den Steinmetz teilweise (Zeichenreihenfolge des Spiels, wie im Original).
- Der eigene Bootsbauer baute im Test auf "Zwei Ufer" kein Schiff (Werft im Schiffsmodus per `game shipyards`, 60000 GF); gesichtet wurde der Bootsbauer der KI. Ursache nicht untersucht (vermutlich kein geeigneter Küstenpunkt in Reichweite).
- Z-Buchstaben des schlafenden Müllers sind 5-7 px groß, am Phone erkennbar, aber grob.

**Hinweise für AP14/AP15**
- AP14: Die Arbeitsbilder legen die Schläge auf die Bilder, an denen die nof*.cpp ihre Sounds abspielen (Fäller 27, Steinmetz 45, Säger 35/39, Waffenschmied 21, Talermacher 87, Metzger 165, Zimmerer Bild 2, Bootsbauer 300/303/307, Schürfer 328/322, Ebner 258/273/276, Kampf: Schild-/Säbelklirren auf Abwehrbild 5, Treffer auf HIT_MOMENT); Klänge passend zu Holzspielzeug (Holzklack für Hammer/Axt, Säge als Raspeln, Metall heller).
- AP15: Missionsbilder (IO.DAT 234 = Standard jeder MissionStatement) sind gezeichnet; `game seek`/`game attack` helfen bei Screenshots der Kampagne. Box-Warnungen in `check` stammen jetzt nur noch aus anderen Gruppen.

## AP14: Sounds

**Erledigt**
- Toolkit `tools/freedata/freedata/sound.py`: Bausteine `strike` (Schlagstab: gedämpfte Teiltöne mit Holz- 1 : 2,756 : 5,404 : 8,933, Marimba-, Glockenspiel-, Stein- und Platten-Verhältnissen, Härte, Rausch-Transient, Tonhöhengleiten), `modal`, `burst`, `swept` (Rauschen durch wandernden Bandpass: Wischen, Schwung, Wasser), `grains` (Knistern, Körner, Erde), `bubble`, `chirp`, `voice` (Formantstimme mit gleitenden Formanten: Schwein, Schaf, Ente), `pluck` (Bogensehne), `echo`, `periodic_noise` (nahtlose Loops); `finish` (FIR-Tiefpass unter 4,8 kHz bzw. 0,43 x Abtastrate, DC weg, Kosinus-Blenden, erstes/letztes Sample 0, Pegel aufs Lautheitsziel mit Spitze höchstens -1 dBFS); Messwerte `loudness` (dB K200: K-Gewichtung als Betragsgang, gleitendes 200-ms-Fenster, Maximum), `metrics` (Spitze, RMS, Lautheit, Länge, hörbare Länge bis -30 dB, Schwerpunkt, Anteil über 3 kHz, Anstieg, Klick-Detektor erstes/letztes Sample und Restpegel der letzten 20 ms, Loop-Naht).
- Modul `tools/freedata/modules/sounds.py` (in `MODULES`): belegt die ganze `SOUND.LST` (55 Schlüssel: 54 Wellen, XMIDI 0), je Index ein Klang nach `roles.json`/`playNOSound` (Liste im Modulkopf), Abtastrate je Index aus `sound.scs` (6000/6500/9000/10025/11025 Hz), 16 Bit mono, kanonischer Header (fmt direkt nach RIFF). Holzspielzeug: Holzklacks für Axt, Hackmesser, Hämmer und Kampf, Kieselklick für Stein (Hauer mit Stollenecho), Marimba (Setzling, Tod), Glockenspiel (Amboss, Taler, Jubel), Filz-Plopp (Setzling, Schaufel), Blasen und Plätschern (Brauen, Brunnen, Angel, Rudern), Sägezähne durch Blatt-/Holzresonanzen (hin heller, her dunkler), Spielzeugpfeifen für Vögel, nahtlose Brandungs-Loops (4,4/5,2/4,4 s, 2-3 Wellen). Tonhöhen in C-Dur-Pentatonik (Tonklassen-Analyse der OGGs, nur im Scratchpad: die Stücke liegen überwiegend in C-, G- und D-Dur bzw. deren Parallelen; C D E G A kommen in allen vor). Nie gelesene Indizes (61, 67, 69, 70, 92, 102, 109-114) bekommen leise Klacks/Töne, 110 eine kleine Fanfare, 114 ein Gurren, 108 32 Samples Stille.
- Pegelkonzept: Klassen mit Lautheitsziel im Spiel (Arbeit -24, Ereignis -23, leise -26, Umgebung -28, Vögel -30 dB K200); Datei = Ziel minus Abspiellautstärke des Kerns (Tiere/Vögel ~60 von 255, Bauarbeiter/Bootsbauer 100-160, Schaufel/Ebner 200, Brandung 55 + 2 x Wasseranteil). Ergebnis im Mix bei Standardlautstärken: Effekte etwa -29 bis -35 dB K200, Musik allein Median -31,6, mit Effekten Median -31,0 / 90 % -27,7: Effekte liegen knapp über der Musik, nicht darüber hinweg.
- `tools/freedata/soundreport.py`: `table` (Werte aller Klänge aus dem Quellbaum, Regeln mit `--check`, ähnlichster anderer Klang, Verlust auf einem Handylautsprecher als Hochpass 500 Hz), `mix <wav>` (Spitze, geclippte Samples, Samples im Soft-Limiter, Lautheitsverteilung, Ereignisse je Klang mit Energieanteil, lautester Effekt gegen den Median).
- Weiler: Im WAV-Modus (`WEILER_AUDIO_WAV`) schreibt `Audio` zusätzlich `<mix.wav>.events` (Zeit, `effect` mit FNV-1a der Quell-Samples und Lautstärke, `ui` mit Name und Faktor); `soundreport.py` ordnet die Hashes den Wellen des Quellbaums zu.
- Weiler: Meldungston (`UiSound::Notify`) höchstens alle 0,4 s und mit Faktor 1,0 statt 0,8 (`Hud.cpp`, `HudImpl.h`).
- Tests: `tools/freedata/tests/test_sounds.py` (Plan = genau alle `SOUND.LST`-Schlüssel, Gruppe `sound` vollständig, Dateien bytegleich, 16 Bit mono, Rate wie `sound.scs`, alle Regeln je Klang, häufige Klänge hörbar höchstens 0,4 s, Arbeit/Ereignis im Spiel innerhalb 1,5 dB, Ereignisse unterscheidbar, Loops ohne Naht, Hash wie Audio.cpp); ui-Test `free_ui_audio` (`tests/ui/free_audio.txt` + `FreeAudio.cmake`: 13 Betriebe, Fäller, Steinmetz, Gärtner, Bauer, Jäger, Angler, Ebner, Zimmerer, Schürfer, Dorfübersicht, Kampf; danach `soundreport.py mix --check`). `tests/ui/README.md`, `data/free/README.md` (Status) ergänzt.

**Abweichungen (mit Grund)**
- WAV-Writer bleibt in `freedata/wav.py` (seit AP3), `sound.py` enthält Synthese und Messung.
- Die Bus-Pegel und der Effekt-Trim in `Audio::mix` blieben unverändert (gelten auch für die Gold Edition); angepasst wurden die Dateien.
- Meldungston geändert (nicht Teil der freien Daten): Im ersten Mix trafen nach einem Vorspulen 62 Meldungen im selben Bild ein, 62 Glocken übereinander trieben den Mix in den Limiter (Spitze -0,1 dBFS, 1230 Samples > 0,8). Mit Sperrzeit 0,4 s: Spitze -6 bis -10 dBFS, kein Sample im Limiter. Faktor 1,0, weil die Glocke sonst 3,5 dB unter einem Arbeitsklang lag (jetzt -32,6 dB K200 im Mix, Musikmedian -32).
- Zusätzlich die nie gelesenen Indizes und XMIDI 0 im Modul (statt Platzhalter-Pieptönen), damit `SOUND.LST` ganz aus einem Generator stammt.
- "Bauende" und "Meldungs-Pling" sind keine `SOUND.LST`-Klänge: Bauplatz setzen = `UiSound::Build`, Meldung (auch "fertig") = `UiSound::Notify`, beide zur Laufzeit in `Audio.cpp` synthetisiert, für beide Datensätze gleich. Gemessen (Mix-Pegel): Build -31, Notify -32,6 dB K200.
- Hörprobe-Bericht: Ich kann nicht hören. Der Bericht beruht auf Messwerten (Tabelle unten, `soundreport.py`), die Hörprüfung bleibt offen (siehe offene Punkte).

**Abnahme**
- `build.py --report --groups sound`: sound 41 Einheiten, 0 Platzhalter (Exit 0); gesamt 384 von 3229 Platzhaltern, nur noch Gruppe `unused`.
- Mix aus laufender Partie (`free_ui_audio`, 132,6 s, 246 Effekte von 28 Klängen, dazu tap/build/notify): Spitze -10,1 dBFS (Läufe schwanken -6 bis -10), 0 geclippte Samples, 0 Samples im Limiter; Mix K200 Median -31,2, 90 % -27,7, Max -24,0; größter Energieanteil Hackmesser 13 %, lautester Effekt 1,8 dB über dem Median. Synthetischer Dichtetest (zufällige Effekte mit Spielpegel, ohne Musik): 4/8/16 Effekte pro Sekunde Spitze -11,3/-9,3/-8,3 dBFS, nie im Limiter.
- Laden übersteht `convertSounds` (Spiel startet und spielt alle 28 vorkommenden Klänge ab; `free_check`: `sound.scs: 53 indices checked`).
- Zwei Läufe `build.py --force` bytegleich (ganzer Quellbaum), Laufzeit unverändert 5,6-5,7 s (Klänge 0,16 s), `SOUND.LST`-Quellen 1,1 MB.
- `ninja -C build` grün; `check: 0 errors, 1106 warnings` (unverändert, nur Box-Warnungen anderer Gruppen); `ctest -LE ui`: 18/18; `ctest -L ui`: 26/26 (neu `free_ui_audio`).

| # | Ereignis | Hz | Länge/hörbar s | Peak dBFS | K200 Datei/Spiel | Schwerp. Hz | >3 kHz | Ende |
|---|---|---|---|---|---|---|---|---|
| 51 | Brauen | 11025 | 0.95/0.82 | -14.5 | -26.0/-26.0 | 431 | 0.0 % | 0, Rest -inf dB |
| 52 | Schmieden | 11025 | 0.75/0.52 | -10.8 | -24.0/-24.0 | 984 | 0.2 % | 0, Rest -45 dB |
| 53 | Axthieb | 11025 | 0.26/0.22 | -10.4 | -24.0/-24.0 | 399 | 0.5 % | 0, Rest -37 dB |
| 54 | Säge hin | 11025 | 0.30/0.28 | -10.7 | -24.0/-24.0 | 1328 | 1.5 % | 0, Rest -40 dB |
| 55 | Säge her | 11025 | 0.30/0.28 | -7.2 | -24.0/-24.0 | 1131 | 1.0 % | 0, Rest -39 dB |
| 56 | Steinklopfen | 11025 | 0.22/0.12 | -7.5 | -24.0/-24.0 | 1090 | 2.2 % | 0, Rest -61 dB |
| 57 | Setzling | 11025 | 0.75/0.60 | -15.7 | -26.0/-26.0 | 677 | 0.7 % | 0, Rest -40 dB |
| 58 | Schmelzen/Prägen | 11025 | 1.70/0.78 | -13.6 | -24.0/-24.0 | 558 | 0.8 % | 0, Rest -61 dB |
| 59 | Hauer | 11025 | 0.53/0.36 | -6.4 | -24.0/-24.0 | 694 | 1.0 % | 0, Rest -70 dB |
| 62 | Angel | 11025 | 0.62/0.46 | -14.1 | -26.0/-26.0 | 1094 | 0.2 % | 0, Rest -inf dB |
| 64 | Sense | 11025 | 0.32/0.26 | -16.9 | -26.0/-26.0 | 2159 | 4.5 % | 0, Rest -inf dB |
| 65 | Füttern | 11025 | 0.68/0.44 | -13.9 | -26.0/-26.0 | 519 | 4.0 % | 0, Rest -inf dB |
| 66 | Hackmesser/Ebner | 11025 | 0.17/0.14 | -7.8 | -23.0/-24.0 | 350 | 0.1 % | 0, Rest -39 dB |
| 68 | Ofen | 11025 | 0.70/0.62 | -12.9 | -26.0/-26.0 | 451 | 0.1 % | 0, Rest -43 dB |
| 72 | Hammer klein | 11025 | 0.14/0.12 | -2.0 | -17.8/-24.0 | 874 | 0.8 % | 0, Rest -34 dB |
| 74 | Bogen | 11025 | 0.72/0.68 | -13.2 | -24.0/-24.0 | 418 | 0.4 % | 0, Rest -34 dB |
| 76 | Schaufel | 11025 | 0.30/0.18 | -6.0 | -21.9/-24.0 | 439 | 1.4 % | 0, Rest -inf dB |
| 77 | Mühle | 11025 | 1.32/1.22 | -16.4 | -28.0/-28.0 | 738 | 0.1 % | 0, Rest -inf dB |
| 78 | Hammer groß | 6000 | 0.18/0.16 | -2.8 | -18.1/-24.0 | 408 | 0.0 % | 0, Rest -33 dB |
| 81 | Schürfer tippt | 11025 | 0.14/0.08 | -9.1 | -26.0/-26.0 | 1465 | 3.2 % | 0, Rest -62 dB |
| 82 | Brunnen | 9000 | 0.75/0.62 | -10.6 | -24.0/-24.0 | 786 | 0.4 % | 0, Rest -inf dB |
| 84 | Rudern | 11025 | 0.62/0.40 | -14.3 | -26.0/-26.0 | 838 | 0.2 % | 0, Rest -inf dB |
| 85 | Baum fällt | 11025 | 1.60/1.22 | -10.3 | -23.0/-23.0 | 279 | 0.2 % | 0, Rest -60 dB |
| 86 | Schwein | 11025 | 0.50/0.38 | -17.1 | -28.0/-28.0 | 463 | 0.0 % | 0, Rest -inf dB |
| 87-91 | Vögel (5) | 11025 | 0.70/0.20-0.44 | -10.8 bis -14.9 | -17.4/-30.0 | 1191-2729 | max 1.1 % | 0, Rest -inf dB |
| 93 | Tempel (Addon) | 11025 | 0.80/0.70 | -17.9 | -28.0/-28.0 | 543 | 0.4 % | 0, Rest -inf dB |
| 94 | Schaf | 6000 | 0.85/0.72 | -6.9 | -15.4/-28.0 | 907 | 0.0 % | 0, Rest -inf dB |
| 95 | Ente | 11025 | 0.48/0.36 | -4.0 | -15.4/-28.0 | 1178 | 0.1 % | 0, Rest -inf dB |
| 96 | Feuer | 11025 | 1.30/1.18 | -9.6 | -28.0/-28.0 | 662 | 5.1 % | 0, Rest -72 dB |
| 98-100 | Brandung (3 Loops) | 11025 | 4.40-5.20 | -8.5 bis -9.6 | -21.1/-28.0 | 232-247 | 1.2 % | Naht 0.01-0.02 |
| 101 | Abwehr | 11025 | 0.42/0.30 | -8.6 | -24.0/-24.0 | 417 | 0.4 % | 0, Rest -44 dB |
| 103 | Ausholen | 11025 | 0.24/0.22 | -15.2 | -26.0/-26.0 | 1285 | 0.1 % | 0, Rest -50 dB |
| 104 | Tod | 6500 | 1.30/1.08 | -8.4 | -23.0/-23.0 | 532 | 0.0 % | 0, Rest -43 dB |
| 105 | Treffer | 10025 | 0.26/0.18 | -8.9 | -24.0/-24.0 | 593 | 0.4 % | 0, Rest -44 dB |
| 107 | Schürfer jubelt | 9000 | 1.40/1.16 | -13.4 | -23.0/-23.0 | 848 | 0.0 % | 0, Rest -40 dB |

Spalten: "hörbar" bis zum letzten 20-ms-Block innerhalb 30 dB vom lautesten; "Spiel" = Datei + Abspiellautstärke des Kerns; "Ende" = letztes Sample 0 und Restpegel der letzten 20 ms gegen den lautesten Block (Klick-Detektor; erstes Sample ist überall 0), bei Loops Sprung über die Naht relativ zum 99-%-Schritt (< 1 = kein Klick). Volle Tabelle mit Anstieg, Handyverlust und ähnlichstem Klang: `python3 tools/freedata/soundreport.py table`.

Hörproben (lokal, Scratchpad `ap14/hoerproben/`): `einzeln/<index>_<ereignis>.wav` (wie erzeugt), `alle_effekte_spielpegel.wav` (alle Klänge nacheinander, 44,1 kHz, im Spielpegel; Reihenfolge in `alle_effekte_spielpegel.txt`), `mix.wav` + `mix.wav.events` + `mix_bericht.txt` (Partie aus `free_ui_audio`), `tabelle.txt`/`tabelle.md`.

**Offene Punkte**
- Hörprüfung durch einen Menschen fehlt (Angenehmheit bei Dauerbeschallung, Wiedererkennbarkeit, Tierstimmen). Die Formantstimmen (Schwein, Schaf, Ente) sind am ehesten Kandidaten für Nacharbeit; alle Parameter stehen kompakt im Modul.
- Auf Handylautsprechern (Hochpass ~500 Hz) verlieren Baum fällt (-10 dB), Hackmesser (-8) und Axt (-6) am meisten; die Obertöne bleiben, der Körper fehlt. Bewusst gelassen, damit es auf Kopfhörern nicht dünn klingt.
- Vögel und Brandung (87-91, 98-100) spielt Weiler weiter nicht ab (kein Aufrufer von `playBirdSounds`/`playOceanBrawling`, Schalter "Vogelgezwitscher" ohne Wirkung); die Klänge sind vorbereitet (Pegel für Lautstärke 60 bzw. 30 % Wasser).
- Der Mix ist nicht bytegleich zwischen Läufen (Zufallslautstärken des Kerns, `rand()`), die Prüfungen sind darum Schwellen.
- Mixpegel gemessen mit den Standardlautstärken (Effekte 0,8, Oberfläche und Musik 0,6).

**Hinweise für AP15**
- Abschluss-QA: `alle_effekte_spielpegel.wav` und `mix.wav` anhören; Änderungen nur in `modules/sounds.py` (Klang) bzw. `CLASSES` (Pegel), danach `python3 tools/freedata/soundreport.py table --check` und `ctest -R "free_py_tests|free_ui_audio"`.
- Dokumentation: Klänge sind synthetisiert (keine Aufnahmen), Lizenz wie die übrigen generierten Daten (CC0, [A3]); `THIRD_PARTY.md` braucht nichts (keine fremden Samples).
- `free_ui_audio` braucht den Quellbaum `build/freedata/src` (Hash-Zuordnung); im Debian-Build ohne ui-Tests irrelevant.

## AP15a: Kampagne "Spandorf" mit SP01 "Erste Späne" und SP02 "Zwei Ufer"

**Erledigt**
- Kampagne `data/free/campaigns/spandorf/` (CC0): `campaign.lua` (Name, Kurz- und Langtext de/en, `mapFolder = ""`, Karten `SP01.WLD`, `SP02.WLD`), `SP01.lua`, `SP02.lua`. Build: Schritt 7 in `data/free/CMakeLists.txt` kopiert jede `*.lua` nach `build/freedata/free/campaigns/<id>/` (installiert über das vorhandene `install(DIRECTORY free/)`). Die Kampagne erscheint nur im freien Modus (`DataPaths::campaignDirs`, AP4).
- Aufbau beider Skripte: Lobby (`onSettingsReady`: Römer, Farbe, Ziel `GO_NONE`, Nebel klassisch; SP02 Spieler 1 = leichte KI "Ostufer"), Tabelle `STEPS` mit je Schritt freigeschalteten Gebäuden, Bild, Text, Zieltext mit Fortschritt und Prüffunktion. `onGameFrame` prüft alle 100 GF den aktuellen Zustand (ein schon erfülltes Ziel geht beim nächsten Prüfen durch, keine Reihenfolge-Klemme), ein Schritt pro Prüfung (Meldungen überschreiben sich nicht). Ereignisse (`onOccupied`, `onResourceFound`) setzen Merker jederzeit. Fortschritt im Postfach ("Ziel: Fällerhütte fertig, ..., Bretter 12/20") per `SetMissionGoal`. Sieg: `SetCampaignChapterCompleted("spandorf", n)`, danach alle Gebäude frei, Abschlusstext.
- Speichern/Laden: `onSave`/`onLoad` mit Versionsnummer, Schritt, Merkern (SP02 zusätzlich geprägte Taler und Rangbasis). Gebäudefreigaben, KI-Gebiet und Postfach-Ziel speichert der Kern nicht (geprüft: `GamePlayer::deserialize` setzt alles frei, `restricted_area` und `PostBox::currentMissionGoal` werden nicht serialisiert); `onStart(false)` setzt sie neu und zeigt die aktuelle Aufgabe mit "Willkommen zurück!" erneut (sonst fehlt nach dem Laden auch die Kachel "Auftrag"). Startwaren nur bei `isFirstStart`.
- SP01 (Ziele wie PLAN 5): 1 Fällerhütte, Baumschule, Sägerei, 20 Bretter; 2 Steinbruch, 15 Bausteine; 3 Angler- und Jagdhütte; 4 Land am Berg (`onOccupied` y <= 20, x 18-46) und ein Fund des Schürfers (außer Wasser), zu Beginn 2 Schürfer ins Stammhaus; 5 Kohle-, Erzstollen, Schmelzhütte, 10 Eisen; 6 Werkzeugstube; 7 Kornhof, Windmühle, Brunnen, Backstube, 10 Brot (Tipp im Text: Stollen anhalten, wenn sie das Brot essen). Bilder: die Berufsfiguren aus IO.DAT (Fäller, Steinmetz, Angler, Schürfer, Hauer, Schmied, Bäcker), Sieg Schaukelpferd.
- SP02: 1 Hafen und Bootswerft (Text: Land bis zum Hafenplatz erweitern, Platz um den Hafen frei lassen, Werft nah am Wasser); 2 Kolonie auf der Goldinsel (eigenes Land im Inselkern x 45-51, y 53-60 um den Goldberg; nur Gebäude auf der Insel reichen dorthin); 3 Goldstollen, Talerpresse, 20 Taler geprägt; 4 drei Soldaten Veteran oder höher und eigenes Land am Westende der Landbrücke (x 37-46, y 8-13), Insel weiter in eigener Hand. Danach Sieg. Die KI ist per `SetRestrictedArea` auf das Ostufer und die Osthälfte der Brücke beschränkt (Polygon x >= 58 bzw. Brücke x >= 50, y <= 28), kann also kein Ziel blockieren, greift aber an (leicht: alle 2500 GF).
- `weiler-headless --mission <Kampagnenordner>:<Index>` (`src/tools/HeadlessMain.cpp`): Ordnername wird in den Kampagnen des aktiven Datensatzes und den RTTR-Kampagnen gesucht; Spieler 0 ist eine KI (`--level`, Standard hard) außer mit `--human`; Missionsmeldungen und erledigte Kapitel als `[mission]`-Zeilen; ein Fehler im Skript (der Kern wirft aus `runGF`) beendet mit "Game stopped at GF ...", Exit 7. Dafür `loadCampaign(folder)` in `src/engine/Campaign.{h,cpp}` (aus `loadCampaigns` herausgelöst).
- Tests: `free_missions` (CI, `tests/FreeMissions.cmake`): beide Missionen 20 min mit KI, erste Meldung bei GF 0, Skript startet, kein Lua-Fehler, SP01 mindestens Ziel 1 (erreicht 2), Spielstand laden: Skript steht auf demselben Schritt und meldet sich. ui-Test `free_ui_campaign` (`tests/ui/free_campaign.txt`): Liste, SP01 komplett, Kapitel 1 als geschafft gespeichert, SP02 mit Werft (Umschalten im Blatt), Expedition (Hafenblatt), Schiff steuern und Kolonie gründen (Schiffsblatt), Gold, Taler, Brücke bis "Kampagne komplett".
- Test-Hooks (`GameScreen.cpp`, `tests/ui/README.md`): `findbq ... from=x,y res=coal|iron|gold|granite`, `game flag` (Flagge auf `found:` mit Straße), `geologist` nimmt eine Flagge auf `found:`, `seek ship|expedition`, Punkt `ship:` bevorzugt ein wartendes Expeditionsschiff, `seafaring` legt einen Bootsbauer in den Hafen. Hilfsfunktion `connectTestFlag` (aus `place`).
- `data/free/README.md`: Abschnitt Kampagne, Dateiliste, Build-Schritt.

**Werft auf "Zwei Ufer" (offener Punkt aus AP13): Ursache und Lösung**
- Ursache: kein Fehler im Kern. Der AP13-Aufbau (`game seafaring` + `game place Bootswerft` + `game shipyards`) stellt einen Hafen ohne Straßenverbindung zum Stammhaus hin, dessen Lager weder einen Bootsbauer noch einen Hammer enthielt. Die Werft blieb unbesetzt ("Wartet auf Bootsbauer"). Mit Bootsbauer im Hafen baute dieselbe Werft im Schiffsmodus 3 Schiffe in 20000 GF (danach waren die 40 Bretter verbraucht). Die KI als Spieler 0 baut auf der Westinsel Schiffe, Expeditionen und Kolonien (siehe unten).
- Regeln aus dem Code (`nofShipWright`): Schiffe nur im Modus "Schiffe", an einem freien Küstenpunkt eines Meeres mit Hafenplätzen im eigenen Land, ohne Straße, höchstens 8 Knoten von der Werftflagge (Weg höchstens 15); je Bauschritt Bretter.
- UI geprüft: Werftblatt hat den Schalter Boote/Schiffe und zeigt "Wartet auf Bootsbauer"; Hafenblatt "Expedition vorbereiten"; Schiffsblatt bei wartender Expedition "Kolonie gründen" und sechs Richtungen (nur erreichbare aktiv), Meldungen "Ein Schiff ist bereit zum Auslaufen"/"Eine Expedition ist gelandet". Der ganze Weg läuft in `free_ui_campaign` über die Blätter. Ergänzt: Hinweis im Werftblatt, wenn im Modus "Schiffe" keine geeignete Küste in Reichweite liegt (`shipSiteInReach` in `Sheets.cpp`, gleiche Regel wie der Kern ohne Wegsuche).
- Zusätzlich gefunden: Der Hafenplatz braucht Bauqualität "Burg"; ein Militärgebäude zwei Knoten daneben macht ihn zu "Haus". Darum der Hinweis "Platz um den Hafen frei lassen" im Missionstext.

**Abweichungen vom Plan (mit Grund)**
- Quellordner `data/free/campaigns/spandorf/` statt `data/free/campaign/spandorf/`: gleiches Layout wie `build/freedata/free/campaigns/` und die Installation.
- SP02-Ziele präzisiert: "20 Taler" = geprägte Taler (Vorrat plus Beförderungen, jede kostet einen Taler; höchster Wert bleibt, weil gefallene Soldaten ihren Rang mitnehmen), sonst fräßen die Militärgebäude den Vorrat und das Ziel klemmte. Sieg nach Ziel 4 (Ränge und Brücke) mit Insel in eigener Hand statt schon bei 20 Talern, damit Ziel 4 Sinn ergibt; KI gebietsbeschränkt statt nur "Sieg ohne Eroberung" (A7), damit Insel und Brücke nicht an der KI hängen.
- Zusätzlich freigeschaltet: SP02 ab Ziel 3 Kornhof, Windmühle, Backstube, Schweinestall, Metzgerei, Werkzeugstube; ab Ziel 4 Erzstollen, Schmelzhütte, Waffenschmiede, Brauserei (neue Soldaten), Wehrturm, Burg, Ausguck.
- Im Testmodus startet die Kampagnenansicht Missionen mit Seed 1 statt der Uhrzeit (reproduzierbare ui-Tests); Toast nach dem letzten Kapitel "Die Kampagne ist komplett." statt "Das nächste Kapitel ist offen." (`GameScreen::completeMission`, gilt auch für Gold).
- Keine Änderung an `third_party/rttr`.

**Abnahme**
- `ninja -C build` grün; `ctest -LE ui`: 19/19 (neu `free_missions`); `ctest -L ui`: 27/27 (neu `free_ui_campaign`, Gold-`ui_camp` unverändert grün); `weiler-datatool check`: 0 Fehler, 1106 Warnungen (unverändert).
- Kampagnenliste im freien Modus: "Kapitel 1 Erste Späne", "Kapitel 2 · gesperrt Zwei Ufer"; nach Kapitel 1 ist Kapitel 2 offen (`campaign.spandorf.done=0`, nach SP02 `0,1`). Gold-Modus mit vorhandener freier Welt: nur "Römische Kampagne" und "Weltkampagne".
- Mission mit Aufzeichnung: `--record` und `--replay` einer SP02-Partie über 40 min gleich (Prüfsumme, Ziele zur selben GF).
- Lua-Fehlerprobe: absichtlicher Fehler im Skript -> "Lua error ..." und "Game stopped", Exit 7 (Test schlägt fehl).

**Wie weit die Missionen automatisiert gespielt wurden**
- Headless, KI als Spieler 0 (hart): SP01 Ziel 1 (GF 9600) und 2 (GF 17000), dann Stillstand: die KI baut ohne Militärgebäude keine Angler-/Jagdhütte (`BuildingPlanner::updateBuildingsWanted`), das Schilderhaus kommt erst mit Ziel 4. SP02 Ziel 1 (GF 25300-27400), Ziel 2 Kolonie auf der Goldinsel (GF ~45500, 38 min), Ziel 3 20 Taler (GF 83200-92800); Ziel 4 in 4 h nicht (die KI baut nicht bis zur Brücke). KI-Ostufer blieb in zwei Läufen über 4 h nie außerhalb ihres Gebiets (Prüfung per Log in einer Kopie des Skripts).
- Skriptgesteuert in der UI (`free_ui_campaign`, Gebäude per `game place` sofort fertig, Lagerstätten per `res=`): SP01 alle 7 Ziele (Sieg bei GF 116600), SP02 alle 4 Ziele (Kolonie GF 21700, 20 Taler GF 52300 mit 3 per `game stock` eingesetzten Veteranen, die als Beförderungen mitzählen, Sieg GF 63400). Die Zeiten sagen wegen der Hooks nichts über die Spieldauer für Menschen.

**Screenshots** (Scratchpad `ap15a/`, Hochformat 1080x2400, ein Querformat): `01_kampagnenliste_frei.png`, `02_sp01_missionsstart.png`, `02b_sp01_missionsstart_quer.png`, `03_sp01_zwischenziel4.png` (Meldung nach Ziel 4), `04_sp01_geschafft_post.png` (Toast "Kapitel 1 geschafft", Postfach mit Ziel), `05_sp02_werft_schiffe.png`, `06_sp02_hafen_expedition.png`, `07_sp02_expedition_kolonie.png` (Schiffsblatt mit "Kolonie gründen"), `08_sp02_kolonie_goldinsel.png`, `09_sp02_kampagne_geschafft.png`, `10_liste_nach_kapitel1.png`, `11_gold_kampagnenliste.png`. Gesichtet.

**Offene Punkte (für AP15b und später)**
- Doku: README (freie Kampagne, `weiler-headless --mission`), `data/man/weiler.6` (falls weiler-headless dort steht: `--mission`), `debian/control`/metainfo (Kampagne mit zwei Kapiteln in der freien Welt erwähnen), `debian/copyright` CC0-Stanza muss `data/free/campaigns/*` mit abdecken; `THIRD_PARTY.md` braucht nichts (keine fremden Inhalte, keine RTTR-Änderung). KI-Hinweis wie bei den übrigen freien Daten (Texte mit KI-Hilfe geschrieben).
- Menschliche Spielprobe fehlt: Dauer (Ziel 45-75 min für SP01), Balance der Startwaren (SP01 16 Bretter/10 Bausteine, SP02 40/30), Brot-Ziel gegen hungrige Stollen, Schwierigkeit der leichten KI an der Brücke.
- SP01: im Testlauf meldeten Stollen nach kurzer Zeit "Dieser Stollen ist erschöpft" (Lagerstätten am Bergrand klein, Kohle/Erz liegen in Clustern, siehe `sp01.json`); ein Mensch braucht dafür die Schürferschilder. Ggf. Mengen am Südrand der Nordberge erhöhen (AP6-Generator).
- Ein Lua-Fehler im laufenden Spiel der App wird nicht abgefangen (Ausnahme aus `Session::runGF`, gilt für alle Kampagnen, vorbestehend); Headless meldet ihn.
- Schiffsnamen (z. B. "Secundinia") kommen aus dem Kern (`noShip`), nicht aus den freien Daten; Herkunft bei der rechtlichen Durchsicht mit prüfen.
- Hochformat: Knopf "Erkundungsfahrt vorbereiten" im Hafenblatt ist rechts abgeschnitten (vorbestehend).
- Englische Missionstexte sind enthalten, die Weiler-UI ist deutsch (A2); RTTR wählt die Sprache nach der Locale (Headless zeigt Englisch).

## AP15b: Dokumentation, Lizenz, Schutzprüfung `compare`, Paketbau, Abschluss-QA

**Erledigt**
- `weiler-datatool compare --orig <S2> --free <S2> --out <dir> [--top n] [--min-size 9] [--provenance f] [--baseline]` (`src/tools/datatool/Compare.{h,cpp}`): je Archiv und Index (BOB: Körper je Index, Overlays über die Links gepaart) alle Bitmaps beider Datensätze, nur sichtbare Fläche ab 9x9 px in beiden. Maße: Alpha-IoU am Anker, Silhouetten-IoU (sichtbare Fläche beider auf 32x32 skaliert), Farbhistogramm-Schnitt (4x4x4), Helligkeitskorrelation und Detailkorrelation (Helligkeit minus lokales 3x3-Mittel, also ohne Grundschattierung), daraus ein Wert 0-1; Schatten nur über die Form. Markiert wird "gleiche Silhouette und gleiche Details" (Silhouette ≥ 0,7 und Detail ≥ 0,5) oder "fast gleiches Bild"; identische Bilder ergeben 1,0. Wiederholte Paare (Kopierregeln) werden über einen Inhaltshash nur einmal gezählt. `provenance.json` (Standard: `<free>/../../src/provenance.json`) ordnet jedem Eintrag das Modul zu; Platzhalter werden getrennt gezählt. Ausgabe nur `report.tsv` (Zahlen) und Kontaktbögen `sheet_NN.png` (Original | Frei, blaues Karo = transparent, rotes Kreuz = Anker, Nummer = Rang in `report.tsv`, markierte Nummern rot); PNG ohne zlib geschrieben. Der Befehl verweigert jeden Ausgabeordner in einem git-Arbeitsbaum (Original-Pixel nie ins Repo). `--baseline` vergleicht zur Kalibrierung die Römer des Originals mit den anderen Völkern des Originals (gleiche Funktion, andere Zeichnung; identische Bilder ausgelassen). Kein ctest (braucht Originaldaten, läuft nie in CI).
- Schiffsnamen im freien Modus: `names.tsv` kennt jetzt `kind=ship` (Schlüssel frei, z. B. laufende Nummer; optional), 24 Spielzeugnamen (Nussschale, Korken, Hobelspan, Kreisel, ... Wäscheklammer). `weiler::shipName(coreName)` (`src/engine/Names.{h,cpp}`) bildet den vom Kern gezogenen und im Spielstand gespeicherten Namen per FNV-1a stabil auf einen Themennamen ab (ohne Thema: Kernname); das Schiffsblatt (`Sheets.cpp`) zeigt "Schiff <Name>". Keine Änderung am Kern, Spielstände und Replays bleiben gleich. `weiler-datatool names` zählt die Schiffe; `free_names` prüft zusätzlich einen doppelten Schiffsschlüssel.
- SP01: drei `deposit`-Features nur für `sp01` am Ende der Featureliste (Kohleflöz (25,19), Erzader (33,18) am Südrand der Nordberge, Menge 6-7; Granitkuppe (39,16) im Osten, 5-7). `mapkit/gen.py`: Lagerstätten ziehen ihre Zufallszahlen aus einem eigenen Generator, und Features am Listenende verschieben keine Rauschkanäle; dadurch ändert sich nur `res.bin` von SP01 (geprüft: alle anderen Layer von SP01 und alle Layer von `sp01frei` bytegleich; keine andere Karte nutzt `deposit`).
- Fußzeile des Hauptmenüs im freien Modus "Freie Spielwelt Spandorf (CC0) · GPL" (vorher las sich "GPL" wie die Lizenz der Welt).
- Doku: `README.md` (Einleitung, Abschnitt "Free game world Spandorf": was sie ist, Auswahl/Umschalten, Kampagne mit 2 Kapiteln, Ordner, Entstehung mit KI-gestützten prozeduralen Werkzeugen, Lizenz CC0/GPL, `weiler-headless --free/--mission`, `-DWEILER_FREE_DATA=OFF`; Build-Abhängigkeiten python3/numpy/PIL; Tests; Lizenzzeile), `THIRD_PARTY.md` (Abschnitt freie Welt; RTTR-Änderung `fillCaches` aus AP4 war schon vermerkt, geprüft gegen `git diff third_party/`: einzige Änderung), `debian/copyright` (Stanza `data/free/*` CC0-1.0 inkl. `campaigns` und der erzeugten Daten, Stanza Generatoren/Build-Regeln GPL-2.0-or-later, Kommentar), `debian/control` (läuft auch ohne Originaldaten), `data/desktop/…metainfo.xml` (Absatz und Listenpunkt de/en; `appstreamcli validate` ok), `data/man/weiler.6` (freie Welt, `--data` auf freie Welt, `WEILER_FREE_DATA`, `data.set`, `/usr/share/games/weiler/free/`), `data/free/README.md` (KI-Hinweis erweitert, Abschnitt Schutzprüfung `compare`, Schiffsnamen), `data/free/maps/README.md` (`deposit`). `data/free/LICENSE` ist der vollständige CC0-1.0-Text (unverändert). `weiler-headless` wird nicht installiert, daher keine eigene Manpage.
- Paketbau: Fund und Korrektur, siehe Abweichungen.

**Abweichungen (mit Grund)**
- **Paketbau-Tests waren seit AP3 rot** (lokal bisher nur mit `nocheck` gebaut, CI baut ohne): Im Paketbau ist `WEILER_SOURCE_PATHS=OFF`, die Programme suchen ihre Programmdaten nur neben sich bzw. in `/usr/share/games/weiler`, das vor der Installation fehlt. Alle `free_*`-Headless-Tests brachen mit "program data (RTTR/gamedata) not found" ab, die `free_ui_*`-Tests ebenso. Korrektur: `tests/CMakeLists.txt` legt bei `WEILER_SOURCE_PATHS=OFF` einen Programmdatenordner `build/tests/appdata` mit Links in Quell- und Build-Baum an (RTTR, fonts, music, gamedata.list, languages, free) und setzt `WEILER_APPDATA` für alle Tests (Entwicklungsbuild unverändert). `debian/rules`: eigenes `override_dh_auto_test` mit `ctest -LE ui` (die ui-Tests brauchen einen GL-Kontext und meist die Originaldaten; vorher liefen sie in CI nur als "übersprungen" durch). Kein Eingriff in `third_party`.
- Schiffsnamen über eine Abbildung beim Anzeigen statt über eine Änderung von `ShipNames.h`/`noShip` (Kern bleibt unberührt, Spielstände bleiben kompatibel).
- `compare` kennt zusätzlich `--baseline` und `--provenance` (Kalibrierung, Platzhalter erkennen); Klänge werden nicht verglichen (alle synthetisiert, AP14).

**Ergebnis `compare`** (lokal gegen `/home/masterq/Projekte/weiler-intern/spieldaten/S2`, Ausgaben nur im Scratchpad)
- 9351 Paare verglichen (4383 kleiner als 9x9 px, 2062 Wiederholungen aus Kopierregeln, 53 nur in einem Satz); 1,1 s. Verteilung der Werte (0,0-0,1 … 0,9-1,0): 320 / 1438 / 5411 / 1903 / 229 / 41 / 8 / 1 / 0 / 0. Kein identisches Bild.
- Markiert: 0 erzeugte Einträge, 4 Platzhalter (RESOURCE.DAT 32, MAP_0_Z 60, IO.DAT 49 und 216, alle Gruppe `unused`). Gesichtet: Die Platzhalter sind graue Karoflächen, die die Inventar-Box des Originals füllen; die hohe Silhouette kommt aus der Box (Strukturzahl), die "Details" aus Kontur gegen Karomuster. Unproblematisch, die Einträge liest das Spiel nie.
- Erzeugte Einträge: höchste Werte 0,58-0,65 nur bei den Terrain-Atlanten (TEX5/6/7: gleiche Kachelpositionen aus der Weltbeschreibung, Inhalt völlig anders) und bei Laufschatten 900-947 (Ellipsenflecken). Detailkorrelation erzeugter Einträge: Median 0,00, 99 % ≤ 0,18, Maximum 0,54 (MAP_0_Z 2258, Warenstapel, Silhouette nur 0,21). Zum Vergleich die Völker des Originals untereinander (`--baseline`, ohne identische Bilder): Detail 95 % ≤ 0,24, Silhouette Median 0,59, 16 Paare markiert; die freien Daten liegen also deutlich weiter vom Original entfernt als die Originalvölker voneinander.
- Selbst gesichtet: Kontaktbögen der 72 ähnlichsten erzeugten Einträge (Schafe, Kornfelder, offene Türen, Gebäude, Figuren, Tropfstein, Schatten, Atlanten). Ähnlich sind nur Größe, Lage am Anker und Funktion (ein Schaf ist weiß, ein Feld gelb, eine Tür dunkel); Formen, Proportionen, Farben im Detail und Zeichenstil (Holzspielzeug, Kontur, Kegelfiguren) sind eigenständig. Keine ungeklärten Befunde.
- Ablage (nur lokal): Scratchpad `ap15b/compare_final/` (Bericht, 7 Bögen), `ap15b/baseline/`.

**Rechtliche Durchsicht (Entwurf, keine Rechtsberatung)**
- Suche nach Marken-, Titel- und Figurennamen (Siedler, Settlers, Blue Byte, Ubisoft, Porträtnamen aus `PortraitConsts.h`, Schiffsnamen) in `data/free`, `tools/freedata`, Kampagnenskripten und Kartentiteln: keine Treffer außer technischen Bezeichnern (`libsiedler2`, Formatname "S2") und "Gold Edition" beschreibend in Doku/DataSetup.
- Schiffsnamen (`ShipNames.h`, 55 je Volk, Römer z. B. "Secundinia"): im Schiffsblatt sichtbar. Herkunft unklar (RTTR-Code, GPL; ob sie auf Namen des Originalspiels zurückgehen, konnte ich nicht klären). Im freien Modus jetzt eigene Namen (siehe oben).
- Porträts (`PortraitConsts.h`: Octavianus, Julius, Brutus, Erik, Knut, Olof, Yamauchi, Tsunami, Hakirawashi, Shaka, Todo, Mnga Tscha, Nabonidus; Bilder IO.DAT 251-263): Weiler zeigt weder Porträtwahl noch diese Namen; der Kern speichert nur den Index im Spielstand. Im freien Datensatz sind IO.DAT 251-263 neutrale Platzhalter. Kein Handlungsbedarf.
- Spielernamen: "Du", "KI n" bzw. aus dem Missionsskript ("Ostufer"); die Kernnamen "Computer %u" nutzt Weiler nicht.
- Kernübersetzung (`rttr-de.mo` der freien Welt) enthält weiterhin RTTR-Meldungen mit "Siedler"/"Settlers 2" (z. B. Ladefehler "Die Siedler II Gold-Edition", "Siedler" als Statistikbegriff, Forumshinweis). Weiler zeigt keine davon in seiner UI (geprüft: keine `_()`-Aufrufe dieser msgids in `src/app`); sie sind GPL-Texte des Kerns, keine freien Daten.
- Strukturdaten aus dem Original (`inventory.json`, Boxen/Anker/Zahlen) und die daraus übernommenen Größen/Ankerpunkte: funktional, keine Pixel, Farben, Texte, Klänge oder Karten. Menschlich zu bestätigen (siehe Gesamtstand).

**Abnahme**
- `cmake -S . -B <scratch>/b -G Ninja && ninja` (frisch, eigener ccache-Ordner, 12 Kerne): 61 s gesamt (Konfiguration 1 s). Freie Daten im selben Build: `build.py` 6,8 s (190 Jobs, 6555 Dateien), `pack` + `check` 0,27 s, Karten 1,1 s parallel dazu, Namen/Katalog/Kampagne < 0,1 s; sie beginnen erst, wenn `weiler-datatool` gebaut ist (nach 52 s), also ~7,2 s Wanduhr am Ende. `check: 0 errors, 1106 warnings` (unverändert, nur Box-Warnungen).
- Haupt-`build/`: `ctest -LE ui`: 19/19 (23 s). `ctest -L ui`: erster Lauf 26/27 (`free_ui_campaign` scheiterte an der ersten SP01-Lagerstättenfassung, siehe unten), nach der Korrektur 27/27 (182 s).
- SP01-Lagerstätten: erste Fassung (Kohle/Erz mittig am Rand) lag außerhalb des Gebiets, das man mit den zwei Schilderhäusern von Ziel 4 erreicht; der Test fand nur einen Erzstollen-Platz. Endfassung: die Stollenplätze, die der Test (und ein Mensch) zuerst nimmt, haben im Radius 2 Kohle 53, Erz 44 und 63 Einheiten (vorher am Rand Kohle 44-51, Erz 30-58, in der äußersten Reihe Erz im Median 0); Plätze mit ≥ 40 Einheiten im erreichbaren Westteil: Kohle 45 → 56, Erz 49 → 70; im Umkreis r22 des Stammhauses (mapgen-Bericht) Kohle 333 → 332, Erz 309 → 433, Granit 227 → 284 (Ostseite), Gold 86 → 52 (für SP01 nicht nötig); Kohle liegt jetzt am Rand statt verstreut. Im ui-Lauf meldet ein Stollen "erschöpft" erst nach Ziel 6 (GF ~100000, Erz für Ziel 5 und 6 längst gefördert); die übrigen Ziele laufen durch, Sieg bei GF 116400. `free_missions`, `free_maps`, `free_headless_determinism` grün, keine Testerwartung geändert.
- `-DWEILER_FREE_DATA=OFF` (frischer Ordner im Scratchpad): Konfiguration und Build grün (64 s), kein `freedata`-Ordner, keine `free_*`-Tests registriert (29 Tests).
- Paketbau: `dpkg-buildpackage -b -us -uc` in einer Kopie des Quellbaums im Scratchpad (ohne root, `DEB_BUILD_OPTIONS=parallel=8`, mit Tests; Build-Abhängigkeiten laut `dpkg-checkbuilddeps` vorhanden): erster Lauf scheiterte im Testschritt (s. Abweichungen), nach der Korrektur grün in 2:03 min, `ctest -LE ui` im Paketbau 19/19 (alle `free_*` laufen jetzt wirklich, z. B. `free_maps` 8,8 s, `free_py_tests` 25 s). `weiler_0.1.0_amd64.deb` 12,7 MB enthält `usr/share/games/weiler/free/` mit `S2/` (42 Dateien in DATA, 12 in GFX, `FREEDATA.INI`), `campaigns/spandorf/` (campaign.lua, SP01/SP02 .lua und .WLD), `languages/rttr-de.mo`, `theme/names.tsv`, `LICENSE`, `README.md`; der Ordner ist bytegleich zu `build/freedata/free` des Entwicklungsbuilds. `lintian --fail-on error --info` auf die `.changes`: keine Meldung (rc 0). Das entpackte Paket (`usr/games/weiler`, ohne `WEILER_FREE_DATA`, ohne Originaldaten) findet die freie Welt unter `<appData>/free`, DataSetup → Hauptmenü → Kampagne → SP01 laufen ohne FAIL (Texte fehlen dort nur, weil die Lato-Links des Pakets in `fonts-lato` zeigen, das beim bloßen Entpacken nicht greift).

**Screenshots** (Scratchpad `ap15b/qa/`, Hoch 1080x2400 `*_p/`, Quer 2400x1080 `*_l/`, `--scale 3`, offscreen; gesichtet)
- `a_p|a_l/shots/01_datasetup.png` (ohne Originaldaten: "Freie Spielwelt Spandorf spielen"), `02_hauptmenue.png`, `03_kampagne.png` (Kapitel 1 offen, 2 gesperrt), `04_sp01_start.png` (Missionsstart mit Bild und Text).
- `b_p|b_l/shots/05_siedlung.png` (Vier Winde, 45 min KI-Autoplay, belebtes Dorf), `06_lager.png` (Stammhaus: Waren), `07_bauring.png`, `08_kampf.png` (zwei Holzsoldaten im Kampf).
- `c_p|c_l/shots/09_hafen.png` (Hafen mit Leuchtturm und Schiff, Zwei Ufer), `10_schiff.png` (Schiffsblatt "Schiff Hobelspan": Themenname aktiv).
- Umschalt-Paar Gold/frei: `qa/switch/fs_game_gold.png` / `fs_game_free.png` (gleiches Spiel bei GF 3021, andere Welt) und `fs_menu_gold.png` / `fs_menu_free.png` (aus `ui_free_switch`; enthält Originalgrafik, nur lokal).
- Paketprobe: `qa/pkg_p/shots/` (entpacktes Paket ohne Originaldaten).
- Sichtbare Fehler: keine neuen. Bekannt und klein (nicht behoben): Hochformat-Hafenblatt "Erkundungsfahrt vorbereiten" abgeschnitten (AP15a), Postfilter "Wirtschaft" knapp (AP5).

**Offene Punkte**
- `compare` vergleicht nur Bitmaps gleicher Indizes; Klänge, Karten und Texte prüft es nicht (alle ohne Originalbezug erzeugt bzw. geschrieben). Schwellen sind Erfahrungswerte aus diesem Lauf und der Völker-Kalibrierung.
- Im Gold-Modus zeigt die Fußzeile weiter "Benötigt die Daten der Gold Edition · GPL", auch wenn die freie Welt vorhanden ist (unverändert gelassen).
- Ein SP01-Stollen am Rand meldet in einer langen Partie weiter irgendwann "erschöpft" (Randplätze erreichen höchstens ~65 Einheiten); für die Ziele reicht es, eine menschliche Spielprobe soll das bestätigen.
- Die CI (`.github/workflows/deb.yml`) habe ich nicht laufen lassen; `debian/rules` und die Test-Programmdaten sind lokal im Paketbau geprüft.

## Gesamtstand

**Fertig (AP1-AP15b)**
- Freie Spielwelt "Spandorf" vollständig erzeugt zur Build-Zeit (`tools/freedata` → `weiler-datatool pack/check/map/names`), ~7 s auf 12 Kernen, bytegleich reproduzierbar: Palette, Terrain, Natur, Gebäude, Schiffe, UI-Symbole, Figuren, Arbeits- und Kampfanimationen, Missionsbilder, 54 synthetisierte Klänge; nur nie gelesene Einträge (Gruppe `unused`) sind Platzhalter. Eigene Namen (Gebäude, Waren, Berufe, Texte, Schiffe) und Kernmeldungen, vier Freispielkarten, Kampagne mit zwei Kapiteln (SP01 "Erste Späne", SP02 "Zwei Ufer").
- Weiler läuft ohne Originaldaten (DataSetup bietet die freie Welt an und merkt sie), schaltet bei beiden Datensätzen in den Einstellungen und im laufenden Spiel um; Spielstände sind welt-unabhängig; `weiler-headless --free/--mission`.
- Tests: `ctest -LE ui` 19/19 (ohne Originaldaten lauffähig, auch im Paketbau), `ctest -L ui` 27/27; Paket baut mit Tests, lintian ohne Meldung; `-DWEILER_FREE_DATA=OFF` baut.
- Doku und Lizenzangaben: README, THIRD_PARTY, debian/copyright (CC0-Stanza), debian/control, metainfo, Manpage, `data/free/README.md`, `data/free/LICENSE` (CC0-1.0).
- Schutzprüfung `compare`: keine ungeklärten Befunde.

**Muss ein Mensch noch prüfen**
- Hörprobe: alle Klänge und ein Mix (`soundreport.py`, Hörproben aus AP14 neu erzeugen); besonders Tierstimmen (Schwein, Schaf, Ente) und Dauerbeschallung.
- Spielprobe und Balance: SP01 (Ziel 45-75 min, Startwaren, Brot-Ziel gegen hungrige Stollen, Lagerstätten am Bergrand), SP02 (leichte KI an der Landbrücke, Seefahrt-Ablauf für Menschen), Freispielkarten mit KI-Stufen; Lesbarkeit der Grafik auf echten Phones (Sichtprüfung erfolgte nur offscreen).
- Rechtliche Freigabe vor Veröffentlichung, ggf. mit externer Beratung: Lizenzwahl CC0-1.0 für Daten und Spezifikationen [A3]; Zulässigkeit der aus dem Original übernommenen Strukturzahlen (`inventory.json`: Indizes, Größen, Anker, Boxen, Frame-Zahlen) und der daraus folgenden Größen/Ankerpunkte; Namensliste (allgemeine Wörter wie Steinbruch, Bergmann bewusst gleich, keine Marken- oder Figurennamen gefunden); Kennzeichnung des KI-Einsatzes (README, `data/free/README.md`, debian/copyright); Sichtung der `compare`-Kontaktbögen durch einen Menschen.

**Bekannte Einschränkungen**
- Nur das römische Volksbild ist gezeichnet; andere Völker und Winterbilder sind Kopien (fremde Spielstände laden, Versätze können abweichen).
- Englische UI wird nicht gebaut [A2]; englische Missionstexte und Namen liegen bereit.
- Vögel und Brandung spielt Weiler nicht ab (Klänge vorbereitet).
- Minimap-Farben kommen aus der RTTR-Weltbeschreibung und passen nicht genau zu den freien Texturen; Bergwiese→Berg zeigt eine harte Dreieckskante.
- ui-Tests laufen nur lokal (GL-Kontext), nicht im Paketbau/CI.
- Hochformat: "Erkundungsfahrt vorbereiten" im Hafenblatt abgeschnitten; Postfilter "Wirtschaft" knapp.
