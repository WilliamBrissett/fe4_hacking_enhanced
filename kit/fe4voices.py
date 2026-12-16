"""Build a recording index and scene folders from a Project Naga FE4 ROM."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
import re

from fe4events import Commenter, Ctx, snes_to_file, text_tokens
from fe4lib import load_rom, sha1


EPILOGUE = 12
SHARED = 13
EPILOGUE_SCENE = 0xB1E58C
EPILOGUE_MAP = 0x8DFF7F
CHAPTER_NAMES = ['Prologue', *(f'Chapter {n}' for n in range(1, 11)),
                 'Endgame', 'Epilogue', 'Shared']


def read(rom, address, length):
    offset = snes_to_file(address)
    if offset is None or offset + length > len(rom):
        return b''
    return rom[offset:offset + length]


def u16(data, start=0):
    return int.from_bytes(data[start:start + 2], 'little')


def u24(data, start=0):
    return int.from_bytes(data[start:start + 3], 'little')


def folder(chapter):
    return f'chapter-{chapter:02}' if chapter < EPILOGUE else CHAPTER_NAMES[chapter].lower()


def event_group(condition):
    if not condition:
        return 'story'
    return {
        0x04: 'talks', 0x16: 'talks', 0x0A: 'villages',
        0x0D: 'battle-quotes', 0x0E: 'battle-quotes',
        0x0F: 'death-quotes', 0x1A: 'death-quotes',
        0x0B: 'map-events', 0x0C: 'map-events', 0x05: 'castle-events',
    }.get(condition[0], 'story')


def message_cues(rom, address, speaker_name):
    """Use the same page, speaker and glyph boundaries as voices_step."""
    body = read(rom, address, min(0x3000, 0x10000 - (address & 0xFFFF)))
    if not body:
        return []
    try:
        tokens = text_tokens(body)
    except IndexError:
        return []
    if not tokens or tokens[-1][0] != b'\x01':
        return []
    result, slot, current = [], 0, address
    portraits = ['', '']
    pending = True
    for token, control in tokens:
        op = token[0]
        if control:
            if op in (5, 6, 7):
                slot = (token[1] if op == 5 else op - 6) & 1
                pending = True
            elif op == 8:
                pending = True
            elif op == 0:
                ext = token[1]
                if ext in (0x21, 0x29, 0x3C, 0x3F):
                    pending = True
                if ext == 0x3C:
                    slot = token[2] & 1
                elif ext == 0x3F:
                    portraits[slot] = speaker_name(u16(token, 2))
        elif pending and op < 0xA6:
            result.append((current, portraits[slot]))
            pending = False
        current += len(token)
    return result


def scene_messages(commands):
    for address, b in sorted(commands.items()):
        # Location cards also call the dialogue renderer for their labels.
        if b[0] in (0x0C, 0x0D, 0x14, 0x58) and len(b) >= 4:
            yield address, u24(b, 1)
        elif b[0] in (0x4A, 0x4D) and len(b) >= 6 and b[1] in (0x31, 0x32):
            yield address + 1, u24(b, 3)


def epilogue_map_pointers(rom):
    # Project Naga uses far pointer loaders for conditional map narration.
    code = read(rom, 0x8DB63D, 0x8DC964 - 0x8DB63D)
    for match in re.finditer(rb'\x22(..\x50)', code, re.DOTALL):
        loader = u24(match[1])
        instructions = read(rom, loader, 13)
        if re.fullmatch(rb'\xaf...\x85\x24\xaf...\x85\x25\x6b', instructions, re.DOTALL):
            yield 0x8DB63D + match.start(), u24(instructions, 1)


def epilogue_map_messages(rom):
    for source, pointer in epilogue_map_pointers(rom):
        yield source, u24(read(rom, pointer, 3))


def death_messages(rom):
    for start, end in zip((0x8EF1DA, 0x8EF248, 0x8EF2E6, 0x8EF328, 0x8EF3CE),
                          (0x8EF248, 0x8EF2E6, 0x8EF328, 0x8EF3CE, 0x8EF500)):
        for address in range(start, end - 3, 4):
            entry = read(rom, address, 4)
            if not u16(entry):
                break
            # Naga replaces the stock 16-bit text with a pointer to a far pointer.
            pointer = 0x8E0000 | u16(entry, 2)
            yield address, u24(read(rom, pointer, 3)), u16(entry)


def build_index(rom):
    ctx, names = Ctx(rom), Commenter(rom)
    numbered = defaultdict(set)
    rows, routes = {}, {}

    def add(chapter, relative, source, message, label, direct=False):
        for page, (cue, speaker) in enumerate(message_cues(rom, message, names.unit), 1):
            path = f'voices/{folder(chapter)}/{relative}/{cue:06X}.ogg'
            rows.setdefault(path, (path, CHAPTER_NAMES[chapter], label, speaker, page,
                                    f'{source:06X}', f'{message:06X}', f'{cue:06X}'))
            if direct:
                routes.setdefault((chapter, 'T', cue), relative)

    pointers = ctx.scene_ptrs()
    for chapter, _, scripts in ctx.chapter_scripts():
        for script, start in scripts:
            condition = None
            for source, command in ctx.ev_walk(start):
                op = command[0]
                if script == 'triggers' and (1 <= op < 0x1E or op == 0x21):
                    condition = command
                    continue
                group = event_group(condition)
                label = ('Opening' if script == 'init' else
                         (names.ev(condition) or f'Event at {source:06X}') if condition else
                         f'Event at {source:06X}')
                if op == 0x30:
                    sid = u16(command, 2)
                    if sid < len(pointers):
                        numbered[sid].add((chapter, group, label))
                elif op in (0x31, 0x32):
                    message = u24(command, 2)
                    if len(command) == 6 and command[5] == 1:
                        group = 'death-quotes'
                    add(chapter, f'{group}/dialogue-{message:06X}', source, message, label, direct=True)
                elif op in (0x20, 0x25, 0x2E):
                    condition = None

    for sid, pointer in enumerate(pointers):
        messages = list(scene_messages(ctx.sc_decode(pointer)))
        if not messages:
            continue
        contexts = numbered[sid] or {(SHARED, 'events', 'Scene without a chapter trigger')}
        if pointer == EPILOGUE_SCENE:
            contexts = {(EPILOGUE, 'story', 'Finale and regional farewells')}
        # A scene can have multiple triggers in one chapter. Keep one recording folder.
        by_chapter = defaultdict(list)
        for chapter, group, label in sorted(contexts):
            by_chapter[chapter].append((group, label))
        for chapter, uses in by_chapter.items():
            group = 'talks' if any(g == 'talks' for g, _ in uses) else uses[0][0]
            relative = f'{group}/scene-{sid:03}'
            routes[chapter, 'S', sid] = relative
            label = '; '.join(dict.fromkeys(label for _, label in uses))
            for source, message in messages:
                add(chapter, relative, source, message, label)

    for chapter, pointer in ctx.narration_ptrs():
        for section, (source, message) in enumerate(scene_messages(ctx.sc_decode(pointer)), 1):
            add(chapter, 'scene-narration', source, message, f'World-map narration, section {section}')

    for source, message, unit in death_messages(rom):
        add(SHARED, f'death-quotes/dialogue-{message:06X}', source, message,
            f'{names.unit(unit)} death quote', direct=True)

    epilogue = [*scene_messages(ctx.sc_decode(EPILOGUE_MAP)), *epilogue_map_messages(rom)]
    for source, message in epilogue:
        add(EPILOGUE, f'narration/dialogue-{message:06X}', source, message,
            'Epilogue world-map narration', direct=True)
    for start, end, group, label in (
        (0xB2D0C1, 0xB2D2AA, 'farewells', 'Regional or unit farewell'),
        (0xB3EDEE, 0xB3EFBF, 'spouses', 'Spouse farewell'),
    ):
        for source in range(start, end, 3):
            message = u24(read(rom, source, 3))
            add(EPILOGUE, f'{group}/dialogue-{message:06X}', source, message, label, direct=True)

    return rows, routes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', help='the actual patched ROM used to play')
    parser.add_argument('--output', default='voices', type=Path)
    args = parser.parse_args()
    _, rom = load_rom(args.rom)
    rows, routes = build_index(bytes(rom))
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'CUES.tsv').open('w', encoding='utf-8', newline='') as stream:
        stream.write(f'# ROM SHA-1 {sha1(rom)}\n')
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        writer.writerow(('Recording path', 'Chapter', 'Trigger', 'Portrait speaker', 'Cue in message',
                         'Script or table entry', 'Message start', 'Cue address'))
        writer.writerows(sorted(rows.values(), key=lambda row: (row[0].rsplit('/', 1)[0], row[5], row[4])))
    with (root / 'routes.tsv').open('w', encoding='ascii', newline='\n') as stream:
        stream.write('# Chapter (12 epilogue, 13 shared), scene or cue in hex, relative folder\n')
        for (chapter, kind, key), relative in sorted(routes.items()):
            stream.write(f'{chapter}\t{kind}{key:06X}\t{relative}\n')
    paths = {path.rsplit('/', 1)[0][len('voices/'):] for path in rows}
    paths.update(f'{folder(chapter)}/{relative}' for (chapter, _, _), relative in routes.items())
    for path in sorted(paths):
        scene = root / path
        scene.mkdir(parents=True, exist_ok=True)
        (scene / '.gitkeep').touch(exist_ok=True)
    print(f'{len(rows)} cues in {len(paths)} folders for ROM {sha1(rom)}')


if __name__ == '__main__':
    main()
