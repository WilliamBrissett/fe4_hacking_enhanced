"""Animated battle HUD and effective critical rates for the Li'l Nordion patch."""
from asm65816 import Asm
from dis65816 import snes_to_file
import fe4lz

ATTACKER, DEFENDER = 0x4EB5, 0x4F15
HUD_DIGIT_COLUMNS = (0x0AF6, 0x0AD8)
SELECTED_UNIT = 0x056F
GET_LUCK = 0x849DE8
SCRIPT_FLAGS = 0x7ECCE6
BATTLE_ROUNDS = 0x7E4F85
INITIATING_DEPLOYMENT = 0x7ECCC6


def install(rom, far, asm):
    code = asm.assemble()
    address = far.alloc(len(code), upper_half=True)
    rom[address:address + len(code)] = code
    return address


def replace(rom, address, expected, data):
    offset = snes_to_file(address)
    if len(expected) != len(data) or rom[offset:offset + len(data)] != expected:
        raise ValueError(f'unexpected battle code at ${address:06X}')
    rom[offset:offset + len(data)] = data


def effective_crit(rom, far):
    """Return the normal strike probability for attacker X and defender Y."""
    a = Asm(0)
    a.phb()
    a.pea('abs', 0x7E7E)
    a.plb()
    a.plb()
    a.lda('abs,y', 0x24)
    a.bit('#', 0x1000)  # Nihil
    a.bne('rel', 'zero')
    a.lda('abs,x', 0x38)
    a.beq('rel', 'end')
    a.cmp('#', 100)
    a.bcs('rel', 'guaranteed')  # Wrath and weapon effectiveness set guaranteed crit
    a.phx()
    a.pha()  # unadjusted rate
    a.lda('abs', SELECTED_UNIT)
    a.pha()
    a.lda('abs,y', 0x06)
    a.beq('rel', 'no_luck')
    a.sta('abs', SELECTED_UNIT)
    a.phy()
    a.jsl('long', GET_LUCK)
    a.ply()
    a.cmp('#', 0xFFFF)  # generic enemies have no Luck field
    a.bne('rel', 'subtract')
    a.label('no_luck')
    a.lda('#', 0)
    a.label('subtract')
    a.pha()
    a.lda('sr', 5)
    a.sec()
    a.sbc('sr', 1)
    a.bcs('rel', 'restore')
    a.lda('#', 0)
    a.label('restore')
    a.tax()
    a.pla()
    a.pla()
    a.sta('abs', SELECTED_UNIT)
    a.pla()
    a.txa()
    a.plx()
    a.bra('rel', 'end')
    a.label('zero')
    a.lda('#', 0)
    a.bra('rel', 'end')
    a.label('guaranteed')
    a.lda('#', 100)
    a.label('end')
    a.plb()
    a.rtl()
    return install(rom, far, a)


def patch_rate_and_hud(rom, far):
    rate = effective_crit(rom, far)
    a = Asm(0)
    a.jsl('long', rate)
    a.cmp('#', 0)
    a.beq('rel', 'no_roll')
    a.jml('long', 0x84E6A3)
    a.label('no_roll')
    a.jml('long', 0x84E6C3)
    hook = install(rom, far, a)
    replace(rom, 0x84E69E, bytes.fromhex('BD 38 00 F0 20'), b'\x5c' + hook.to_bytes(3, 'little') + b'\xea')

    # The animated HUD's shared numeric renderer gets the tilemap column in X.
    # Switch only the two former level slots and preserve the width check.
    a = Asm(0)
    a.cpx('#', HUD_DIGIT_COLUMNS[0])
    a.beq('rel', 'attacker')
    a.cpx('#', HUD_DIGIT_COLUMNS[1])
    a.beq('rel', 'defender')
    a.lda('dp_ind_long,y', 0x24)
    a.bra('rel', 'width')
    a.label('attacker')
    a.phx()
    a.phy()
    a.ldx('#', ATTACKER)
    a.ldy('#', DEFENDER)
    a.bra('rel', 'crit')
    a.label('defender')
    a.phx()
    a.phy()
    a.ldx('#', DEFENDER)
    a.ldy('#', ATTACKER)
    a.label('crit')
    a.lda('long', SCRIPT_FLAGS)
    a.bit('#', 0x10)
    a.bne('rel', 'scripted')
    a.lda('long,x', 0x7E003A)
    a.cmp('#', 0x00FF)  # no attack for this combatant
    a.beq('rel', 'zero')
    a.jsl('long', rate)
    a.bra('rel', 'restore')
    a.label('scripted')
    # Scripted outcomes are already queued by side. The live flags describe
    # only the last resolved strike, so use the first queued strike for X.
    a.lda('#', 0)
    a.cpx('#', ATTACKER)
    a.beq('rel', 'side')
    a.inc()
    a.label('side')
    a.pha()
    a.ldx('#', 0)
    a.label('next_round')
    a.lda('long,x', BATTLE_ROUNDS)
    a.cmp('#', 0xFFFF)
    a.beq('rel', 'no_scripted_attack')
    a.op('and', '#', 0x00FF)
    a.cmp('#', 0x00FE)  # skill activation event
    a.beq('rel', 'skip_round')
    a.op('and', '#', 1)
    a.cmp('sr', 1)
    a.beq('rel', 'scripted_attack')
    a.label('skip_round')
    a.inx()
    a.inx()
    a.cpx('#', 160)
    a.bcc('rel', 'next_round')
    a.label('no_scripted_attack')
    a.pla()
    a.bra('rel', 'zero')
    a.label('scripted_attack')
    a.pla()
    a.lda('long,x', BATTLE_ROUNDS)
    a.bit('#', 4)
    a.beq('rel', 'zero')
    a.lda('#', 100)
    a.bra('rel', 'restore')
    a.label('zero')
    a.lda('#', 0)
    a.label('restore')
    a.ply()
    a.plx()
    a.label('width')
    a.cmp('#', 100)
    a.jml('long', 0x9598D4)
    hook = install(rom, far, a)
    replace(rom, 0x9598CF, bytes.fromhex('B7 24 C9 64 00'), b'\x5c' + hook.to_bytes(3, 'little') + b'\xea')


def patch_weapon_name(rom):
    """Use the slot's explicit right-aligned graphic for the left-side weapon."""
    replace(rom, 0x510E0E, bytes.fromhex('BF 00 00 50'), bytes.fromhex('BF 04 00 50'))
    replace(rom, 0x510E1B, bytes.fromhex('BF 02 00 50'), bytes.fromhex('BF 06 00 50'))
    replace(rom, 0x510E21, bytes.fromhex('BF 01 00 50'), bytes.fromhex('BF 05 00 50'))
    replace(rom, 0x510E25, bytes.fromhex('18 69 00 01'), b'\xea' * 4)


def patch_relationship_support(rom, far):
    """Give eligible counterattacks the same relationship bonus as attacks."""
    # The relationship lookup can check either side. Triangle attacks remain
    # exclusive to the initiator and must not shadow a counter's support.
    a = Asm(0)
    a.lda('dp', 0x14)
    a.cmp('long', INITIATING_DEPLOYMENT)
    a.beq('rel', 'triangle')
    a.jml('long', 0x87BC41)
    a.label('triangle')
    a.lda('dp', 0x1A)
    a.cmp('#', 2)
    a.jml('long', 0x87BC37)
    hook = install(rom, far, a)
    replace(rom, 0x87BC32, bytes.fromhex('A5 1A C9 02 00'), b'\x5c' + hook.to_bytes(3, 'little') + b'\xea')

    # Keep the initiator's original bonus and animation setup. On the counter
    # path, preserve the initiator's animation participants and lookup scratch.
    a = Asm(0)
    a.bne('rel', 'counter')
    a.sta('dp', 0x14)
    a.jml('long', 0x84DA7C)
    a.label('counter')
    a.php()
    a.pha()
    a.lda('abs,x', 0x00)
    a.bmi('rel', 'invalid')
    a.lda('abs,y', 0x00)
    a.bpl('rel', 'lookup')
    a.label('invalid')
    a.pla()
    a.plp()
    a.jml('long', 0x84DAD9)
    a.label('lookup')
    a.phy()
    scratch = (*range(0, 0x28, 2), 0x0571, 0x0573, 0x7F442A, 0x7F442C, 0x7F442E)
    for addr in scratch:
        mode = 'dp' if addr < 0x100 else 'abs' if addr < 0x10000 else 'long'
        a.lda(mode, addr)
        a.pha()
    a.lda('abs,x', 0x00)
    a.sta('dp', 0x14)
    a.lda('abs,y', 0x00)
    a.sta('dp', 0x16)
    a.jsl('long', 0x87BB50)
    a.dec()
    a.cmp('#', 2)
    a.bcs('rel', 'restore')
    a.lda('abs,x', 0x38)
    a.clc()
    a.adc('#', 20)
    a.cmp('#', 101)
    a.bcc('rel', 'store')
    a.lda('#', 100)
    a.label('store')
    a.sta('abs,x', 0x38)
    a.label('restore')
    for addr in reversed(scratch):
        mode = 'dp' if addr < 0x100 else 'abs' if addr < 0x10000 else 'long'
        a.pla()
        a.sta(mode, addr)
    a.ply()
    a.pla()
    a.plp()
    a.jml('long', 0x84DAD9)
    hook = install(rom, far, a)
    replace(rom, 0x84DA78, bytes.fromhex('D0 5F 85 14'), b'\x5c' + hook.to_bytes(3, 'little'))


# Three 8x8 glyphs use the battle HUD's highlight, fill, and shadow palette.
CRT = (
    ('........', '.11113..', '1222223.', '1223333.', '1223....', '122313..', '.222223.', '..33333.'),
    ('........', '1111113.', '1222223.', '1223323.', '1222223.', '1223323.', '1223.123', '3333..33'),
    ('........', '11111111', '22222223', '33223333', '..1223..', '..1223..', '.122223.', '.333333.'),
)


def patch_label(rom, far):
    tiles = bytearray(fe4lz.decompress(rom, 0xE03539))
    if len(tiles) != 0x400:
        raise ValueError('unexpected battle HUD tile count')
    for tile, glyph in enumerate(CRT, 0x29):  # LEV, VRAM BG3 tiles $169–$16B
        for y, row in enumerate(glyph):
            for plane in (0, 1):
                tiles[tile * 16 + y * 2 + plane] = sum(
                    ((int(ink) >> plane) & 1) << (7 - x) for x, ink in enumerate(row) if ink != '.')
    packed = fe4lz.compress(tiles)
    dest = far.alloc(len(packed), upper_half=True)
    rom[dest:dest + len(packed)] = packed
    if fe4lz.decompress(rom, dest) != tiles:
        raise ValueError('recompressed battle HUD did not round-trip')
    replace(rom, 0x959930, bytes.fromhex('39 35'), (dest & 0xFFFF).to_bytes(2, 'little'))
    replace(rom, 0x959935, b'\xe0', bytes([dest >> 16]))
    # Battle dialogue restores the HUD from a separate graphics queue.
    replace(rom, 0x97B601, bytes.fromhex('39 35 E0'), dest.to_bytes(3, 'little'))


def apply(rom, far):
    patch_rate_and_hud(rom, far)
    patch_relationship_support(rom, far)
    patch_weapon_name(rom)
    patch_label(rom, far)
