// Cheats on the player's units (game RAM). See cheats.c for the layout.
#ifndef FE4_CHEATS_H
#define FE4_CHEATS_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct CheatUnit {
  uint32_t handle;
  char name[16];
  int hp, maxHp, level, exp, gold;
} CheatUnit;

enum { CHEAT_HEAL = 1, CHEAT_GOLD = 2, CHEAT_EXP = 3 };

enum { CHEAT_FIRST_COPY = 145, CHEAT_LAST_COPY = 254 };
enum {
  CHEAT_COPY_SAVE_BYTES = (CHEAT_LAST_COPY - CHEAT_FIRST_COPY + 1) * 6,
  CHEAT_UNIT_LIMIT = 72, CHEAT_UNIT_SAVE_BYTES = 10,
  CHEAT_ITEM_SAVE_BYTES = CHEAT_COPY_SAVE_BYTES + CHEAT_UNIT_LIMIT * CHEAT_UNIT_SAVE_BYTES
};
enum { CHEAT_ITEM_SAVE_PC = 0x91EEF8, CHEAT_ITEM_LOAD_PC = 0x91EF46, CHEAT_UNIT_LOAD_PC = 0x91EF4F };
typedef struct CheatItem {
  char name[40];
  uint8_t type, uses, ringBonus;
} CheatItem;

int cheat_army(const uint8_t* ram, const uint8_t* rom, int romLen, CheatUnit* out, int max); // the player's units
int cheat_selected(const uint8_t* ram, const uint8_t* rom, int romLen, CheatUnit* u);        // the unit the cursor was last on (player's)
void cheat_name(const uint8_t* rom, int romLen, uint32_t nameId, char* out, int n);           // a unit name from the ROM's name table
int cheat_apply(uint8_t* ram, const uint8_t* rom, int romLen, int what, int allUnits);       // returns how many units changed
int cheat_items(const uint8_t* rom, int len, int labels, CheatItem* out);
int cheat_item_target(const uint8_t* ram);
const char* cheat_item_error(const uint8_t* ram);
int cheat_give_item(uint8_t* ram, int target, const CheatItem* item);
void cheat_item_save_slot(uint8_t* ram, uint8_t* slot, unsigned pc);

#ifdef __cplusplus
}
#endif
#endif
