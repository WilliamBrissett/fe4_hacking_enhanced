"""Campaign mode, temporary defeats, and Casual Valkyrie for Li'l Nordion."""

from asm65816 import Asm
from fe4nordion_bugfixes import patch_bytes
from fe4names import render, to_tiles


# Permanent event flag 255 is the campaign mode. Flags 129–152 track defeats
# by generation ID. The stock save codec already stores all 256 flags.
MODE = 0x7E52B6
DEFEATS = 0x7E52A7
CHOOSER = 0x7E52B5  # cleared before the title handler enters the chronology
SELECTED = 0x056F
ITEM = 0x0583
VALKYRIE = 0x62
FORTIFY_EFFECT = 5
DEPLOYMENT_STATE = 0x7E438B
DEPLOYMENT_UNIT = 0x7E46EB
DEPLOYMENT_FACTION = 0x7E477B
DEPLOYMENT_BUFFER = 0x7E489B


def campaign_menu(a):
    # The port advertises the display for this menu by setting $52B5 to 1.
    # The game handles SNES input, including cancel, and owns the chosen mode.
    a.label('new_game')
    a.lda('long', CHOOSER)
    a.op('and', '#', 0xFF)
    a.beq('rel', 'start')
    a.cmp('#', 1)
    a.beq('rel', 'classic_cursor')
    a.lda('dp', 0xE8)  # newly pressed buttons, in SNES hardware bit order
    a.bit('#', 0x8000)
    a.bne('rel', 'cancel')
    a.bit('#', 0x1080)
    a.bne('rel', 'confirm')
    a.bit('#', 0x0800)
    a.bne('rel', 'classic_cursor')
    a.bit('#', 0x0400)
    a.beq('rel', 'wait')
    a.lda('#', 3)
    a.bra('rel', 'set_cursor')
    a.label('classic_cursor')
    a.lda('#', 2)
    a.label('set_cursor')
    store_byte(a, CHOOSER)
    a.label('wait')
    a.jml('long', 0x91D898)  # return through an RTS in the title handler's bank
    a.label('cancel')
    a.lda('#', 1)
    a.sta('abs', 0x0304)
    a.stz('abs', 0x1864)
    a.lda('#', 0)
    store_byte(a, CHOOSER)
    a.bra('rel', 'wait')
    a.label('confirm')
    a.lda('long', CHOOSER)
    a.op('and', '#', 0xFF)
    a.cmp('#', 3)
    a.bne('rel', 'start')
    a.lda('#', 0x80)
    a.bra('rel', 'set_mode')
    a.label('start')
    a.lda('#', 0)
    a.label('set_mode')
    store_byte(a, MODE)
    a.lda('#', 0)
    store_byte(a, CHOOSER)
    clear_defeats(a)
    a.stz('abs', 0x185A)
    a.stz('abs', 0x1864)
    a.jml('long', 0x91E6DE)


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


def apply(rom, far):
    description_slot = 138  # first unused Naga item-help slot, not an item ID
    picture = description_picture()
    # Naga loads the tile count as a word, including the pointer's low byte.
    # Match the original graphics' alignment so it remains a 48-tile DMA.
    picture_start = (far.alloc(len(picture) + 0xFF) + 0xFF) & ~0xFF
    rom[picture_start:picture_start + len(picture)] = picture
    patch_bytes(rom, 0x507000 + 16 * description_slot, b'\x00' * 16,
                bytes((0x30,)) + picture_start.to_bytes(3, 'little') + b'\x00' * 12)

    a = Asm(0x700000)
    campaign_menu(a)
    casualty_hooks(a)
    staff_hooks(a, description_slot)
    a.origin = far.alloc(len(a.assemble()))
    code = a.assemble()
    rom[a.origin:a.origin + len(code)] = code

    def hook(address, original, label, jump=False):
        expected = bytes.fromhex(original)
        replacement = bytes((0x5C if jump else 0x22,)) + a.labels[label].to_bytes(3, 'little')
        patch_bytes(rom, address, expected, replacement.ljust(len(expected), b'\xEA'))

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
