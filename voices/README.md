# Voice recordings

From the map menu, open **Options** and find **Voice Acting** at the top right. Press **Select** or press **Down** after the last setting to focus it. Press **Left** for **Off** or **Right** for **On**, then **Up**, **A**, or **B** to return to the other settings. The port remembers the choice in `fe4port.ini` across all saves.

**Off** is the default and plays the original typing sound. **On** plays recordings alongside original or custom music and mutes the typing sound, including for lines that have yet to be recorded. Dialogue still advances with the game's normal timing and controls. A clip plays once and stops when a new cue takes over or the dialogue closes.

## Find the filename for a line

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
| `scene-narration/` | World-map narration within that chapter |
| `scene-NNN/` | A numbered event scene, using its three-digit decimal ID |
| `scene-other/` | Text rendered outside a numbered event scene, such as standalone battle quotes |

The checked-in chapter folders have starters for narration and standalone dialogue. Use the scene folder printed in the log for each cue. The voice system follows text rendered by the dialogue engine. Chapter cards and other text baked into graphics do not emit cues.
