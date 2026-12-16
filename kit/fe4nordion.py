#!/usr/bin/env python3
"""Build the Li'l Nordion name patch for the supported Project Naga ROM."""
import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import tempfile

import fe4chaptitle as titles
import fe4events as events
import fe4gen2 as gen2
import fe4hack
import fe4lib as lib
import fe4lz
import fe4names as names
import fe4nordion_adept as adept
import fe4nordion_ai as enemy_ai
import fe4nordion_battle as battle
import fe4nordion_bugfixes as bugfixes
import fe4nordion_casual as casual
import fe4nordion_convoy as convoy
import fe4nordion_gold as gold
import fe4nordion_magic as magic_swords
import fe4nordion_weapons as killer_weapons
import fe4nordion_procs as combat_procs
import fe4nordion_status as status
import fe4skillmenu as skills
import fe4voices as voice_index
from asm65816 import Asm
from dis65816 import snes_to_file

MAPPINGS = Path(__file__).with_name('localization') / 'lil_nordion.csv'
GRAPHICS = MAPPINGS.parent / 'graphics'
# PDF and cartridge spelling differ in a few contexts.
DIALOGUE_ALIASES = {'Waltz': 'Watlz', 'Eriu': 'Eliu', 'Andre': 'André'}
# The game has a second block of the seven Grannvale castle records.
CASTLE_ALIAS_FIRST = 1326
CASTLE_ALIAS_IDS = range(7, 14)
TEXT_WIDTHS = 0x119971
CRITICAL_SKILL = 16
# Chronology DMA descriptors point to 16-pixel-high strips, stored by tile column.
CHRONOLOGY_LABELS = {
    0x91FB10: (0x460400, ((36, 52, 'Yng'),)),
    0x91FB60: (0x461800, ((82, 153, 'Loptr Order.'), (6, 31, 'Gair,'))),
    0x91FB90: (0x462400, ((51, 73, 'Gair'),)),
    0x91FBA0: (0x462800, ((80, 109, 'Loptrian'),)),
    0x91FC20: (0x464800, ((30, 57, 'Maera'),)),
    0x91FC40: (0x465000, ((66, 96, 'Dahna:'),)),
    0x91FC80: (0x466000, ((70, 99, 'Loptrian'),)),
}
FACTION_NAMES = {
    'Dominion of the Lords': 'The Coalition of Kings',
    'Loptyrian Order': 'Loptr Order',
    'Loptyr Empire': 'Loptrian Empire',
    'Loptyr... Empire': 'Loptrian... Empire',
}
# The Gen 2 enemy death quote table uses offsets into Naga's far pointer table.
LOCALIZED_DEATH_QUOTES = {
    0x8EF674: 0x686985, 0x8EF680: 0x686A15, 0x8EF6BF: 0x686E19, 0x8EF70A: 0x68734A,
}
BLOOD_CHART_LOADS = (0x898292, 0x898483)
BLOOD_CHART_NAMES = ('Baldur', 'Odo', 'Dain', 'Ullur', 'Neir', 'Nova', 'Tordo', 'Hezul', 'Vala')
WEAPON_SUFFIXES = {'sword', 'blade', 'edge', 'lance', 'axe', 'bow', 'ballista', 'tome', 'staff'}
EQUIPMENT_OVERRIDES = {
    'item': {
        8: ('Barrier sword', 'Barrier Blade'),
        14: ('Shield sword', 'Safeguard'),
        16: ('Earth sword', 'Lands Sword'),
        17: ('Bolt sword', 'Levin Sword'),
        24: ('Wingslayer', 'Wing Clipper'),
        32: ('Horseslayer', 'Ridersbane'),
        81: ('Jormungand', 'Jörmungandr'),
        84: ('Loptyr', 'Loptous'),
        98: ('Valkyria', 'Valkyrie'),
    },
    'class': {
        11: ('Arch Knight', 'Steppe Knight'),
        12: ('Forest Knight', 'Blade Knight'),
        18: ('Dracorider', 'Wyvern Rider'),
        19: ('Dracoknight', 'Wyvern Knight'),
        20: ('Dragonmaster', 'Wyvern Lord'),
        21: ('Archer', 'Bow Fighter'),
        22: ('Myrmidon', 'Sword Fighter'),
        34: ('Armr. Lance', 'Lance Armor'),
        35: ('Armored Axe', 'Axe Armor'),
        36: ('Armored Bow', 'Bow Armor'),
        37: ('Armr. Sword', 'Sword Armor'),
        39: ('Fighter', 'Axe Fighter'),
    },
}


def load_mappings():
    with MAPPINGS.open(encoding='utf-8', newline='') as file:
        return list(csv.DictReader(file))


def capitalize_weapon_type(label):
    words = label.split()
    if len(words) == 2 and words[1].lower() in WEAPON_SUFFIXES:
        return f'{words[0]} {words[1].capitalize()}'
    return label


def equipment_mappings(source):
    """Resolve display-only changes against the original graphics and stable IDs."""
    for kind, id_, slot in names.rows_for(source):
        if kind not in EQUIPMENT_OVERRIDES:
            continue
        old = names.current_name(source, slot)
        if id_ in EQUIPMENT_OVERRIDES[kind]:
            expected, new = EQUIPMENT_OVERRIDES[kind][id_]
            if old != expected:
                raise ValueError(f'{kind} {id_}: expected {expected!r}, found {old!r}')
        elif kind == 'item' and id_ < lib.ITEM_COUNT:
            new = capitalize_weapon_type(old)
        elif kind == 'item':
            new = re.sub(r' (?:ring|band)$', ' Ring', old, flags=re.IGNORECASE)
        else:
            continue
        if old != new:
            yield {'kind': kind, 'pdf_name': old, 'rom_name': old, 'name': new, 'ids': str(id_)}


def apply_broken_weapon_text(rom, source):
    # The three rank-specific pictures share a single secondary text slot.
    for index in lib.BROKEN_NAME_IDX:
        offset = lib.ITEM_NAMES + 16 * index
        old = lib.decode(source[offset:offset + 16])
        new = capitalize_weapon_type(old)
        if old != new:
            rom[offset:offset + 16] = (names.encode_name(new, 15) + b'\x01').ljust(16, b'\0')


def apply_balance(rom):
    """Change only the requested growth and base durability bytes."""
    men, women = gen2.love_lists(rom)
    finn = men.index(5)
    for woman in (21, 24):  # Tailtiu, Brigid
        pointer = gen2.LOVE_GROW + 2 * women.index(woman)
        offset = int.from_bytes(rom[pointer:pointer + 2], 'little')
        address = gen2.LOVE_GROW + offset + finn
        if rom[address] != 10:
            raise ValueError(f'unexpected starting growth byte at {address:06X}')
        rom[address] = 7
    for item in (100, 101):  # Sleep, Berserk
        address = lib.ITEMS + item * lib.ITEM_SIZE
        if rom[address:address + 3] != bytes((item, 1, 1)):
            raise ValueError(f'unexpected staff record at {address:06X}')
        rom[address + 2] = 3


def apply_shop_rules(rom):
    """Allow all stocked purchases and Star-rank Pawn Shop sales."""
    patches = (
        # Armory and Pawn Shop share this list builder. Leave its initial
        # enabled flag in place for every item in stock.
        (0x8A9E35, 'B0 07', '80 07'),  # BCS -> BRA
        # Show the standard sell price for Star-rank items as well.
        (0x8AAC1B, '30 1A', 'EA EA'),  # BMI -> NOPs
        # The Pawn Shop sale routine already computes the price before
        # checking for Star rank. Continue into inventory removal and payment.
        (0x84B2E6, 'F0 16', 'EA EA'),  # BEQ -> NOPs
    )
    for address, expected, replacement in patches:
        offset = snes_to_file(address)
        original = bytes.fromhex(expected)
        if rom[offset:offset + len(original)] != original:
            raise ValueError(f'unexpected shop check at ${address:06X}')
        rom[offset:offset + len(original)] = bytes.fromhex(replacement)


def apply_save_rules(rom):
    # The player map menu grays out Save once $0D79's $1000 bit is set.
    # The normal save format already stores deployment and moved states.
    offset = snes_to_file(0x85DDF9)
    if rom[offset:offset + 8] != bytes.fromhex('AD 79 0D 89 00 10 F0 06'):
        raise ValueError('unexpected map menu Save check at $85:DDF9')
    rom[offset + 6] = 0x80  # Always skip the disabled-menu entry.


def apply_critical(rom, far):
    """Replace the shared battle Crit getter and both help panes."""
    # Keep the getter's PHB/PHP/PHK/PLB so the relocated code still sees
    # WRAM through bank $84. Its callers receive A and keep their flags.
    hook = snes_to_file(0x84FD9C)
    if rom[hook - 4:hook + 5] != bytes.fromhex('8B 08 4B AB AD 83 05 F0 53'):
        raise ValueError('unexpected battle Crit getter')
    a = Asm(0)
    a.lda('abs', 0x0583)  # active item record, zero for no weapon
    a.beq('rel', 'done')
    a.stz('abs', 0x0574)  # accumulated Crit bonuses
    a.jsl('long', 0x849461)  # unit type
    a.cmp('#', 2)
    a.bcs('rel', 'check_skill')  # static enemy weapons have no kill count
    a.jsl('long', 0x87E13D)  # physical weapon kill count and >= 50 check
    a.bcc('rel', 'check_skill')
    a.sbc('#', 50)  # carry set by the successful check
    a.sta('abs', 0x0574)

    a.label('check_skill')
    a.lda('#', CRITICAL_SKILL)
    a.jsl('long', 0x87A19D)  # personal or class skill
    a.bcs('rel', 'skill_bonus')
    a.jsl('long', 0x87E444)  # equipped weapon skills
    a.bit('#', 0x0010)  # item Critical
    a.beq('rel', 'base')
    a.label('skill_bonus')
    a.lda('abs', 0x0574)
    a.clc()
    a.adc('#', 20)
    a.sta('abs', 0x0574)

    a.label('base')
    a.jsl('long', 0x849800)  # save active weapon stat bonus
    a.pha()
    a.jsl('long', 0x87E3EB)  # get item stat bonus
    a.jsl('long', 0x849813)  # apply it while reading total Skill
    a.jsl('long', 0x849BCB)
    a.lsr()
    a.clc()
    a.adc('abs', 0x0574)
    a.cmp('#', 101)
    a.bcc('rel', 'store')
    a.lda('#', 100)
    a.label('store')
    a.sta('abs', 0x0574)
    a.pla()
    a.jsl('long', 0x849813)
    a.lda('abs', 0x0574)
    a.label('done')
    a.plp()
    a.plb()
    a.rtl()
    code = a.assemble()
    entry = far.alloc(len(code), upper_half=True)
    rom[entry:entry + len(code)] = code
    rom[hook:hook + 4] = b'\x5c' + entry.to_bytes(3, 'little')

    row = skills.vanilla_rows(rom).index(CRITICAL_SKILL)
    help_start = skills.DESC + row * skills.DESC_SIZE
    status_ptr = snes_to_file(0x89AC56 + 3 * CRITICAL_SKILL)
    if snes_to_file(int.from_bytes(rom[status_ptr:status_ptr + 3], 'little')) != help_start:
        raise ValueError('Critical: expected matching status and map help graphics')
    description = skills.desc_picture('Critical', ['Adds 20 points to', 'critical hit rate.'])
    rom[help_start:help_start + len(description)] = description


def apply_chronology(rom):
    """Replace the baked names using the original outlined 2bpp font."""
    for address, (strip, edits) in CHRONOLOGY_LABELS.items():
        record = snes_to_file(address)
        size = int.from_bytes(rom[record:record + 2], 'little')
        if (not 0 < size <= 0x400 or size % 32
                or rom[record + 2:record + 5] != strip.to_bytes(3, 'little')):
            raise ValueError(f'unexpected chronology descriptor at {address:06X}')
        pixels = [[0] * (size // 4) for _ in range(16)]
        for x in range(size // 4):
            for y in range(16):
                offset = strip + (x // 8) * 32 + 2 * y
                bit = 7 - x % 8
                pixels[y][x] = (rom[offset] >> bit & 1) | ((rom[offset + 1] >> bit & 1) << 1)
        # Work from right to left so each edit uses the original pixel columns.
        for left, right, name in edits:
            graphic, _ = names.render(name)
            end = 1 + max(x for row in graphic for x, col in enumerate(row) if col)
            for y, row in enumerate(pixels):
                row[left:right] = graphic[y][:end]
        # Grow the DMA length by whole tile columns only if the original padding
        # runs out. Each strip reserves $400 bytes and its own VRAM area.
        width = 1 + max(x for row in pixels for x, col in enumerate(row) if col)
        columns = max(size // 32, (width + 7) // 8)
        if columns > 25:
            raise ValueError(f'chronology line at {address:06X} is too wide')
        data = bytearray()
        for col in range(columns):
            for row in pixels:
                lo = hi = 0
                for x, value in enumerate(row[col * 8:col * 8 + 8]):
                    lo |= (value & 1) << (7 - x)
                    hi |= (value >> 1) << (7 - x)
                data.extend((lo, hi))
        rom[strip:strip + len(data)] = data
        rom[record:record + 2] = len(data).to_bytes(2, 'little')


def graphics_asset(rom, far, name, size, compressed=False):
    data = (GRAPHICS / name).read_bytes()
    if not data or not compressed and len(data) != size:
        raise ValueError(f'unexpected size for {name}')
    dest = far.alloc(len(data), upper_half=True)
    rom[dest:dest + len(data)] = data
    if compressed and len(fe4lz.decompress(rom, dest)) != size:
        raise ValueError(f'unexpected decompressed size for {name}')
    return dest


def apply_narration_layers(rom, far):
    # During the map band, BG3 wraps within the grid's own page so scrolling
    # cannot sample the second page at the edges.
    bugfixes.patch_bytes(rom, 0x80B5A2, bytes.fromhex('29 FC 09 01 85 78'),
                         bytes.fromhex('29 FC EA EA 85 78'))
    # During the lower panel, the IRQ blanks the display to switch BG2 to the
    # dialogue frame. Widen BG3 here so the text on its second page is visible.
    # VBlank restores the grid's one-page setting from $78 for the next frame.
    a = Asm(0, m16=False)
    a.lda('dp', 0x78)
    a.ora('#', 1)
    a.sta('abs', 0x2109)
    a.lda('#', 0)
    a.sta('abs', 0x210F)  # displaced low-byte write to BG2 horizontal scroll
    a.rtl()
    code = a.assemble()
    address = far.alloc(len(code), upper_half=True)
    rom[address:address + len(code)] = code
    bugfixes.patch_bytes(rom, 0x8B96A0, bytes.fromhex('A9 00 8D 0F 21'),
                         b'\x22' + address.to_bytes(3, 'little') + b'\xEA')


def apply_world_map(rom, far):
    tiles = graphics_asset(rom, far, 'WorldMap.4bpp.fe4', 0x6000, compressed=True)
    pointer = snes_to_file(0x80B623)
    if rom[pointer:pointer + 3] != bytes.fromhex('10 00 41'):
        raise ValueError('unexpected world map graphics pointer')
    rom[pointer:pointer + 3] = tiles.to_bytes(3, 'little')

    for address, source, name, size in (
        (0x80B4C6, 0x414EC0, 'WorldMap.tilemap.fe4', 0x2000),
        (0x80B4E2, 0x413800, 'WorldMapTileset.tilemap.fe4', 0x2400),
    ):
        dest = graphics_asset(rom, far, name, size, compressed=True)
        offset = snes_to_file(address)
        expected = b'\xa2' + (source & 0xFFFF).to_bytes(2, 'little') + bytes.fromhex('86 C8 A9 41')
        if rom[offset:offset + 7] != expected:
            raise ValueError(f'unexpected world map loader at {address:06X}')
        rom[offset + 1:offset + 3] = (dest & 0xFFFF).to_bytes(2, 'little')
        rom[offset + 6] = dest >> 16

    rgb = (GRAPHICS / 'WorldMap.pal').read_bytes()
    if len(rgb) != 3 * 256:
        raise ValueError('expected 256 RGB entries in the world map palette')
    palette = bytearray()
    for red, green, blue in zip(rgb[::3], rgb[1::3], rgb[2::3]):
        color = (red >> 3) | ((green >> 3) << 5) | ((blue >> 3) << 10)
        palette.extend(color.to_bytes(2, 'little'))
    start = snes_to_file(0x8CDC00)
    # The supplied palette marks these duplicate paper colors with diagnostic
    # orange/white swatches. Keep the in-game paper ramp behind the lettering.
    for color in (36, 41, 42, 47):
        offset = 2 * color
        palette[offset:offset + 2] = rom[start + offset:start + offset + 2]
    rom[start:start + len(palette)] = palette


def apply_blood_chart(rom, far):
    dest = graphics_asset(rom, far, 'GenealogyWheel.4bpp.fe4', 0x2600, compressed=True)
    for address in BLOOD_CHART_LOADS:
        offset = snes_to_file(address)
        if rom[offset:offset + 10] != bytes.fromhex('A9 5E 42 85 25 A9 A0 5E 85 24'):
            raise ValueError(f'unexpected Holy Blood chart loader at {address:06X}')
        rom[offset + 1:offset + 3] = (dest >> 8).to_bytes(2, 'little')
        rom[offset + 6:offset + 8] = (dest & 0xFFFF).to_bytes(2, 'little')
    for address, old, name in (
        (0x80BE26, 0xDE1600, 'GenealogyWheel.tilemap'),
        (0x80BE35, 0xDE1E80, 'GenealogyWheelLoptous.tilemap'),
    ):
        dest = graphics_asset(rom, far, name, 0x440)
        offset = snes_to_file(address)
        if rom[offset:offset + 5] != old.to_bytes(3, 'little') + b'\x40\x04':
            raise ValueError(f'unexpected Holy Blood map loader at {address:06X}')
        rom[offset:offset + 3] = dest.to_bytes(3, 'little')
    return BLOOD_CHART_NAMES


def apply_name_slots(rom, mappings, far, space):
    matched = []
    territories = {r['rom_name']: r['name'] for r in mappings if r['kind'] == 'castle'}
    aliases = []
    for row in mappings:
        kind, old, new = row['kind'], row['rom_name'], row['name']
        if kind not in ('character', 'castle', 'item', 'class'):
            continue
        for id_ in map(int, row['ids'].split()):
            slot = names.KINDS[kind][0] + id_
            actual = names.current_name(rom, slot)
            if actual != old:
                raise ValueError(f'{kind} name slot {id_} has {actual!r}, expected {old!r}')
            matched.append({'kind': kind, 'id': id_, 'name': new})
            if kind == 'castle' and id_ in CASTLE_ALIAS_IDS:
                alias = CASTLE_ALIAS_FIRST + id_ - CASTLE_ALIAS_IDS.start
                aliases.append((slot, alias))
    # Generic units display their territory using character name slots, not castle IDs.
    for kind, id_, slot in names.rows_for(rom):
        if kind != 'character':
            continue
        old = names.current_name(rom, slot)
        if old in territories:
            matched.append({'kind': kind, 'id': id_, 'name': territories[old]})
    # The original possessive form exceeds the existing 56-pixel unit label.
    matched.append({'kind': 'character', 'id': 129, 'name': 'Erinys squad'})
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'names.csv'
        with path.open('w', encoding='utf-8', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=('kind', 'id', 'name'))
            writer.writeheader()
            writer.writerows(matched)
        names.apply(rom, path, far, space, battle_name_variants=True)
    for slot, alias in aliases:
        start = names.SLOTS + 16 * slot
        copy = names.SLOTS + 16 * alias
        rom[copy:copy + 16] = rom[start:start + 16]
    return matched


def title_pixels(title, font_path):
    from PIL import Image, ImageDraw, ImageFont

    scale = 4
    font = ImageFont.truetype(font_path, 16 * scale)
    im = Image.new('L', (titles.W * scale, titles.H * scale))
    draw = ImageDraw.Draw(im)
    x0, y0, x1, y1 = draw.textbbox((0, 0), title, font=font, stroke_width=scale)
    if x1 - x0 > im.width or y1 - y0 > im.height:
        raise ValueError(f'chapter card font is too large for {title!r}')
    xy = ((im.width - (x1 - x0)) // 2 - x0, (im.height - (y1 - y0)) // 2 - y0)
    draw.text(xy, title, fill=255, font=font, stroke_width=scale, stroke_fill=32)
    pixels = im.resize((titles.W, titles.H), Image.Resampling.LANCZOS).tobytes()
    return ''.join(str(min(8, (value + 15) // 32)) for value in pixels)


def apply_chapters(rom, mappings, font, far, space):
    chapter_names = {}
    for row in mappings:
        if row['kind'] == 'chapter':
            ch = int(row['ids'])
            if titles._slot_text(rom, ch) != row['rom_name']:
                raise ValueError(f'chapter {ch}: unexpected original title')
            chapter_names[ch] = row['name']
    data = {ch: {'text': title} for ch, title in chapter_names.items()}
    titles._write_slots(rom, data)
    record_result = titles._record(rom, data)
    if record_result.startswith('left'):
        raise ValueError(f'chapter turn record: {record_result}')
    if font:
        titles._write_cards(rom, far, space, {ch: title_pixels(title, font) for ch, title in chapter_names.items()})
    else:
        sheet = graphics_asset(rom, far, 'ChapterCards.4bpp.fe4', titles.SHEET_TILES * 32, compressed=True)
        layout = graphics_asset(rom, far, 'ChapterCards.tilemap.fe4', titles.CHAPTERS * titles.BLOCK, compressed=True)
        titles.install_shared_art(rom, sheet, layout)
    return chapter_names


def apply_skills(rom, mappings):
    # These free cells are reserved for added skill text by the existing kit.
    cells = iter(skills.FREE_CELLS)
    vanilla = skills.vanilla_rows(rom)
    for row in mappings:
        if row['kind'] != 'skill':
            continue
        sid, title = int(row['ids']), row['name']
        index = vanilla.index(sid)
        picture, width = names.render(title)
        if width > skills.NAME_CELLS:
            raise ValueError(f'{title}: skill name exceeds {skills.NAME_CELLS} tiles')
        tiles = names.to_tiles(picture, width)
        cells_text = bytearray()
        for col in range(width):
            cell = next(cells)
            top, bottom = skills.cell_addr(cell), skills.cell_addr(cell + 16)
            rom[top:top + 16] = tiles[col * 16:(col + 1) * 16]
            rom[bottom:bottom + 16] = tiles[(width + col) * 16:(width + col + 1) * 16]
            cells_text += (0x100 + cell).to_bytes(2, 'big')
        cells_text += skills.SPACE * (skills.NAME_CELLS - width)
        start = skills.ROW_TEXT + 32 * index
        rom[start:start + len(cells_text)] = cells_text

        help_start = skills.DESC + index * skills.DESC_SIZE
        status_ptr = 0x09AC56 + 3 * sid
        if snes_to_file(int.from_bytes(rom[status_ptr:status_ptr + 3], 'little')) != help_start:
            raise ValueError(f'skill {sid}: expected matching status and map help graphics')
        heading = skills._line(title)
        rom[help_start:help_start + len(heading)] = heading


def dialogue_changes(source, mappings, far, rom):
    replacements = {r['pdf_name']: r['name'] for r in mappings if r['kind'] in ('character', 'castle')}
    # Equipment labels can also occur in ordinary prose. Generic class nouns
    # such as "archer" and "fighter" take their new labels only in the class table.
    equipment = {r['rom_name'].casefold(): r['name'] for r in mappings
                 if r['kind'] == 'item' or
                 (r['kind'] == 'class' and r['rom_name'] not in ('Archer', 'Fighter'))}
    for old in ('dracorider', 'dracoknight', 'dragonmaster'):
        if old in equipment:
            equipment[old + 's'] = equipment[old] + 's'
    replacements.update({alias: replacements[old] for alias, old in DIALOGUE_ALIASES.items()})
    # The PDF's District entry is scoped to the northern Thracian region.
    replacements.pop('District')
    replacements['Manster District'] = 'Munster Region'
    replacements.update(FACTION_NAMES)
    keys = sorted(replacements, key=len, reverse=True)
    alternatives = list(map(re.escape, keys))
    if equipment:
        equipment_keys = sorted(equipment, key=len, reverse=True)
        alternatives.append('(?i:' + '|'.join(map(re.escape, equipment_keys)) + ')')
    pattern = re.compile(r"(?<![\w-])(?:" + '|'.join(alternatives) + r")(?![\w-])")
    hits = Counter()
    overflow = []
    changed = 0
    ctx = events.Ctx(source)
    refs = ctx.text_refs()
    for pointer, message in LOCALIZED_DEATH_QUOTES.items():
        offset = snes_to_file(pointer)
        if source[offset:offset + 3] != message.to_bytes(3, 'little'):
            raise ValueError(f'unexpected death quote pointer at {pointer:06X}')
        refs.setdefault(message, []).append((pointer, 0, 'Gen 2 enemy death quote', 'DEATH_QUOTE'))
    for addr, (start, end) in events.message_spans(source, refs).items():
        original = source[start:end]
        blocks = re.split(r'(\{[^}]+\})', events.text_decode(original))
        message_hits = Counter()

        def replace(match):
            name = match[0]
            new = replacements[name] if name in replacements else equipment[name.casefold()]
            if name != new:
                message_hits[name] += 1
            return new

        for i in range(0, len(blocks), 2):
            if addr == 0x648374:
                blocks[i], count = re.subn(r'\bDistrict\b', 'Region', blocks[i])
                message_hits['District'] += count
            if addr == 0x60339B:
                # Naga shortened the original Jun River bridge order to "the bridge".
                blocks[i], count = re.subn('Put the bridge back up, boys!',
                                          'Put the Yng River bridge back up, boys!', blocks[i])
                message_hits['Jun River'] += count
            blocks[i] = pattern.sub(replace, blocks[i])
        localized = events.text_encode(''.join(blocks))
        if localized == original:
            continue
        if any(op == 'CASTLE_POPUP' for _, _, _, op in refs[addr]):
            localized = center_popup(source, localized, original)
        reflowed = fit_dialogue(source, localized, original)
        if reflowed is None:
            overflow.append((addr, tuple(sorted(message_hits))))
            continue
        dst = far.alloc(len(reflowed) + 1)
        rom[dst:dst + len(reflowed)] = reflowed
        for command, offset, _, _ in refs[addr]:
            pointer = snes_to_file(command) + offset
            rom[pointer:pointer + 3] = dst.to_bytes(3, 'little')
        hits.update(message_hits)
        changed += 1
    return changed, hits, overflow


def extra_dialogue_refs(rom, ctx):
    """Far text pointers outside the chapter/scene tables decoded by text_refs."""
    for table_entry, _, _ in voice_index.death_messages(rom):
        yield 0x8E0000 | voice_index.u16(voice_index.read(rom, table_entry, 4), 2), 'death'
    for start, end in ((0xB2D0C1, 0xB2D2AA), (0xB3EDEE, 0xB3EFBF)):
        for pointer in range(start, end, 3):
            yield pointer, 'epilogue'
    for source, command in ctx.sc_decode(voice_index.EPILOGUE_MAP).items():
        if command[0] == 0x58:
            yield source + 1, 'epilogue'
    for _, pointer in voice_index.epilogue_map_pointers(rom):
        yield pointer, 'epilogue'
    for a, (vm, command, _) in ctx.all_commands().items():
        if vm == 'sc' and len(command) >= 6 and command[0] in (0x4A, 0x4D) and command[1] in (0x31, 0x32):
            yield a + 3, 'scene'


def remaining_character_names(rom, mappings, far):
    """Localize quote, farewell and dynamically printed character names."""
    source = bytes(rom)
    ctx = events.Ctx(source)
    refs = defaultdict(set)
    for message, uses in ctx.text_refs().items():
        for caller, offset, _, op in uses:
            refs[message].add((snes_to_file(caller) + offset, op))
    for pointer, kind in extra_dialogue_refs(source, ctx):
        offset = snes_to_file(pointer)
        message = int.from_bytes(source[offset:offset + 3], 'little')
        # Only Naga dialogue banks or the localization allocator's banks.
        if 0x60 <= message >> 16 <= 0x68 or 0x70 <= message >> 16 <= 0x7D:
            refs[message].add((offset, kind))

    replacements = {row[key]: row['name'] for row in mappings if row['kind'] == 'character'
                    for key in ('pdf_name', 'rom_name') if row[key] and row[key] != row['name']}
    replacements.update({alias: replacements[old] for alias, old in DIALOGUE_ALIASES.items()})
    replacements.update({'Gerard': 'Gerald', 'Fetra': 'Fódla'})
    keys = sorted(replacements, key=len, reverse=True)
    pattern = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, keys)) + r')(?!\w)')

    def localize(original, kinds, dynamic=False):
        blocks = re.split(r'(\{[^}]+\})', events.text_decode(original))

        def replace(match):
            name = match[0]
            if not dynamic:
                # Ulster is also the modern name of the castle. Ring still
                # appears in item names and as a standalone common noun.
                if name == 'Ulster' and not kinds.intersection(('death', 'epilogue')):
                    return name
                if name == 'Ring' and not re.search(
                        r'\b(?:Lord|Duke|Count|Father)\s+$', match.string[:match.start()]):
                    return name
            return replacements[name]

        for i in range(0, len(blocks), 2):
            blocks[i] = pattern.sub(replace, blocks[i])
        return events.text_encode(''.join(blocks))

    changed, overflow = 0, []
    for address, (start, end) in events.message_spans(source, refs).items():
        original = source[start:end]
        kinds = {kind for _, kind in refs[address]}
        localized = localize(original, kinds)
        if localized == original:
            continue
        updated = fit_dialogue(source, localized, original)
        if updated is None:
            overflow.append(address)
            continue
        dst = far.alloc(len(updated))
        rom[dst:dst + len(updated)] = updated
        for offset, _ in refs[address]:
            rom[offset:offset + 3] = dst.to_bytes(3, 'little')
        changed += 1

    # The unit-name dialogue controls read a separate table of 16-byte
    # strings, independent of UI name graphics and battle display names.
    for i in range(63):
        low = voice_index.u16(voice_index.read(source, 0x8D920D + 2 * i, 2))
        start = snes_to_file(0x500000 | low)
        end = events.message_end(source, start)
        original = source[start:end]
        updated = localize(original, set(), dynamic=True)
        if updated != original:
            if len(updated) > 16 or not 0x505C00 <= start <= 0x505FE0 or start % 16:
                raise ValueError(f'unexpected dialogue name slot at {start:06X}')
            rom[start:start + 16] = updated.ljust(16, b'\0')
            changed += 1
    return changed, overflow


def line_width(source, tokens):
    return sum(source[TEXT_WIDTHS + b[0] - 0x10] for b, ctl in tokens if not ctl)


def center_popup(source, localized, original):
    """Preserve the original label's center using Naga's 1–10 pixel space glyphs."""
    def name_start(data):
        start = 1
        while start < len(data) and 0xA6 <= data[start] <= 0xAF:
            start += 1
        return start

    if localized[0] != 0x09 or original[0] != 0x09:
        return localized
    old_start, new_start = name_start(original), name_start(localized)
    old_width = line_width(source, events.text_tokens(original[old_start:].split(b'\x02', 1)[0]))
    new_width = line_width(source, events.text_tokens(localized[new_start:].split(b'\x02', 1)[0]))
    padding = sum(code - 0xA5 for code in original[1:old_start])
    padding = max(0, padding + (old_width - new_width) // 2)
    tens, units = divmod(padding, 10)
    spacers = b'\xaf' * tens + (bytes([0xA5 + units]) if units else b'')
    return localized[:1] + spacers + localized[new_start:]


def dialogue_lines(message):
    lines = [[]]
    for token in events.text_tokens(message):
        lines[-1].append(token)
        if token[0] in (b'\x01', b'\x02', b'\x04', b'\x06', b'\x07', b'\x00\x29'):
            lines.append([])
    return lines


def fit_dialogue(source, localized, original):
    """Move words across existing simple line breaks, preserving text controls."""
    lines = dialogue_lines(localized)
    limits = [max(224, line_width(source, line)) for line in dialogue_lines(original)]
    space = (b'\xbf', False)
    for i, line in enumerate(lines):
        while line_width(source, line) > limits[i]:
            if line[-1][0] != b'\x02' or not lines[i + 1] or lines[i + 1][0][1]:
                return None
            cut = next((n for n in range(len(line) - 2, -1, -1) if line[n] == space), None)
            if cut is None or any(ctl for _, ctl in line[cut + 1:-1]):
                return None
            lines[i + 1][:0] = line[cut + 1:-1] + [space]
            del line[cut:-1]
    return b''.join(token for line in lines for token, _ in line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    parser.add_argument('output', type=Path, help='output IPS patch')
    parser.add_argument('--font', help='render the localized chapter subtitles with this TrueType font instead of the imported cards (Pillow)')
    args = parser.parse_args()
    copier, rom = lib.load_rom(args.rom)
    source = bytes(rom)
    if lib.sha1(source) != lib.EXPECTED_SHA1:
        parser.error('the ROM must match the supported Project Naga image')
    if args.output.resolve() == args.rom.resolve():
        parser.error('the ROM and patch must be different files')
    far, space = lib.FreeSpace(), lib.BankSpace(rom)
    mappings = load_mappings() + list(equipment_mappings(source))
    slots = apply_name_slots(rom, mappings, far, space)
    apply_broken_weapon_text(rom, source)
    apply_balance(rom)
    apply_shop_rules(rom)
    apply_save_rules(rom)
    apply_critical(rom, far)
    battle.apply(rom, far)
    apply_chronology(rom)
    apply_world_map(rom, far)
    blood_labels = apply_blood_chart(rom, far)
    chapters = apply_chapters(rom, mappings, args.font, far, space)
    apply_skills(rom, mappings)
    count, hits, overflow = dialogue_changes(source, mappings, far, rom)
    adept.apply(rom, far, space, convoy.MODE, casual.FOLLOW_UP_BIT, fit_dialogue)
    bugfixes.apply(rom, far)
    hits.update(blood_labels)
    killer_weapons.apply(rom, far, space)
    combat_procs.apply(rom, far)
    enemy_ai.apply(rom, far)
    magic_swords.apply(rom, far)
    traded_names = {id_: names.current_name(rom, slot)
                    for kind, id_, slot in names.rows_for(rom) if kind == 'item'}
    traded_names.update((row['id'], row['name']) for row in slots if row['kind'] == 'item')
    traded_names.update((item, label) for item, label, *_ in killer_weapons.WEAPONS)
    traded_names[adept.ADEPT_RING] = adept.RING_NAME
    casual.apply(rom, far, traded_names)
    gold.apply(rom, far)
    status.apply(rom, far)
    apply_narration_layers(rom, far)
    extra, name_overflow = remaining_character_names(rom, mappings, far)
    if name_overflow:
        raise ValueError('Character names need manual layout at ' +
                         ', '.join(f'${address:06X}' for address in name_overflow))
    lib.fix_checksum(rom)
    fe4hack.write_ips(bytes(copier) + source, bytes(copier) + rom, args.output)
    skill_count = sum(row['kind'] == 'skill' for row in mappings)
    card_count = len(chapters) if args.font else titles.CHAPTERS
    print(f'{len(slots)} name slots, {len(chapters)} chapter titles, {card_count} chapter cards, '
          f'{skill_count} skill labels, {count} messages and {extra} additional character-name updates')
    if overflow:
        print('Messages that need manual line layout:')
        for addr, keys in overflow:
            print(f'  ${addr:06X}: {", ".join(keys)}')
    pending = [r['pdf_name'] for r in mappings if not r['ids'] and not hits[r['pdf_name']]]
    if pending:
        print('Names with no exact slot or dialogue match: ' + ', '.join(pending))


if __name__ == '__main__':
    main()
