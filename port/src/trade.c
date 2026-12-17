#include <stdio.h>
#include <string.h>
#include "trade.h"
#include "cheats.h"

enum {
  TRADE_FLAG = 0x52B3, CONVOY_FLAG = 0x52B4,
  CONVOY_OPEN = 0x1FD1A, CONVOY_OFFER = 0x1FD1C, SOURCE_ITEM = 0x1FD0E,
  CONVOY_OWNER = 0x1FF, CONVOY_PENDING = 0x1FE, CONVOY_STORE = 4, CONVOY_TAKE = 5,
  SOURCE_UNIT = 0x1FD04, SOURCE_SLOT = 0x1FD06,
  TARGET_UNIT = 0x1FD08, TARGET_SLOT = 0x1FD0A, FACTION_DIRECTORY = 0x2180,
  ITEM_COUNT = 0x3D87, ITEM_TABLE = 0x3D8B, SELECTED = 0x056F, OFFER = 0x1FD14,
  DEPLOYMENT_STATE = 0x438B, DEPLOYMENT_X = 0x441B, DEPLOYMENT_Y = 0x44AB,
  DEPLOYMENT_UNIT = 0x46EB, DEPLOYMENT_SELECTED = 0x0772, CASTLE_SELECTED = 0x089F
};

static unsigned word(const uint8_t* ram, unsigned addr) {
  return ram[addr] | ram[addr + 1] << 8;
}

static void put_word(uint8_t* ram, unsigned addr, unsigned value) {
  ram[addr] = value;
  ram[addr + 1] = value >> 8;
}

static unsigned ram_pointer(const uint8_t* ram, unsigned addr) {
  unsigned bank = ram[addr + 2];
  if(bank != 0x7e && bank != 0x7f) return 0;
  return word(ram, addr) + ((bank - 0x7e) << 16);
}

static unsigned hook_pc(const uint8_t* rom, int len, unsigned offset, unsigned opcode) {
  if(offset + 4 > (unsigned)len || rom[offset] != opcode) return 0;
  unsigned pc = word(rom, offset + 1) | (unsigned)rom[offset + 3] << 16;
  return pc >= 0x700000 && pc < (unsigned)len ? pc : 0;
}

TradeHooks trade_hooks(const uint8_t* rom, int len) {
  TradeHooks hooks = {.labels = -1, .categories = -1};
  unsigned entry = hook_pc(rom, len, 0x00B30D, 0x22);
  if(!entry || entry + 13 > (unsigned)len || memcmp(rom + entry + 2, "FE4TRADE", 8)) return hooks;
  unsigned labels = word(rom, entry + 10) | (unsigned)rom[entry + 12] << 16;
  if(labels < 0x700000 || labels + 8 + 256 * 32 > (unsigned)len || memcmp(rom + labels, "FE4TRADE", 8)) return hooks;
  hooks.mapMenu = hook_pc(rom, len, 0x05E24F, 0x5C);
  hooks.castleMenu = hook_pc(rom, len, 0x0A9860, 0x22);
  hooks.castleInput = hook_pc(rom, len, 0x0A9389, 0x22);
  if(hooks.mapMenu && hooks.castleMenu && hooks.castleInput) {
    hooks.labels = labels + 8;
    unsigned category = hooks.labels + 256 * 32;
    if(category + 8 + 256 <= (unsigned)len && !memcmp(rom + category, "FE4CNVY1", 8))
      hooks.categories = category + 8;
  }
  return hooks;
}

bool trade_expand_convoy(uint8_t* rom, int len, const TradeHooks* hooks) {
  if(hooks->categories < 0) return false;
  unsigned supply = hook_pc(rom, len, 0x07E1B5, 0x5C);
  if(!supply || supply < 0x700080 || supply + 0x100 > (unsigned)len) return false;

  // Older Nordion patches scan only the first 144 copies. Find all three
  // loops together around the Supply hook before extending their bounds.
  static const uint8_t loop[] = {0xE8, 0xE8, 0xE8, 0xE8, 0xE8, 0xE8, 0xE0, 0x60, 0x03, 0x90};
  static const uint8_t back[] = {0xDD, 0xD8, 0xD0};
  unsigned operands[3], count = 0;
  for(unsigned i = supply - 0x80; i + sizeof loop < supply + 0x100; i++) {
    if(memcmp(rom + i, loop, sizeof loop)) continue;
    if(count == 3 || rom[i + sizeof loop] != back[count]) return false;
    operands[count++] = i + 7;
  }
  if(count != 3) return false;
  for(unsigned i = 0; i < count; i++) {
    rom[operands[i]] = (CHEAT_LAST_COPY * 6) & 0xFF;
    rom[operands[i] + 1] = (CHEAT_LAST_COPY * 6) >> 8;
  }
  return true;
}

bool trade_hook_at(const TradeHooks* hooks, uint32_t pc) {
  return hooks->labels >= 0 && (pc == hooks->mapMenu || pc == hooks->castleMenu || pc == hooks->castleInput);
}

static bool player_phase(const uint8_t* ram) {
  unsigned mode = word(ram, 0x0300);
  return (mode == 0x10 || mode == 0x0A) &&
         !word(ram, 0x0D91) && !word(ram, 0x171A) && !word(ram, 0x1882);
}

static bool read_unit(const uint8_t* ram, unsigned handle, TradeUnit* unit) {
  if(handle < 0x2000 || handle > 0xffe0 || ram[handle] > 1) return false;
  unsigned personal = ram_pointer(ram, handle + 1);
  unsigned inventory = ram_pointer(ram, handle + 13);
  if(!personal || personal > 0x1fff0 || !inventory || inventory > 0x1fff0) return false;
  if((word(ram, personal) & 0x0200) || ram[personal + 6] != 0 || ram[personal + 8] == 3) return false;
  unsigned count = ram[inventory + 1];
  if(count > TRADE_SLOTS) return false;
  unit->handle = handle;
  unit->count = count;
  unit->equipped = ram[inventory];
  memcpy(unit->copies, ram + inventory + 5, count);
  return true;
}

static unsigned player_roster(const uint8_t* ram) {
  unsigned list = FACTION_DIRECTORY + word(ram, FACTION_DIRECTORY);
  if(list < FACTION_DIRECTORY + 16 || list > 0x21e0 || ram[list + 4] > TRADE_UNITS ||
     list + 5 + 2 * ram[list + 4] > 0x2243) return 0;
  return list;
}

static bool field_position(const uint8_t* ram, unsigned handle, unsigned personal, bool selected, int* x, int* y) {
  unsigned dep = ram[personal + 4];
  if(dep >= 0x90 || (dep & 1) || word(ram, DEPLOYMENT_UNIT + dep) != handle) return false;
  // The unit choosing an action is temporarily hidden in the deployment table.
  unsigned mask = selected ? 0xA0 : 0xE0;
  if((word(ram, DEPLOYMENT_STATE + dep) & mask) != 0x80) return false;
  *x = word(ram, DEPLOYMENT_X + dep);
  *y = word(ram, DEPLOYMENT_Y + dep);
  return *x < 64 && *y < 64;
}

static bool eligible_pair(const uint8_t* ram, unsigned list, unsigned actor, unsigned partner) {
  if(!list || actor == partner) return false;
  TradeUnit a, b;
  if(!read_unit(ram, actor, &a) || !read_unit(ram, partner, &b)) return false;
  unsigned pa = ram_pointer(ram, actor + 1), pb = ram_pointer(ram, partner + 1);
  bool fieldA = !!(word(ram, pa) & 0x8000), fieldB = !!(word(ram, pb) & 0x8000);
  if(!fieldA && !fieldB) {
    unsigned base = ram[list + 1];
    return base != 0xff && ram[pa + 5] == base && ram[pb + 5] == base;
  }
  int ax, ay, bx, by;
  if(!fieldA || !fieldB || !field_position(ram, actor, pa, true, &ax, &ay) ||
     !field_position(ram, partner, pb, false, &bx, &by)) return false;
  int dx = ax - bx, dy = ay - by;
  return (dx == 0 && (dy == 1 || dy == -1)) || (dy == 0 && (dx == 1 || dx == -1));
}

static bool owns(const uint8_t* ram, unsigned handle, unsigned copy) {
  if(!copy) return false;
  unsigned addr = ITEM_TABLE + 6 * (copy - 1);
  return ram[addr + 2] == 1 && word(ram, addr + 3) == handle;
}

static unsigned unit_id(const uint8_t* ram, const uint8_t* rom, int len, unsigned handle, unsigned field) {
  unsigned ptr = ram_pointer(ram, handle + 7);
  if(ptr && ptr + 4 <= 0x20000) return word(ram, ptr + field);
  unsigned bank = ram[handle + 9], address = word(ram, handle + 7);
  if(bank >= 0xc0) address += (bank - 0xc0) << 16;
  else if(bank >= 0x80 && bank < 0xc0 && address >= 0x8000) address += (bank - 0x80) << 16;
  else return 0xffff;
  return address + 4 <= (unsigned)len ? word(rom, address + field) : 0xffff;
}

static bool convoy_access(const uint8_t* ram, const uint8_t* rom, int len, unsigned actor) {
  if(!(ram[CONVOY_FLAG] & 1) || !player_phase(ram)) return false;
  unsigned list = player_roster(ram);
  TradeUnit u;
  if(!list || !read_unit(ram, actor, &u)) return false;
  unsigned pa = ram_pointer(ram, actor + 1);
  unsigned lordId = word(ram, 0x0D6A) >= 6 ? 25 : 1;  // Seliph or Sigurd
  for(int i = 0; i < ram[list + 4]; i++) {
    unsigned lord = word(ram, list + 5 + i * 2);
    if(!read_unit(ram, lord, &u) || unit_id(ram, rom, len, lord, 0) != lordId) continue;
    unsigned pl = ram_pointer(ram, lord + 1);
    if(word(ram, 0x0300) == 0x0A)
      return !(word(ram, pa) & 0x8000) && !(word(ram, pl) & 0x8000) &&
             ram[pa + 5] == ram[pl + 5] && ram[pa + 5] == word(ram, CASTLE_SELECTED);
    int x, y;
    if(actor == lord) return field_position(ram, lord, pl, true, &x, &y);
    return (word(ram, pa) & 0x8000) && eligible_pair(ram, list, actor, lord);
  }
  return false;
}

void trade_prepare(const TradeHooks* hooks, uint32_t pc, uint8_t* ram, const uint8_t* rom, int len) {
  put_word(ram, OFFER, 0);
  if(hooks->categories >= 0) put_word(ram, CONVOY_OFFER, 0);
  if(!player_phase(ram)) return;
  unsigned list = player_roster(ram);
  if(!list) return;
  unsigned actor = word(ram, SELECTED);
  bool field = pc == hooks->mapMenu;
  if(field) {
    unsigned dep = word(ram, DEPLOYMENT_SELECTED);
    if(dep >= 0x90 || (dep & 1)) return;
    actor = word(ram, DEPLOYMENT_UNIT + dep);
  }
  if(hooks->categories >= 0 && convoy_access(ram, rom, len, actor))
    put_word(ram, CONVOY_OFFER, actor);
  if(!(ram[TRADE_FLAG] & 1)) return;
  if(!field) {
    if(word(ram, CASTLE_SELECTED) != ram[list + 1] || actor < 0x2000 || actor > 0xffe0) return;
    unsigned personal = ram_pointer(ram, actor + 1);
    if(!personal || (word(ram, personal) & 0x8000)) return;
  }
  for(unsigned i = 0; i < ram[list + 4]; i++) {
    unsigned partner = word(ram, list + 5 + 2 * i);
    if(eligible_pair(ram, list, actor, partner)) {
      put_word(ram, OFFER, actor);
      return;
    }
  }
}

static void read_item(TradeView* view, const uint8_t* ram, const uint8_t* rom, int labels, unsigned copy) {
  unsigned addr = ITEM_TABLE + 6 * (copy - 1), id = ram[addr];
  TradeItem* item = &view->items[copy];
  memcpy(item->name, rom + labels + 32 * id, sizeof item->name);
  item->name[sizeof item->name - 1] = 0;
  if(!item->name[0]) snprintf(item->name, sizeof item->name, "Item %u", id);
  item->uses = ram[addr + 1];
}

static void read_inventory(TradeView* view, TradeUnit* unit, const uint8_t* ram, const uint8_t* rom, int labels) {
  for(int j = 0; j < unit->count; j++) {
    unsigned copy = unit->copies[j];
    if(owns(ram, unit->handle, copy)) read_item(view, ram, rom, labels, copy);
    else unit->copies[j] = 0;
  }
}

static void trade_read(TradeView* view, const uint8_t* ram, const uint8_t* rom, int len, int labels) {
  view->count = 0;
  unsigned list = player_roster(ram);
  if(labels < 0 || !list || !(ram[TRADE_FLAG] & 1) || !player_phase(ram)) return;
  // Slot zero is always the actor who selected Trade. The other pane only
  // contains units the actor can reach from this action menu.
  unsigned actor = view->actor;
  if(!read_unit(ram, actor, &view->roster[0])) return;
  for(int i = -1; i < ram[list + 4]; i++) {
    unsigned handle = i < 0 ? actor : word(ram, list + 5 + 2 * i);
    if(i >= 0 && (view->count >= TRADE_UNITS || !eligible_pair(ram, list, actor, handle))) continue;
    TradeUnit* unit = &view->roster[view->count];
    if(!read_unit(ram, handle, unit)) continue;
    cheat_name(rom, len, unit_id(ram, rom, len, handle, 2), unit->name, sizeof unit->name);
    if(!unit->name[0]) snprintf(unit->name, sizeof unit->name, "Unit %d", i < 0 ? 1 : i + 1);
    read_inventory(view, unit, ram, rom, labels);
    view->count++;
  }
  if(!view->open) {
    view->unit[0] = 0;
    view->unit[1] = 1;
    view->slot[0] = view->slot[1] = view->pane = 0;
    view->heldPane = -1;
    view->direction = view->repeat = 0;
    view->error = false;
  }
  if(view->unit[1] >= view->count) view->open = false;
}

static void convoy_read(TradeView* view, const uint8_t* ram, const uint8_t* rom, int len, const TradeHooks* hooks) {
  TradeUnit* unit = &view->roster[0];
  view->open = convoy_access(ram, rom, len, view->actor) && read_unit(ram, view->actor, unit);
  if(!view->open) return;
  cheat_name(rom, len, unit_id(ram, rom, len, view->actor, 2), unit->name, sizeof unit->name);
  read_inventory(view, unit, ram, rom, hooks->labels);
  view->convoyCount = view->convoyTotal = view->convoyPending = 0;
  for(int copy = 1; copy <= ram[ITEM_COUNT]; copy++) {
    unsigned address = ITEM_TABLE + 6 * (copy - 1);
    if(ram[address + 2] != 2) continue;
    unsigned owner = word(ram, address + 3);
    if(owner == CONVOY_PENDING) view->convoyPending++;
    if(owner != CONVOY_OWNER) continue;
    view->convoyTotal++;
    if(view->filter && view->filter != rom[hooks->categories + ram[address]]) continue;
    if(view->convoyCount >= CONVOY_CAPACITY) continue;
    view->convoyCopies[view->convoyCount++] = copy;
    read_item(view, ram, rom, hooks->labels, copy);
  }
  int sizes[2] = { unit->count, view->convoyCount };
  for(int i = 0; i < 2; i++) {
    if(view->slot[i] >= sizes[i]) view->slot[i] = sizes[i] - 1;
    if(view->slot[i] < 0) view->slot[i] = 0;
  }
  int maxTop = view->convoyCount > CONVOY_ROWS ? view->convoyCount - CONVOY_ROWS : 0;
  if(view->convoyTop > maxTop) view->convoyTop = maxTop;
  if(view->slot[1] < view->convoyTop) view->convoyTop = view->slot[1];
  if(view->slot[1] >= view->convoyTop + CONVOY_ROWS)
    view->convoyTop = view->slot[1] - CONVOY_ROWS + 1;
}

static bool trade_submit(const TradeView* view, uint8_t* ram, int side, int slot) {
  if(!player_phase(ram) || word(ram, TRADE_REQUEST) || view->heldPane < 0 || side == view->heldPane ||
     view->unit[0] >= view->count || view->unit[1] >= view->count) return false;
  TradeUnit source, target;
  if(!read_unit(ram, view->roster[view->unit[view->heldPane]].handle, &source) ||
     !read_unit(ram, view->roster[view->unit[side]].handle, &target) ||
     !eligible_pair(ram, player_roster(ram), view->actor, view->roster[view->unit[1]].handle)) return false;
  int held = view->heldSlot;
  if(held < 0 || held >= source.count || slot < 0 || slot > target.count || slot >= TRADE_SLOTS ||
     !owns(ram, source.handle, source.copies[held]) ||
     (slot < target.count && !owns(ram, target.handle, target.copies[slot]))) return false;
  put_word(ram, SOURCE_UNIT, source.handle);
  put_word(ram, SOURCE_SLOT, held + 1);
  put_word(ram, TARGET_UNIT, target.handle);
  put_word(ram, TARGET_SLOT, slot == target.count ? 0 : slot + 1);
  put_word(ram, TRADE_REQUEST, 1);
  return true;
}

enum {
  PAD_B = 1 << 0, PAD_UP = 1 << 4, PAD_DOWN = 1 << 5, PAD_LEFT = 1 << 6,
  PAD_RIGHT = 1 << 7, PAD_A = 1 << 8, PAD_L = 1 << 10, PAD_R = 1 << 11
};

static bool selectable(const TradeView* view, int pane, int slot) {
  const TradeUnit* unit = &view->roster[view->unit[pane]];
  if(slot < 0 || slot >= TRADE_SLOTS) return false;
  if(slot < unit->count) return unit->copies[slot] != 0;
  return slot == unit->count && view->heldPane >= 0 && view->heldPane != pane;
}

static int move_slot(const TradeView* view, int pane, int start, int step) {
  for(int slot = start; slot >= 0 && slot < TRADE_SLOTS; slot += step) {
    if(selectable(view, pane, slot)) return slot;
  }
  return -1;
}

static void focus_pane(TradeView* view, int pane) {
  view->pane = pane;
  if(!selectable(view, pane, view->slot[pane])) view->slot[pane] = move_slot(view, pane, 0, 1);
}

static void cancel_item(TradeView* view) {
  int pane = view->heldPane;
  view->heldPane = -1;
  view->slot[pane] = view->heldSlot;
  focus_pane(view, pane);
}

static void trade_navigate(TradeView* view, uint8_t* ram, unsigned pressed) {
  if(word(ram, TRADE_REQUEST)) return;
  if(pressed) view->error = false;
  if(pressed & PAD_B) {
    if(view->heldPane >= 0) cancel_item(view);
    else view->open = false;
    return;
  }
  // Lock the recipient while an item is picked up, so a shoulder press can't
  // silently redirect the trade to a different ally.
  if(view->count > 2 && view->heldPane < 0 && (pressed & (PAD_L | PAD_R))) {
    int partners = view->count - 1;
    int delta = pressed & PAD_L ? -1 : 1;
    view->unit[1] = 1 + (view->unit[1] - 1 + delta + partners) % partners;
    view->slot[1] = 0;
    focus_pane(view, 1);
    return;
  }
  if(pressed & PAD_LEFT) focus_pane(view, 0);
  else if(pressed & PAD_RIGHT) focus_pane(view, 1);

  int pane = view->pane, slot = view->slot[pane];
  if(pressed & (PAD_UP | PAD_DOWN)) {
    int dir = pressed & PAD_UP ? -1 : 1;
    int next = move_slot(view, pane, slot + dir, dir);
    if(next >= 0) view->slot[pane] = slot = next;
  }
  if(!(pressed & PAD_A) || !selectable(view, pane, slot)) return;
  if(view->heldPane == pane) {
    cancel_item(view);
  } else if(view->heldPane >= 0) {
    view->error = !trade_submit(view, ram, pane, slot);
  } else {
    view->heldPane = pane;
    view->heldSlot = slot;
    focus_pane(view, 1 - pane);
  }
}

static void convoy_navigate(TradeView* view, uint8_t* ram, unsigned pressed) {
  if(word(ram, TRADE_REQUEST)) return;
  if(pressed) view->error = false;
  if(pressed & PAD_B) {
    view->open = false;
    return;
  }
  if(pressed & (PAD_L | PAD_R)) {
    view->filter = (view->filter + CONVOY_FILTERS + ((pressed & PAD_L) ? -1 : 1)) % CONVOY_FILTERS;
    view->slot[1] = view->convoyTop = 0;
    view->pane = 1;
    return;
  }
  if(pressed & PAD_LEFT) view->pane = 0;
  else if(pressed & PAD_RIGHT) view->pane = 1;
  int pane = view->pane;
  TradeUnit* unit = &view->roster[0];
  int count = pane ? view->convoyCount : unit->count;
  int slot = view->slot[pane];
  if((pressed & PAD_UP) && slot > 0) slot--;
  else if((pressed & PAD_DOWN) && slot + 1 < count) slot++;
  view->slot[pane] = slot;
  if(!(pressed & PAD_A) || slot >= count) return;
  if((pane && unit->count == TRADE_SLOTS) ||
     (!pane && (view->convoyTotal >= CONVOY_CAPACITY || !unit->copies[slot]))) {
    view->error = true;
    return;
  }
  put_word(ram, SOURCE_UNIT, view->actor);
  if(pane) put_word(ram, SOURCE_ITEM, view->convoyCopies[slot]);
  else put_word(ram, SOURCE_SLOT, slot + 1);
  put_word(ram, TRADE_REQUEST, pane ? CONVOY_TAKE : CONVOY_STORE);
}

unsigned trade_buttons(TradeView* view, uint8_t* ram, unsigned buttons) {
  view->swallow &= buttons;
  unsigned pressed = buttons & ~view->previous & ~view->swallow;
  view->previous = buttons;
  if(!view->open) return buttons & ~view->swallow;

  // Repeat the vertical direction at game speed. A/B and shoulders only
  // react to a fresh press, including the A used to enter Trade.
  unsigned direction = buttons & ~view->swallow & (PAD_UP | PAD_DOWN);
  if(direction != view->direction) {
    view->direction = direction;
    view->repeat = 16;
  } else if(direction && --view->repeat == 0) {
    pressed |= direction;
    view->repeat = 5;
  }
  if(view->convoy) convoy_navigate(view, ram, pressed);
  else trade_navigate(view, ram, pressed);
  if(!view->open) view->swallow = buttons;
  return 0;
}

void trade_frame(TradeView* view, uint8_t* ram, const uint8_t* rom, int len, const TradeHooks* hooks) {
  unsigned actor = word(ram, TRADE_OPEN);
  unsigned convoyActor = hooks->categories >= 0 ? word(ram, CONVOY_OPEN) : 0;
  if(actor || convoyActor) {
    view->convoy = convoyActor != 0;
    view->actor = convoyActor ? convoyActor : actor;
    put_word(ram, TRADE_OPEN, 0);
    if(convoyActor) put_word(ram, CONVOY_OPEN, 0);
    view->open = false;
    view->swallow = view->previous;
    if(view->convoy) {
      view->pane = 1;
      view->slot[0] = view->slot[1] = view->filter = view->convoyTop = 0;
      view->unit[0] = 0;
      view->heldPane = -1;
      view->direction = view->repeat = 0;
      view->error = false;
      convoy_read(view, ram, rom, len, hooks);
    } else {
      trade_read(view, ram, rom, len, hooks->labels);
      view->open = view->count >= 2;
    }
  } else if(view->open) {
    if(view->convoy) convoy_read(view, ram, rom, len, hooks);
    else trade_read(view, ram, rom, len, hooks->labels);
    if(!view->open || (!view->convoy && view->count < 2)) {
      view->open = false;
      view->swallow = view->previous;
    }
  }
  unsigned result = word(ram, TRADE_REQUEST);
  if(result == 2 || result == 3) {
    put_word(ram, TRADE_REQUEST, 0);
    if(result == 2) view->heldPane = -1;
    view->error = result != 2;
  }
  if(view->open && !view->convoy) focus_pane(view, view->pane);
}
