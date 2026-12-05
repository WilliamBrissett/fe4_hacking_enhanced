"""Let Normal-mode AI take legal attacks with zero damage or hit chance."""

from asm65816 import Asm
from fe4nordion_battle import install, replace

ATTACK_SCORE = 0x441C
BEST_SCORE = 0x4434
NO_TARGET = 0xC000
FALLBACK_SCORE = NO_TARGET + 1  # below any calculated score


def apply(rom, far):
    def hook(site, original, asm):
        expected = bytes.fromhex(original)
        dest = install(rom, far, asm)
        replace(rom, site, expected, b'\x5c' + dest.to_bytes(3, 'little') + b'\xea' * (len(expected) - 4))

    # The shared estimator returns carry on rejection. Also return V set when
    # the attack is legal but its damage or hit is too low. Range failures
    # clear V so callers can distinguish them. A and carry keep their old
    # values for the counterattack estimate and the scripted threat check.
    def rejected(asm, legal):
        asm.lda('#', 0)
        asm.op('sep' if legal else 'rep', '#8', 0x40)
        asm.sec()
        asm.jml('long', 0x86A529)  # RTS in the bank of the original JSR

    a = Asm(0)
    a.cmp('#', 1)
    a.bmi('rel', 'no_damage')
    a.jml('long', 0x86A4CA)
    a.label('no_damage')
    rejected(a, legal=True)
    hook(0x86A4C5, 'c9 01 00 30 5b', a)

    a = Asm(0)
    a.bmi('rel', 'no_hit')
    a.beq('rel', 'no_hit')
    a.jml('long', 0x86A506)
    a.label('no_hit')
    rejected(a, legal=True)
    hook(0x86A502, '30 21 f0 1f', a)

    a = Asm(0)
    rejected(a, legal=False)
    hook(0x86A525, 'a9 00 00 38', a)

    # Only the outgoing target scorer uses the extra flag. Cleared option bit
    # means Normal. A fallback needs no damage/risk calculation.
    a = Asm(0)
    a.bvc('rel', 'reject')
    a.jsl('long', 0x87C003)
    a.cmp('#', 0)
    a.bne('rel', 'reject')
    a.lda('#', FALLBACK_SCORE)
    a.sta('abs', ATTACK_SCORE)
    a.jml('long', 0x86A343)  # original success epilogue
    a.label('reject')
    a.jml('long', 0x86A346)
    hook(0x86A2CC, '5c 46 a3 86', a)

    # Two attack styles perform extra risk checks after scoring. Bypass those
    # checks for the Normal-only fallback, after reachability was established.
    for site, original, accept in ((0x86A1AB, 'ad 50 44 4a', 0x86A1C9),
                                   (0x86A1EB, 'ad 50 44 38', 0x86A21D)):
        a = Asm(0)
        a.lda('abs', ATTACK_SCORE)
        a.cmp('#', FALLBACK_SCORE)
        a.beq('rel', 'accept')
        a.data(bytes.fromhex(original))
        a.jml('long', site + 4)
        a.label('accept')
        a.jml('long', accept)
        hook(site, original, a)

    # Compare fallback candidates by distance and never let the original
    # leadership/random selection promote one over a viable attack.
    a = Asm(0)
    a.lda('abs', ATTACK_SCORE)
    a.cmp('#', FALLBACK_SCORE)
    a.bne('rel', 'viable')
    a.lda('abs', BEST_SCORE)
    a.cmp('#', NO_TARGET)
    a.beq('rel', 'compare')
    a.cmp('#', FALLBACK_SCORE)
    a.beq('rel', 'compare')
    a.jml('long', 0x86A2AF)  # keep the previously selected viable target
    a.label('viable')
    a.lda('abs', BEST_SCORE)
    a.cmp('#', FALLBACK_SCORE)
    a.beq('rel', 'compare')
    a.cmp('#', NO_TARGET)
    a.jml('long', 0x86A25E)
    a.label('compare')
    a.jml('long', 0x86A277)
    hook(0x86A258, 'ad 34 44 c9 00 c0', a)

    # The reachability-only style can reuse the score word without writing it.
    # Clear a leftover fallback marker before scoring a new unit.
    a = Asm(0)
    a.lda('abs', ATTACK_SCORE)
    a.cmp('#', FALLBACK_SCORE)
    a.bne('rel', 'init_best')
    a.lda('#', NO_TARGET)
    a.sta('abs', ATTACK_SCORE)
    a.label('init_best')
    a.lda('#', NO_TARGET)
    a.sta('abs', BEST_SCORE)
    a.jml('long', 0x86B507)
    hook(0x86B501, 'a9 00 c0 8d 34 44', a)

    # The separate Canto/castle attack check returns zero for rejection and
    # uses a nonzero result only as permission to attack. Its equipment and
    # range checks still go directly to the original zero return.
    a = Asm(0)
    a.jsl('long', 0x87C003)
    a.cmp('#', 0)
    a.bne('rel', 'reject')
    a.lda('#', 1)
    a.jml('long', 0x86C0A2)
    a.label('reject')
    a.jml('long', 0x86C0AA)
    permit = install(rom, far, a)

    a = Asm(0)
    a.cmp('#', 1)
    a.bmi('rel', 'no_damage')
    a.jml('long', 0x86C071)
    a.label('no_damage')
    a.jml('long', permit)
    hook(0x86C068, 'c9 01 00 10 04', a)

    a = Asm(0)
    a.bmi('rel', 'no_hit')
    a.beq('rel', 'no_hit')
    a.jml('long', 0x86C09E)
    a.label('no_hit')
    a.jml('long', permit)
    hook(0x86C09A, '30 0e f0 0c', a)
