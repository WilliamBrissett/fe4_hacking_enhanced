"""Tint capped stat numbers in the unit status window."""

from asm65816 import Asm
from fe4nordion_battle import install, replace

# Each site sets the digit tile and palette after fetching the displayed stat.
# Class record offsets 2–7 cover Str through Res. HP and Luck have fixed caps.
STAT_DIGITS = (
    (0x899589, 0),  # max HP (current HP has its own renderer)
    (0x899711, 2), (0x899732, 3), (0x899753, 4), (0x899774, 5),
    (0x8997A3, 8),  # Luck
    (0x8997B8, 6), (0x8997D9, 7),
)


def apply(rom, far):
    a = Asm(0)
    for _, stat in STAT_DIGITS:
        a.label(f'stat_{stat}')
        a.pha()  # original number to draw
        a.ldx('#', stat)
        a.bra('rel', 'check_cap')

    a.label('check_cap')
    a.phx()
    a.lda('long', 0x7E056F)
    a.tax()
    a.lda('long,x', 0x7E0000)
    a.op('and', '#', 0xFF)
    a.plx()
    a.cmp('#', 3)  # generic units derive their stats from class and level without these caps
    a.beq('rel', 'normal_digits')
    a.cpx('#', 0)
    a.beq('rel', 'hp_cap')
    a.cpx('#', 8)
    a.beq('rel', 'global_cap')

    a.jsl('long', 0x84A084)  # populates $057A with the current class record
    a.txa()
    a.clc()
    a.adc('long', 0x7E057A)
    a.tax()
    a.lda('long,x', 0x830000)
    a.op('and', '#', 0xFF)
    a.clc()
    a.adc('#', 15)
    a.cmp('#', 30)
    a.bcc('rel', 'compare_cap')
    a.label('global_cap')
    a.lda('#', 30)
    a.bra('rel', 'compare_cap')
    a.label('hp_cap')
    a.lda('#', 80)
    a.label('compare_cap')
    a.cmp('sr', 1)
    a.beq('rel', 'capped_digits')
    a.bcs('rel', 'normal_digits')
    a.label('capped_digits')
    # BG3 palette 7 is free on the status window. Match the original digits'
    # outline and shadow, with a warm yellow surface in place of pale cyan.
    for offset, color in enumerate((0x2DE9, 0x3BFF, 0x0441)):
        a.lda('#', color)
        a.sta('long', 0x7E013A + 2 * offset)
    a.ldx('#', 0x3D20)
    a.bra('rel', 'draw_digits')
    a.label('normal_digits')
    a.ldx('#', 0x3920)
    a.label('draw_digits')
    a.stx('dp', 0x0A)
    a.pla()
    a.rtl()

    address = install(rom, far, a)
    for site, stat in STAT_DIGITS:
        target = address + a.labels[f'stat_{stat}']
        replace(rom, site, bytes.fromhex('A2 20 39 86 0A'), b'\x22' + target.to_bytes(3, 'little') + b'\xea')
