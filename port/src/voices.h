#ifndef FE4_VOICES_H
#define FE4_VOICES_H

#include "snes.h"

bool voices_init(const uint8_t* rom, int len, const char* directory, bool log, bool enabled);
bool voices_interpret(uint32_t pc);
void voices_step(Cpu* cpu);
void voices_reset(void);
void voices_before_frame(bool skipping);
void voices_after_frame(const uint8_t* ram);
void voices_set_enabled(bool on);

#endif
