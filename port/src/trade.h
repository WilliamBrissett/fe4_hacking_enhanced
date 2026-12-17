#ifndef FE4_TRADE_H
#define FE4_TRADE_H

#include <stdbool.h>
#include <stdint.h>

#define TRADE_UNITS 64
#define TRADE_SLOTS 7
#define CONVOY_CAPACITY 100
#define CONVOY_FILTERS 13
#define CONVOY_ROWS 7

/* Fields in the native FE4 trade patch's transient mailbox. */
enum { TRADE_HOST = 0x1FD00, TRADE_REQUEST = 0x1FD02, TRADE_OPEN = 0x1FD12, TRADE_HOST_VERSION = 0x72,
       CONVOY_HOST = 0x1FD18, CONVOY_HOST_VERSION = 0x73 };

typedef struct {
  uint32_t mapMenu, castleMenu, castleInput;
  int labels, categories;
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
  bool open, error, convoy;
  uint16_t actor;
  int count, unit[2], slot[2], pane, heldPane, heldSlot;
  unsigned previous, swallow, direction;
  int repeat;
  int convoyTotal, convoyPending, convoyCount, filter, convoyTop;
  uint8_t convoyCopies[CONVOY_CAPACITY];
  TradeUnit roster[TRADE_UNITS];
  TradeItem items[256];
} TradeView;

TradeHooks trade_hooks(const uint8_t* rom, int len);
bool trade_expand_convoy(uint8_t* rom, int len, const TradeHooks* hooks);
bool trade_hook_at(const TradeHooks* hooks, uint32_t pc);
void trade_prepare(const TradeHooks* hooks, uint32_t pc, uint8_t* ram, const uint8_t* rom, int len);
unsigned trade_buttons(TradeView* view, uint8_t* ram, unsigned buttons);
void trade_frame(TradeView* view, uint8_t* ram, const uint8_t* rom, int len, const TradeHooks* hooks);
void trade_draw(const TradeView* view, const uint8_t* rom, uint32_t* pixels, int stride, int scale);

#endif
