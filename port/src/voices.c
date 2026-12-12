#include "voices.h"

#include <stdio.h>
#include <stdlib.h>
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
  EPILOGUE = 12, SHARED = 13,
  CURSOR = 0x18400, CURSOR_MOVE = 0x18428, SHOW_ENEMY_AI = 0x1842c,
  B = 1, SELECT = 4, UP = 16, DOWN = 32, LEFT = 64, RIGHT = 128,
  A = 256, L = 1024, R = 2048
};

static bool supported, enabled, logCues, newLine, skipping, focused;
static uint16_t previousButtons, suppressedButtons;
static char root[1100];
static unsigned messageStart;

typedef struct {
  unsigned chapter, key;
  char kind, folder[48];
} VoiceRoute;

static VoiceRoute* routes;
static size_t routeCount;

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
  messageStart = 0;
}

static void load_routes(void) {
  free(routes);
  routes = NULL;
  routeCount = 0;
  char path[1200];
  snprintf(path, sizeof path, "%s/routes.tsv", root);
  FILE* f = fopen(path, "r");
  if(!f) return;
  size_t capacity = 0;
  char line[256];
  while(fgets(line, sizeof line, f)) {
    VoiceRoute entry = {0};
    if(sscanf(line, "%u %c%x %47s", &entry.chapter, &entry.kind, &entry.key, entry.folder) != 4 ||
       entry.chapter > SHARED || (entry.kind != 'S' && entry.kind != 'T') ||
       entry.folder[0] == '/' ||
       strspn(entry.folder, "abcdefghijklmnopqrstuvwxyz0123456789-ABCDEF/") != strlen(entry.folder)) continue;
    if(routeCount == capacity) {
      size_t next = capacity ? capacity * 2 : 256;
      VoiceRoute* grown = realloc(routes, next * sizeof *routes);
      if(!grown) break;
      routes = grown;
      capacity = next;
    }
    routes[routeCount++] = entry;
  }
  fclose(f);
}

static const VoiceRoute* find_route(unsigned chapter, char kind, unsigned key) {
  for(size_t i = 0; i < routeCount; i++)
    if(routes[i].chapter == chapter && routes[i].kind == kind && routes[i].key == key)
      return &routes[i];
  return NULL;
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
  load_routes();
  return true;
}

bool voices_interpret(uint32_t pc) {
  return supported && (enabled || logCues) &&
    (pc == DIALOGUE_START || pc == DIALOGUE_CHARACTER || pc == DIALOGUE_CONTROL || pc == DIALOGUE_SOUND);
}

static void chapter_folder(char* folder, size_t length, unsigned chapter) {
  if(chapter < EPILOGUE) snprintf(folder, length, "chapter-%02u", chapter);
  else snprintf(folder, length, "%s", chapter == SHARED ? "shared" : "epilogue");
}

static void make_scene_folders(char* path) {
  // The root can be absolute. Only create the components appended to it.
  for(char* p = path + strlen(root) + 1; *p; p++) {
    if(*p == '/') { *p = 0; MKDIR(path); *p = '/'; }
  }
  MKDIR(path);
}

static bool open_clip(const char* folder, const char* scene, unsigned address) {
  static const char* extensions[] = { "ogg", "flac", "wav", "mp3" };
  char path[1240];
  for(unsigned i = 0; i < sizeof extensions / sizeof *extensions; i++) {
    snprintf(path, sizeof path, "%s/%s/%s/%06X.%s", root, folder, scene, address, extensions[i]);
    if(voice_clip_start(path)) return true;
  }
  return false;
}

static void play_line(Snes* s, unsigned address) {
  const uint8_t* ram = s->ram;
  unsigned chapter = word(ram, CHAPTER);
  if(chapter >= EPILOGUE) chapter = EPILOGUE;
  unsigned scene = word(ram, EVENT_ID);
  bool narration = word(ram, MODE) == WORLD_MAP;
  bool numbered = word(ram, EVENT_ACTIVE) && scene < SCENE_COUNT &&
                  pointer(s->cart->rom, SCENE_TABLE + scene * 3) == pointer(ram, EVENT_SCRIPT);
  char folder[20], legacyFolder[20], legacyScene[24], fallback[48];
  chapter_folder(legacyFolder, sizeof legacyFolder, chapter);
  if(narration) snprintf(legacyScene, sizeof legacyScene, "scene-narration");
  else if(numbered) snprintf(legacyScene, sizeof legacyScene, "scene-%03u", scene);
  else snprintf(legacyScene, sizeof legacyScene, "scene-other");

  const VoiceRoute* route = chapter >= 11 ? find_route(EPILOGUE, 'T', address) : NULL;
  if(!route && !narration) route = find_route(chapter, 'T', address);
  if(!route && !narration && numbered) {
    route = find_route(chapter, 'S', scene);
    if(!route && chapter >= 11) route = find_route(EPILOGUE, 'S', scene);
    if(!route) route = find_route(SHARED, 'S', scene);
  }
  if(!route && !narration) route = find_route(SHARED, 'T', address);
  chapter_folder(folder, sizeof folder, route ? route->chapter : chapter);
  if(narration) snprintf(fallback, sizeof fallback, "%s", legacyScene);
  else if(numbered) snprintf(fallback, sizeof fallback, "events/%s", legacyScene);
  else snprintf(fallback, sizeof fallback, "other/dialogue-%06X", messageStart ? messageStart : address);
  const char* sceneFolder = route ? route->folder : fallback;

  voice_clip_stop();
  if(logCues) {
    char scenePath[1200];
    snprintf(scenePath, sizeof scenePath, "%s/%s/%s", root, folder, sceneFolder);
    make_scene_folders(scenePath);
    printf("Voice cue at frame %u: voices/%s/%s/%06X\n", s->frames, folder, sceneFolder, address);
    fflush(stdout);
  }
  if(!enabled || skipping) return;
  if(!open_clip(folder, sceneFolder, address) &&
     (strcmp(folder, legacyFolder) || strcmp(sceneFolder, legacyScene)))
    open_clip(legacyFolder, legacyScene, address);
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
    messageStart = pointer(ram, TEXT_POINTER);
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
