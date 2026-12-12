#include "voices.h"

#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <direct.h>
#define MKDIR(p) _mkdir(p)
#else
#include <sys/stat.h>
#define MKDIR(p) mkdir(p, 0755)
#endif

#include "cart.h"
#include "cpu.h"
#include "music.h"

enum {
  DIALOGUE_START = 0x918127, DIALOGUE_CHARACTER = 0x9183e2, DIALOGUE_CONTROL = 0x918a01,
  DIALOGUE_SOUND = 0x9189b4, DIALOGUE_SOUND_RETURN = 0x8a00,
  DIALOGUE_STATUS = 0x1882, DIALOGUE_ENABLED = 1,
  TEXT_POINTER = 0x24, ACTIVE_TEXT_POINTER = 0x186a,
  MODE = 0x0300, STEP = 0x0304, OPTIONS = 0x29, WORLD_MAP = 0x0d,
  CHAPTER = 0x0d6a, EVENT_ACTIVE = 0x171a, EVENT_ID = 0x1732, EVENT_SCRIPT = 0x1738,
  SCENE_TABLE = 0xfe8bf, SCENE_COUNT = 562,
  CURSOR = 0x18400, CURSOR_MOVE = 0x18428, SHOW_ENEMY_AI = 0x1842c,
  B = 1, SELECT = 4, UP = 16, DOWN = 32, LEFT = 64, RIGHT = 128,
  A = 256, L = 1024, R = 2048
};

static bool supported, enabled, logCues, newLine, skipping, focused;
static uint16_t previousButtons, suppressedButtons;
static char root[1100];

static unsigned word(const uint8_t* ram, unsigned at) {
  return ram[at] | (unsigned)ram[at + 1] << 8;
}

static unsigned pointer(const uint8_t* ram, unsigned at) {
  return word(ram, at) | (unsigned)ram[at + 2] << 16;
}

void voices_reset(void) {
  voice_clip_stop();
  newLine = false;
  skipping = false;
  focused = false;
  previousButtons = suppressedButtons = 0;
}

bool voices_init(const uint8_t* rom, int len, const char* directory, bool log, bool on) {
  static const struct { unsigned offset; uint8_t bytes[5]; } signatures[] = {
    { 0x118127, { 0x08, 0x8d, 0xd0, 0x18, 0xa5 } },
    { 0x1183e2, { 0xad, 0x53, 0x17, 0xf0, 0x08 } },
    { 0x118a01, { 0xc9, 0x00, 0x00, 0xd0, 0x0a } },
    { 0x1189b4, { 0xad, 0x8a, 0x18, 0xc9, 0xff } },
    { 0x09eb5e, { 0x22, 0xbd, 0xa4, 0x80, 0x02 } }, // $89:EB5E
    { 0x119971, { 0x07, 0x06, 0x06, 0x06, 0x05 } }, // Latin font widths
  };
  voices_reset();
  supported = false;
  for(unsigned i = 0; i < sizeof signatures / sizeof *signatures; i++) {
    unsigned at = signatures[i].offset;
    if(at + 5 > (unsigned)len || memcmp(rom + at, signatures[i].bytes, 5)) return false;
  }
  if(len < 0x12a000 || rom[0x118a00] != 0x60) return false;
  supported = true;
  enabled = on;
  logCues = log;
  snprintf(root, sizeof root, "%s", directory);
  if(logCues) MKDIR(root);
  return true;
}

bool voices_interpret(uint32_t pc) {
  return supported && (enabled || logCues) &&
    (pc == DIALOGUE_START || pc == DIALOGUE_CHARACTER || pc == DIALOGUE_CONTROL || pc == DIALOGUE_SOUND);
}

static void play_line(Snes* s, unsigned address) {
  const uint8_t* ram = s->ram;
  unsigned chapter = word(ram, CHAPTER);
  unsigned scene = word(ram, EVENT_ID);
  char folder[20], sceneFolder[24];
  if(chapter < 12) snprintf(folder, sizeof folder, "chapter-%02u", chapter);
  else snprintf(folder, sizeof folder, "epilogue");
  if(word(ram, MODE) == WORLD_MAP) snprintf(sceneFolder, sizeof sceneFolder, "scene-narration");
  else if(word(ram, EVENT_ACTIVE) && scene < SCENE_COUNT &&
          pointer(s->cart->rom, SCENE_TABLE + scene * 3) == pointer(ram, EVENT_SCRIPT))
    snprintf(sceneFolder, sizeof sceneFolder, "scene-%03u", scene);
  else snprintf(sceneFolder, sizeof sceneFolder, "scene-other");

  voice_clip_stop();
  char scenePath[1160];
  snprintf(scenePath, sizeof scenePath, "%s/%s/%s", root, folder, sceneFolder);
  if(logCues) {
    char chapterPath[1120];
    snprintf(chapterPath, sizeof chapterPath, "%s/%s", root, folder);
    MKDIR(chapterPath);
    MKDIR(scenePath);
    printf("Voice cue at frame %u: voices/%s/%s/%06X\n", s->frames, folder, sceneFolder, address);
    fflush(stdout);
  }
  if(!enabled || skipping) return;
  static const char* extensions[] = { "ogg", "flac", "wav", "mp3" };
  char path[1200];
  for(unsigned i = 0; i < sizeof extensions / sizeof *extensions; i++) {
    snprintf(path, sizeof path, "%s/%06X.%s", scenePath, address, extensions[i]);
    if(voice_clip_start(path)) break;
  }
}

void voices_step(Cpu* cpu) {
  const unsigned pc = (unsigned)cpu->k << 16 | cpu->pc;
  if(!voices_interpret(pc) || cpu->e || cpu->mf || cpu->xf || cpu->intWanted ||
     cpu->resetWanted || cpu->stopped || cpu->waiting) return;
  if(pc == DIALOGUE_SOUND) {
    if(enabled) cpu->pc = DIALOGUE_SOUND_RETURN;
    return;
  }
  Snes* s = cpu->mem;
  const uint8_t* ram = s->ram;
  if(pc == DIALOGUE_START) {
    voice_clip_stop();
    newLine = true;
  } else if(pc == DIALOGUE_CONTROL) {
    // Normal line wraps stay in the same clip. A new speaker, page or
    // wait-for-input starts a new cue at the next printed glyph.
    unsigned cmd = cpu->a & 0xff;
    if(cmd == 0) {
      unsigned ptr = pointer(ram, TEXT_POINTER) + 1;
      cmd = cart_read(s->cart, ptr >> 16, ptr & 0xffff);
      if(cmd == 0x21 || cmd == 0x29 || cmd == 0x3c || cmd == 0x3f) newLine = true;
    } else if(cmd == 5 || cmd == 6 || cmd == 7 || cmd == 8) newLine = true;
  } else if(newLine && (cpu->a & 0xff) < 0xa6) {
    unsigned ptr = pointer(ram, ACTIVE_TEXT_POINTER);
    if(ptr) {
      newLine = false;
      play_line(s, ptr);
    }
  }
}

void voices_before_frame(bool skip) {
  skipping = skip;
  if(skipping) voice_clip_stop();
}

void voices_after_frame(const uint8_t* ram) {
  if(!(word(ram, DIALOGUE_STATUS) & DIALOGUE_ENABLED)) {
    voice_clip_stop();
    newLine = false;
  }
}

bool voices_options_visible(const uint8_t* ram) {
  return supported && word(ram, MODE) == OPTIONS && word(ram, STEP) == 0;
}

bool voices_options_focused(void) { return focused; }

uint16_t voices_options_input(const uint8_t* ram, uint16_t buttons, int* setting) {
  unsigned pressed = buttons & ~previousButtons;
  previousButtons = buttons;
  suppressedButtons &= buttons;
  if(!voices_options_visible(ram)) focused = false;
  else if(focused) {
    if(pressed & (UP | A | B | SELECT)) focused = false;
    else if(pressed & (LEFT | RIGHT | L | R)) {
      *setting = (pressed & (RIGHT | R)) != 0;
      enabled = *setting;
      if(!enabled) voice_clip_stop();
    }
    suppressedButtons |= buttons;
  } else if((pressed & SELECT) || ((pressed & DOWN) && !word(ram, CURSOR_MOVE) &&
                                   word(ram, CURSOR) == 7u + (word(ram, SHOW_ENEMY_AI) != 0))) {
    focused = true;
    suppressedButtons |= buttons;
  }
  return buttons & ~suppressedButtons;
}
