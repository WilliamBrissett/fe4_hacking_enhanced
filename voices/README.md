# Voice recordings

From the map menu, open **Options** and find **Voice Acting** at the top right. Press **Select** or press **Down** after the last setting to focus it. Press **Left** for **Off** or **Right** for **On**, then **Up**, **A**, or **B** to return to the other settings. The port remembers the choice in `fe4port.ini` across all saves.

**Off** is the default and plays the original typing sound. **On** plays recordings alongside original or custom music and mutes the typing sound, including for lines that have yet to be recorded. Dialogue still advances with the game's normal timing and controls. A clip plays once and stops when a new cue takes over or the dialogue closes.

## Find the filename for a line

Open [CUES.tsv](CUES.tsv) in a spreadsheet and filter **Chapter** or search
**Trigger** or **Portrait speaker**. Each row lists a recording path, the
cue number within that message, the source address, and the message address.
Paths use `.ogg` as the example extension. Copy the entire `voices` folder
next to `FE4.exe` and keep `routes.tsv` with it. The port reads that file at
startup to pick the scene and category.

To look up script text from your ROM, use the kit's extract command and
search `events/dialogue.txt` for the **Message start** column, prefixed by
`@`. The cue number counts from the start of that message.

The index was generated from the Li'l Nordion narration v37 ROM. It covers
dialogue reached through the chapter event scripts, every numbered scene,
chapter narration, and the indexed death quote and Epilogue branches. It
includes alternate branches and some shared scenes with no fixed chapter
trigger. A static index can miss dialogue selected by native code at runtime.
For those lines, or to confirm a cue after changing the ROM, use the live log.

Launch the port with `--voice-log` and play through the scene using the ROM you intend to ship with the recordings. You can leave Voice Acting off during this pass. Run from the repository root when working with this folder.

```sh
port/work/fe4 "your-game.sfc" --voices voices --voice-log
```

For an installed Windows build, put `voices` beside `FE4.exe` and run `FE4.exe --voice-log`. On Windows, read `fe4port.log` beside the executable. On Linux, the cue list goes to the terminal. The port creates the chapter and scene folders as each cue is logged.

For example, the first world-map narration cue shown after the Prologue chronology in the reference Li'l Nordion build is logged as follows.

```text
Voice cue at frame 3132: voices/chapter-00/scene-narration/783EC5
```

Save a recording of that cue as `voices/chapter-00/scene-narration/783EC5.ogg`. Use the same six uppercase hexadecimal characters printed in the log and a lowercase extension. Frames help identify the cue in a test run. The file uses the ROM text address, so its name works at any point when the same cue is played. If dialogue moves to a different ROM address after editing, log its cues again.

Each recording covers the text from one cue to the next, usually one speaker's dialogue through the next page or button prompt. Normal wrapped lines can share a clip. The port accepts Ogg Vorbis (`.ogg`), FLAC (`.flac`), WAV (`.wav`), and MP3 (`.mp3`). If several formats exist for the same cue, it tries them in that order.

## Folder layout

| Folder | Contents |
| --- | --- |
| `chapter-00/` | Prologue |
| `chapter-01/` through `chapter-10/` | Chapters 1–10 |
| `chapter-11/` | Endgame |
| `epilogue/` | Epilogue |
| `shared/` | Chapter-independent quotes and scenes |
| `scene-narration/` | World-map narration within that chapter |
| `story/` | Opening scenes, story events, and chapter endings |
| `talks/` | Optional mid-chapter Talk conversations |
| `scene-NNN/` | A numbered event scene, using its three-digit decimal ID |
| `other/dialogue-XXXXXX/` | Runtime dialogue without an indexed scene or cue |

For example, the Prologue opening is in `chapter-00/story/scene-001/`.
Ethlyn's optional conversation with Sigurd is in
`chapter-00/talks/scene-419/`. Each village, map event, battle quote, and
farewell has its own scene or dialogue folder. A `dialogue-XXXXXX`
folder identifies a message called without a numbered scene.
Common death quotes are under `shared/death-quotes/`. The Epilogue has
separate folders for story scenes, narration, regional farewells, and spouse
dialogue. Earlier `scene-NNN/` and `scene-other/` recordings still play
from their original paths.

The voice system follows text rendered by the dialogue engine. Chapter cards
and other text baked into graphics do not emit cues.

## Regenerate for an edited ROM

From the repository root, give the generator the ROM you actually play.
Use an alternate output directory to compare a new index before adopting it.

```sh
python3 kit/fe4voices.py "your-game.sfc" --output voices
```

This refreshes the two TSV files and creates missing directories. Existing
recordings stay in place. Use `--voice-log` after switching builds if the ROM
moved or rewrote a message.
