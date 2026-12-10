"""Arden's Chapter 2 reward when Global Follow-Up is enabled."""

from asm65816 import Asm
from dis65816 import snes_to_file
import fe4events as events
import fe4lib as lib
import fe4skillmenu as skills
from fe4nordion_bugfixes import patch_bytes, write_message


ADEPT_RING = 141                 # item type, separate from the physical copy
PURSUIT_RING = 110
RING_NAME = 'Adept Ring'
RING_COPY = 137                  # the original Chapter 2 reward's saved slot
RING_TYPE = 0x7E3D8B + (RING_COPY - 1) * 6
ADEPT_MASK = 0x2000
SCENE = 113
SCENE_START = 0x8E8A9B


def record(rom):
    start = lib.RINGS + (PURSUIT_RING - lib.ITEM_COUNT) * lib.RING_SIZE
    ring = bytearray(rom[start:start + lib.RING_SIZE])
    if ring[0] != PURSUIT_RING or ring[1] != 2 or ring[8:10] != b'\x00\x08':
        raise ValueError('unexpected Pursuit Ring record')
    ring[0] = ADEPT_RING
    ring[8:10] = ADEPT_MASK.to_bytes(2, 'little')
    return ring


def apply(rom, far, space, mode, bit, fit_dialogue):
    # The stock item skill check and the status screen share this mask table.
    patch_bytes(rom, 0x87A280 + 2 * 5, b'\x00\x00', ADEPT_MASK.to_bytes(2, 'little'))
    help_art = b''.join(skills._line(line, 128) for line in ('Grants Adept.', '', ''))
    destination = (far.alloc(len(help_art) + 0xFF) + 0xFF) & ~0xFF
    rom[destination:destination + len(help_art)] = help_art
    patch_bytes(rom, 0x507000 + 16 * ADEPT_RING, bytes(16),
                b'\x30' + destination.to_bytes(3, 'little') + bytes(12))

    # The save codec stores this copy's owner, state, durability and kills.
    # Restore its type from the saved modifier whenever loading a campaign.
    a = Asm(0)
    a.label('set_ring_type')
    a.php()
    a.rep('#8', 0x20)
    a.pha()
    a.sep('#8', 0x20)
    a.lda('long', mode)
    a.op('and', '#', 1 << bit)
    a.beq('rel', 'pursuit')
    a.lda('#', ADEPT_RING)
    a.bra('rel', 'store')
    a.label('pursuit')
    a.lda('#', PURSUIT_RING)
    a.label('store')
    a.sta('long', RING_TYPE)
    a.rep('#8', 0x20)
    a.pla()
    a.plp()
    a.rtl()
    a.label('load_ring_type')
    a.jsl('long', 'set_ring_type')
    a.jml('long', 0x87FC51)
    a.origin = far.alloc(len(a.assemble()), upper_half=True)
    code = a.assemble()
    rom[a.origin:a.origin + len(code)] = code
    patch_bytes(rom, 0x91EF4F, bytes.fromhex('22 51 FC 87'),
                b'\x22' + a.labels['load_ring_type'].to_bytes(3, 'little'))

    start = snes_to_file(SCENE_START)
    stock = bytes(rom[start:start + 0x26])
    if stock[10:19] != bytes.fromhex('4A 57 04 00 89 12 F7 7F 0C'):
        raise ValueError('unexpected Arden ring scene')
    current_text = stock[19:22]
    source = snes_to_file(int.from_bytes(current_text, 'little'))
    original = bytes(rom[source:events.message_end(rom, source)])
    script = events.text_decode(original)
    if script.count('Alec') != 2 or 'with how he can attack twice...' not in script:
        raise ValueError('unexpected Arden ring dialogue')
    updated = script.replace('Alec', 'Quan').replace('with how he can attack twice...',
                                                     'with how he can strike again...')
    message = fit_dialogue(rom, events.text_encode(updated), original)
    if message is None:
        raise ValueError('Adept Ring dialogue exceeds the text window')
    adept_text = write_message(rom, far, message)

    # Keep the stock give-item path and timing. Choose the type before the
    # award, and use the same permanent flag to choose the conversation.
    flag = (mode - 0x7E5297) * 8 + bit
    prefix = stock[:10] + b'\x45' + a.labels['set_ring_type'].to_bytes(3, 'little') + stock[10:18]
    choice = bytes((0x07, flag, 0x05, 9, 0))  # test flag, then jump to the Quan text
    suffix = stock[22:]
    size = len(prefix) + len(choice) + 4 + 3 + 4 + len(suffix)
    # RUN_EVENT_CONDITION uses the script bank for both operands and WRAM.
    offset, scene = space.alloc(SCENE_START, size)
    end_dialogue = scene + size - len(suffix)
    data = (prefix + choice + b'\x0c' + current_text + b'\x02' + (end_dialogue & 0xFFFF).to_bytes(2, 'little')
            + b'\x0c' + adept_text + suffix)
    rom[offset:offset + size] = data
    patch_bytes(rom, 0x8FE8BF + 3 * SCENE, SCENE_START.to_bytes(3, 'little'), scene.to_bytes(3, 'little'))
