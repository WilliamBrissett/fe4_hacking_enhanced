#ifndef FE4_PHASE_SKIP_H
#define FE4_PHASE_SKIP_H

#include "cpu.h"

bool phase_skip_supported(const uint8_t* rom, int len);
bool phase_skip_interpret(uint32_t pc);
void phase_skip_step(Cpu* cpu);
void phase_skip_reset(void);
unsigned phase_skip_input(const uint8_t* ram, unsigned buttons, unsigned previous);
void phase_skip_frame(const uint8_t* ram);
bool phase_skip_active(void);
bool phase_skip_fast(const uint8_t* ram);

#endif
