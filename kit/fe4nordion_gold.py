"""Player-army wallet using the stock money operations and save format."""

from asm65816 import Asm
from fe4nordion_bugfixes import patch_bytes

# Unused permanent event flags 184–217. Save/load already copies this area.
LOW = 0x7E52AE
HIGH = 0x7E52B0
ENABLED = 0x7E52B2  # bit 1 records the Generation 2 carryover
CAPACITY = 999_999
SELECTED = 0x7E056F
AMOUNT = 0x7E0574

GET_MONEY = 0x849F0D
SET_MONEY = 0x849F32
GET_EXTENDED = 0x8498ED
SET_FACTION = 0x849729
DRAW_NUMBER = 0x89A18C


def money(a):
    a.label('pool_selected')
    # Carry is set only for a player-controlled unit in a Global Gold campaign.
    a.lda('long', ENABLED)
    a.bit('#', 1)
    a.beq('rel', 'personal_wallet')
    a.phx()
    a.lda('long', SELECTED)
    a.beq('rel', 'pool_ineligible')
    a.tax()
    a.lda('long,x', 0x7E0000)
    a.op('and', '#', 0xFF)
    a.cmp('#', 2)
    a.bcs('rel', 'pool_ineligible')
    a.jsl('long', 0x849716)  # current faction slot, including named enemies
    a.plx()
    a.cmp('#', 0)
    a.bne('rel', 'personal_wallet')
    a.sec()
    a.rts()
    a.label('pool_ineligible')
    a.plx()
    a.label('personal_wallet')
    a.clc()
    a.rts()

    a.label('get_wallet')
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'get_personal')
    a.jsr('abs', 'affordable_balance')
    a.jml('long', 0x849F28)
    a.label('get_personal')
    a.ldx('abs', 0x056F)
    a.lda('long,x', 0x7E0000)
    a.jml('long', 0x849F19)
    a.label('affordable_balance')
    # Legacy callers compare the balance to a 16-bit price. The three money
    # displays read the complete wallet directly instead.
    a.lda('long', HIGH)
    a.beq('rel', 'balance_low')
    a.lda('#', 0xFFFF)
    a.rts()
    a.label('balance_low')
    a.lda('long', LOW)
    a.rts()

    a.label('set_wallet')
    # The stock partial-repair transaction sets the remainder of a balance
    # smaller than the repair bill. That path only ever sets a 16-bit value.
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'set_personal')
    a.pla()
    a.sta('long', LOW)
    a.pha()
    a.lda('#', 0)
    a.sta('long', HIGH)
    a.pla()
    a.jml('long', 0x849F4F)
    a.label('set_personal')
    a.ldx('abs', 0x056F)
    a.lda('long,x', 0x7E0000)
    a.jml('long', 0x849F3F)

    a.label('add_wallet')
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'add_personal')
    a.lda('long', AMOUNT)
    a.jsr('abs', 'deposit')
    a.jml('long', 0x84B263)
    a.label('add_personal')
    a.ldy('#', 0)
    a.jsl('long', GET_EXTENDED)
    a.jml('long', 0x84B249)

    a.label('deposit')
    a.clc()
    a.op('adc', 'long', LOW)
    a.sta('long', LOW)
    a.lda('long', HIGH)
    a.adc('#', 0)
    a.sta('long', HIGH)
    a.cmp('#', CAPACITY >> 16)
    a.bcc('rel', 'deposit_done')
    a.bne('rel', 'deposit_full')
    a.lda('long', LOW)
    a.cmp('#', CAPACITY & 0xFFFF)
    a.bcc('rel', 'deposit_done')
    a.label('deposit_full')
    a.lda('long', LOW)
    a.sec()
    a.sbc('#', CAPACITY & 0xFFFF)
    a.pha()
    a.lda('#', CAPACITY & 0xFFFF)
    a.sta('long', LOW)
    a.lda('#', CAPACITY >> 16)
    a.sta('long', HIGH)
    a.pla()  # the original add API returns overflow
    a.rts()
    a.label('deposit_done')
    a.lda('#', 0)
    a.rts()

    a.label('subtract_wallet')
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'subtract_personal')
    a.lda('long', LOW)
    a.sec()
    a.op('sbc', 'long', AMOUNT)
    a.pha()
    a.lda('long', HIGH)
    a.sbc('#', 0)
    a.bcc('rel', 'overdrawn')
    a.sta('long', HIGH)
    a.pla()
    a.sta('long', LOW)
    a.jsr('abs', 'affordable_balance')
    a.jml('long', 0x84B27E)
    a.label('overdrawn')
    a.pla()
    a.lda('#', 0)
    a.sta('long', LOW)
    a.sta('long', HIGH)
    a.jml('long', 0x84B27E)
    a.label('subtract_personal')
    a.jsl('long', GET_MONEY)
    a.jml('long', 0x84B271)

    a.label('join_wallet')
    a.jsl('long', SET_FACTION)
    a.php()
    a.pha()
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'join_done')
    a.phb()
    a.phx()
    a.jsl('long', GET_EXTENDED)
    a.lda('abs,x', 0x000B)
    a.stz('abs,x', 0x000B)
    a.jsr('abs', 'deposit')
    a.plx()
    a.plb()
    a.label('join_done')
    a.pla()
    a.plp()
    a.rtl()

    a.label('finn_inheritance')
    # Finn's original personal balance is halved when his Gen 2 data loads.
    # The army wallet is converted once at the generation transition.
    a.lda('long', ENABLED)
    a.bit('#', 1)
    a.bne('rel', 'finn_done')
    a.jsl('long', GET_MONEY)
    a.lsr()
    a.jsl('long', SET_MONEY)
    a.label('finn_done')
    a.rtl()

    a.label('give_gold')
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'give_personal')
    a.lda('#', 0)
    a.rtl()
    a.label('give_personal')
    a.jml('long', GET_MONEY)

    a.label('steal_capacity')
    # The next instruction tests against the original personal cap of 50,000.
    a.jsr('abs', 'pool_selected')
    a.bcc('rel', 'give_personal')
    a.lda('long', HIGH)
    a.cmp('#', CAPACITY >> 16)
    a.bcc('rel', 'can_steal')
    a.lda('long', LOW)
    a.cmp('#', CAPACITY & 0xFFFF)
    a.bcc('rel', 'can_steal')
    a.lda('#', 50000)
    a.rtl()
    a.label('can_steal')
    a.lda('#', 0)
    a.rtl()


def generation(a):
    a.label('generation_wallet')
    a.php()
    a.pha()
    a.lda('long', ENABLED)
    a.op('and', '#', 0x03)
    a.cmp('#', 1)
    a.bne('rel', 'generation_continue')

    # This call site is reached when entering Chapter 6, before preparing the
    # children. Use the game's unsigned 32-bit divider and preserve its work
    # registers. The quotient discards any fractional gold.
    scratch = (0x14, 0x16, 0x18, 0x1A, 0x1C, 0x1E)
    for address in scratch:
        a.lda('dp', address)
        a.pha()
    a.lda('long', LOW)
    a.sta('dp', 0x18)
    a.lda('long', HIGH)
    a.sta('dp', 0x1A)
    a.lda('#', 10)
    a.sta('dp', 0x1C)
    a.stz('dp', 0x1E)
    a.jsl('long', 0x80A1D8)
    a.lda('dp', 0x18)
    a.sta('long', LOW)
    a.lda('dp', 0x1A)
    a.sta('long', HIGH)
    a.lda('long', ENABLED)
    a.op('ora', '#', 2)
    a.sta('long', ENABLED)
    for address in reversed(scratch):
        a.pla()
        a.sta('dp', address)

    a.label('generation_continue')
    a.pla()
    a.plp()
    a.jml('long', 0x8481FF)


def displays(a):
    a.label('shop_wallet')
    a.jsr('abs', 'pool_selected')
    a.bcs('rel', 'shop_pool')
    a.jsl('long', GET_MONEY)
    a.ldx('#', 0x0646)
    a.jml('long', 0x8AB111)
    a.label('shop_pool')
    a.ldx('#', 0x0644)  # allow one more digit, keeping the right edge
    a.lda('#', 0x2520)
    a.bra('rel', 'draw_wallet')

    a.label('list_wallet')
    a.pha()
    a.jsr('abs', 'pool_selected')
    a.bcs('rel', 'list_pool')
    a.pla()
    a.jml('long', DRAW_NUMBER)
    a.label('list_pool')
    a.pla()
    a.dex()
    a.dex()
    a.lda('dp', 0x0A)
    a.bra('rel', 'draw_wallet')

    a.label('info_wallet')
    a.pha()
    a.jsr('abs', 'pool_selected')
    a.bcs('rel', 'info_pool')
    a.pla()
    a.jml('long', DRAW_NUMBER)
    a.label('info_pool')
    a.pla()
    a.lda('dp', 0x0A)

    # Draw six places with the native BG3 digits and transparency. The original
    # renderers on these paths already use these same direct-page variables.
    a.label('draw_wallet')
    a.phb()
    a.phk()
    a.plb()
    a.sta('dp', 0x0A)
    a.lda('long', LOW)
    a.sta('dp', 0)
    a.lda('long', HIGH)
    a.sta('dp', 2)
    a.stz('dp', 6)
    a.ldy('#', 0)
    a.label('next_place')
    a.stz('dp', 4)
    a.label('next_digit')
    a.lda('dp', 0)
    a.sec()
    a.sbc('abs,y', 'places_lo')
    a.pha()
    a.lda('dp', 2)
    a.sbc('abs,y', 'places_hi')
    a.bcc('rel', 'place_ready')
    a.sta('dp', 2)
    a.pla()
    a.sta('dp', 0)
    a.inc('dp', 4)
    a.bra('rel', 'next_digit')
    a.label('place_ready')
    a.pla()
    a.lda('dp', 4)
    a.op('ora', 'dp', 6)
    a.bne('rel', 'draw_digit')
    a.cpy('#', 10)
    a.beq('rel', 'draw_digit')
    a.lda('#', 0x00FF)
    a.sta('long,x', 0x7E8388)
    a.sta('long,x', 0x7E83C8)
    a.bra('rel', 'advance_place')
    a.label('draw_digit')
    a.inc('dp', 6)
    a.lda('dp', 4)
    a.clc()
    a.adc('dp', 0x0A)
    a.sta('long,x', 0x7E8388)
    a.adc('#', 0x10)
    a.sta('long,x', 0x7E83C8)
    a.label('advance_place')
    a.inx()
    a.inx()
    a.iny()
    a.iny()
    a.cpy('#', 12)
    a.bcc('rel', 'next_place')
    a.plb()
    a.rtl()
    places = (100000, 10000, 1000, 100, 10, 1)
    a.label('places_lo')
    a.data(b''.join((place & 0xFFFF).to_bytes(2, 'little') for place in places))
    a.label('places_hi')
    a.data(b''.join((place >> 16).to_bytes(2, 'little') for place in places))


def apply(rom, far):
    a = Asm(0x700000)
    money(a)
    generation(a)
    displays(a)
    a.origin = far.alloc(len(a.assemble()))
    code = a.assemble()
    rom[a.origin:a.origin + len(code)] = code

    for address, target, jump, expected in (
        (0x849F12, 'get_wallet', True, 'AE 6F 05 BF 00 00 7E'),
        (0x849F38, 'set_wallet', True, 'AE 6F 05 BF 00 00 7E'),
        (0x84B242, 'add_wallet', True, 'A0 00 00 22 ED 98 84'),
        (0x84B26D, 'subtract_wallet', True, '22 0D 9F 84'),
        (0x84C007, 'join_wallet', False, '22 29 97 84'),
        (0x8481AD, 'generation_wallet', False, '22 FF 81 84'),
        (0x8482DF, 'finn_inheritance', False, '22 0D 9F 84 4A 22 32 9F 84'),
        (0x85E7CC, 'give_gold', False, '22 0D 9F 84'),
        (0x85E80F, 'give_gold', False, '22 0D 9F 84'),
        (0x879F9C, 'give_gold', False, '22 0D 9F 84'),
        (0x84EAEB, 'steal_capacity', False, '22 0D 9F 84'),
        (0x8AA310, 'shop_wallet', False, '22 0D 9F 84 A2 46 06 22 11 B1 8A'),
        (0x899A38, 'info_wallet', False, '22 8C A1 89'),
        (0x8BB266, 'list_wallet', False, '22 8C A1 89'),
    ):
        expected = bytes.fromhex(expected)
        call = bytes((0x5C if jump else 0x22,)) + a.labels[target].to_bytes(3, 'little')
        patch_bytes(rom, address, expected, call.ljust(len(expected), b'\xEA'))
