"""Weapon-independent inheritance and stacking for Astra, Luna, and Sol."""

from asm65816 import Asm
from dis65816 import snes_to_file
from fe4nordion_battle import install, replace
import fe4skillmenu as menu

ACTIVE_PROCS = 0x7ECCDC
ASTRA, LUNA, SOL = (0x01, 0x02, 0x04)
SKILLS = (
    (19, ASTRA, 'Astra', ['Strikes five times.', 'Chance: Skill%.']),
    (20, LUNA, 'Luna', ['Ignores Defense and', 'Resistance. Sure hit.', 'Chance: Skill%.']),
    (21, SOL, 'Sol', ['Drains HP on hit.', 'Attacks always hit.', 'Chance: Skill%.']),
)


def patch_inheritance(rom):
    # The child record routine unions both parents' personal skills and then
    # applies a three-byte mask. These three skills occupy byte 1, bits 3–5.
    start = snes_to_file(0x87A975)
    for offset in range(start + 1, snes_to_file(0x87A9EA), 3):
        if rom[offset] not in (0x07, 0xFF):
            raise ValueError('unexpected personal skill inheritance mask')
        rom[offset] |= 0x38


def patch_activation(rom, far):
    # Keep the native deployment, sleeping, active weapon/range, staff, and
    # Nihil checks. At this point X is the eligible unit's action structure.
    a = Asm(0)
    a.phy()
    a.lda('abs,x', 0x06)
    a.sta('abs', 0x056F)
    a.cpx('abs', 0xCCD8)
    a.bne('far', 'hidden')  # only the striking side rolls for these three skills
    for skill, flag, _, _ in SKILLS:
        a.lda('#', skill)
        a.jsl('long', 0x87A19D)   # has personal or class skill
        a.bcc('rel', f'next_{skill}')
        a.jsl('long', 0x849BCB)   # total Skill
        a.jsl('long', 0x84EF9C)   # carry clear on success
        a.bcs('rel', f'next_{skill}')
        a.lda('long', ACTIVE_PROCS)
        a.ora('#', flag)
        a.sta('long', ACTIVE_PROCS)
        a.lda('#', (skill << 8) | 0xFE)
        a.sta('abs', 0x054A)
        a.lda('#', 0x7E00)
        a.sta('abs', 0x055D)
        a.lda('#', 0x4F81)
        a.sta('abs', 0x055C)
        a.jsl('long', 0x82E465)   # queue the native visual for the proc
        a.label(f'next_{skill}')
    a.lda('long', ACTIVE_PROCS)
    a.bne('rel', 'end')           # preserve precedence over the hidden effects
    a.label('hidden')
    a.lda('abs,x', 0x28)
    a.jsl('long', 0x87E31D)
    a.jsl('long', 0x87E48D)
    a.cmp('#', 0)                 # hidden skills 22/23 keep their sword check
    a.bne('rel', 'end')
    a.ply()
    a.ldy('#', 22)
    a.jml('long', 0x84E14F)       # original checks and event for IDs 22–23
    a.label('end')
    a.ply()
    a.jml('long', 0x84E166)       # caller entered via JSR
    hook = install(rom, far, a)
    replace(rom, 0x84E136, bytes.fromhex('bd2800 221de387'), b'\x5c' + hook.to_bytes(3, 'little') + b'\xea' * 3)


def patch_effects(rom, far):
    # The active-skill word is now a bitmask, so each effect reads its own bit.
    replace(rom, 0x84E2BE, bytes.fromhex('c91300 d009'), bytes((0x89, ASTRA, 0, 0xF0, 9)))
    replace(rom, 0x84E568, bytes.fromhex('c91400 f073 c91500 f06e'),
            bytes((0x89, LUNA | SOL, 0, 0xD0, 0x73)) + b'\xea' * 5)
    # The target's +3C contains Defense or Resistance, selected for the
    # attacking weapon at $84:D9B6. Both types bypass it on the same branch.
    replace(rom, 0x84E6D2, bytes.fromhex('c91400 f015'), bytes((0x89, LUNA, 0, 0xD0, 0x15)))
    replace(rom, 0x84EF03, bytes.fromhex('c91500 d00a'), bytes((0x89, SOL, 0, 0xF0, 0x0A)))

    # Scripted strikes bypass the normal proc selector. Initialize the mask
    # before building their scripted queue so an earlier fight cannot leak in.
    a = Asm(0)
    a.pha()
    a.lda('#', 0)
    a.sta('long', ACTIVE_PROCS)
    a.pla()
    a.phx()
    a.phy()
    a.lda('dp', 0x24)
    a.jml('long', 0x84DF95)
    hook = install(rom, far, a)
    replace(rom, 0x84DF91, bytes.fromhex('da5aa524'), b'\x5c' + hook.to_bytes(3, 'little'))

    # Hel can now trigger Astra or Sol. Read live HP for each strike so later
    # strikes cannot deal or drain damage after Hel has reduced the foe to 1.
    a = Asm(0)
    a.jsl('long', 0x8498C6)
    a.dec()
    a.rtl()
    hook = install(rom, far, a)
    replace(rom, 0x84E91E, bytes.fromhex('b910003a'), b'\x22' + hook.to_bytes(3, 'little'))
    a = Asm(0)
    a.lda('long', ACTIVE_PROCS)
    a.bit('#', SOL)
    a.beq('rel', 'done')
    a.lda('abs,x', 0x06)
    a.sta('abs', 0x056F)
    a.jsl('long', 0x84A927)
    a.label('done')
    a.lda('abs', 0x0574)
    a.sep('#8', 0x20)
    a.jml('long', 0x84E931)
    hook = install(rom, far, a)
    replace(rom, 0x84E92C, bytes.fromhex('ad7405 e220'), b'\x5c' + hook.to_bytes(3, 'little') + b'\xea')


def patch_help(rom):
    for skill, _, name, lines in SKILLS:
        row = menu.vanilla_rows(rom).index(skill)
        offset = menu.ROW_TEXT + row * 32 + 2 * menu.NAME_CELLS
        if rom[offset:offset + len(menu.TYPES['sword'])] != menu.TYPES['sword']:
            raise ValueError(f'unexpected skill category for {name}')
        rom[offset:offset + len(menu.TYPES['combat']) + 2] = menu.TYPES['combat'] + b'\0\0'
        offset = menu.DESC + row * menu.DESC_SIZE
        rom[offset:offset + menu.DESC_SIZE] = menu.desc_picture(name, lines)


def apply(rom, far):
    patch_inheritance(rom)
    patch_activation(rom, far)
    patch_effects(rom, far)
    patch_help(rom)
