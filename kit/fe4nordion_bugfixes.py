"""Fix relationship and conditional dialogue bugs in the Project Naga ROM."""

from dis65816 import snes_to_file
from fe4events import message_end, text_encode


def patch_bytes(rom, address, expected, replacement):
    offset = snes_to_file(address)
    if rom[offset:offset + len(expected)] != expected:
        raise ValueError(f'unexpected bugfix input at ${address:06X}')
    rom[offset:offset + len(replacement)] = replacement


def write_message(rom, far, message):
    offset = far.alloc(len(message))
    rom[offset:offset + len(message)] = message
    return offset.to_bytes(3, 'little')


def restore_death_quotes(rom, far):
    # The stock death-quote table still handles Reptor after the betrayal
    # and Ishtore when Liza is dead. These event overrides serve the other cases.
    for command, flag, original, portrait, quote in (
        (0x86E257, 56, 0x62F9D8, 0x00F5, 'I-impossible... Guh...'),
        (0x86EAC4, 52, 0x644094, 0x0252, 'Liza...{02}The rest is up to you...'),
    ):
        message = (bytes.fromhex('07 00 3D 00 3F') + portrait.to_bytes(2, 'little')
                   + text_encode('{09}' + quote + '{00 1D C8}{01}'))
        pointer = write_message(rom, far, message)
        prefix = bytes((0x31, flag))
        patch_bytes(rom, command, prefix + original.to_bytes(3, 'little') + b'\x01',
                    prefix + pointer + b'\x01')


def fix_epilogue(rom, far):
    # Add the missing spouse dispatches and remove Lester's from the row for
    # an unmarried Lester when Brigid's children are alive.
    for entry, message, call, add in (
        (0xB2D1D2, 0x674F64, 0x91BCA4, True),   # Febail with a living spouse
        (0xB2D271, 0x678E1B, 0x91BCD1, True),   # Oifey with a living spouse
        (0xB2D1E7, 0x6759DA, 0x91BCAE, False),  # Lester without a living spouse
    ):
        start = snes_to_file(message)
        body = bytes(rom[start:message_end(rom, start)])
        dispatch = b'\x00\x2D' + call.to_bytes(3, 'little')
        if not body.endswith(b'\x01'):
            raise ValueError(f'unexpected epilogue at ${message:06X}')
        body = body[:-1]
        has_dispatch = body.endswith(dispatch)
        if add:
            if has_dispatch:
                raise ValueError(f'spouse dispatch already present at ${message:06X}')
            body += dispatch
        else:
            if not has_dispatch:
                raise ValueError(f'spouse dispatch missing at ${message:06X}')
            body = body[:-len(dispatch)]
        updated = write_message(rom, far, body + b'\x01')
        patch_bytes(rom, entry, message.to_bytes(3, 'little'), updated)


def apply(rom, far):
    # Restore the woman being processed before either rejection branch.
    # STY preserves both the result and carry from the candidate's ID lookup.
    patch_bytes(rom, 0x84C3FD, bytes.fromhex('B0 0C C9 10 00 B0 07 8C 6F 05'),
                bytes.fromhex('8C 6F 05 B0 09 C9 10 00 B0 04'))
    restore_death_quotes(rom, far)
    fix_epilogue(rom, far)
