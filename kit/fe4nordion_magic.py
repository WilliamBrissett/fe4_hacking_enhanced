"""Use each magic sword's existing spell for combat at either distance."""

from asm65816 import Asm
from fe4nordion_battle import install, replace

FIRST_SWORD = 15
AFTER_LAST_SWORD = 20
ITEM_POINTER = 0x7E0583


def apply(rom, far):
    def hook(site, original, opcode, dest):
        expected = bytes.fromhex(original)
        replace(rom, site, expected, bytes([opcode]) + dest.to_bytes(3, 'little')
                + b'\xea' * (len(expected) - 4))

    # Resolve the working ROM pointer only. Inventory, sword rank, durability,
    # and the sword's own special-effect ID still use the original item.
    a = Asm(0)
    a.phx()
    a.lda('long', ITEM_POINTER)
    a.beq('rel', 'unresolved')
    a.tax()
    a.lda('long,x', 0x830000)
    a.op('and', '#', 0xFF)
    a.cmp('#', FIRST_SWORD)
    a.bcc('rel', 'unresolved')
    a.cmp('#', AFTER_LAST_SWORD)
    a.bcs('rel', 'unresolved')
    a.jsl('long', 0x87E65F)  # the sword's linked tome ID
    a.jsl('long', 0x87E31D)
    a.sec()
    a.bra('rel', 'done')
    a.label('unresolved')
    a.clc()
    a.label('done')
    a.plx()
    a.rtl()
    resolve = install(rom, far, a)

    # The normal battle and forecast both use DB25 for might, resistance,
    # hit, speed and triangle. Keep the old range rule for other weapon IDs.
    a = Asm(0)
    a.jsl('long', resolve)
    a.bcs('rel', 'done')
    a.lda('abs', 0x4EAB)
    a.cmp('#', 2)
    a.bcc('rel', 'done')
    a.jml('long', 0x84DB44)
    a.label('done')
    a.jml('long', 0x84DB4C)
    hook(0x84DB3C, 'ad ab 4e c9 02 00 90 08', 0x5C, install(rom, far, a))

    # The equipped-weapon stat readers also feed the AI's target lists.
    a = Asm(0)
    a.jsl('long', 0x84F4A5)
    a.jml('long', resolve)
    equipped = install(rom, far, a)
    for site in (0x84FE8F, 0x84FE98, 0x84FEA2, 0x84FEAC, 0x84FEB5):
        hook(site, '22 a5 f4 84', 0x22, equipped)

    # The item comparison pane sets its pointer separately for each stat.
    for site, getter in ((0x84B888, 0x87E48D),  # arena action-struct weapon type
                         (0x8599A6, 0x84FCB0), (0x8599DC, 0x84FD00), (0x859A1A, 0x84FD4C)):
        a = Asm(0)
        a.pha()
        a.jsl('long', resolve)
        a.pla()  # the avoid getter takes a terrain argument in A
        a.jml('long', getter)
        hook(site, (b'\x22' + getter.to_bytes(3, 'little')).hex(), 0x22, install(rom, far, a))

    # The AI caches the candidate attack pointer, might and type before it
    # checks proficiency. Restore the sword pointer at the equipment check.
    a = Asm(0)
    a.lda('long', ITEM_POINTER)
    a.pha()
    a.jsl('long', resolve)
    a.lda('long', ITEM_POINTER)
    a.sta('long,x', 0x7E2027)
    a.jsl('long', 0x84FCB0)
    a.cmp('#', 256)
    a.bcc('rel', 'store_might')
    a.lda('#', 255)
    a.label('store_might')
    a.sep('#8', 0x20)
    a.sta('long,x', 0x7E202A)
    a.rep('#8', 0x20)
    a.jsl('long', 0x87E48D)
    a.sep('#8', 0x20)
    a.sta('long,x', 0x7E2029)
    a.rep('#8', 0x20)
    a.pla()
    a.sta('long', ITEM_POINTER)
    a.jml('long', 0x86B5AC)
    hook(0x86B584, 'af 83 05 00 9f 27 20 7e', 0x5C, install(rom, far, a))

    # The special Canto/castle estimator also reads the weapon type directly.
    a = Asm(0)
    a.jsl('long', resolve)
    a.jml('long', 0x87E543)
    hook(0x86C021, '22 43 e5 87', 0x22, install(rom, far, a))
