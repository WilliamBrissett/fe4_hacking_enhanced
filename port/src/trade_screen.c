// Draw the trade inventory in the game's 256x224 picture, before video scaling.
#include <stdio.h>
#include "trade.h"
#include "voices.h"

enum {
  PANEL_DARK = 0x11192B, PANEL_BLUE = 0x243C60, PANEL_LIGHT = 0x375E89,
  GOLD_DARK = 0x76512B, GOLD = 0xE3B970,
  // Dialogue BG3 palette 0 uses white strokes and a dark blue outline.
  DIALOGUE_WHITE = 0xFFFFFF, DIALOGUE_OUTLINE = 0x081018,
  // The Project Naga dialogue font, read by the in-game renderer at $51:007C.
  FONT_TILES = 0x128000, FONT_WIDTHS = 0x119971
};

typedef struct {
  uint32_t* pixels;
  int stride, scale;
  const uint8_t* rom;
} TradeScreen;

static void fill(const TradeScreen* screen, int x, int y, int w, int h, uint32_t color) {
  color |= 0xff000000;
  for(int row = y * screen->scale; row < (y + h) * screen->scale; row++) {
    uint32_t* line = screen->pixels + row * screen->stride;
    for(int col = x * screen->scale; col < (x + w) * screen->scale; col++) line[col] = color;
  }
}

static int glyph(const unsigned char** text) {
  unsigned c = *(*text)++;
  if(c >= 'A' && c <= 'Z') return 0x10 + c - 'A';
  if(c >= 'a' && c <= 'z') return 0x2a + c - 'a';
  if(c >= '0' && c <= '9') return 0x50 + c - '0';
  switch(c) {
    case ' ': return 0xbf;
    case '.': return 0x44;
    case ',': return 0x45;
    case '!': return 0x47;
    case '\'': return 0x48;
    case '-': return 0x49;
    case ':': return 0x4c;
    case 0xc3: {
      // Naga's Latin accents also used by kit/fe4lib.py.
      static const uint8_t accents[64] = {
        [0x01] = 0x6b, [0x09] = 0x73, [0x21] = 0x89, [0x29] = 0x91,
        [0x2d] = 0x95, [0x30] = 0x98, [0x33] = 0x9b, [0x36] = 0x9e, [0x3c] = 0xa3
      };
      unsigned tail = **text;
      if(tail >= 0x80 && tail < 0xc0) {
        (*text)++;
        if(accents[tail - 0x80]) return accents[tail - 0x80];
      }
      break;
    }
  }
  while((**text & 0xc0) == 0x80) (*text)++;
  return 0x46;
}

static void text(const TradeScreen* screen, const char* string, int x, int y, int edge) {
  const unsigned char* p = (const unsigned char*)string;
  while(*p) {
    int index = glyph(&p) - 0x10;
    int width = screen->rom[FONT_WIDTHS + index];
    if(width > 16 || x + width > edge) break;
    const uint8_t* bits = screen->rom + FONT_TILES + (index / 8) * 0x200 + (index % 8) * 32;
    for(int row = 2; row < 16; row++) {
      for(int col = 0; col < width; col++) {
        const uint8_t* planes = bits + 0x100 * (row / 8) + 16 * (col / 8) + 2 * (row % 8);
        unsigned mask = 0x80 >> (col % 8);
        if(planes[1] & mask)
          fill(screen, x + col, y + row - 2, 1, 1, planes[0] & mask ? DIALOGUE_OUTLINE : DIALOGUE_WHITE);
      }
    }
    x += width;
  }
}

static void cursor(const TradeScreen* screen, int x, int y) {
  for(int row = 0; row < 7; row++) {
    int w = row < 4 ? row + 1 : 7 - row;
    fill(screen, x, y + row, w, 1, GOLD);
  }
}

static void inventory(const TradeScreen* screen, const TradeView* view, int pane, int x) {
  const TradeUnit* unit = &view->roster[view->unit[pane]];
  bool active = view->pane == pane;
  fill(screen, x, 52, 106, 16, active ? PANEL_LIGHT : PANEL_BLUE);
  text(screen, unit->name, x + 5, 53, x + 78);
  text(screen, "Uses", x + 81, 53, x + 106);
  for(int slot = 0; slot < TRADE_SLOTS; slot++) {
    int y = 70 + slot * 15;
    bool held = view->heldPane == pane && view->heldSlot == slot;
    bool focused = active && view->slot[pane] == slot;
    fill(screen, x, y, 106, 14, focused ? PANEL_LIGHT : PANEL_BLUE);
    if(held) fill(screen, x, y, 1, 14, GOLD);
    if(focused) cursor(screen, x + 3, y + 3);
    unsigned copy = slot < unit->count ? unit->copies[slot] : 0;
    if(copy) {
      const TradeItem* item = &view->items[copy];
      text(screen, item->name, x + 11, y, x + 78);
      if(unit->equipped & (0x80 >> slot)) text(screen, "E", x + 80, y, x + 85);
      char uses[4];
      snprintf(uses, sizeof uses, "%u", item->uses);
      text(screen, uses, x + 89, y, x + 106);
    } else if(slot == unit->count) {
      if(view->heldPane >= 0 && view->heldPane != pane)
        text(screen, "Empty slot", x + 11, y, x + 78);
      else if(!slot)
        text(screen, "No items", x + 11, y, x + 78);
    }
  }
}

static void convoy(const TradeScreen* screen, const TradeView* view) {
  static const char* filters[] = {
    "All", "Swords", "Lances", "Axes", "Bows", "Staves", "Fire", "Thunder",
    "Wind", "Light", "Dark", "Rings", "Items"
  };
  char capacity[24];
  snprintf(capacity, sizeof capacity, "%d of %d", view->convoyTotal, CONVOY_CAPACITY);
  text(screen, "Convoy", 25, 34, 108);
  text(screen, capacity, 118, 34, 224);
  fill(screen, 131, 52, 106, 16, view->pane ? PANEL_LIGHT : PANEL_BLUE);
  text(screen, filters[view->filter], 136, 53, 213);
  text(screen, "Uses", 212, 53, 237);
  for(int row = 0; row < CONVOY_ROWS; row++) {
    int slot = view->convoyTop + row;
    int y = 70 + row * 15;
    bool selected = view->pane && view->slot[1] == slot;
    fill(screen, 131, y, 106, 14, selected ? PANEL_LIGHT : PANEL_BLUE);
    if(selected) cursor(screen, 134, y + 3);
    if(slot < view->convoyCount) {
      const TradeItem* item = &view->items[view->convoyCopies[slot]];
      text(screen, item->name, 142, y, 209);
      char uses[4];
      snprintf(uses, sizeof uses, "%u", item->uses);
      text(screen, uses, 220, y, 235);
    } else if(!row) {
      text(screen, "No items", 142, y, 213);
    }
  }
  if(view->convoyCount > CONVOY_ROWS) {
    int height = (104 * CONVOY_ROWS) / view->convoyCount;
    int offset = ((104 - height) * view->convoyTop) / (view->convoyCount - CONVOY_ROWS);
    fill(screen, 238, 70, 1, 104, GOLD_DARK);
    fill(screen, 237, 70 + offset, 2, height, GOLD);
  }

  fill(screen, 19, 176, 218, 1, GOLD_DARK);
  if(view->error) {
    const TradeUnit* actor = &view->roster[view->unit[0]];
    const char* message = "No item selected.";
    if(view->pane && actor->count == TRADE_SLOTS) message = "Inventory is full.";
    else if(!view->pane && view->convoyTotal == CONVOY_CAPACITY) message = "Convoy is full.";
    text(screen, message, 25, 179, 231);
  } else {
    text(screen, view->pane ? "A: Take" : "A: Store", 25, 179, 89);
    text(screen, "B: Back", 90, 179, 155);
    text(screen, "L or R: Filter", 157, 179, 236);
    if(view->convoyPending) {
      char pending[24];
      snprintf(pending, sizeof pending, "%d waiting", view->convoyPending);
      text(screen, pending, 171, 34, 236);
    }
  }
}

void trade_draw(const TradeView* view, const uint8_t* rom, uint32_t* pixels, int stride, int scale) {
  if(!view->open) return;
  // Both aspect modes use the central 256 pixels for menus. The original game
  // frame is doubled by LakeSnes in standard view and 1x in widescreen.
  TradeScreen screen = { pixels + (stride - 256 * scale) / 2, stride, scale, rom };
  fill(&screen, 16, 30, 228, 168, PANEL_DARK);
  fill(&screen, 14, 28, 228, 168, GOLD_DARK);
  fill(&screen, 15, 29, 226, 166, GOLD);
  fill(&screen, 17, 31, 222, 162, PANEL_DARK);
  fill(&screen, 19, 33, 218, 17, PANEL_BLUE);
  inventory(&screen, view, 0, 19);
  if(view->convoy) {
    convoy(&screen, view);
    return;
  }
  text(&screen, "Trade", 25, 34, 108);
  inventory(&screen, view, 1, 131);
  fill(&screen, 19, 176, 218, 1, GOLD_DARK);
  if(view->error) text(&screen, "Cannot trade those items.", 25, 179, 231);
  else if(view->heldPane >= 0) {
    text(&screen, "A: Confirm", 25, 179, 111);
    text(&screen, "B: Cancel", 112, 179, 231);
  } else {
    text(&screen, "A: Select", 25, 179, 86);
    text(&screen, "B: Back", 87, 179, 146);
    if(view->count > 2) text(&screen, "L or R: Change ally", 147, 179, 236);
  }
}

void voices_options_draw(const uint8_t* rom, uint32_t* pixels, int stride, int scale, bool enabled) {
  TradeScreen screen = { pixels + (stride - 256 * scale) / 2, stride, scale, rom };
  bool focused = voices_options_focused();
  // Reuse the right header so every native setting can show its full help text.
  fill(&screen, 159, 8, 89, 16, focused ? PANEL_LIGHT : PANEL_BLUE);
  if(focused) cursor(&screen, 162, 13);
  text(&screen, "Voice Acting", 167, 10, 227);
  text(&screen, enabled ? "On" : "Off", 230, 10, 248);
  if(focused) {
    fill(&screen, 159, 33, 89, 119, PANEL_DARK);
    text(&screen, "Left or Right", 165, 36, 246);
    text(&screen, "Mutes typing", 165, 60, 246);
    text(&screen, "sounds when On.", 165, 76, 246);
    text(&screen, "Up to go back", 165, 128, 246);
  }
}
