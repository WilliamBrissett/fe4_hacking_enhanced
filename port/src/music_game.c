// Native FE4 song cues. The original song script runs when no file can play.
#include "music_game.h"

#include <string.h>
#include "music.h"
#include "snes.h"

enum {
  SONG_ROUTINE = 0x9677, SONG_START = 0x968a, SONG_END = 0x96f0,
  SOUND_ROUTINE = 0x8f6f, SOUND_ENQUEUE = 0x8fd6,
  SONG_ACTIVE = 0x04c6, SOUND_QUEUE = 0x04d8, MUSIC_RESUME = 0x04eb,
  SOUND_STATUS = 0x04f6
};

bool music_game_supported(const uint8_t* rom, int len) {
  // Check the instructions and the continuation that the host intercepts.
  static const uint8_t start[] = { 0x9d, 0xc6, 0x04, 0x29, 0xff, 0x00 };
  static const uint8_t end[] = { 0xae, 0xee, 0x04, 0x48, 0xbd, 0xba, 0x04, 0x9d, 0x10, 0x05 };
  static const uint8_t enqueue[] = { 0x68, 0x9d, 0xd8, 0x04 };
  return len >= SONG_END + (int)sizeof end &&
         !memcmp(rom + SONG_START, start, sizeof start) &&
         !memcmp(rom + SONG_END, end, sizeof end) &&
         !memcmp(rom + SOUND_ENQUEUE - 1, enqueue, sizeof enqueue);
}

bool music_game_interpret(uint32_t pc) {
  // Interpret from the routines' entry points, so a compiled block cannot
  // run straight through a cue that sits in the middle of a block.
  if((pc >> 16) != 0x80) return false;
  uint16_t offset = pc;
  return (offset >= SONG_ROUTINE && offset <= SONG_START) ||
         (offset >= SOUND_ROUTINE && offset <= SOUND_ENQUEUE);
}

static void stop_original_music(uint8_t* ram) {
  if(ram[SOUND_STATUS] & 2) {
    // Same insertion as $80:8FA3. F8 stops music and leaves effects playing.
    unsigned offset = 0;
    while(offset < 6 && (ram[SOUND_QUEUE + offset] || ram[SOUND_QUEUE + offset + 1])) offset += 2;
    ram[SOUND_QUEUE + offset] = 0xf8;
    ram[SOUND_QUEUE + offset + 1] = 0;
  }
  ram[MUSIC_RESUME] = 0;
}

void music_game_step(Cpu* cpu) {
  if(cpu->k != 0x80 || cpu->db != 0x80 || cpu->e || cpu->mf || cpu->xf ||
     cpu->resetWanted || cpu->stopped || cpu->waiting || cpu->intWanted) return;

  if(cpu->pc == SOUND_ENQUEUE) {
    unsigned command = cpu->a & 0xff;
    if(command >= 0xe0 && command <= 0xe2) music_fade();
  } else if(cpu->pc == SONG_START && cpu->x == 0 && music_start(cpu->a & 0xff)) {
    Snes* snes = cpu->mem;
    snes->ram[SONG_ACTIVE] = cpu->a & 0xff;
    snes->ram[SONG_ACTIVE + 1] = cpu->a >> 8;
    stop_original_music(snes->ram);

    // $80:96F0 records the last request, clears the completed script and
    // restores the saved direct-page pointers. A = 0 marks completion.
    cpu->a = 0;
    cpu->z = true;
    cpu->n = false;
    cpu->pc = SONG_END;
  }
}
