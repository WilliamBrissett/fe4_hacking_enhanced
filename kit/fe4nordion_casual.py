"""Campaign mode, temporary defeats, and Casual Valkyrie for Li'l Nordion."""

from asm65816 import Asm
import fe4nordion_gold as gold
import fe4nordion_convoy as convoy
import fe4nordion_growth as growth
import fe4nordion_trade as trade
from fe4nordion_bugfixes import patch_bytes
from fe4names import render, to_tiles


# Permanent event flag 255 is the campaign mode. Flags 129–152 track defeats
# by generation ID. The stock save codec already stores all 256 flags.
MODE = 0x7E52B6
DEFEATS = 0x7E52A7
CHOOSER = 0x7E52B5  # transient title graphics and selection state
GROWTH_CHOICE = trade.PAGE + 1
SELECTED = 0x056F
ITEM = 0x0583
VALKYRIE = 0x62
FORTIFY_EFFECT = 5
DEPLOYMENT_STATE = 0x7E438B
DEPLOYMENT_UNIT = 0x7E46EB
DEPLOYMENT_FACTION = 0x7E477B
DEPLOYMENT_BUFFER = 0x7E489B


# Title BG3 uses word addresses $4800 (map) and $5000 (2bpp tiles).
# The original title list lives in $7E:8388. Keep its buffer for B / Back.
TITLE_MAP = 0x4800
MODE_TILE = 0x180
MODE_TILE_VRAM = 0x5000 + MODE_TILE * 8
TITLE_PALETTE = 0x013A  # colors 1–3 of the title screen's unused BG3 palette 7
COLOR_MATH = 0x9B  # CGADSUB shadow
BG3_COLOR_MATH = 0x0004
MODIFIER_BAND = 0x1C0  # tilemap rows 7–14, first three modifiers
GROWTH_BAND = 0x3C0    # tilemap rows 15–16, growth modifier
GROWTH_BAND_END = 0x440
MODIFIER_MAPS = 4 * 8  # four cursor rows and three binary modifiers


def mode_pictures():
    """Build the campaign and modifier BG3 maps with shared tiles."""
    tiles = {}
    maps = []

    def write_text(pixels, text, x, y, color=2):
        rows, _ = render(text)
        for dy, row in enumerate(rows[3:]):
            for dx, pixel in enumerate(row):
                if pixel == 2:
                    pixels[y + dy][x + dx] = color

    # Draw the first three modifiers separately from the five growth values.
    # Each band includes the cursor when it is on a row in that band.
    first_growth_map = 2 + MODIFIER_MAPS
    for option in range(first_growth_map + 2 * len(growth.OPTIONS)):
        second = option >= 2
        alternate = option == 1
        growth_band = option >= first_growth_map
        pixels = [bytearray(256) for _ in range(256)]
        left, right, top, bottom = 32, 235, 25, 204
        for y in range(top, bottom):
            for x in range(left, right):
                edge = min(x - left, right - x - 1, y - top, bottom - y - 1)
                pixels[y][x] = 3 if edge in (0, 3) else 1
        for y in (52, 176):
            pixels[y][left + 12:right - 12] = bytes((3,)) * (right - left - 24)

        if second:
            write_text(pixels, 'Gameplay modifiers', 87, 35, 3)
            values = option - 2
            growth_value = 0
            if growth_band:
                growth_value, selected = divmod(option - first_growth_map, 2)
                values = 24 * selected
            cursor_y = 60 + (values >> 3) * 20
            rows = (('Pawn Shop', not (values & 1)), ('Global Gold', bool(values & 2)),
                    ('Global Convoy', bool(values & 4)))
            for row, (label, enabled) in enumerate(rows):
                y = 60 + row * 20
                write_text(pixels, label, 55, y)
                write_text(pixels, 'Yes' if enabled else 'No', 184 if enabled else 187, y, 3)
                for dy, dx in enumerate((3, 2, 1, 0, 1, 2, 3)):
                    pixels[y + 1 + dy][171 + dx] = 3
                    pixels[y + 1 + dy][207 - dx] = 3
            option_text = growth.OPTIONS[growth_value]
            text_pixels, _ = render(option_text)
            width = 1 + max(x for row in text_pixels for x, pixel in enumerate(row) if pixel == 2)
            write_text(pixels, 'Growth Modifier', 55, 120)
            write_text(pixels, option_text, 189 - width // 2, 120, 3)
            for dy, dx in enumerate((3, 2, 1, 0, 1, 2, 3)):
                pixels[121 + dy][160 + dx] = 3
                pixels[121 + dy][218 - dx] = 3
        else:
            cursor_y = 106 if alternate else 60
            write_text(pixels, 'Select a game mode', 84, 35, 3)
            write_text(pixels, 'Classic Mode', 55, 60, 2 if alternate else 3)
            write_text(pixels, 'Fallen allies stay defeated.', 55, 75)
            write_text(pixels, 'Valkyrie can revive one ally.', 55, 88)
            write_text(pixels, 'Casual Mode', 55, 106, 3 if alternate else 2)
            write_text(pixels, 'Fallen allies return next chapter.', 55, 121)
            write_text(pixels, 'Losing Sigurd or Seliph ends the game.', 55, 134)
            write_text(pixels, 'Valkyrie fully heals and cures', 55, 147)
            write_text(pixels, 'every ally on the map.', 55, 160)
        write_text(pixels, 'A / Start: Confirm    B: Back', 68, 184)
        for dy, width in enumerate((1, 2, 3, 4, 5, 4, 3, 2, 1)):
            pixels[cursor_y + dy][45:45 + width] = bytes((3,)) * width

        tilemap = bytearray()
        for y in range(0, 256, 8):
            for x in range(0, 256, 8):
                rows = [row[x:x + 8] for row in pixels[y:y + 8]]
                tile = bytes(to_tiles(rows + [bytes(8)] * 8, 1)[:16])
                if any(tile):
                    number = tiles.setdefault(tile, MODE_TILE + len(tiles))
                    entry = 0x3C00 | number  # BG3 priority and palette 7
                else:
                    entry = 0x03FF  # native title menu's transparent tile
                tilemap += entry.to_bytes(2, 'little')
        if option == 2:
            maps.append(tilemap)  # full modifier screen, including the border
        if growth_band:
            maps.append(tilemap[GROWTH_BAND:GROWTH_BAND_END])
        elif second:
            maps.append(tilemap[MODIFIER_BAND:GROWTH_BAND])
        else:
            maps.append(tilemap)
    if MODE_TILE + len(tiles) >= 0x03FF:
        raise ValueError('campaign menu tiles exceed the title BG3 tile space')
    return b''.join(tiles), maps


def queue_title_graphic(a, source, size, target):
    a.lda('#', source & 0xFFFF)
    a.sta('dp', 0x24)
    a.sep('#8', 0x20)
    a.lda('#', source >> 16)
    a.sta('dp', 0x26)
    a.rep('#8', 0x20)
    a.lda('#', size)
    a.sta('dp', 0)
    a.lda('#', target)  # VRAM word address for VMADD
    a.sta('dp', 2)
    a.jsl('long', 0x80A58C)


def campaign_menu(a, gfx, size, classic, casual, modifier_base, *modifiers):
    chunks = (size + 2399) // 2400
    a.label('new_game')
    a.lda('long', CHOOSER)
    a.bit('#', 0xFF)  # distinguish the native menu from the legacy port overlay handshake
    a.beq('far', 'first_upload')
    a.op('and', '#', 0xFF)
    for chunk in range(1, chunks):
        a.cmp('#', chunk)
        a.beq('far', f'upload_{chunk}')
    a.cmp('#', chunks)
    a.beq('far', 'first_option')
    a.lda('dp', 0xE8)  # newly pressed SNES buttons
    a.bit('#', 0x8000)
    a.bne('far', 'cancel')
    a.bit('#', 0x1080)
    a.bne('far', 'confirm')
    a.lda('long', trade.PAGE)
    a.bit('#', 1)
    a.bne('rel', 'modifier_input')
    a.lda('dp', 0xE8)
    a.bit('#', 0x0800)
    a.bne('far', 'first_option')
    a.bit('#', 0x0400)
    a.beq('far', 'wait')
    a.lda('#', 0x11)
    a.bra('far', 'draw_option')
    a.label('modifier_input')
    a.lda('dp', 0xE8)
    a.bit('#', 0x0800)
    a.bne('rel', 'modifier_up')
    a.bit('#', 0x0400)
    a.bne('rel', 'modifier_down')
    a.bit('#', 0x0300)  # Left or Right
    a.beq('far', 'wait')
    a.lda('long', CHOOSER)
    a.op('and', '#', 0x18)
    a.cmp('#', 0x18)
    a.beq('rel', 'cycle_growth')
    for _ in range(3):
        a.lsr()
    a.asl()
    a.tax()
    a.lda('long,x', 'modifier_bits')
    a.sta('dp', 0)
    a.lda('long', CHOOSER)
    a.op('and', '#', 0x3F)
    a.op('eor', 'abs', 0x0000)
    a.bra('far', 'draw_option')
    a.label('cycle_growth')
    a.lda('dp', 0xE8)
    a.bit('#', 0x0200)  # Left
    a.bne('rel', 'cycle_growth_left')
    a.lda('long', GROWTH_CHOICE)
    a.op('and', '#', 0xFF)
    a.inc()
    a.cmp('#', len(growth.OPTIONS))
    a.bcc('rel', 'save_growth_choice')
    a.lda('#', 0)
    a.bra('rel', 'save_growth_choice')
    a.label('cycle_growth_left')
    a.lda('long', GROWTH_CHOICE)
    a.op('and', '#', 0xFF)
    a.bne('rel', 'previous_growth')
    a.lda('#', len(growth.OPTIONS))
    a.label('previous_growth')
    a.dec()
    a.label('save_growth_choice')
    store_byte(a, GROWTH_CHOICE)
    a.lda('long', CHOOSER)
    a.op('and', '#', 0xFF)
    a.bra('rel', 'draw_option')
    a.label('modifier_up')
    a.lda('long', CHOOSER)
    a.op('and', '#', 0x3F)
    a.cmp('#', 0x28)
    a.bcc('rel', 'wait')
    a.sec()
    a.sbc('#', 8)
    a.bra('rel', 'draw_option')
    a.label('modifier_down')
    a.lda('long', CHOOSER)
    a.op('and', '#', 0x3F)
    a.cmp('#', 0x38)
    a.bcs('rel', 'wait')
    a.clc()
    a.adc('#', 8)
    a.bra('rel', 'draw_option')
    a.label('first_option')
    a.lda('#', 0x10)
    a.label('draw_option')
    a.jsr('abs', 'draw_selection')
    a.label('wait')
    a.jml('long', 0x91D898)

    a.label('first_upload')
    # Upload the tiles in batches to stay within the title vblank budget.
    a.lda('#', BG3_COLOR_MATH)
    a.trb('dp', COLOR_MATH)
    for i, color in enumerate((0x0465, 0x5FBF, 0x16DF)):
        a.lda('#', color)
        a.sta('abs', TITLE_PALETTE + i * 2)
    a.lda('#', 0)
    store_byte(a, trade.PAGE)
    for chunk in range(chunks):
        a.label(f'upload_{chunk}')
        a.lda('#', chunk + 1)
        store_byte(a, CHOOSER)
        offset = chunk * 2400
        queue_title_graphic(a, gfx + offset, min(2400, size - offset), MODE_TILE_VRAM + offset // 2)
        a.bra('far', 'wait')

    a.label('draw_selection')
    a.pha()
    store_byte(a, CHOOSER)
    a.lda('long', trade.PAGE)
    a.bit('#', 1)
    a.bne('rel', 'draw_modifier')
    a.pla()
    a.bit('#', 1)
    a.bne('rel', 'draw_casual')
    queue_title_graphic(a, classic, 0x800, TITLE_MAP)
    a.rts()
    a.label('draw_casual')
    queue_title_graphic(a, casual, 0x800, TITLE_MAP)
    a.rts()
    a.label('draw_modifier')
    a.pla()
    a.op('and', '#', 0x1F)
    a.jsr('abs', 'draw_modifier_rows')
    a.lda('long', CHOOSER)
    a.op('and', '#', 0x18)
    a.cmp('#', 0x18)
    a.lda('#', 0)
    a.rol()  # carry set for the fourth row, selecting its cursor variant
    a.sta('dp', 0)
    a.lda('long', GROWTH_CHOICE)
    a.op('and', '#', 0xFF)
    a.asl()
    a.adc('dp', 0)
    a.jsr('abs', 'draw_growth_row')
    a.rts()

    for name, start, end, addresses in (
        ('modifier_rows', MODIFIER_BAND, GROWTH_BAND, modifiers[:MODIFIER_MAPS]),
        ('growth_row', GROWTH_BAND, GROWTH_BAND_END, modifiers[MODIFIER_MAPS:]),
    ):
        a.label(f'draw_{name}')
        a.asl()
        a.tax()
        a.lda('long,x', f'{name}_low')
        a.sta('dp', 0x24)
        a.lda('long,x', f'{name}_high')
        a.sta('dp', 0x25)
        a.lda('#', end - start)
        a.sta('dp', 0)
        a.lda('#', TITLE_MAP + start // 2)
        a.sta('dp', 2)
        a.jsl('long', 0x80A58C)
        a.rts()
        a.label(f'{name}_low')
        a.data(b''.join((address & 0xFFFF).to_bytes(2, 'little') for address in addresses))
        a.label(f'{name}_high')
        a.data(b''.join((address >> 8).to_bytes(2, 'little') for address in addresses))
    a.label('modifier_bits')
    a.data(bytes.fromhex('01 00 02 00 04 00'))

    a.label('cancel')
    a.lda('long', trade.PAGE)
    a.bit('#', 1)
    a.beq('rel', 'return_to_title')
    a.lda('#', 0)
    store_byte(a, trade.PAGE)
    a.lda('long', MODE)
    a.op('and', '#', 0x80)
    for _ in range(7):
        a.lsr()
    a.op('ora', '#', 0x10)
    a.bra('far', 'draw_option')
    a.label('return_to_title')
    queue_title_graphic(a, 0x7E8388, 0x800, TITLE_MAP)
    a.jsr('abs', 'restore_title_colors')
    a.lda('#', 1)
    a.sta('abs', 0x0304)
    a.lda('#', 0xFFFF)
    a.sta('abs', 0x1864)
    a.lda('#', 0)
    store_byte(a, CHOOSER)
    a.bra('far', 'wait')

    a.label('confirm')
    a.lda('long', trade.PAGE)
    a.bit('#', 1)
    a.bne('rel', 'confirm_modifier')
    a.lda('long', CHOOSER)
    a.op('and', '#', 1)
    for _ in range(7):
        a.asl()
    store_byte(a, MODE)
    a.lda('#', 0)
    store_byte(a, GROWTH_CHOICE)
    a.lda('#', 1)
    store_byte(a, trade.PAGE)
    a.lda('#', 0x20)
    store_byte(a, CHOOSER)
    queue_title_graphic(a, modifier_base, 0x800, TITLE_MAP)
    a.bra('far', 'wait')
    a.label('confirm_modifier')
    a.lda('long', CHOOSER)
    a.bit('#', 4)
    a.beq('rel', 'check_trade_host')
    a.lda('long', convoy.HOST)
    a.op('and', '#', 0xFF)
    a.cmp('#', convoy.HOST_VERSION)
    a.bne('rel', 'modifier_unavailable')
    a.label('check_trade_host')
    a.lda('long', CHOOSER)
    a.bit('#', 1)
    a.beq('rel', 'start')
    a.lda('long', trade.HOST)
    a.op('and', '#', 0xFF)
    a.cmp('#', trade.HOST_VERSION)
    a.beq('rel', 'start')
    a.label('modifier_unavailable')
    a.lda('#', 0x22)
    a.jsl('long', 0x808FAD)
    a.bra('far', 'wait')
    a.label('start')
    a.lda('long', CHOOSER)
    a.op('and', '#', 1)
    store_byte(a, trade.TRADE_MODE)
    a.lda('long', CHOOSER)
    a.lsr()
    a.op('and', '#', 1)
    store_byte(a, gold.ENABLED)
    a.lda('long', CHOOSER)
    a.lsr()
    a.lsr()
    a.op('and', '#', 1)
    a.sta('dp', 0)
    a.lda('long', GROWTH_CHOICE)
    a.op('and', '#', 0xFF)
    for _ in range(growth.MODE_SHIFT):
        a.asl()
    a.op('ora', 'dp', 0)
    store_byte(a, convoy.MODE)
    a.lda('#', 0)
    a.sta('long', gold.LOW)
    a.sta('long', gold.HIGH)
    a.jsr('abs', 'restore_title_colors')
    a.lda('#', 0)
    store_byte(a, CHOOSER)
    store_byte(a, trade.PAGE)
    clear_defeats(a)
    a.stz('abs', 0x185A)
    a.stz('abs', 0x1864)
    a.jml('long', 0x91E6DE)
    a.label('restore_title_colors')
    a.lda('#', BG3_COLOR_MATH)
    a.tsb('dp', COLOR_MATH)
    for i in range(3):
        a.stz('abs', TITLE_PALETTE + i * 2)
    a.rts()


def store_byte(a, address):
    a.sep('#8', 0x20)
    a.sta('long', address)
    a.rep('#8', 0x20)


def clear_defeats(a):
    a.sta('long', DEFEATS)
    a.sta('long', DEFEATS + 2)


def casualty_hooks(a):
    a.label('casual_defeat_flag')
    a.lda('long', MODE)
    a.bit('#', 0x80)
    a.beq('rel', 'no_defeat_flag')
    a.jsl('long', 0x849716)  # faction slot, zero for the player's army
    a.op('ora', '#', 0)
    a.bne('rel', 'no_defeat_flag')
    a.jsl('long', 0x84A358)  # accepts both living and defeated units
    a.cmp('#', 2)  # Sigurd and Seliph use ID 1
    a.bcc('rel', 'no_defeat_flag')
    a.cmp('#', 25)
    a.bcs('rel', 'no_defeat_flag')
    a.clc()
    a.adc('#', 128)
    a.sec()
    a.rtl()
    a.label('no_defeat_flag')
    a.clc()
    a.rtl()

    a.label('record_escape')
    # Escape removes the unit from the game's roster. A Casual combat
    # defeat needs the ordinary defeated entry so the unit can return.
    a.php()
    a.pha()
    a.jsl('long', 'casual_defeat_flag')
    a.bcs('rel', 'set_defeat_flag')
    a.pla()
    a.plp()
    a.jml('long', 0x84B1C8)

    a.label('record_defeat')
    a.php()
    a.pha()
    a.jsl('long', 'casual_defeat_flag')
    a.bcc('rel', 'do_death')
    a.label('set_defeat_flag')
    a.jsl('long', 0x8680BE)
    a.label('do_death')
    a.pla()
    a.plp()
    a.jml('long', 0x84A982)

    a.label('count_loss')
    # A is already the loss-table index (generation ID - 1, plus 24 in Gen 2).
    a.php()
    a.pha()
    a.jsl('long', 'temporary_defeat')
    a.bcc('rel', 'do_count_loss')
    a.pla()
    a.plp()
    a.rtl()
    a.label('do_count_loss')
    a.pla()
    a.plp()
    a.jml('long', 0x91EB0F)

    a.label('death_event')
    # Combat death events can permanently remove a unit or its partner.
    # Retreat dialogue remains in the normal battle-quote dispatch.
    a.php()
    a.pha()
    a.jsl('long', 'temporary_defeat')
    a.bcc('rel', 'do_death_event')
    a.pla()
    a.plp()
    a.clc()
    a.rtl()
    a.label('do_death_event')
    a.pla()
    a.plp()
    a.jml('long', 0x8682BC)

    a.label('temporary_defeat')
    a.jsl('long', 'casual_defeat_flag')
    a.bcs('rel', 'test_defeat_flag')
    a.rtl()
    a.label('test_defeat_flag')
    a.jml('long', 0x86812E)

    a.label('chapter_clear')
    a.php()
    a.pha()
    a.lda('long', MODE)
    a.bit('#', 0x80)
    a.beq('rel', 'save_turncount')
    a.phx()
    a.phy()
    for address in (SELECTED, 0x0574, 0x0580):
        a.lda('abs', address)
        a.pha()
    a.ldx('#', 1)
    a.label('next_roster_unit')
    a.stx('abs', 0x0574)
    a.lda('#', 0)
    a.jsl('long', 0x84BEF4)  # select the player's unit at this roster slot
    a.lda('abs', SELECTED)
    a.beq('rel', 'roster_end')
    a.jsl('long', 0x8495E5)
    a.bit('#', 0x0200)
    a.beq('rel', 'advance_roster')
    a.jsl('long', 0x84A358)
    a.clc()
    a.adc('#', 128)
    a.jsl('long', 0x86812E)
    a.bcc('rel', 'advance_roster')
    a.jsl('long', 0x84A9B6)
    a.label('advance_roster')
    a.inx()
    a.bra('rel', 'next_roster_unit')
    a.label('roster_end')
    a.lda('#', 0)
    clear_defeats(a)
    for address in (0x0580, 0x0574, SELECTED):
        a.pla()
        a.sta('abs', address)
    a.ply()
    a.plx()
    a.label('save_turncount')
    a.pla()
    a.plp()
    a.jml('long', 0x81B2AA)


def staff_hooks(a, description_slot):
    # Return carry set for Casual Valkyrie, preserving A and X for callers.
    a.label('is_casual_valkyrie')
    a.pha()
    a.phx()
    a.lda('long', MODE)
    a.bit('#', 0x80)
    a.beq('rel', 'other_staff')
    a.ldx('abs', ITEM)
    a.lda('long,x', 0x830000)
    a.op('and', '#', 0xFF)
    a.cmp('#', VALKYRIE)
    a.bne('rel', 'other_staff')
    a.plx()
    a.pla()
    a.sec()
    a.rtl()
    a.label('other_staff')
    a.plx()
    a.pla()
    a.clc()
    a.rtl()

    a.label('staff_effect')
    a.jsl('long', 'is_casual_valkyrie')
    a.bcc('rel', 'original_effect')
    a.lda('#', FORTIFY_EFFECT)
    a.rtl()
    a.label('original_effect')
    a.lda('abs,x', 6)
    a.op('and', '#', 0xFF)
    a.rtl()

    a.label('staff_available')
    a.jsl('long', 'is_casual_valkyrie')
    a.bcc('rel', 'original_available')
    a.lda('abs', 0x0D79)
    a.bit('#', 0x20)  # stock castle-menu flag
    a.bne('rel', 'castle')
    a.sec()
    a.rtl()
    a.label('castle')
    a.clc()
    a.rtl()
    a.label('original_available')
    a.phx()
    a.jsl('long', 0x87E40A)
    a.jml('long', 0x87E6AA)

    a.label('staff_range')
    # Untargeted staff rounds use a dummy distance of one tile. Valkyrie's
    # original range is zero, so permit this action before the range check.
    a.lda('abs,x', 0x28)
    a.cmp('#', VALKYRIE)
    a.bne('rel', 'original_range')
    a.lda('long', MODE)
    a.bit('#', 0x80)
    a.beq('rel', 'original_range')
    a.sec()
    a.jml('long', 0x84E4EC)
    a.label('original_range')
    a.sec()
    a.lda('long', 0x7E4EAB)
    a.jml('long', 0x84E4DC)

    a.label('staff_heal')
    a.php()
    a.jsl('long', 'is_casual_valkyrie')
    a.bcs('rel', 'heal_all')
    a.plp()
    a.jml('long', 0x87E89A)
    a.label('heal_all')
    a.phx()
    a.phy()
    a.lda('abs', SELECTED)
    a.pha()
    a.jsl('long', 0x849716)
    a.pha()  # caster's faction
    a.ldy('#', 0)
    a.label('map_unit')
    a.tyx()
    a.lda('long,x', DEPLOYMENT_STATE)
    a.op('and', '#', 0xE0)  # alive, visible and not defeated
    a.cmp('#', 0x80)
    a.bne('rel', 'advance_map')
    a.lda('long,x', DEPLOYMENT_FACTION)
    a.tax()
    a.lda('sr', 1)
    a.jsl('long', 0x84C15F)
    a.cmp('#', 0)  # own faction
    a.beq('rel', 'heal_unit')
    a.cmp('#', 2)  # explicit allied-faction bit (called Neutral in the source)
    a.bne('rel', 'advance_map')
    a.label('heal_unit')
    a.tyx()
    a.lda('long,x', DEPLOYMENT_UNIT)
    a.beq('rel', 'advance_map')
    a.sta('abs', SELECTED)
    a.jsl('long', 0x849AE5)
    a.jsl('long', 0x8498D9)
    a.jsl('long', 0x849768)
    a.cmp('#', 4)  # Silence, Sleep, and Berserk are the map ailments
    a.bcc('rel', 'advance_map')
    a.lda('#', 0)
    a.jsl('long', 0x84977B)
    a.lda('#', 0)
    a.jsl('long', 0x84983C)
    a.lda('long,x', DEPLOYMENT_BUFFER)
    a.op('and', '#', 0xDFFF)
    a.sta('long,x', DEPLOYMENT_BUFFER)
    a.lda('long,x', DEPLOYMENT_STATE)
    a.op('and', '#', 0xDFFF)
    a.sta('long,x', DEPLOYMENT_STATE)
    a.label('advance_map')
    a.iny()
    a.iny()
    a.cpy('#', 72 * 2)
    a.bcc('rel', 'map_unit')
    a.pla()
    a.pla()
    a.sta('abs', SELECTED)
    a.ply()
    a.plx()
    a.plp()
    a.rtl()

    a.label('staff_help')
    a.cmp('#', VALKYRIE)
    a.bne('rel', 'description_index')
    a.jsl('long', 'is_casual_valkyrie')
    a.bcc('rel', 'description_index')
    a.lda('#', description_slot)
    a.label('description_index')
    for _ in range(4):
        a.asl()
    a.tax()
    a.rtl()

    a.label('staff_animation')
    a.lda('abs', 0x4EDD)
    # Both animation selectors single out the resurrection item. Let the
    # Casual staff use the ordinary staff animation route instead.
    a.cmp('#', VALKYRIE)
    a.bne('rel', 'animation_done')
    a.lda('long', MODE)
    a.bit('#', 0x80)
    a.beq('rel', 'resurrection_animation')
    a.lda('#', 0x5C)  # compare as Fortify for animation classification only
    a.cmp('#', VALKYRIE)
    a.rtl()
    a.label('resurrection_animation')
    a.lda('#', VALKYRIE)
    a.cmp('#', VALKYRIE)
    a.label('animation_done')
    a.rtl()


def description_picture():
    # Naga displays both 64-pixel halves of each 128x16 row.
    picture = bytearray()
    for halves in (('Fully heals', 'and cures'), ('all allies', 'on the map.'), ('', '')):
        rows = []
        for line in halves:
            pixels, width = render(line)
            if width > 8:
                raise ValueError(f'Valkyrie help text too wide: {line!r}')
            rows.append([row + [0] * (64 - len(row)) for row in pixels])
        picture += to_tiles([left + right for left, right in zip(*rows)], 16)
    return picture


def apply(rom, far, traded_names):
    description_slot = 138  # first unused Naga item-help slot, not an item ID
    picture = description_picture()
    # Naga loads the tile count as a word, including the pointer's low byte.
    # Match the original graphics' alignment so it remains a 48-tile DMA.
    picture_start = (far.alloc(len(picture) + 0xFF) + 0xFF) & ~0xFF
    rom[picture_start:picture_start + len(picture)] = picture
    patch_bytes(rom, 0x507000 + 16 * description_slot, b'\x00' * 16,
                bytes((0x30,)) + picture_start.to_bytes(3, 'little') + b'\x00' * 12)

    tiles, maps = mode_pictures()
    assets = []
    for data in (tiles, *maps):
        address = far.alloc(len(data))
        rom[address:address + len(data)] = data
        assets.append(address)

    a = Asm(0x700000)
    campaign_menu(a, assets[0], len(tiles), *assets[1:])
    casualty_hooks(a)
    staff_hooks(a, description_slot)
    trade.emit(a, trade.item_labels(rom, far, traded_names))
    trade.action_hooks(a,
        trade.action_label(rom, far, 'Trade', trade.ACTION_ROW, trade.MAP_LABEL_TILE),
        trade.action_label(rom, far, 'Convoy', trade.CONVOY_ACTION_ROW, trade.CONVOY_LABEL_TILE))
    convoy.emit(a)
    growth.emit(a)
    a.origin = far.alloc(len(a.assemble()))
    code = a.assemble()
    rom[a.origin:a.origin + len(code)] = code

    def hook(address, original, label, jump=False):
        expected = bytes.fromhex(original)
        replacement = bytes((0x5C if jump else 0x22,)) + a.labels[label].to_bytes(3, 'little')
        patch_bytes(rom, address, expected, replacement.ljust(len(expected), b'\xEA'))

    hook(0x809D57, '22 03 99 80', 'trade_frame')
    hook(0x80B30D, '22 03 99 80', 'trade_frame')
    hook(trade.ACTION_MENU, 'FA 22 BE F3 82', 'trade_action_add', jump=True)
    hook(0x85E378, '22 F8 83 85', 'trade_action_input')
    hook(trade.CASTLE_MENU, '22 46 EF 87', 'trade_castle_menu')
    hook(trade.CASTLE_INPUT, '22 46 EF 87', 'trade_castle_input')
    hook(0x8A988D, '22 54 93 87', 'trade_castle_draw')
    hook(0x87E1B5, 'E2 20 A5 00 9D 02 00 C2 20', 'convoy_set_supply', jump=True)
    hook(0x84C010, '22 D8 CD 8B', 'convoy_recruit')
    hook(0x87FBEC, '48 BD 03 00', 'convoy_save_owner', jump=True)
    hook(0x87FC8B, 'BD 03 00 89 00 FE', 'convoy_load_owner', jump=True)
    growth.hooks(hook)
    hook(0x87EF57, 'BD 05 00 29 FF 00', 'castle_services')
    hook(0x91E6D8, '9C 5A 18 9C 64 18', 'new_game', jump=True)
    hook(0x84B944, '22 82 A9 84', 'record_defeat')
    hook(0x84B94A, '22 C8 B1 84', 'record_escape')
    hook(0x84B97D, '22 0F EB 91', 'count_loss')
    hook(0x84B993, '22 BC 82 86', 'death_event')
    hook(0x8699D1, '22 AA B2 81', 'chapter_clear')
    hook(0x87E418, 'BD 06 00 29 FF 00', 'staff_effect')
    hook(0x87E6A5, 'DA 22 0A E4 87', 'staff_available', jump=True)
    hook(0x84E4D7, '38 AF AB 4E 7E', 'staff_range', jump=True)
    hook(0x84E9B7, '22 9A E8 87', 'staff_heal')
    hook(0x512318, '0A 0A 0A 0A AA', 'staff_help')
    hook(0x512715, '0A 0A 0A 0A AA', 'staff_help')
    # The two animation checks each have a three-byte LDA before the CMP.
    hook(0x84DE4B, 'AD DD 4E C9 62 00', 'staff_animation')
    hook(0x84DEB1, 'AD DD 4E C9 62 00', 'staff_animation')
