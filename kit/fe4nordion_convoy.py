"""Shared Supply backed by the game's saved physical item records."""

from fe4nordion_weapons import WEAPONS
from fe4nordion_adept import ADEPT_RING, PURSUIT_RING

MODE = 0x7E52B4  # permanent event flag 232
HOST = 0x7FFD18
HOST_VERSION = 0x73
OPEN = 0x7FFD1A
OFFER = 0x7FFD1C
ROW = 0x7FFD1E
CAPACITY = 100
OWNER = 0x1FF
PENDING = 0x1FE
STORE = 4
TAKE = 5
ITEMS = 0x7E3D8B
ITEM_BYTES = 254 * 6  # includes the extra physical copies used by the port's item cheat


def categories(rom):
    """Match the bank $83 item lookup, including broken weapons and new items."""
    def word(addr):
        return int.from_bytes(rom[addr:addr + 2], 'little')

    table = 0x038000 + word(0x038010)
    kinds = bytearray([12] * 256)  # other items
    for item in range(138):
        record = table + word(table + 2 * item)
        equip = rom[record + 1]
        if equip == 2 and item != 137:
            kinds[item] = 11  # rings
        elif equip < 2 and rom[record + 10] <= 9:
            kinds[item] = 1 + rom[record + 10]
    for item, _, art, *_ in WEAPONS:
        kinds[item] = kinds[art]
    kinds[ADEPT_RING] = kinds[PURSUIT_RING]
    return b'FE4CNVY1' + kinds


def emit(a):
    import fe4nordion_trade as trade

    a.label('convoy_apply')
    a.lda('long', trade.SOURCE)
    a.sta('abs', trade.SELECTED)
    a.lda('long', trade.REQUEST)
    a.cmp('#', STORE)
    a.bne('rel', 'convoy_take')
    a.jsr('abs', 'convoy_has_room')
    a.bcc('far', 'trade_invalid')
    a.lda('long', trade.SOURCE_SLOT)
    a.jsl('long', 0x84F338)
    a.bcs('far', 'trade_invalid')
    a.jsl('long', 0x87E01E)
    a.bcs('far', 'trade_invalid')
    a.lda('long', trade.SOURCE_SLOT)
    a.jsl('long', 0x84F23E)
    a.bcs('far', 'trade_invalid')
    a.lda('#', 2)
    a.sta('dp', 0)
    a.lda('abs', trade.SELECTED)
    a.sta('dp', 2)
    a.jsl('long', 0x87E1A7)  # converts the normal Supply destination
    a.bra('far', 'trade_success')

    a.label('convoy_take')
    a.jsl('long', 0x84F316)
    a.cmp('#', 7)
    a.bcs('far', 'trade_invalid')
    a.lda('long', trade.SOURCE_ITEM)
    a.jsl('long', 0x87E01E)
    a.bcs('far', 'trade_invalid')
    a.jsl('long', 0x87E188)
    a.lda('dp', 0)
    a.cmp('#', 2)
    a.bne('far', 'trade_invalid')
    a.lda('dp', 2)
    a.cmp('#', OWNER)
    a.bne('far', 'trade_invalid')
    a.lda('long', trade.SOURCE_ITEM)
    a.sta('abs', trade.ITEM_ARG)
    a.jsl('long', 0x84F142)
    a.jsr('abs', 'convoy_admit_pending')
    a.bra('far', 'trade_success')

    # Carry is set if the 100 saved Supply slots are not full.
    a.label('convoy_has_room')
    a.phx()
    a.phy()
    a.ldx('#', 0)
    a.ldy('#', CAPACITY)
    a.label('convoy_count_loop')
    a.lda('long,x', ITEMS + 2)
    a.op('and', '#', 0xFF)
    a.cmp('#', 2)
    a.bne('rel', 'convoy_count_next')
    a.lda('long,x', ITEMS + 3)
    a.cmp('#', OWNER)
    a.bne('rel', 'convoy_count_next')
    a.dey()
    a.beq('rel', 'convoy_full')
    a.label('convoy_count_next')
    for _ in range(6):
        a.inx()
    a.cpx('#', ITEM_BYTES)
    a.bcc('rel', 'convoy_count_loop')
    a.sec()
    a.bra('rel', 'convoy_count_exit')
    a.label('convoy_full')
    a.clc()
    a.label('convoy_count_exit')
    a.ply()
    a.plx()
    a.rts()

    a.label('convoy_admit_pending')
    a.ldx('#', 0)
    a.label('convoy_pending_loop')
    a.lda('long,x', ITEMS + 2)
    a.op('and', '#', 0xFF)
    a.cmp('#', 2)
    a.bne('rel', 'convoy_pending_next')
    a.lda('long,x', ITEMS + 3)
    a.cmp('#', PENDING)
    a.bne('rel', 'convoy_pending_next')
    a.lda('#', OWNER)
    a.sta('long,x', ITEMS + 3)
    a.rts()
    a.label('convoy_pending_next')
    for _ in range(6):
        a.inx()
    a.cpx('#', ITEM_BYTES)
    a.bcc('rel', 'convoy_pending_loop')
    a.rts()

    # Hook the common Supply writer after it has installed DB=$7E and saved X.
    # Rewards and forced storage still work at capacity. Their physical copies
    # wait in the same save records until a withdrawal makes room.
    a.label('convoy_set_supply')
    a.lda('dp', 0)
    a.op('and', '#', 0xFF)
    a.cmp('#', 2)
    a.bne('rel', 'convoy_personal_supply')
    a.lda('long', MODE)
    a.bit('#', 1)
    a.beq('rel', 'convoy_personal_supply')
    a.lda('dp', 2)
    a.cmp('#', 0x2000)
    a.bcc('rel', 'convoy_personal_supply')
    a.lda('abs', trade.SELECTED)
    a.pha()
    a.lda('dp', 2)
    a.sta('abs', trade.SELECTED)
    a.jsl('long', 0x849716)
    a.cmp('#', 1)
    a.pla()
    a.sta('abs', trade.SELECTED)
    a.bcs('rel', 'convoy_personal_supply')
    a.jsr('abs', 'convoy_has_room')
    a.lda('#', OWNER)
    a.bcs('rel', 'convoy_write_supply')
    a.lda('#', PENDING)
    a.label('convoy_write_supply')
    a.sta('abs,x', 3)
    a.sep('#8', 0x20)
    a.lda('#', 2)
    a.sta('abs,x', 2)
    a.rep('#8', 0x20)
    a.lda('dp', 2)
    a.jml('long', 0x87E1C3)
    a.label('convoy_personal_supply')
    a.sep('#8', 0x20)
    a.lda('dp', 0)
    a.sta('abs,x', 2)
    a.rep('#8', 0x20)
    a.jml('long', 0x87E1BE)

    # Children can receive personal Supply copies before they join the army.
    a.label('convoy_recruit')
    a.lda('long', MODE)
    a.bit('#', 1)
    a.beq('rel', 'convoy_recruit_done')
    a.phx()
    a.ldx('#', 0)
    a.label('convoy_recruit_loop')
    a.lda('long,x', ITEMS + 2)
    a.op('and', '#', 0xFF)
    a.cmp('#', 2)
    a.bne('rel', 'convoy_recruit_next')
    a.lda('long,x', ITEMS + 3)
    a.cmp('long', 0x7E056F)
    a.bne('rel', 'convoy_recruit_next')
    a.jsr('abs', 'convoy_has_room')
    a.lda('#', OWNER)
    a.bcs('rel', 'convoy_recruit_write')
    a.lda('#', PENDING)
    a.label('convoy_recruit_write')
    a.sta('long,x', ITEMS + 3)
    a.label('convoy_recruit_next')
    for _ in range(6):
        a.inx()
    a.cpx('#', ITEM_BYTES)
    a.bcc('rel', 'convoy_recruit_loop')
    a.plx()
    a.label('convoy_recruit_done')
    a.jml('long', 0x8BCDD8)

    # Supply owners normally translate between a live unit pointer and a
    # 6-bit character ID. Both convoy owner codes already fit the 9-bit field.
    a.label('convoy_save_owner')
    a.pha()
    a.lda('abs,x', 3)
    a.cmp('#', PENDING)
    a.beq('rel', 'convoy_save_skip')
    a.cmp('#', OWNER)
    a.beq('rel', 'convoy_save_skip')
    a.jml('long', 0x87FBF0)
    a.label('convoy_save_skip')
    a.pla()
    a.jml('long', 0x87FC39)

    a.label('convoy_load_owner')
    a.lda('abs,x', 3)
    a.cmp('#', PENDING)
    a.beq('rel', 'convoy_load_skip')
    a.cmp('#', OWNER)
    a.beq('rel', 'convoy_load_skip')
    a.bit('#', 0xFE00)
    a.jml('long', 0x87FC91)
    a.label('convoy_load_skip')
    a.jml('long', 0x87FCAB)
