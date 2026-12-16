"""Free trading uses the game's inventory operations from the in-game trade menu."""

from fe4nordion_bugfixes import patch_bytes
import fe4nordion_convoy as convoy

TRADE_MODE = 0x7E52B3  # permanent event flag 224
HOST = 0x7FFD00
REQUEST = 0x7FFD02
SOURCE = 0x7FFD04
SOURCE_SLOT = 0x7FFD06
TARGET = 0x7FFD08
TARGET_SLOT = 0x7FFD0A  # zero to give, nonzero to swap
PAGE = 0x7FFD0C
SOURCE_ITEM = 0x7FFD0E
TARGET_ITEM = 0x7FFD10
SELECTED = 0x056F
ITEM_ARG = 0x0574


def item_labels(rom, far, names):
    # Fixed-stride UTF-8 labels so the port can show full localized item names.
    labels = b'FE4TRADE' + b''.join(names.get(i, '').encode().ljust(32, b'\0') for i in range(256))
    if len(labels) != 8 + 256 * 32:
        raise ValueError('trade item label exceeds 32 bytes')
    labels += convoy.categories(rom)
    address = far.alloc(len(labels))
    rom[address:address + len(labels)] = labels
    return address


def emit(a, labels):
    # The port identifies this entry through the frame hook and reads the
    # label table pointer beside its signature.
    a.label('trade_frame')
    a.bra('rel', 'trade_check')
    a.data(b'FE4TRADE')
    a.long(labels)
    a.label('trade_check')
    a.php()
    a.rep('#8', 0x30)
    a.pha()
    a.lda('long', REQUEST)
    a.cmp('#', 1)
    a.beq('rel', 'check_trade_mode')
    a.cmp('#', convoy.STORE)
    a.bcc('far', 'trade_frame_end')
    a.cmp('#', convoy.TAKE + 1)
    a.bcs('far', 'trade_frame_end')
    a.lda('long', convoy.MODE)
    a.bra('rel', 'check_exchange_mode')
    a.label('check_trade_mode')
    a.lda('long', TRADE_MODE)
    a.label('check_exchange_mode')
    a.bit('#', 1)
    a.beq('far', 'trade_frame_end')
    a.phx()
    a.phy()
    a.phb()
    a.sep('#8', 0x20)
    a.lda('#', 0x80)
    a.pha()
    a.rep('#8', 0x20)
    a.plb()
    # Inventory and lookup calls use these general-purpose game variables.
    for address in (SELECTED, ITEM_ARG, 0x0580, 0x0583, 0x0585, 0x0587):
        a.lda('abs', address)
        a.pha()
    a.ldx('#', 0)
    a.label('trade_save_dp')
    a.lda('dp,x', 0)
    a.pha()
    a.inx()
    a.inx()
    a.cpx('#', 0x68)
    a.bcc('rel', 'trade_save_dp')
    a.jsr('abs', 'trade_apply')
    a.sta('long', REQUEST)
    a.ldx('#', 0x66)
    a.label('trade_restore_dp')
    a.pla()
    a.sta('dp,x', 0)
    a.dex()
    a.dex()
    a.bpl('rel', 'trade_restore_dp')
    for address in (0x0587, 0x0585, 0x0583, 0x0580, ITEM_ARG, SELECTED):
        a.pla()
        a.sta('abs', address)
    a.plb()
    a.ply()
    a.plx()
    a.label('trade_frame_end')
    a.pla()
    a.plp()
    a.jml('long', 0x809903)

    a.label('trade_apply')
    a.lda('abs', 0x0300)
    a.cmp('#', 0x10)
    a.beq('rel', 'trade_check_phase')
    a.cmp('#', 0x0A)
    a.bne('far', 'trade_invalid')
    a.label('trade_check_phase')
    a.lda('abs', 0x0D91)
    a.op('ora', 'abs', 0x171A)
    a.bne('far', 'trade_invalid')
    a.lda('long', REQUEST)
    a.cmp('#', convoy.STORE)
    a.bcs('far', 'convoy_apply')
    a.lda('long', SOURCE)
    a.cmp('long', TARGET)
    a.beq('far', 'trade_invalid')
    a.sta('abs', SELECTED)
    a.lda('long', SOURCE_SLOT)
    a.jsl('long', 0x84F338)  # physical item index
    a.bcs('far', 'trade_invalid')
    a.sta('long', SOURCE_ITEM)
    a.lda('long', TARGET)
    a.sta('abs', SELECTED)
    a.lda('long', TARGET_SLOT)
    a.beq('rel', 'trade_room')
    a.jsl('long', 0x84F338)
    a.bcs('rel', 'trade_invalid')
    a.sta('long', TARGET_ITEM)
    a.bra('rel', 'trade_remove')
    a.label('trade_room')
    a.jsl('long', 0x84F316)
    a.cmp('#', 7)
    a.bcs('rel', 'trade_invalid')
    a.lda('#', 0)
    a.sta('long', TARGET_ITEM)
    a.label('trade_remove')
    a.lda('long', SOURCE)
    a.sta('abs', SELECTED)
    a.lda('long', SOURCE_SLOT)
    a.jsl('long', 0x84F23E)
    a.bcs('rel', 'trade_invalid')
    a.lda('long', TARGET)
    a.sta('abs', SELECTED)
    a.lda('long', TARGET_SLOT)
    a.beq('rel', 'trade_give')
    a.jsl('long', 0x84F23E)
    a.label('trade_give')
    a.lda('long', SOURCE_ITEM)
    a.sta('abs', ITEM_ARG)
    a.jsl('long', 0x84F142)
    a.lda('long', TARGET_ITEM)
    a.beq('rel', 'trade_success')
    a.sta('abs', ITEM_ARG)
    a.lda('long', SOURCE)
    a.sta('abs', SELECTED)
    a.jsl('long', 0x84F142)
    a.label('trade_success')
    a.lda('#', 2)
    a.rts()
    a.label('trade_invalid')
    a.lda('#', 3)
    a.rts()

    a.label('castle_services')
    a.lda('abs,x', 5)
    a.op('and', '#', 0xFF)
    a.pha()
    a.lda('long', TRADE_MODE)
    a.bit('#', 1)
    a.bne('rel', 'hide_pawn_service')
    a.pla()
    a.rtl()
    a.label('hide_pawn_service')
    a.pla()
    a.op('and', '#', 0xFFBF)
    a.rtl()


OPEN = 0x7FFD12  # actor who invoked Trade
OFFER = 0x7FFD14  # actor with an eligible partner at the current menu hook
ROW = 0x7FFD16
ACTION_MENU = 0x85E24F
CASTLE_MENU = 0x8A9860
CASTLE_INPUT = 0x8A9389
HOST_VERSION = 0x72


ACTION_ROW = 0x85F100
MAP_LABEL_TILE = 0xD0
CONVOY_ACTION_ROW = 0x85F120
CONVOY_LABEL_TILE = 0xD6
CASTLE_LABEL_TILE = 0x1E0


def action_label(rom, far, label, row_address, tile):
    from fe4names import render, to_tiles

    pixels, width = render(label)
    graphics = to_tiles(pixels, width)
    address = far.alloc(len(graphics))
    rom[address:address + len(graphics)] = graphics
    text = label_codes(tile, width)
    # The native list builder switches DB to this bank and reads the low WRAM
    # menu variables through its mirrors, so the descriptor must stay in $85.
    row = b'\x7E\xE2\x85\x01\x01\x81\x40' + text + b'\0\0'
    patch_bytes(rom, row_address, bytes(len(row)), row)
    return address, width * 16


def castle_label(rom, far):
    from fe4names import render, to_tiles

    pixels, width = render('Trade')
    # The service slot's center is four pixels past the closest tile alignment.
    pixels = [([0] * 4 + row)[:width * 8] for row in pixels]
    graphics = to_tiles(pixels, width)
    address = far.alloc(len(graphics))
    rom[address:address + len(graphics)] = graphics
    return label_codes(CASTLE_LABEL_TILE, width), address, width * 16


def label_codes(first, width):
    return b''.join((0x100 + first + i).to_bytes(2, 'big') for i in range(width))


def action_hooks(a, trade_label, convoy_label, castle_trade_label):
    text, castle_graphics, castle_size = castle_trade_label
    a.label('trade_action_add')
    a.lda('#', 0xFFFF)
    a.sta('long', ROW)
    a.sta('long', convoy.ROW)
    for name, offer, row, descriptor, tile in (
        ('trade', OFFER, ROW, ACTION_ROW, MAP_LABEL_TILE),
        ('convoy', convoy.OFFER, convoy.ROW, CONVOY_ACTION_ROW, CONVOY_LABEL_TILE),
    ):
        a.lda('long', offer)
        a.beq('rel', f'skip_{name}_action')
        a.jsl('long', 0x82F3BE)
        a.asl()
        a.inc()  # native cursor values are 1, 3, 5, ...
        a.sta('long', row)
        a.lda('#', descriptor & 0xFFFF)
        a.jsr('abs', 'append_action')
        a.lda('#', 0x4000 + 8 * tile)
        a.jsr('abs', f'{name}_upload_label')
        a.label(f'skip_{name}_action')
    a.plx()  # displaced PLX and menu count read
    a.jsl('long', 0x82F3BE)
    a.jml('long', 0x85E254)

    a.label('append_action')
    a.sta('abs', 0x0540)
    a.sep('#8', 0x20)
    a.lda('#', ACTION_ROW >> 16)
    a.sta('abs', 0x0542)
    a.rep('#8', 0x20)
    a.jsl('long', 0x82F343)
    a.inc('abs', 0x0545)
    a.inc('abs', 0x0545)
    a.rts()

    a.label('trade_action_input')
    a.lda('dp', 0xE8)
    a.bit('#', 0x0080)
    a.beq('rel', 'trade_action_original')
    a.lda('abs,x', 0x1097)
    a.cmp('long', ROW)
    a.beq('rel', 'open_trade_action')
    a.cmp('long', convoy.ROW)
    a.bne('rel', 'trade_action_original')
    a.jsl('long', 0x8582AC)
    a.jsl('long', 0x858516)
    a.bne('rel', 'trade_action_original')
    a.lda('long', convoy.OFFER)
    a.beq('rel', 'trade_action_original')
    a.sta('long', convoy.OPEN)
    a.bra('rel', 'exchange_sound')
    a.label('open_trade_action')
    a.jsl('long', 0x8582AC)
    a.jsl('long', 0x858516)
    a.bne('rel', 'trade_action_original')
    a.lda('long', OFFER)
    a.beq('rel', 'trade_action_original')
    a.sta('long', OPEN)
    a.label('exchange_sound')
    a.lda('#', 0x0A)
    a.jsl('long', 0x808FAD)
    a.rtl()
    a.label('trade_action_original')
    a.jml('long', 0x8583F8)

    a.label('trade_castle_menu')
    a.lda('long', OFFER)
    a.beq('rel', 'trade_castle_services')
    a.lda('#', 0x4000 + 8 * CASTLE_LABEL_TILE)
    a.jsr('abs', 'castle_trade_upload_label')
    a.label('trade_castle_services')
    a.jsl('long', 0x87EF46)
    a.pha()
    a.lda('long', convoy.MODE)
    a.bit('#', 1)
    a.beq('rel', 'castle_service_flags')
    a.lda('long', convoy.OFFER)
    a.bne('rel', 'castle_service_flags')
    a.pla()
    a.op('and', '#', 0xFFEF)
    a.rtl()
    a.label('castle_service_flags')
    a.pla()
    a.rtl()

    a.label('trade_castle_input')
    a.lda('abs', 0x0895)
    a.cmp('#', 2)
    a.beq('rel', 'castle_supply_input')
    a.cmp('#', 1)
    a.bne('rel', 'trade_castle_original')
    a.lda('long', OFFER)
    a.beq('rel', 'trade_castle_original')
    a.sta('long', OPEN)
    a.lda('#', 0x0A)
    a.jsl('long', 0x808FAD)
    a.label('trade_castle_original')
    a.jml('long', 0x87EF46)

    a.label('castle_supply_input')
    a.lda('long', convoy.MODE)
    a.bit('#', 1)
    a.beq('rel', 'trade_castle_original')
    a.jsl('long', 0x87EF46)
    a.pha()
    a.bit('#', 0x10)
    a.beq('rel', 'castle_supply_done')
    a.lda('long', convoy.OFFER)
    a.beq('rel', 'castle_supply_done')
    a.sta('long', convoy.OPEN)
    a.lda('#', 0x0A)
    a.jsl('long', 0x808FAD)
    a.label('castle_supply_done')
    a.pla()
    a.op('and', '#', 0xFFEF)
    a.rtl()

    a.label('trade_castle_draw')
    a.cpx('#', 0x150B)  # the castle window's former Pawn Shop cell
    a.bne('rel', 'trade_castle_blank')
    a.lda('long', OFFER)
    a.beq('rel', 'trade_castle_blank')
    # Clear the disabled shop caption in its original palette before drawing
    # the centered Trade label in the palette for active services.
    a.jsl('long', 0x879354)
    a.phx()
    a.inx()
    a.inx()
    a.inx()
    a.lda('#', 'trade_castle_text')
    a.sta('dp', 0x24)
    a.sep('#8', 0x20)
    a.phk()
    a.pla()
    a.sta('dp', 0x26)
    a.rep('#8', 0x20)
    a.lda('abs', 0x053A)
    a.pha()
    a.lda('#', 0x3C00)
    a.sta('abs', 0x053A)
    a.jsl('long', 0x879354)
    a.pla()
    a.sta('abs', 0x053A)
    a.plx()
    a.rtl()
    a.label('trade_castle_blank')
    a.jml('long', 0x879354)

    for name, (graphics, size) in (('trade', trade_label), ('convoy', convoy_label),
                                    ('castle_trade', (castle_graphics, castle_size))):
        a.label(f'{name}_upload_label')
        a.phx()
        a.phy()
        a.tay()
        for dp in (0, 2, 0x24, 0x25):
            a.lda('dp', dp)
            a.pha()
        # Naga draws the bottom half 16 tiles after the top. Transfer each
        # half on its own so padding can't erase the neighboring label.
        a.sty('dp', 2)
        a.phy()
        for half in range(2):
            if half:
                a.pla()
                a.clc()
                a.adc('#', 16 * 8)
                a.sta('dp', 2)
            source = graphics + half * size
            a.lda('#', source & 0xFFFF)
            a.sta('dp', 0x24)
            a.sep('#8', 0x20)
            a.lda('#', source >> 16)
            a.sta('dp', 0x26)
            a.rep('#8', 0x20)
            a.lda('#', size)
            a.sta('dp', 0)
            a.jsl('long', 0x80A58C)
        for dp in (0x25, 0x24, 2, 0):
            a.pla()
            a.sta('dp', dp)
        a.ply()
        a.plx()
        a.rts()

    a.label('trade_castle_text')
    a.data(text + b'\0\0')
