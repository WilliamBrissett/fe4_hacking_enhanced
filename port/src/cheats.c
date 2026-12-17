// Cheats: read and change the player's units in the game's RAM.
//
// Units (found for the port; see the project notes):
//   $7E:2180  directory: 8 words, offsets from $2180 to each army's unit list (army slot 0 = the player)
//   list      +0 army id, +1 ?, +2/+3 relations, +4 count, +5 handles (words, bank $7E)
//   handle    +0 type (0/2 named, 1 child, 3 generic), +1 ptr24 unit object, +4 ptr24 unit data, +7 ptr24 record+13 (ROM)
//   object    +0D current HP
//   data      +0 max HP, +1..+7 Str Mag Skl Spd Def Res Lck, +8 class, +9 level, +0A authority,
//             +0B gold (word, the game caps it at 50,000), +0D EXP
//   $056F     handle of the unit the cursor was last on
// Names: the record's name ID (record+15) indexes 16-byte slots at file 0x500000, text at +8.
#include <stdio.h>
#include <string.h>
#include "cheats.h"

// Global Gold shares the ROM patch's saved event-flag bytes.
enum { GOLD_LOW = 0x52AE, GOLD_HIGH = 0x52B0, GLOBAL_GOLD = 0x52B2 };

static uint32_t w16(const uint8_t* r, uint32_t a) { return r[a] | r[a + 1] << 8; }

// RAM offset of a 24-bit pointer in banks $7E/$7F, or 0 if it isn't one
static uint32_t ram_ptr(const uint8_t* r, uint32_t a) {
  uint8_t bank = r[a + 2];
  if(bank != 0x7E && bank != 0x7F) return 0;
  return (uint32_t)(bank - 0x7E) * 0x10000 + w16(r, a);
}

static int handle_ok(const uint8_t* r, uint32_t h) {
  if(h < 0x2000 || h > 0xFFE0) return 0;
  uint8_t t = r[h];
  if(t > 3) return 0;
  uint32_t o = ram_ptr(r, h + 1), d = ram_ptr(r, h + 4);
  if(!o || o + 0x20 > 0x20000) return 0;
  if(t != 3 && (!d || d + 0x10 > 0x20000)) return 0;
  return 1;
}

static void decode_name(const uint8_t* text, int len, char* out, int n) {
  // Project Naga's accented name codes, shared with kit/fe4lib.py.
  static const uint8_t accentTail[256] = {
    [0x6B] = 0x81, [0x73] = 0x89, [0x89] = 0xA1, [0x91] = 0xA9,
    [0x95] = 0xAD, [0x98] = 0xB0, [0x9B] = 0xB3, [0x9E] = 0xB6, [0xA3] = 0xBC,
  };
  if(n <= 0) return;
  out[0] = 0;
  int k = 0;
  for(int i = 0; i < len && k < n - 1; i++) {
    uint8_t b = text[i]; char c;
    if(b == 0x00 || b == 0x01) break;
    if(b >= 0x10 && b <= 0x29) c = 'A' + b - 0x10;
    else if(b >= 0x2A && b <= 0x43) c = 'a' + b - 0x2A;
    else if(b == 0xBF) c = ' ';
    else if(b == 0x48) c = '\'';
    else if(b == 0x49) c = '-';
    else if(b == 0x44) c = '.';
    else if(accentTail[b]) {
      if(k + 2 >= n) break;
      out[k++] = (char)0xC3;
      out[k++] = (char)accentTail[b];
      continue;
    }
    else break;
    out[k++] = c;
  }
  out[k] = 0;
  while(k && out[k - 1] == ' ') out[--k] = 0;
}

void cheat_name(const uint8_t* rom, int romLen, uint32_t nid, char* out, int n) {
  if(n <= 0) return;
  out[0] = 0;
  uint32_t a = 0x500000 + 16 * nid + 8;
  if(nid <= 575 && a + 8 <= (uint32_t)romLen) decode_name(rom + a, 8, out, n);
}

static int unit_info(const uint8_t* r, const uint8_t* rom, int romLen, uint32_t h, CheatUnit* u) {
  memset(u, 0, sizeof *u);
  if(!handle_ok(r, h) || r[h] == 3) return 0;
  uint32_t o = ram_ptr(r, h + 1), d = ram_ptr(r, h + 4);
  u->handle = h;
  u->hp = r[o + 0x0D]; u->maxHp = r[d];
  u->level = r[d + 9]; u->exp = r[d + 0x0D];
  u->gold = (r[GLOBAL_GOLD] & 1) ? w16(r, GOLD_LOW) + (w16(r, GOLD_HIGH) << 16) : w16(r, d + 0x0B);
  // name through the record in ROM (types 0 and 2; children use their own record layout)
  uint32_t rp = (uint32_t)((r[h + 9] & 0x3F) << 16 | w16(r, h + 7));
  if(r[h + 9] >= 0x80 && r[h + 9] < 0xC0 && rp + 4 < (uint32_t)romLen && r[h] != 1)
    cheat_name(rom, romLen, rom[rp + 2] | rom[rp + 3] << 8, u->name, sizeof u->name);
  if(!u->name[0]) snprintf(u->name, sizeof u->name, "Unit");
  return u->maxHp > 0 && u->maxHp < 100 && u->level > 0 && u->level <= 40;
}

int cheat_army(const uint8_t* r, const uint8_t* rom, int romLen, CheatUnit* out, int max) {
  uint32_t list = 0x2180 + w16(r, 0x2180);
  if(list + 5 > 0x2400) return 0;
  int cnt = r[list + 4], n = 0;
  if(cnt > 64) return 0;
  for(int i = 0; i < cnt && n < max; i++) {
    uint32_t h = w16(r, list + 5 + 2 * i);
    if(unit_info(r, rom, romLen, h, &out[n])) n++;
  }
  return n;
}

int cheat_selected(const uint8_t* r, const uint8_t* rom, int romLen, CheatUnit* u) {
  // only units of the player's army
  CheatUnit army[64]; int n = cheat_army(r, rom, romLen, army, 64);
  uint32_t h = w16(r, 0x056F);
  for(int i = 0; i < n; i++) if(army[i].handle == h) { *u = army[i]; return 1; }
  return 0;
}

static void apply_one(uint8_t* r, uint32_t h, int what) {
  uint32_t o = ram_ptr(r, h + 1), d = ram_ptr(r, h + 4);
  if(!o || !d) return;
  switch(what) {
    case CHEAT_HEAL: r[o + 0x0D] = r[d]; break;
    case CHEAT_GOLD: {
      uint32_t balance = (r[GLOBAL_GOLD] & 1) ? GOLD_LOW : d + 0x0B;
      r[balance] = 50000 & 0xff;
      r[balance + 1] = 50000 >> 8;
      if(r[GLOBAL_GOLD] & 1) r[GOLD_HIGH] = r[GOLD_HIGH + 1] = 0;
      break;
    }
    case CHEAT_EXP: if(r[d + 0x0D] < 99) r[d + 0x0D] = 99; break;
  }
}

int cheat_apply(uint8_t* r, const uint8_t* rom, int romLen, int what, int allUnits) {
  CheatUnit army[64]; int n = cheat_army(r, rom, romLen, army, 64), done = 0;
  uint32_t sel = w16(r, 0x056F);
  for(int i = 0; i < n; i++) if(allUnits || army[i].handle == sel) { apply_one(r, army[i].handle, what); done++; }
  return done;
}

// Native copy records for slots 1..144 are owned by the campaign, even if
// they haven't been awarded yet. The RAM table has room for extra copies.
enum {
  ITEM_COUNT = 0x3D87, ITEM_TABLE = 0x3D8B, ITEM_SIZE = 6,
  CHEAT_ITEM_TABLE = ITEM_TABLE + (CHEAT_FIRST_COPY - 1) * ITEM_SIZE,
  UNIT_TABLE = 0x2243, INVENTORY_LIMIT = 7,
  // The native inventory reserves an eighth byte beyond its seven usable slots.
  DIRECT_ITEM_MARKER = 5 + INVENTORY_LIMIT, DIRECT_ITEM_EDITED = 0xFC
};

static unsigned item_record(const uint8_t* rom, int len, unsigned id) {
  unsigned table = 0x38000 + w16(rom, 0x38010);
  if(id < 138 && table + 2 * id + 2 <= (unsigned)len)
    return table + w16(rom, table + 2 * id);

  // Li'l Nordion's item lookup hook has one CMP/BNE/LDA/JML per added item.
  if(id >= 142 || rom[0x7E327] != 0x5C) return 0;
  unsigned entry = w16(rom, 0x7E328) | (unsigned)rom[0x7E32A] << 16;
  if(entry < 0x700000 || entry + 48 > (unsigned)len) return 0;
  for(int i = 0; i < 4; i++, entry += 12) {
    const uint8_t* code = rom + entry;
    if(code[0] != 0xC9 || code[3] != 0xD0 || code[5] != 0xA9 ||
       memcmp(code + 8, "\x5c\x3a\xe3\x87", 4)) return 0;
    if(w16(code, 1) == id) return 0x30000 + w16(code, 6);
  }
  return 0;
}

int cheat_items(const uint8_t* rom, int len, int labels, CheatItem* out) {
  static const uint8_t ringBonuses[] = {0, 0x10, 0x40, 0x80, 8, 4, 2, 0x20};
  static const char* extraNames[] = {
    "Broken Holy Sword", "Broken Holy Lance", "Broken Holy Bow",
    "Drained Thunder Tome (A)", "Drained Thunder Tome (B)", "Drained Thunder Tome (C)",
    "Drained Holy Wind Tome", "Drained Wind Tome (A)", "Drained Wind Tome (B)", "Drained Wind Tome (C)",
    "Drained Holy Light Tome", "Drained Light Tome (A)", "Drained Light Tome (B)", "Drained Light Tome (C)",
    "Broken Holy Staff", "Circlet", "Killing Edge", "Killer Lance", "Killer Axe", "Adept Ring"
  };
  static const unsigned broken[] = {25, 37, 46, 55, 85, 103};
  // Both native save hooks need the stock item save/load call boundaries.
  if(len < 0x120000 || memcmp(rom + 0x11EEF4, "\x22\xc5\xfb\x87\x20\xa1\xf5", 7) ||
     memcmp(rom + 0x11EF43, "\x20\xe1\xf2\x20\x2c\xf4", 6) ||
     memcmp(rom + 0x11EF4C, "\x20\x97\xef", 3)) return 0;
  // Check where this ROM seeds its campaign copies before reserving the tail.
  if(rom[0x480D0] != 0xA9 || rom[0x480D1] || rom[0x480D6] != 0xA9 ||
     memcmp(rom + 0x480DC, "\x22\x12\xdf\x87", 4)) return 0;
  unsigned bank = rom[0x480D2];
  if(bank >= 0x80) bank &= 0x3F;
  unsigned seed = (bank << 16) + w16(rom, 0x480D7);
  if(seed + CHEAT_FIRST_COPY >= (unsigned)len) return 0;
  unsigned copies = 0;
  while(copies < CHEAT_FIRST_COPY && w16(rom, seed + copies) != 0xFFFF) copies++;
  if(copies == CHEAT_FIRST_COPY) return 0;
  int n = 0;
  for(unsigned id = 0; id < 142; id++) {
    unsigned address = item_record(rom, len, id);
    if(!address || address + 10 > (unsigned)len || rom[address] != id || rom[address + 1] > 2) continue;
    CheatItem* item = &out[n++];
    item->type = id;
    item->uses = rom[address + 2];
    unsigned bonus = rom[address + 5];
    item->ringBonus = rom[address + 1] == 2 && bonus < sizeof ringBonuses ? ringBonuses[bonus] : 0;
    item->name[0] = 0;
    if(labels >= 0 && labels + 256 * 32 <= len)
      snprintf(item->name, sizeof item->name, "%.32s", (const char*)rom + labels + 32 * id);
    if(id >= 122) {
      if(!item->name[0]) snprintf(item->name, sizeof item->name, "%s", extraNames[id - 122]);
      continue;
    }
    // The cartridge gives each A/B/C broken variant the same text index.
    unsigned rank = 0, raw = id;
    for(unsigned i = 0; i < sizeof broken / sizeof *broken && id >= broken[i]; i++) {
      if(id < broken[i] + 3) {
        rank = id - broken[i] + 1;
        raw -= rank - 1;
        break;
      }
      raw -= 2;
    }
    if(!item->name[0] && len >= 0x506700 + 16 * 110)
      decode_name(rom + 0x506700 + 16 * raw, 16, item->name, sizeof item->name);
    if(!item->name[0]) snprintf(item->name, sizeof item->name, "Item %u", id);
    if(rank) snprintf(item->name + strlen(item->name), sizeof item->name - strlen(item->name),
                      " (%c)", 'A' + rank - 1);
  }
  return n;
}

int cheat_item_target(const uint8_t* r) {
  // The selected handle can linger when the cursor moves onto an empty tile.
  // Use the visible deployment at the cursor's map coordinates.
  if(w16(r, 0x0300) != 0x10 || w16(r, 0x0D91) || w16(r, 0x171A) ||
     w16(r, 0x1882) || w16(r, 0x0766)) return 0;
  unsigned x = (w16(r, 0x0768) + w16(r, 0x0598)) >> 4;
  unsigned y = (w16(r, 0x076A) + w16(r, 0x059A)) >> 4;
  for(unsigned dep = 0; dep < 2 * CHEAT_UNIT_LIMIT; dep += 2) {
    if((w16(r, 0x438B + dep) & 0xE0) != 0x80 || w16(r, 0x441B + dep) != x ||
       w16(r, 0x44AB + dep) != y) continue;
    unsigned h = w16(r, 0x46EB + dep);
    if(!handle_ok(r, h)) continue;
    unsigned personal = ram_ptr(r, h + 1);
    if(r[personal + 4] == dep && !(w16(r, personal) & 0x0200)) return h;
  }
  return 0;
}

static unsigned free_copy(const uint8_t* r) {
  for(unsigned id = CHEAT_FIRST_COPY; id <= CHEAT_LAST_COPY; id++) {
    unsigned a = ITEM_TABLE + (id - 1) * ITEM_SIZE;
    if((r[a + 2] == 0 || r[a + 2] == 7) && !w16(r, a + 3)) return id;
  }
  return 0;
}

static unsigned cheat_inventory(const uint8_t* r, unsigned h) {
  unsigned inv = ram_ptr(r, h + 13);
  return inv && inv <= 0x1fff2 && r[inv + 2] == INVENTORY_LIMIT + 1 && r[inv + 3] == 1 ? inv : 0;
}

const char* cheat_item_error(const uint8_t* r) {
  unsigned h = cheat_item_target(r);
  if(!h) return "Put the cursor on a unit during the player phase.";
  unsigned inv = cheat_inventory(r, h);
  if(!inv) return "This unit's inventory is unavailable.";
  if(r[inv + 1] >= INVENTORY_LIMIT) return "This unit's inventory is full.";
  if(r[h] < 2 && !free_copy(r)) return "No cheat item slots are available.";
  return NULL;
}

int cheat_give_item(uint8_t* r, int target, const CheatItem* item) {
  if(target != cheat_item_target(r) || cheat_item_error(r)) return 0;
  unsigned inv = cheat_inventory(r, target), entry = item->type;
  if(r[target] < 2) {
    // Player-style inventory slots refer to a physical copy, as in $84:F142.
    entry = free_copy(r);
    unsigned a = ITEM_TABLE + (entry - 1) * ITEM_SIZE;
    r[a] = item->type;
    r[a + 1] = item->uses;
    r[a + 2] = 1;
    r[a + 3] = target;
    r[a + 4] = target >> 8;
    r[a + 5] = 0;
    if(r[ITEM_COUNT] < entry) r[ITEM_COUNT] = entry;
  } else {
    // Holy and generic enemy inventories refer directly to the item type ($84:F3E6).
    r[inv + DIRECT_ITEM_MARKER] = DIRECT_ITEM_EDITED;
  }
  r[inv + 5 + r[inv + 1]] = entry;
  r[inv + 1]++;
  r[ram_ptr(r, target + 1) + 0x0A] |= item->ringBonus;
  return 1;
}

static void direct_item_save_slot(uint8_t* ram, uint8_t* slot, int loading) {
  if(!loading) memset(slot, 0, CHEAT_UNIT_LIMIT * CHEAT_UNIT_SAVE_BYTES);
  // Native saves write and recreate units in this directory's order ($91:EF55 / $91:EF97).
  for(unsigned i = 0; i < ram[UNIT_TABLE] && i < CHEAT_UNIT_LIMIT; i++, slot += CHEAT_UNIT_SAVE_BYTES) {
    unsigned h = w16(ram, UNIT_TABLE + 4 + 2 * i);
    if(!handle_ok(ram, h) || ram[h] < 2) continue;
    unsigned inv = cheat_inventory(ram, h), personal = ram_ptr(ram, h + 1);
    if(!inv) continue;
    if(loading) {
      if(!slot[0] || slot[0] > INVENTORY_LIMIT) continue;
      ram[inv + 1] = slot[0];
      ram[inv] = slot[1];
      ram[personal + 0x0A] = slot[2];
      memcpy(ram + inv + 5, slot + 3, INVENTORY_LIMIT);
      ram[inv + DIRECT_ITEM_MARKER] = DIRECT_ITEM_EDITED;
    } else if(ram[inv + DIRECT_ITEM_MARKER] == DIRECT_ITEM_EDITED) {
      slot[0] = ram[inv + 1];
      slot[1] = ram[inv];
      slot[2] = ram[personal + 0x0A];
      memcpy(slot + 3, ram + inv + 5, INVENTORY_LIMIT);
    }
  }
}

void cheat_item_save_slot(uint8_t* ram, uint8_t* slot, unsigned pc) {
  uint8_t* records = ram + CHEAT_ITEM_TABLE;
  if(pc == CHEAT_ITEM_LOAD_PC) {
    memcpy(records, slot, CHEAT_COPY_SAVE_BYTES);
    for(unsigned i = CHEAT_LAST_COPY; i >= CHEAT_FIRST_COPY; i--) {
      if(!records[(i - CHEAT_FIRST_COPY) * ITEM_SIZE + 2]) continue;
      if(ram[ITEM_COUNT] < i) ram[ITEM_COUNT] = i;
      break;
    }
  } else if(pc == CHEAT_UNIT_LOAD_PC) {
    direct_item_save_slot(ram, slot + CHEAT_COPY_SAVE_BYTES, 1);
  } else if(pc == CHEAT_ITEM_SAVE_PC) {
    memcpy(slot, records, CHEAT_COPY_SAVE_BYTES);
    direct_item_save_slot(ram, slot + CHEAT_COPY_SAVE_BYTES, 0);
  }
}
