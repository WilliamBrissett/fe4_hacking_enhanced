#ifndef FE4_MUSIC_GAME_H
#define FE4_MUSIC_GAME_H

#include "cpu.h"

bool music_game_supported(const uint8_t* rom, int len);
bool music_game_interpret(uint32_t pc);
void music_game_step(Cpu* cpu);
void music_game_reset(void);

#endif
