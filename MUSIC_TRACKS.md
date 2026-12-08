# FE4 music track IDs

Use the **decimal ID** at the front of the filename in the `music` folder next to `FE4.exe`. For example, `017 - Birth of a Holy Knight.flac` replaces the Prologue map music and `049 - Player attack.ogg` replaces the regular player-initiated battle theme. In the port, use **F1 → Audio → Look for new files** to rescan and **Now playing** to confirm the ID in the scene you are scoring. Ogg Vorbis, FLAC, MP3 and WAV work with the port's native playback. An optional same-name `.txt` can set `loop_start` and `loop_end` in seconds. [Port music instructions](port/README.txt#L79)

These are the original song request numbers used by the current Li'l Nordion build. Chapter map themes use the localized chapter titles. Other titles are descriptive English cue names based on their in-game uses, since the ROM stores numbers and sequences. Some passages share a melody while using separate IDs. A replacement is selected by the requested ID, so give each used ID its own file if you want to replace all of those passages. For a scene cue with many uses, the table gives representative scenes and links to the full event and dialogue cross-reference below.

## Opening, chronology and credits

| Decimal | Hex | Title | Where it plays |
| ---: | ---: | --- | --- |
| 1 | 01 | Opening legend, part 1 | First part of the story montage before the title screen. |
| 2 | 02 | Opening legend, part 2 | Second part of the pre-title montage. |
| 3 | 03 | Title screen | Starts when the title appears. |
| 4 | 04 | The Jugdral Chronology | The chronology that opens a new game. |
| 5 | 05 | Unidentified opening cue | Upload-only script. No normal request found. |
| 6 | 06 | Julia at Velthomer | Endgame, when Julia visits Velthomer and discovers what was hidden there. |
| 7 | 07 | Velthomer discovery sound | Sound effect during Julia's Endgame visit to Velthomer. |
| 8 | 08 | Velthomer resume command | Audio control command later in the same scene. |
| 9 | 09 | Departure stinger | Chapter 2 opening dialogue and Ares's Chapter 7 recruitment dialogue. |
| 10 | 0A | Drawbridge stinger | Chapter 4 bridge-lowering dialogue. |
| 11 | 0B | Memorial | Epilogue memorial and a branch of the rankings display. |
| 12 | 0C | Rankings test version | Sound test. Uses the rankings music with a different script from 14. |
| 13 | 0D | Staff roll | Epilogue staff credits. Related closing-credits cue at 90. |
| 14 | 0E | Final rankings | Epilogue rankings display. |
| 15 | 0F | Jugdral after the war | Epilogue world-map narration. |
| 16 | 10 | Unidentified upload and sound effect | Combined upload and sound effect. No normal request found. |

## Map and army phases

| Decimal | Hex | Title | Where it plays |
| ---: | ---: | --- | --- |
| 17 | 11 | Birth of a Holy Knight | Prologue map opening and player phase. |
| 18 | 12 | Inheritors of Light | Chapter 6 map opening and player phase. |
| 19 | 13 | Lady of the Forest | Chapter 1 map opening and player phase. |
| 20 | 14 | Dance in the Skies | Chapter 4 map opening and player phase. Also requested during the bridge dialogue. |
| 21 | 15 | Unidentified sound sequence | Upload, sound command and effect. No normal request found. |
| 22 | 16 | Unidentified sound effect | No normal request found. |
| 23 | 17 | Grannvale enemy phase, Endgame version | Endgame armies from Belhalla, Friege, Dozel, and the other Grannvale houses. Also in the Dozel and Friege reinforcement scenes. Shares music data with 25. |
| 24 | 18 | Beyond the Desert | Chapter 7 map opening and player phase. |
| 25 | 19 | Grannvale enemy phase | Grannvale castle armies, including the Lübeck assignment, and scenes such as Andrey's reinforcements in Chapter 4 and Galatia's in Chapter 9. |
| 26 | 1A | Endgame world-map narration | Endgame narration before the chapter card. Also plays in Chapter 5 talks involving Ayra or Lachesis, Ced's Chapter 8 talk with Seliph, and Endgame talks involving Nanna or Jeanne. |
| 27 | 1B | Light and Dark | Chapter 10 map opening and player phase. |
| 28 | 1C | Eldigan, the Lionheart | Chapter 3 map opening and player phase. |
| 29 | 1D | Allied army phase | Green allied factions' turns and Nordion's arrival scene. |
| 30 | 1E | Wyvern Knights of Thracia | Chapter 8 map opening and player phase. |
| 31 | 1F | Silesse enemy phase | Chapter 4 forces assigned to Tófa, Seiren, Zaxon or Silesse. |
| 32 | 20 | Map victory | Replaces the player-phase theme after all enemies are gone, while the map is still active. |
| 33 | 21 | Verdane enemy phase | Verdane, Evans, Genoa and Marpha armies in the Prologue and Chapter 1. |
| 34 | 22 | Agustria enemy phase | Agustrian armies in Chapters 2 and 3, plus the Hochrhein and Sylvale reinforcement scenes. |
| 35 | 23 | Orgahil enemy phase | Orgahil pirates' turns and the Chapter 3 opening scene. |
| 36 | 24 | For Whose Sake | Chapter 9 map opening and player phase. |
| 37 | 25 | Aed enemy phase | Forces assigned to Fionnuala, Aed and Dahna, mainly in Chapters 5 and 7. |
| 38 | 26 | Isaach enemy phase | Isaach faction turns and Danann's reaction in Chapter 6. Also plays at the start of the Chapter 6 opening scene. |
| 39 | 27 | Munster District enemy phase | Forces assigned to Leonster, Connacht, Munster, Mergen and Ulster. |
| 40 | 28 | Thracia enemy phase | Thracian armies' turns and deployments, including Thracia's Chapter 3 arrival and Chapter 8 reaction to Munster. |
| 41 | 29 | Miletos enemy phase | Miletos, Plutarch, Kronos and Rhódos forces in Chapter 10. |
| 42 | 2A | Neutral army phase | Yellow neutral factions' turns and the Infini brigands' arrival in Chapter 2. |
| 43 | 2B | Doorway to Destiny | Chapter 5 map opening and player phase. |
| 44 | 2C | Disturbance in Agustria | Chapter 2 map opening and player phase. |
| 45 | 2D | End of the Holy War | Endgame player phase after the initial map entrance. |
| 46 | 2E | End of the Holy War, map entrance | First player phase of Endgame. Shares music data with 45. |
| 47 | 2F | Unidentified sound effect | No normal request found. |
| 48 | 30 | Julius's death sound | Effect in Julius's Endgame death dialogue. |

## Battles, the arena and promotions

| Decimal | Hex | Title | Where it plays |
| ---: | ---: | --- | --- |
| 49 | 31 | Player attack | Regular player-side combat, subject to the special battle themes below. Also used by the staff routine when it selects the player battle theme. |
| 50 | 32 | Enemy attack | Regular enemy-side and other hostile attacks, including the equivalent staff case. |
| 51 | 33 | Boss battle | Named boss battles and event-scripted battles, including Midir against Munnir in the Prologue. |
| 52 | 34 | Arvis battle | Combat against Arvis when his special battle rule applies. |
| 53 | 35 | Julius battle | Combat when Seliph or Julia fights Julius and meets the special battle rule. |
| 54 | 36 | Major boss battle | Major-boss roster, including Chagall, Eldigan, Lombard, Reptor, Bloom, Ishtar and Manfroy. |
| 55 | 37 | Dance | Dance action animation. The scene version is 71. |
| 56 | 38 | Dancer battle | Replaces the regular player battle theme when the dancer battle check applies. The scene version is 72. |
| 57 | 39 | Battle victory | Standard battle-animation victory cue. |
| 58 | 3A | Staff use | Staff animations such as Heal, Fortify, Return and Rescue. |
| 59 | 3B | Arena battle | The arena fight itself. |
| 60 | 3C | Class change | Promotion animation in the castle. |
| 61 | 3D | Valkyrie | Valkyrie Staff animation. The arena menu uses a version of the same music at 75. |
| 62 | 3E | Recruitable enemy battle | Combat against an enemy who passes the recruitable-unit check. |
| 63 | 3F | Arena victory | Arena fight victory. Shares the upload data of 57. |
| 64 | 40 | Victory over Julius | Battle-animation victory when the sequence returns to the map in the post-Julius mode. |
| 65 | 41 | Player attack, event version | Chapter 7, Ulster's troops mobilizing and Ares confronting Bramsel. Same composition as 49. |
| 66 | 42 | Enemy attack, sound-test version | Sound test version of 50. No normal request found. |
| 67 | 43 | Boss battle, sound-test version | Sound test version of 51. No normal request found. |
| 68 | 44 | Arvis battle, sound-test version | Sound test version of 52. No normal request found. |
| 69 | 45 | Julius battle, sound-test version | Sound test version of 53. No normal request found. |
| 70 | 46 | Major boss battle, sound-test version | Sound test version of 54. No normal request found. |
| 71 | 47 | Dance, event version | Lewyn and Silvia's Chapter 2 arrival dialogue and Silvia's Safeguard village visit in Chapter 4. |
| 72 | 48 | Dancer battle, event version | Silvia's Chapter 2 talks, Ares and Bramsel and Lene or Laylea in Chapter 7, and Laylea with Charlot in Chapter 9. |
| 73 | 49 | Battle victory, sound-test version | Sound test version of 57. No normal request found. |
| 74 | 4A | Staff use, sound-test version | Sound test version of 58. No normal request found. |
| 75 | 4B | Arena menu | The arena screen before the fight. Uses the Valkyrie melody. |
| 76 | 4C | Player attack, unused alias | Same script as 65. No normal request found. |
| 77 | 4D | Arena battle, sound-test version | Sound test version of 59. No normal request found. |
| 78 | 4E | Class change, sound-test version | Sound test version of 60. No normal request found. |
| 79 | 4F | Recruitable enemy battle, sound-test version | Sound test version of 62. No normal request found. |
| 80 | 50 | Battle against Julia | Used when Julia is the defender and her special battle rule applies. Shares a melody with the scene cue at 131. |

## Scenes, narration and castle interiors

| Decimal | Hex | Title | Where it plays |
| ---: | ---: | --- | --- |
| 81 | 51 | Villages and Claud's arrival | Chapter 1 village 3, Claud and Tailtiu's Chapter 3 arrival, and Endgame village 1. |
| 82 | 52 | Belhalla ending cue | Chapter 5 ending sequence at Belhalla. |
| 83 | 53 | Seliph at the shore | Dialogue in Seliph's Chapter 10 shore scene after fighting Arvis. The same music data is used by 95. |
| 84 | 54 | Deirdre's theme | Deirdre's Chapter 1 appearance, her Chapter 2 talk with Ethlyn, Chapters 1 and 3 castle scenes, Julia and Seliph's Chapter 8 talk, and the Chapter 10 shore scene. |
| 85 | 55 | Agustria and Nordion | First scenes of Chapters 1 and 2, Nordion's Chapter 1 appearance and the Agustria epilogue. |
| 86 | 56 | Silesse and the pegasus knights | Chapter 4 opening, Erinys in Chapter 2, Fee's arrival or talks in Chapters 6 and 8, and the Silesse epilogue. |
| 87 | 57 | Thracian castle | Castle interiors for Meath, Cappadocia, Lutetia, Thracia and Galatia. |
| 88 | 58 | Unused scene music | Sound test. No normal request found. |
| 89 | 59 | Lübeck seized | Chapter 5 conversation after the capture of Lübeck. |
| 90 | 5A | Staff roll, opening cue | Part of the epilogue credits sequence. Uses the same main sequence as 13 with a different playback setup. |
| 91 | 5B | Family and village conversations | Chapters 4 and 6–10. Examples include Silvia and Claud, Deimne in Isaach, Laylea at the Barrier Blade village, and Febail and Patty. |
| 92 | 5C | Jugdral world-map narration, Gen 2 | World-map narration before the maps of Chapters 6–10. Endgame uses 26. |
| 93 | 5D | Loss and grief | Sigurd's reaction to Eldigan's death, the reaction to Annand's death, and dialogue after capturing Fionnuala. Shared music data with 114. |
| 94 | 5E | Jugdral world-map narration, Gen 1 | Before the Prologue and Chapters 1–4. Includes the narration after the chronology when starting a new game. |
| 95 | 5F | Seliph and Muirne | Their Chapter 8 adjacent conversation. The current ROM requests the same music data as 83 with a different playback command. |
| 96 | 60 | Friends and family | Recurring talks across both generations, including Azelle and Edain, Edain and Ethlyn, Midir and Brigid, and Finn with Lana, Larcei or Nanna. |
| 97 | 61 | Chapter 5 world-map narration | World-map sequence immediately before Chapter 5. |
| 98 | 62 | Serious conversations | Recurring story and sibling conversations, including Lachesis and Eldigan, Lewyn and Sigurd, Sigurd and Byron, and Leif and Altena. Also heard in parts of the Chapter 2 and 9 story. |
| 99 | 63 | Enemy councils and reinforcements | Chapter 3 and 8 first scenes and many hostile scenes, including Verdane and Agustria mobilizing, Aida's betrayal, Ulster's troops and the Endgame Yngvi reinforcements. |
| 100 | 64 | Arden's reflection | Chapter 2 Pursuit Ring scene, Arden on the cliff in Chapter 5, and Larcei or Creidne talking to Iuchar or Iucharba in Chapter 6. |
| 101 | 65 | Late-game companion talks | Erinys and Lewyn in Chapter 4 and many Endgame conversations involving the children or substitutes. |
| 102 | 66 | Eldigan and impending battle | Chapter 5 opening, Eldigan and Lachesis or Sigurd in Chapter 3, and several castle deployments and opening scenes. |
| 103 | 67 | Chapter 10 companion talks | Leif and Altena, Nanna or Jeanne and Leif, and Seliph with Fee or Lene. |
| 104 | 68 | Allies confer | Prologue conversations with Sigurd and later talks involving Claud, Ares, Leif, Shannan and Oifey. Also in Chapters 7 and 9 openings. |
| 105 | 69 | Claud and Tailtiu | Claud's Chapter 3–5 dialogue, Tailtiu's Chapter 5 conversations, and the Endgame Dozel capture scene. |
| 106 | 6A | Lord or home castle lost | Reactions to losing Sigurd, Seliph, or the home castle. Also the early game reactions to Quan, Ethlyn or Finn falling. |
| 107 | 6B | Opening scene and urgent developments | Prologue and Chapter 7 first scenes, and scenes including Lewyn and Silvia's arrival, Annand's deployment, and Thracia or Meath mobilizing. |
| 108 | 6C | Captivity and danger | Edain's Prologue abduction, Orgahil's arrival, Donovan and the Chapter 4 bridge, Ares's recruitment, and Coirpre taken hostage. |
| 109 | 6D | Grannvale castle | Castle interiors for Velthomer, Friege, Belhalla, Dozel, Edda, Chalphy and Yngvi. |
| 110 | 6E | Agustrian castle | Castle interiors for Madino, Sylvale, Infini, Agusti, Hochrhein, Makariy and Nordion. |
| 111 | 6F | Thieves and villagers | Dew's conversations with Edain or Lachesis, select Chapter 6 and 9 villages, and several Patty or Daisy talks. |
| 112 | 70 | Quan, Ethlyn and Finn | Quan and Finn's Chapters 1–2 talks, Ethlyn and Quan in Chapter 3, Chapter 4 opening, Leonster's Chapter 5 appearance, and Finn and Leif in Chapter 8. |
| 113 | 71 | Miletos castle | Castle interiors for Miletos, Plutarch, Kronos and Rhódos. |
| 114 | 72 | Game Over | The Game Over screen after the loss reaction. Shares music data with 93. |
| 115 | 73 | Meeting new allies | Recruitment and friendly conversations, including Prologue reinforcements and the Yngvi capture, Jamke and Ayra in Chapter 1, Beowolf and Chulainn in Chapter 2, and Gen 2 arrivals and talks. |
| 116 | 74 | Arvis's theme | Arvis's Prologue appearance and talk with Sigurd, Chapter 5 Fionnuala and Belhalla scenes, and the Miletos scene in Chapter 10. |
| 117 | 75 | Brothers, rivals and comrades | Ayra with Lex or Chulainn, Larcei with Scáthach or their substitutes, Oifey talking with Diarmuid or Tristan, and Asaello with Daisy. |
| 118 | 76 | Chapter ending | Prologue and several later chapter endings, and the Chapter 2 Infini capture. Shared music data with 124 and 125. |
| 119 | 77 | Castle and chapter aftermath | Selected castle captures and endings throughout both generations, including Genoa, Sylvale, Silesse, Mergen, and several Thracian and Miletos castles. |
| 120 | 78 | Belhalla ending stinger | Another cue within the Chapter 5 ending sequence. |
| 121 | 79 | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 122 | 7A | Manfroy and the Loptr Order | Chapter 10 opening, sightings of Manfroy from Chapters 1–10, the Fenrir reveal, and the Endgame Seliph and Julia scene while Manfroy lives. |
| 123 | 7B | Tailtiu and Tine | Tailtiu's talk with Azelle and Tine or Linda's conversations with Seliph and others in Chapters 7–Endgame. |
| 124 | 7C | Castle seized | Seizure scenes such as Genoa, Hochrhein, Makariy, Madino, Tófa, Fionnuala, Ganesha, Isaach, Sofala, Leonster and Connacht. |
| 125 | 7D | Chapter 6 ending | Chapter 6 closing scene. Another playback variant of the tune used by 118 and 124. |
| 126 | 7E | Belhalla epilogue | Opening audience in Belhalla after the final battle. Another playback variant of 135. |
| 127 | 7F | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 128 | 80 | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 129 | 81 | Altena and Thracia | Chapter 9 first scene, Altena's appearances and talks with Leif, Hannibal or Travant scenes, and subsequent talks with Altena. |
| 130 | 82 | Shannan and the final campaign | Shannan and Patty or Daisy in Chapter 7, Seliph and Hannibal in Chapter 9, and Endgame opening and Friege capture. |
| 131 | 83 | Julius and Ishtar | Scenes involving Julius and Ishtar from Chapter 8 onwards, several Endgame scenes at Belhalla and Velthomer, and Tine or Linda talking with Seliph. |
| 132 | 84 | Julia's theme | Julia's Gen 2 conversations and the Endgame scenes after Manfroy or Julius is gone. |
| 133 | 85 | Thracian advance and the Aed tragedy | Quan and Ethlyn's Chapter 5 fate, Thracia's advance in Chapters 5 and 8–9, the Meath deployment and Endgame Thracian deployment. |
| 134 | 86 | Lewyn's counsel and castle aftermath | Chapter 6 ending dialogue, plus the Aed, Dahna and Thracia capture scenes. |
| 135 | 87 | Seliph and Oifey | Their Chapter 6 and 10 talks, Chapter 6 ending dialogue and Endgame village 2. |
| 136 | 88 | Verdane castle | Verdane, Evans, Genoa and Marpha castle interiors, and Chulainn's recruitment at Evans. |
| 137 | 89 | Silesse castle | Tófa, Seiren, Zaxon, Silesse and Lübeck castle interiors. |
| 138 | 8A | Isaach castle | Tirnanog, Ganesha, Sofala, Isaach and Ribaut castle interiors. |
| 139 | 8B | Aed castle | Fionnuala, Aed and Dahna castle interiors. |
| 140 | 8C | Munster District castle | Leonster, Connacht, Munster, Mergen, Ulster and Orgahil castle interiors. |
| 141 | 8D | Belhalla massacre | Second part of the Chapter 5 ending dialogue. |
| 142 | 8E | Lex and the Brave Axe | Chapter 1 event at the lakeside where Lex receives the Brave Axe. |
| 143 | 8F | Brave Axe discovery sound | Sound effect during the lakeside dialogue in Lex's Chapter 1 event. |
| 144 | 90 | Brave Axe audio command | Audio control command in the same lakeside dialogue. |

## Epilogue audiences and remaining aliases

The country and house audiences depend on which characters survive and who returns home.

| Decimal | Hex | Title | Where it plays |
| ---: | ---: | --- | --- |
| 145 | 91 | Isaach epilogue | Isaach audience. Also plays when Ayra talks to Quan in Chapter 1. |
| 146 | 92 | New Thracia epilogue | New Thracia audience. |
| 147 | 93 | Verdane epilogue | Verdane audience. |
| 148 | 94 | Yngvi epilogue | Yngvi audience. |
| 149 | 95 | Friege epilogue | Friege audience. |
| 150 | 96 | Dozel epilogue | Dozel audience. |
| 151 | 97 | Edda epilogue | Edda audience. |
| 152 | 98 | Velthomer epilogue | Velthomer audience. |
| 153 | 99 | Chalphy epilogue | Chalphy audience. |
| 154 | 9A | Farewell at Belhalla | Final epilogue conversation before the ending sequence. |
| 155 | 9B | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 156 | 9C | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 157 | 9D | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 158 | 9E | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 159 | 9F | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |
| 160 | A0 | Birth of a Holy Knight, unused alias | Same script as 17. No normal request found. |

## Source references

- The current build's 160 scripts start at `$F7:943E`. `song_script` reads the sequence and playback commands. `tables` reads the map, army, opening and battle assignments. The port's replacement hook observes the native slot-0 music requests, including tracks that start directly after an upload. Some sound-only and control IDs in the table use the request slot without starting a replaceable music track. [ROM music layout](kit/ROM_MAP.md#music-v) · [Kit music reader](kit/fe4music.py) · [Native replacement hook](port/src/music_game.c)
- For the exact event, dialogue, code, and sound-test references behind each hex ID, use the disassembly's index. Its sound-test positions are separate from the native request numbers used for filenames. The battle and victory selectors and the final audience script resolve cases where music is assigned conditionally. [Song-script cross-reference](https://github.com/oliverwstein/FireEmblem4Disassembly/blob/ed7ec63318927d4ee0008a230327b328e3d83f27/audio/SONGS.md) · [Sound engine](https://github.com/oliverwstein/FireEmblem4Disassembly/blob/ed7ec63318927d4ee0008a230327b328e3d83f27/docs/reference/sound.md) · [Epilogue events](https://github.com/oliverwstein/FireEmblem4Disassembly/blob/ed7ec63318927d4ee0008a230327b328e3d83f27/events/ChapterFinal/EventChapterFinalEnding.asm)
