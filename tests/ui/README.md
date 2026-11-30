# Interface test scripts

Scripts for the built-in test mode (`weiler --script <file>`): synthetic touch input, screenshots and checks.
`ctest -L ui` runs them offscreen (see `tests/CMakeLists.txt`, screenshots in the build folder). By hand: from a
working folder that contains a `shots/` directory, with a separate user data folder:

    mkdir -p work/shots/long && cd work
    WEILER_USERDATA=$PWD/userdata SDL_VIDEO_DRIVER=offscreen weiler --data <S2 folder> --size 1080x2400 --scale 3 \
        --script ../tests/ui/sheets.txt --map DATA/MAPS4/KARTE01.WLD --ais 1

`--reveal` shows the whole map of `--map` without fog of war (screenshots of the landscape, e.g. with
`game center x,y` and `game zoom <z>`); `--map` also takes an absolute path (campaign maps, maps of
`weiler-datatool randommap --landscape 1|2`).

| Script | Start | Checks |
|--------|-------|--------|
| `tut.txt` | first start (empty user data) | introduction steps |
| `sheets.txt`, `misc.txt`, `build.txt` | `--map DATA/MAPS4/KARTE01.WLD --ais 1` | ring, road, sheets, pause, speed, back gesture |
| `taps.txt` | as above | taps of frequent actions (build and connect, stop production, tear down a site) |
| `save.txt` | as above | save slots, quick save/load |
| `road.txt` | as above | quick swipe from a flag pans, hold and drag builds a road without flags between, with flags from the road bar, choices at the road end, drag back cancels, donkey road and tear down from the middle of a road, road stays open with "build on release: never", a road ending on another road sets a flag there |
| `upgrade.txt` | as above | guardhouse upgraded to watchtower (costs, progress, building site look), the node behind the tower takes a tap (flag), no fortress without room, watchtower to fortress with save and load during the upgrade |
| `map.txt` | as above, `--size 2400x1080` | dialog over the map wins, map follows a held finger, layers, small corner map |
| `grids.txt` | as above, portrait and landscape | store, inventory, tools, statistics as grids; building size marks and badges |
| `camp.txt` | main menu | campaign missions |
| `land.txt` | main menu, `--size 2400x1080` or `1920x1080` | landscape layout |
| `attack.txt` | `--map DATA/MAPS3/AKARTE01.WLD --ais 1 --warmup 60000 --autoplay` | attack sheet, garrison (troop limits, exchange) |
| `messages.txt` | as `attack.txt` | soldiers / room in the name labels of military buildings; messages: unread first and bold, a tap marks one read, jumps to its place (marked) and keeps the list open and low, "Alle gelesen"; home button to the headquarters and back to the remembered place |
| `goal.txt` | `--map DATA/MAPS3/AKARTE01.WLD --ais 1 --warmup 60000 --autoplay --objective conquer` | victory condition in the post office, team victory |
| `perf.txt`, `names.txt` | `--map ... --warmup 36000 --autoplay` | frame time (`[perf]` lines), name labels |
| `datasetup1..3.txt` | no game data (`DataSetup.cmake`: own home folder, data linked in) | missing data, folder dialog and own browser, remembered folder, removable medium gone and back, lower case names |
| `datasetup4..5.txt` | no original data, only the free world (`DataSetup.cmake` with `FREE`, test `ui_datasetup_free`) | the free world is offered and chosen, the settings offer to set up the original data, the next start goes straight into the free world |
| `free_smoke.txt` | free world: `--data build/freedata/free/S2 --map DATA/MAPS4/VIERWIND.WLD --ais 1` | world, figures, build ring, placing and connecting a building, names of the free world (ring, store, inventory, tools) |
| `free_buildings.txt` | free world: `--map DATA/MAPS4/VIERWIND.WLD --ais 1 --reveal` (test `free_ui_buildings`) | every building type placed with `game place`, building sites at three stages, village and close-ups |
| `free_work.txt` | free world: `--map DATA/MAPS4/VIERWIND.WLD --ais 1 --reveal` (test `free_ui_work`) | work animations of 13 workshops, field workers, leveller and builder, a fight and the catapult, each found with `game seek` and photographed a few game frames apart |
| `free_audio.txt` | free world: `--map DATA/MAPS4/VIERWIND.WLD --ais 1 --reveal` with `WEILER_AUDIO_WAV` (`FreeAudio.cmake`, test `free_ui_audio`) | the sound effects of the free world heard in a running game (workshops, field workers, builder, geologist, an overview of the village, a fight); `tools/freedata/soundreport.py mix` checks the mix: no clipping, every effect known, none holding half of the effect energy |
| `free_campaign.txt` | free world: main menu (test `free_ui_campaign`) | campaign "Spandorf": the list, chapter 1 played through with the test hooks (every goal message, the chapter marked as done), chapter 2 with boatyard (ships), expedition, steering the ship and founding the colony in the sheets of the interface, then gold, thalers and the land bridge until the campaign is complete (the test mode starts missions with seed 1) |
| `free_switch.txt` | original data and free world, main menu (`FreeSwitch.cmake`) | switching in the settings (menu background changes), in a running game and back (the three `game dump` blocks must be equal), badge of a savegame of the other world, the names follow the world |
| `record.txt` | `--map DATA/MAPS4/KARTE01.WLD --ais 1` (`RecordReplay.cmake`) | the game is recorded in `REPLAYS/`, the log names the file, `weiler-headless --replay` plays it back equal (also a barracks built and upgraded to a guardhouse) |
| `genlong.py` | writes a long game script: `python3 genlong.py long.txt` | economy, military, attack |

Test hooks of the game screen: `game seafaring` places a harbor with wares, a boatwright and a ship next to it (ship and expedition
sheets without a long game, e.g. on `DATA/MAPS/MISS203.WLD`), `game place <building name> [site]` puts a finished building (or with `site` a
building site) with its flag on `found:` (see `findbq`) and connects it by road to the nearest own flag (every building
type on screen without a long game, e.g. `game findbq medium min=2` then `game place Sägerei`), `game gameover win|lose|team <mask>` shows the end of game sheet (team: bit mask of the winning players),
`game seek job:<n>|bld:<name>|fight|ship|expedition [<max GF>]` runs the game until a figure of job n works on the map (a building worker in a work state, others standing), the named own building works (also the catapult turning), a fight happens, the player has a ship or a ship waits for expedition orders, and centres on it (work and fight animations, seafaring; the point `ship:` is the waiting ship, else the first one), `game flag` puts a flag on `found:` and connects it by road, `game geologist` calls a geologist to that flag (or to the flag of the building at `found:`), `game findbq ... from=x,y res=coal|iron|gold|granite` searches from a node or only on deposits, `game attack <n>` attacks the building at `found:` (see `findenemy`) with up to n soldiers, `game geologist` calls a geologist to the flag of `found:` (or the HQ flag), `game shipyards` switches every own boatyard to ships, `game stock ware|job <enum number> <n>` adds wares or people to the HQ (e.g. soldiers of every rank: `game stock job 25 3`), `game donkeyroads` turns every road at the HQ flag into a donkey road and puts 10 donkeys into the HQ, `game boatroad` builds a boat road over water between two own coastal nodes near the HQ (flags on both ends, connected by land, boats in the HQ; e.g. on `DATA/MAPS4/ZWEIUFER.WLD` of the free world), `game expect connected|nothing found` checks the building placed at `found:` (its flag has a road / it is gone),
`game findroad` puts `found:` on the nearest own road node without flag (`game findroad flag`: where a flag fits and a road
from the HQ flag can end), `game expect roadat|noroadat|donkeyat|flagat found` checks the road through it (a flag on it),
`game expect bld <name>` the finished building at `found:`, `game expect upgrading found` a military building being upgraded,
the point `foundnb:nw|ne|w|e|sw|se` is a neighbour node of `found:`, `game setting <key> <int>` changes a setting. `drag x0 y0 x1 y1 [frames] [hold]` rests `hold` frames before moving.
With `WEILER_AUDIO_WAV=<file.wav>` the test mode writes the audio mix (music, effects, interface sounds) into a WAV
file instead of playing it, and lists every sound it starts in `<file.wav>.events` (seconds, `effect` with the FNV-1a
hash of the source samples and the volume 0-255, or `ui` with the name and gain); `tools/freedata/soundreport.py mix
<file.wav>` maps the hashes to the waves of the free world and reports levels and shares.

Measurements: `perf <frames> [label]` measures the next frames and prints `[perf]` (frame time mean and percentiles,
simulation/world/interface time, GPU wait, draw calls, game frame times, memory, atlas); `perfasync` measures while
the following commands run (gestures); `overdraw [heatmap.png]` prints the shaded fragments per pixel of the next
frame; `game speed <1..8>` sets the game speed. Load times are printed as `[time]` lines. Frame pacing (sleeping
between frames) is off in the test mode unless `WEILER_TEST_PACING=1` is set.

Test hooks of the game data screen: `game dialog <folder>|cancel|fail` delivers the result of the folder dialog (the
test mode opens no real dialog; `fail` opens the own folder browser), `game expect missing|unreachable|browse|busy|idle|free|nofree`
checks its state (`free`: the free world is offered); menu screens: `game expect dataset original|free`, the point
`backdrop:` exists once the menu background world is shown (`waitfor backdrop: <frames>`); `rename <from> <to>` moves a folder (a removable medium that disappears or comes back).

Finger steps `down x y`, `move x y [frames]`, `up x y` hold one finger across commands (checks while holding).
`game mark` remembers the camera and the number of own flags; `game expect moved|still|flags <n>|flagsmin <n>`
compares with it; `game expect road <parts>|noroad|cornermap on|off|layers <mask>` checks the interface state.

`waitfor <point> <frames>` only waits if a command that waits (`wait`, `shot`, ...) follows it; the next commands
run in the same frame otherwise.

Failures are printed as `[script] FAIL`, the exit code is 4 then. Commands are listed in `src/app/TestScript.h`.
