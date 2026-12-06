// Observe FE4's presentation routines without changing the combat or map simulation.
#include "phase_skip.h"

#include <string.h>
#include "snes.h"
#include "ppu.h"

enum {
  BATTLE_SETUP = 0x84d548, SCRIPTED_BATTLE = 0x84df87,
  ANIM_LEVEL = 0x96865c, ANIM_LEVEL_SCREEN = 0x9686e7,
  ANIM_DEATH = 0x968840, ANIM_DEATH_ALT = 0x968890,
  MAP_LEVEL = 0x9e9342, MAP_DEATH = 0x9ea0b9, MAP_DEATH_ALT = 0x9ea0e0,
  MAP_REMOVE_DEFEATED = 0x81b088,
  MAP_MODE = 0x0300, MAIN_LOOP = 0x00d7, BATTLE_LOOP = 0xc144,
  FACTION = 0x0d91, FACTION_AREA = 0x2180, DEFEATED_UNIT = 0x0d85,
  DEPLOYMENT_UNIT = 0x46eb, DEPLOYMENT_STATE = 0x438b, DEFEATED_FLAG = 0x20,
  UNIT_DEAD = 0x0200, EVENT_BUSY = 0x171a,
  FIRST_COMBATANT = 0x4eb5, SECOND_COMBATANT = 0x4f15, GAINED_LEVELS = 0x4ecb,
  PROC_OFFSET = 0x0ed7, PROC_BANK = 0x0ef7, PROC_LAST_ROUND = 0x1077,
  DIALOGUE_STATUS = 0x1882, DIALOGUE_ACTIVE_OR_WAIT = 0x0006, JOY_INPUT = 0xe4, SNES_A = 0x0080,
  SELECT_BUTTON = 1u << 2, A_BUTTON = 1u << 8
};

static bool available, active, swallowSelect, scripted, animated;
static unsigned procSlot, procAddress, deathFrames;

static unsigned word(const uint8_t* ram, unsigned addr) {
  return ram[addr] | ram[addr + 1] << 8;
}

bool phase_skip_supported(const uint8_t* rom, int len) {
  static const struct { unsigned pc; uint8_t bytes[6]; } signatures[] = {
    { BATTLE_SETUP,       { 0x8b, 0x08, 0xe2, 0x20, 0xa9, 0x7e } },
    { SCRIPTED_BATTLE,    { 0x8b, 0x08, 0xe2, 0x20, 0xa9, 0x7e } },
    { ANIM_LEVEL,         { 0xaf, 0xcb, 0x4e, 0x7e, 0xf0, 0x58 } },
    { ANIM_LEVEL_SCREEN,  { 0xaf, 0xcb, 0x4e, 0x7e, 0xf0, 0x0e } },
    { ANIM_DEATH,         { 0xaf, 0x59, 0xfc, 0x7f, 0x89, 0x00 } },
    { ANIM_DEATH_ALT,     { 0xaf, 0x59, 0xfc, 0x7f, 0x89, 0x00 } },
    { MAP_LEVEL,          { 0xbd, 0x37, 0x0f, 0x29, 0xfb, 0xff } },
    { MAP_DEATH,          { 0x5a, 0xda, 0xbd, 0x37, 0x0f, 0x29 } },
    { MAP_DEATH_ALT,      { 0x5a, 0xda, 0xbd, 0x37, 0x0f, 0x29 } },
    { MAP_REMOVE_DEFEATED,{ 0xad, 0x1a, 0x17, 0xd0, 0x56, 0xad } },
  };
  available = false;
  for(unsigned i = 0; i < sizeof signatures / sizeof *signatures; i++) {
    unsigned offset = signatures[i].pc - 0x800000;
    if(offset + sizeof signatures[i].bytes > (unsigned)len ||
       memcmp(rom + offset, signatures[i].bytes, sizeof signatures[i].bytes)) return false;
  }
  available = true;
  return true;
}

static bool hostile_phase(const uint8_t* ram) {
  unsigned faction = word(ram, FACTION);
  unsigned player = word(ram, FACTION_AREA);
  return faction > 0 && faction < 7 && player >= 16 && player < 0x1000 &&
         (ram[FACTION_AREA + player + 2] & (1u << faction));
}

static bool on_map(const uint8_t* ram) {
  return word(ram, MAP_MODE) == 0x10 || word(ram, MAIN_LOOP) == BATTLE_LOOP;
}

void phase_skip_reset(void) {
  active = false;
  swallowSelect = false;
  scripted = false;
  animated = false;
  procAddress = 0;
  deathFrames = 0;
}

bool phase_skip_active(void) { return active; }

bool phase_skip_fast(void) { return active && !animated && !procAddress && !deathFrames; }

unsigned phase_skip_input(const uint8_t* ram, unsigned buttons, unsigned previous) {
  if(!(buttons & SELECT_BUTTON)) swallowSelect = false;
  if(available && (buttons & SELECT_BUTTON) && !(previous & SELECT_BUTTON) &&
     (active || (hostile_phase(ram) && (on_map(ram) || scripted || word(ram, DIALOGUE_STATUS))))) {
    active = !active;
    swallowSelect = true;
  }
  if(swallowSelect) buttons &= ~SELECT_BUTTON;
  // Use the dialogue engine's A-button speed-up and page advance. Send
  // fresh presses and leave dialogue for highlighted deaths alone.
  if(phase_skip_fast() && (word(ram, DIALOGUE_STATUS) & DIALOGUE_ACTIVE_OR_WAIT)) {
    buttons &= ~A_BUTTON;
    if(!(word(ram, JOY_INPUT) & SNES_A)) buttons |= A_BUTTON;
  }
  return buttons;
}

static bool unit_dead(const uint8_t* ram, unsigned deployment) {
  if(deployment >= 0x90 || (deployment & 1) ||
     !(ram[DEPLOYMENT_STATE + deployment] & DEFEATED_FLAG)) return false;
  unsigned handle = word(ram, DEPLOYMENT_UNIT + deployment);
  if(handle < 0x2000 || handle > 0xfffc) return false;
  unsigned bank = ram[handle + 3];
  if(bank != 0x7e && bank != 0x7f) return false;
  unsigned personal = word(ram, handle + 1);
  if(personal == 0xffff) return false;
  return (word(ram, personal + ((bank - 0x7e) << 16)) & UNIT_DEAD) != 0;
}

static unsigned proc_address(const uint8_t* ram, unsigned slot) {
  unsigned offset = word(ram, PROC_OFFSET + slot);
  return offset ? offset | (unsigned)ram[PROC_BANK + slot] << 16 : 0;
}

void phase_skip_frame(const uint8_t* ram) {
  if(!available) return;
  // Scene transitions can change the game mode while the same faction acts.
  if(!hostile_phase(ram)) {
    active = false;
    scripted = false;
    animated = false;
    procAddress = 0;
    deathFrames = 0;
    return;
  }
  if(word(ram, MAIN_LOOP) != BATTLE_LOOP) animated = false;
  if(procAddress && proc_address(ram, procSlot) != procAddress) procAddress = 0;
  if(deathFrames) deathFrames--;
}

bool phase_skip_interpret(uint32_t pc) {
  switch(pc) {
    case BATTLE_SETUP: case SCRIPTED_BATTLE:
    case ANIM_LEVEL: case ANIM_LEVEL_SCREEN: case ANIM_DEATH: case ANIM_DEATH_ALT:
    case MAP_LEVEL: case MAP_DEATH: case MAP_DEATH_ALT: case MAP_REMOVE_DEFEATED:
      return true;
    default:
      return false;
  }
}

void phase_skip_step(Cpu* cpu) {
  uint32_t pc = (uint32_t)cpu->k << 16 | cpu->pc;
  if(!phase_skip_interpret(pc) || cpu->e || cpu->mf || cpu->xf ||
     cpu->resetWanted || cpu->stopped || cpu->waiting || cpu->intWanted) return;
  Snes* snes = cpu->mem;
  const uint8_t* ram = snes->ram;
  if(!hostile_phase(ram)) return;

  if(pc == BATTLE_SETUP || pc == SCRIPTED_BATTLE) {
    scripted = pc == SCRIPTED_BATTLE;
    return;
  }
  unsigned defeated = word(ram, DEFEATED_UNIT);
  bool combatant = defeated == word(ram, FIRST_COMBATANT) || defeated == word(ram, SECOND_COMBATANT);
  bool death = (!scripted || !combatant) && unit_dead(ram, defeated);
  bool level = !scripted && word(ram, GAINED_LEVELS) == 1;
  bool wasFast = phase_skip_fast();
  switch(pc) {
    case ANIM_LEVEL: case ANIM_LEVEL_SCREEN:
      if(level) animated = true;
      break;
    case ANIM_DEATH: case ANIM_DEATH_ALT:
      if(death && combatant) animated = true;
      break;
    case MAP_LEVEL: case MAP_DEATH: case MAP_DEATH_ALT:
      if(cpu->x < 32 && !(cpu->x & 1) &&
         (pc == MAP_LEVEL ? level : death && combatant && word(ram, PROC_LAST_ROUND + cpu->x) == 0xffff)) {
        procSlot = cpu->x;
        procAddress = proc_address(ram, procSlot);
      }
      break;
    case MAP_REMOVE_DEFEATED:
      // A defeat can also be resolved directly on the map, with no battle proc.
      if(death && !word(ram, EVENT_BUSY) && !animated && !procAddress) deathFrames = 45;
      break;
  }
  if(wasFast && !phase_skip_fast()) snes->ppu->skipRender = false;
}
