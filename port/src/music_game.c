// Native FE4 song cues. Keep the sound scripts running so they load the
// samples and instrument settings used by both the score and sound effects.
#include "music_game.h"

#include <string.h>
#include "music.h"
#include "snes.h"

enum {
  SONG_ROUTINE = 0x9677, SONG_START = 0x968a, SONG_END = 0x96f0,
  SOUND_ROUTINE = 0x8f6f, SOUND_ENQUEUE = 0x8fd6, UPLOAD_DONE = 0x992d,
  SONG_REQUEST = 0x04ba, SONG_LAST = 0x0510, SONG_SLOT = 0x04ee,
  SOUND_QUEUE = 0x04d8, MUSIC_RESUME = 0x04eb, SOUND_STATUS = 0x04f6,
  UPLOAD_REQUEST = 0x04fa
};
static unsigned upload_song;

void music_game_reset(void) { upload_song = 0; }

bool music_game_supported(const uint8_t* rom, int len) {
  static const uint8_t start[] = { 0x9d, 0xc6, 0x04, 0x29, 0xff, 0x00 };
  static const uint8_t end[] = { 0xae, 0xee, 0x04, 0x48, 0xbd, 0xba, 0x04, 0x9d, 0x10, 0x05 };
  static const uint8_t enqueue[] = { 0x68, 0x9d, 0xd8, 0x04 };
  static const uint8_t uploaded[] = { 0x22, 0xb3, 0x91, 0x80, 0x9c, 0xfa, 0x04 };
  return len >= UPLOAD_DONE + 3 &&
         !memcmp(rom + SONG_START, start, sizeof start) &&
         !memcmp(rom + SONG_END, end, sizeof end) &&
         !memcmp(rom + SOUND_ENQUEUE - 1, enqueue, sizeof enqueue) &&
         !memcmp(rom + UPLOAD_DONE - 4, uploaded, sizeof uploaded);
}

bool music_game_interpret(uint32_t pc) {
  // Interpret from the routines' entry points, so a compiled block cannot
  // run straight through a cue that sits in the middle of a block.
  if((pc >> 16) != 0x80) return false;
  uint16_t offset = pc;
  return (offset >= SONG_ROUTINE && offset <= SONG_START) ||
         (offset >= SOUND_ROUTINE && offset <= SOUND_ENQUEUE) ||
         offset == SONG_END || offset == UPLOAD_DONE;
}

static void queue_music_stop(uint8_t* ram) {
  // The SPC may start a song after an upload even before its status comes back.
  unsigned offset = 0;
  while(offset < 6 && (ram[SOUND_QUEUE + offset] || ram[SOUND_QUEUE + offset + 1])) offset += 2;
  ram[SOUND_QUEUE + offset] = 0xf8;
  ram[SOUND_QUEUE + offset + 1] = 0;
}

static void handle_command(Cpu* cpu, uint8_t* ram) {
  unsigned command = cpu->a & 0xff;
  if(command >= 0xe0 && command <= 0xe2) {
    music_fade();
    return;
  }

  unsigned song = ram[SONG_REQUEST];
  bool map = (command >= 0xcb && command <= 0xcd) || command == 0xf1;
  if(!song || ram[SONG_SLOT] || (!map && (command < 0xc8 || command > 0xca))) return;
  if(!music_start(song, map)) return;

  ram[MUSIC_RESUME] = 0;
  // Swap just the music start for a music-only stop. Preserve the original
  // accumulator and flags across the intercepted STA by writing its result.
  if(ram[SOUND_STATUS] & 2) {
    ram[SOUND_QUEUE + cpu->x] = 0xf8;
    ram[SOUND_QUEUE + cpu->x + 1] = 0;
  }
  cpu->pc = SOUND_ENQUEUE + 3;
}

void music_game_step(Cpu* cpu) {
  if(cpu->k != 0x80 || cpu->db != 0x80 || cpu->e || cpu->mf || cpu->xf ||
     cpu->resetWanted || cpu->stopped || cpu->waiting || cpu->intWanted) return;
  Snes* snes = cpu->mem;
  uint8_t* ram = snes->ram;

  if(cpu->pc == SOUND_ENQUEUE) {
    handle_command(cpu, ram);
  } else if(cpu->pc == SONG_START && cpu->x == 0) {
    upload_song = 0;
    music_note_request(cpu->a & 0xff);
  } else if(cpu->pc == SONG_END && ram[SONG_SLOT] == 0 && ram[SONG_REQUEST] &&
            (ram[UPLOAD_REQUEST] || ram[UPLOAD_REQUEST + 1])) {
    // Some cues, including the opening and title, end with an upload that
    // starts the song on the SPC without a separate play command.
    upload_song = ram[SONG_REQUEST];
  } else if(cpu->pc == UPLOAD_DONE && upload_song && !ram[SONG_REQUEST]) {
    unsigned song = upload_song;
    upload_song = 0;
    if(song == ram[SONG_LAST] && music_start(song, 0)) {
      ram[MUSIC_RESUME] = 0;
      queue_music_stop(ram);
    }
  }
}
