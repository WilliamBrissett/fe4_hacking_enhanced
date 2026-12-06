#ifndef FE4_TRADE_H
#define FE4_TRADE_H

#include <stdbool.h>
#include <stdint.h>

#define TRADE_UNITS 64
#define TRADE_SLOTS 7

/* Fields in the native FE4 trade patch's transient mailbox. */
enum { TRADE_HOST = 0x1FD00, TRADE_REQUEST = 0x1FD02, TRADE_OPEN = 0x1FD12, TRADE_HOST_VERSION = 0x72 };

typedef struct {
  uint32_t mapMenu, castleMenu, castleInput;
  int labels;
} TradeHooks;

typedef struct {
  uint8_t count, copies[TRADE_SLOTS], equipped;
  uint16_t handle;
  char name[24];
} TradeUnit;

typedef struct {
  char name[32];
  uint8_t uses;
} TradeItem;

typedef struct {
  bool open;
  uint16_t actor;
  int count, unit[2], slot[2], pane, heldPane, heldSlot;
  uint16_t input;
  TradeUnit roster[TRADE_UNITS];
  TradeItem items[256];
} TradeView;

TradeHooks trade_hooks(const uint8_t* rom, int len);
bool trade_hook_at(const TradeHooks* hooks, uint32_t pc);
void trade_prepare(const TradeHooks* hooks, uint32_t pc, uint8_t* ram);
void trade_read(TradeView* view, const uint8_t* ram, const uint8_t* rom, int len, int labels);
bool trade_submit(const TradeView* view, uint8_t* ram, int side, int slot);

#endif
