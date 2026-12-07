"""Campaign growth rates for personal, inherited, and class-based stats."""

from fe4nordion_convoy import MODE as CAMPAIGN_FLAGS

OPTIONS = ('Default', 'Doubled', 'Halved', '100%', '0%')
DOUBLED, HALVED, HUNDRED, ZERO = range(1, len(OPTIONS))
MODE_SHIFT = 1  # bit 0 of CAMPAIGN_FLAGS is Global Convoy
MODE_MASK = 0x0E


def emit(a):
    # The eight personal getters reach this hook with A = base + blood,
    # $0574 = blood, and the personal record's bank still in DB.
    a.label('growth_personal')
    a.bra('rel', 'growth_personal_read')
    a.data(b'FE4GROW')  # lets the port identify the modifier on patched ROMs
    a.label('growth_personal_read')
    a.phy()
    a.pha()
    a.lda('long', 0x7E0574)
    a.tay()
    a.pla()
    a.jsr('abs', 'growth_adjust')
    a.ply()
    a.rtl()

    # The seven generic growth getters have the same bank/register epilogue.
    a.label('growth_class')
    a.op('and', '#', 0xFF)
    a.phy()
    a.ldy('#', 0)
    a.jsr('abs', 'growth_adjust')
    a.ply()
    a.plx()
    a.plp()
    a.plb()
    a.rtl()

    a.label('growth_adjust')
    a.tax()  # combined rate, before the stock floor at zero
    a.phy()  # signed Holy Blood bonus at $01,S
    a.lda('long', CAMPAIGN_FLAGS)
    a.op('and', '#', MODE_MASK)
    for option, label in ((DOUBLED, 'double'), (HALVED, 'half'), (HUNDRED, 'hundred'), (ZERO, 'zero')):
        a.cmp('#', option << MODE_SHIFT)
        a.beq('rel', f'growth_{label}')
    a.txa()
    a.bra('rel', 'growth_floor')
    a.label('growth_double')
    a.txa()
    a.sec()
    a.sbc('sr', 1)
    a.asl()
    a.bra('rel', 'growth_floor')
    a.label('growth_half')
    a.txa()
    a.bmi('rel', 'growth_zero')
    a.lsr()
    a.bra('rel', 'growth_floor')
    a.label('growth_hundred')
    a.lda('#', 100)
    a.clc()
    a.adc('sr', 1)
    a.label('growth_floor')
    a.bpl('rel', 'growth_return')
    a.label('growth_zero')
    a.lda('#', 0)
    a.label('growth_return')
    a.ply()
    a.rts()

    # Keep one RNG draw per stat. Each full 100% grants a point, and the
    # original roll at $84:ACF6 checks the remaining percentage.
    a.label('growth_roll')
    a.stz('abs', 0x0574)
    a.label('growth_roll_loop')
    a.cmp('#', 100)
    a.bcc('rel', 'growth_roll_remainder')
    a.inc('abs', 0x0574)
    a.sbc('#', 100)
    a.bra('rel', 'growth_roll_loop')
    a.label('growth_roll_remainder')
    a.jml('long', 0x84ACF6)

    # Child starting stats include growth for their starting levels. The
    # native fixed-point lookup supports 0–100%, and its wrapper up to 200%.
    a.label('growth_child_levels')
    a.stz('dp', 0x18)
    a.cmp('#', 101)
    a.bcc('rel', 'growth_child_one_lookup')
    a.cmp('#', 201)
    a.bcc('rel', 'growth_child_two_lookups')
    a.stz('dp', 0x14)
    a.label('growth_child_loop')
    a.sbc('#', 100)
    a.pha()
    a.lda('#', 0x100)  # native fixed-point value for 100%
    a.clc()
    a.adc('dp', 0x14)
    a.sta('dp', 0x14)
    a.pla()
    a.cmp('#', 100)
    a.bcs('rel', 'growth_child_loop')
    a.jsl('long', 0x80A899)
    a.clc()
    a.adc('dp', 0x14)
    a.sta('dp', 0x14)
    a.jml('long', 0x87A82D)
    a.label('growth_child_one_lookup')
    a.jml('long', 0x87A81A)
    a.label('growth_child_two_lookups')
    a.jml('long', 0x87A811)


def hooks(hook):
    hook(0x84A488, '10 03 A9 00 00', 'growth_personal')
    for stat in range(7):
        hook(0x87A5DA + 24 * stat, '29 FF 00 FA 28 AB 6B', 'growth_class', jump=True)
    hook(0x84ACE7, '9C 74 05 C9 64 00 90 07 EE 74 05 38 E9 64 00', 'growth_roll', jump=True)
    hook(0x87A80A, '64 18 C9 65 00 90 09', 'growth_child_levels', jump=True)
