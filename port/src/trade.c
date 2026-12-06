#include <stdio.h>
#include <string.h>
#include "trade.h"
#include "cheats.h"

enum {
  TRADE_FLAG = 0x52B3, SOURCE_UNIT = 0x1FD04, SOURCE_SLOT = 0x1FD06,
  TARGET_UNIT = 0x1FD08, TARGET_SLOT = 0x1FD0A, FACTION_DIRECTORY = 0x2180,
  ITEM_TABLE = 0x3D8B, SELECTED = 0x056F, OFFER = 0x1FD14,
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
  TradeHooks hooks = {.labels = -1};
  unsigned entry = hook_pc(rom, len, 0x00B30D, 0x22);
  if(!entry || entry + 13 > (unsigned)len || memcmp(rom + entry + 2, "FE4TRADE", 8)) return hooks;
  unsigned labels = word(rom, entry + 10) | (unsigned)rom[entry + 12] << 16;
  if(labels < 0x700000 || labels + 8 + 256 * 32 > (unsigned)len || memcmp(rom + labels, "FE4TRADE", 8)) return hooks;
  hooks.mapMenu = hook_pc(rom, len, 0x05E24F, 0x5C);
  hooks.castleMenu = hook_pc(rom, len, 0x0A9860, 0x22);
  hooks.castleInput = hook_pc(rom, len, 0x0A9389, 0x22);
  if(hooks.mapMenu && hooks.castleMenu && hooks.castleInput) hooks.labels = labels + 8;
  return hooks;
}

bool trade_hook_at(const TradeHooks* hooks, uint32_t pc) {
  return hooks->labels >= 0 && (pc == hooks->mapMenu || pc == hooks->castleMenu || pc == hooks->castleInput);
}

static bool player_phase(const uint8_t* ram) {
  unsigned mode = word(ram, 0x0300);
  return (ram[TRADE_FLAG] & 1) && (mode == 0x10 || mode == 0x0A) &&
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

void trade_prepare(const TradeHooks* hooks, uint32_t pc, uint8_t* ram) {
  put_word(ram, OFFER, 0);
  if(!player_phase(ram)) return;
  unsigned list = player_roster(ram);
  if(!list) return;
  unsigned actor = word(ram, SELECTED);
  if(pc == hooks->mapMenu) {
    unsigned dep = word(ram, DEPLOYMENT_SELECTED);
    if(dep >= 0x90 || (dep & 1)) return;
    actor = word(ram, DEPLOYMENT_UNIT + dep);
  } else {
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

static bool owns(const uint8_t* ram, unsigned handle, unsigned copy) {
  if(!copy) return false;
  unsigned addr = ITEM_TABLE + 6 * (copy - 1);
  return ram[addr + 2] == 1 && word(ram, addr + 3) == handle;
}

static unsigned unit_name_id(const uint8_t* ram, const uint8_t* rom, int len, unsigned handle) {
  unsigned ptr = ram_pointer(ram, handle + 7);
  if(ptr && ptr + 4 <= 0x20000) return word(ram, ptr + 2);
  unsigned bank = ram[handle + 9], address = word(ram, handle + 7);
  if(bank >= 0xc0) address += (bank - 0xc0) << 16;
  else if(bank >= 0x80 && bank < 0xc0 && address >= 0x8000) address += (bank - 0x80) << 16;
  else return 0xffff;
  return address + 4 <= (unsigned)len ? word(rom, address + 2) : 0xffff;
}

void trade_read(TradeView* view, const uint8_t* ram, const uint8_t* rom, int len, int labels) {
  view->count = 0;
  unsigned list = player_roster(ram);
  if(labels < 0 || !list || !player_phase(ram)) return;
  // Slot zero is always the actor who selected Trade. The other pane only
  // contains units the actor can reach from this action menu.
  unsigned actor = view->actor;
  if(!read_unit(ram, actor, &view->roster[0])) return;
  for(int i = -1; i < ram[list + 4]; i++) {
    unsigned handle = i < 0 ? actor : word(ram, list + 5 + 2 * i);
    if(i >= 0 && (view->count >= TRADE_UNITS || !eligible_pair(ram, list, actor, handle))) continue;
    TradeUnit* unit = &view->roster[view->count];
    if(!read_unit(ram, handle, unit)) continue;
    cheat_name(rom, len, unit_name_id(ram, rom, len, handle), unit->name, sizeof unit->name);
    if(!unit->name[0]) snprintf(unit->name, sizeof unit->name, "Unit %d", i < 0 ? 1 : i + 1);
    for(int j = 0; j < unit->count; j++) {
      unsigned copy = unit->copies[j];
      if(!owns(ram, handle, copy)) { unit->copies[j] = 0; continue; }
      unsigned addr = ITEM_TABLE + 6 * (copy - 1), id = ram[addr];
      TradeItem* item = &view->items[copy];
      memcpy(item->name, rom + labels + 32 * id, sizeof item->name);
      item->name[sizeof item->name - 1] = 0;
      if(!item->name[0]) snprintf(item->name, sizeof item->name, "Item %u", id);
      item->uses = ram[addr + 1];
    }
    view->count++;
  }
  if(!view->open) {
    view->unit[0] = 0;
    view->unit[1] = 1;
    view->slot[0] = view->slot[1] = view->pane = 0;
    view->heldPane = -1;
  }
  if(view->unit[1] >= view->count) view->open = false;
}

bool trade_submit(const TradeView* view, uint8_t* ram, int side, int slot) {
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
