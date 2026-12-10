"""New Killer weapons and their placements for the Li'l Nordion patch."""

import fe4lib as lib
import fe4names as names
from asm65816 import Asm
from dis65816 import snes_to_file
import fe4nordion_adept as adept

# ID, name, ordinary weapon whose graphics we reuse, weight, might, hit.
WEAPONS = (
    (138, 'Killing Edge', 2, 3, 10, 100),
    (139, 'Killer Lance', 30, 9, 16, 100),
    (140, 'Killer Axe', 42, 12, 18, 90),
)
EDGE, LANCE, AXE = (row[0] for row in WEAPONS)
EDGE_COPY, LANCE_COPY, AXE_COPY, HANNIBAL_COPY = range(141, 145)
CRITICAL_TEMPLATE = 53  # Killer Bow
# Bosses have ordinary equipment (type IDs) independent of their drops (instances).
BOSS_WEAPONS = (
    (161, LANCE, LANCE_COPY),  # Ch. 3 Chagall
    (207, AXE, AXE_COPY),      # Ch. 4 Donovan
    (285, EDGE, EDGE_COPY),    # Ch. 7 Bloom
    (337, LANCE, LANCE_COPY),  # Ch. 8 Maykov
)


def replace(rom, address, expected, replacement):
    expected = bytes.fromhex(expected)
    offset = snes_to_file(address)
    if len(expected) != len(replacement) or rom[offset:offset + len(expected)] != expected:
        raise ValueError(f'unexpected Killer weapon patch site at ${address:06X}')
    rom[offset:offset + len(expected)] = replacement


def install(rom, far, asm):
    data = asm.assemble()
    address = far.alloc(len(data), upper_half=True)
    rom[address:address + len(data)] = data
    return address.to_bytes(3, 'little')


def write_item_name(rom, far, item, name):
    pix, width = names.render(name)
    slot = names.SLOTS + (1024 + item) * 16
    if any(rom[slot:slot + 16]):
        raise ValueError(f'occupied name slot for {name}')
    right = names.right_align(pix, width * 8)
    for variant, image in enumerate((pix, right)):
        tiles = names.to_tiles(image, width)
        address = far.alloc(len(tiles))
        rom[address:address + len(tiles)] = tiles
        offset = slot + 4 * variant
        rom[offset:offset + 4] = bytes([width]) + address.to_bytes(3, 'little')
    rom[slot + 8:slot + 16] = names.encode_name(name, 8).ljust(8, b'\0')


def add_records(rom, far, space):
    ring_offset = lib.ITEM_SIZE * len(WEAPONS)
    first, records = space.alloc(0x830000, ring_offset + lib.RING_SIZE)
    for index, (item, name, art, weight, might, hit) in enumerate(WEAPONS):
        offset = lib.ITEMS + art * lib.ITEM_SIZE
        record = bytearray(rom[offset:offset + lib.ITEM_SIZE])
        values = {'id': item, 'rank': 'C', 'price': 10_000, 'uses': 50, 'wt': weight,
                  'mt': might, 'hit': hit, 'min_range': 1, 'max_range': 1, 'skills': 'Critical'}
        for field, pos, kind in lib.ITEM_FIELDS:
            if field in values:
                lib.put_field(record, pos, kind, values[field])
        offset = first + index * lib.ITEM_SIZE
        rom[offset:offset + lib.ITEM_SIZE] = record

        write_item_name(rom, far, item, name)

    rom[first + ring_offset:first + ring_offset + lib.RING_SIZE] = adept.record(rom)
    write_item_name(rom, far, adept.ADEPT_RING, adept.RING_NAME)

    # Return the bank-$83 record pointer through the existing getter's epilogue.
    a = Asm(0)
    offsets = [(item, index * lib.ITEM_SIZE) for index, (item, *_rest) in enumerate(WEAPONS)]
    offsets.append((adept.ADEPT_RING, ring_offset))
    for item, offset in offsets:
        a.cmp('#', item)
        a.bne('rel', f'next_{item}')
        a.lda('#', (records & 0xffff) + offset)
        a.jml('long', 0x87E33A)
        a.label(f'next_{item}')
    a.asl()
    a.clc()
    a.adc('long', 0x838010)
    a.jml('long', 0x87E32D)
    replace(rom, 0x87E327, '0a 18 6f 10 80 83', b'\x5c' + install(rom, far, a) + b'\xea\xea')


def add_presentation(rom, far):
    # Menu icons and battle-weapon graphics have separate, bounded ID tables.
    for site, table in ((0x8BBEA3, 0x8BBED5), (0xD586BB, 0x998725)):
        a = Asm(0)
        icons = [(item, art) for item, _, art, *_stats in WEAPONS]
        if site == 0x8BBEA3:
            icons.append((adept.ADEPT_RING, adept.PURSUIT_RING))
        for item, art in icons:
            a.cpx('#', 2 * item)
            a.bne('rel', f'next_{item}')
            a.lda('long', table + 2 * art)
            a.rtl()
            a.label(f'next_{item}')
        a.lda('long,x', table)
        a.rtl()
        replace(rom, site, (b'\xbf' + table.to_bytes(3, 'little')).hex(), b'\x22' + install(rom, far, a))

    # Translate only the art lookup to an existing physical weapon. This also
    # feeds the palette calculation, which reuses the map-weapon index.
    for site, original, resume in (
        (0x9E8E01, 'da 5a c9 ff ff', 0x9E8E06),
        (0x87E46D, '0a 18 6f 0e 80 83', 0x87E473),
    ):
        a = Asm(0)
        aliases = [(item, art if site == 0x9E8E01 else CRITICAL_TEMPLATE)
                   for item, _, art, *_stats in WEAPONS]
        if site == 0x87E46D:
            aliases.append((adept.ADEPT_RING, adept.PURSUIT_RING))
        for item, template in aliases:
            a.cmp('#', item)
            a.bne('rel', f'next_{item}')
            a.lda('#', template)
            a.bra('rel', 'done')
            a.label(f'next_{item}')
        a.label('done')
        displaced = bytes.fromhex(original)
        a.data(displaced)
        a.jml('long', resume)
        replace(rom, site, original, b'\x5c' + install(rom, far, a) + b'\xea' * (len(displaced) - 4))


def add_instances(rom, far):
    # Save files already store state/durability/owner/kills for slots 1..144.
    # New types come from this relocated seed table every time the game loads.
    end = lib.INSTANCES + EDGE_COPY
    if rom[end:end + 2] != b'\xff\xff':
        raise ValueError('unexpected end of the player item table')
    data = bytes(rom[lib.INSTANCES + 1:end]) + bytes([EDGE, LANCE, AXE, AXE]) + b'\xff\xff'
    address = far.alloc(len(data))
    rom[address:address + len(data)] = data
    replace(rom, 0x8480D1, '00 83', bytes((0, address >> 16)))
    replace(rom, 0x8480D7, '89 f4', (address & 0xffff).to_bytes(2, 'little'))

    # Old saves contain zero state in the reserved slots. Normalize after the
    # native load loop, without changing the size or layout of the save.
    for site, original, loop in ((0x91F31B, 'c9 91 00 d0 d6', 0x91F2F6),
                                 (0x91F345, 'c9 91 00 d0 e1', 0x91F32B)):
        a = Asm(0)
        a.cmp('#', HANNIBAL_COPY + 1)
        a.beq('rel', 'normalize')
        a.jml('long', loop)
        a.label('normalize')
        for instance in range(EDGE_COPY, HANNIBAL_COPY + 1):
            a.lda('#', instance)
            a.jsl('long', 0x87E01E)
            a.bcs('rel', f'next_{instance}')
            a.jsl('long', 0x87E188)
            a.lda('dp', 0)
            a.bne('rel', f'next_{instance}')
            a.jsl('long', 0x87E1C7)
            a.label(f'next_{instance}')
        a.jml('long', site + 5)  # original RTS
        replace(rom, site, original, b'\x5c' + install(rom, far, a) + b'\xea')


def add_inventory(rom, far):
    # At the end of initial equipment loading, append one item before the
    # game chooses the equipped weapon. Player units take physical instances.
    a = Asm(0)
    a.jsl('long', 0x84A333)
    for char, item in [(13, EDGE_COPY), (36, HANNIBAL_COPY),
                       *((char, item) for char, item, _ in BOSS_WEAPONS)]:
        a.cmp('#', char)
        a.bne('rel', f'next_{char}')
        a.lda('#', item)
        a.sta('abs', 0x0574)
        a.jsl('long', 0x84F0E9)
        a.bra('rel', 'equip')
        a.label(f'next_{char}')
    a.label('equip')
    a.jml('long', 0x84F939)
    replace(rom, 0x84F0D6, '22 39 f9 84', b'\x22' + install(rom, far, a))


def add_drop_rewards(rom, far):
    # The original defeat handler awards a drop if the defeated unit owns it
    # or if it is unclaimed. Reuse that rule for its vanilla reward, and use
    # the unclaimed state for each new physical copy (including inheritance).
    a = Asm(0)
    a.lda('abs,y', 8)  # defeated character ID
    for char, _, instance in BOSS_WEAPONS:
        a.cmp('#', char)
        a.bne('rel', f'next_{char}')
        a.lda('#', instance)
        a.bra('rel', 'boss')
        a.label(f'next_{char}')
    a.jsl('long', 0x84FA23)
    a.jml('long', 0x84E796)
    a.label('boss')
    a.pha()
    a.jsl('long', 0x84FA23)
    a.pha()
    a.lda('abs,x', 6)
    a.sta('abs', 0x056F)
    a.jsl('long', 0x849716)
    a.cmp('#', 0)
    a.bne('far', 'end')
    a.lda('sr', 1)
    a.cmp('#', 0xff)
    a.beq('rel', 'bonus')
    a.jsl('long', 0x87E01E)
    a.bcs('rel', 'bonus')
    a.jsl('long', 0x87E188)
    a.lda('abs,y', 6)
    a.cmp('dp', 2)
    a.beq('rel', 'base')
    a.lda('dp', 0)
    a.cmp('#', 7)
    a.bne('rel', 'bonus')
    a.label('base')
    a.lda('sr', 1)
    a.sta('abs,x', 0x1C)
    a.label('bonus')
    a.lda('sr', 3)
    a.jsl('long', 0x87E01E)
    a.bcs('rel', 'end')
    a.jsl('long', 0x87E188)
    a.lda('dp', 0)
    a.cmp('#', 7)
    a.bne('rel', 'end')
    # The low byte is the visible primary reward. If there are two rewards,
    # keep the original one in the high byte until the actual award phase.
    a.lda('abs,x', 0x1C)
    a.bmi('rel', 'primary')
    a.xba()
    a.clc()
    a.adc('sr', 3)
    a.bra('rel', 'store')
    a.label('primary')
    a.lda('sr', 3)
    a.label('store')
    a.sta('abs,x', 0x1C)
    a.label('end')
    a.pla()
    a.pla()
    a.jml('long', 0x84E7CC)
    replace(rom, 0x84E792, '22 23 fa 84', b'\x5c' + install(rom, far, a))

    # The native reward dialog has room for one item. Deliver any simultaneous
    # vanilla reward to the victor's Supply, then show the Killer weapon.
    a = Asm(0)
    a.lda('abs,x', 0x1C)
    a.op('and', '#', 0xff00)
    a.beq('rel', 'award')
    a.lda('dp', 0)
    a.pha()
    a.lda('dp', 2)
    a.pha()
    a.lda('abs,x', 0x1C)
    a.xba()
    a.op('and', '#', 0xff)
    a.jsl('long', 0x87E01E)
    a.lda('#', 2)
    a.sta('dp', 0)
    a.lda('abs', 0x056F)
    a.sta('dp', 2)
    a.jsl('long', 0x87E1A7)
    a.pla()
    a.sta('dp', 2)
    a.pla()
    a.sta('dp', 0)
    a.lda('abs,x', 0x1C)
    a.op('and', '#', 0xff)
    a.sta('abs,x', 0x1C)
    a.sta('abs', 0x0574)
    a.label('award')
    a.jml('long', 0x84B457)
    replace(rom, 0x84EF89, '22 57 b4 84', b'\x22' + install(rom, far, a))


def apply(rom, far, space):
    add_records(rom, far, space)
    add_presentation(rom, far)
    add_instances(rom, far)
    add_inventory(rom, far)
    add_drop_rewards(rom, far)
