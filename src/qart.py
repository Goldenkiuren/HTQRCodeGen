"""Make a QR code's data modules agree with a picture, using the code's unused padding.

A QR symbol holds a fixed number of data codewords. When the message is shorter,
the encoder ends it with a terminator and fills the rest with pad codewords that
decoders never read. Those pad bits can be anything. Every module of the final
symbol is an XOR (linear over GF(2)) of message bits, including through the
Reed-Solomon error correction, so we can solve for pad bits that set chosen
modules to chosen colors: the most visible modules first, until the free bits
run out. Error correction is untouched. This is the idea behind Russ Cox's
"QArt codes" (https://research.swtch.com/qart).
"""
import numpy as np
from segno import consts
from segno import encoder as E


def message_bits(data, error, version):
    """The standard data bit stream, and how many of its leading bits are the actual message."""
    buff = E.Buffer()
    for segment in E.prepare_data(data, None, None):
        E.write_segment(buff, segment, None, E.version_range(version), False)
    capacity = consts.SYMBOL_CAPACITY[version][error]
    E.write_terminator(buff, capacity, None, len(buff))
    E.write_padding_bits(buff, version, len(buff))
    fixed = len(buff)
    E.write_pad_codewords(buff, version, capacity, len(buff))
    return np.array(buff.getbits(), dtype=np.uint8), fixed


def build_matrix(bits, version, error, mask):
    """Full symbol (no quiet zone) as a uint8 array of 0/1, for a given data bit stream and mask."""
    final = E.make_final_message(version, error, E.Buffer(bits.tolist()))
    width = E.calc_matrix_size(version)
    matrix = E.make_matrix(width, width)
    E.add_finder_patterns(matrix, width, width)
    E.add_alignment_patterns(matrix, width, width)
    E.add_codewords(matrix, final, version)
    mask, matrix = E.find_and_apply_best_mask(matrix, width, width, mask)
    E.add_format_info(matrix, version, error, mask)
    E.add_version_info(matrix, version)
    return np.array(matrix, dtype=np.uint8)


def _effects(bits, fixed, version, error, data_idx):
    """For each free bit, which data modules flip when it flips (independent of the mask)."""
    base = build_matrix(bits, version, error, 0).ravel()[data_idx]
    effects = np.zeros((len(bits) - fixed, len(data_idx)), dtype=np.uint8)
    for i in range(fixed, len(bits)):
        flipped = bits.copy()
        flipped[i] ^= 1
        effects[i - fixed] = build_matrix(flipped, version, error, 0).ravel()[data_idx] ^ base
    return effects


def _solve(rows, rhs, nfree):
    """Greedy GF(2) elimination: satisfy constraints in order, skipping any that conflict.

    rows: per constraint, an int bitmask of the free bits that affect it; rhs: required parity.
    Returns the free-bit assignment (int bitmask) and how many constraints are met by construction.
    """
    basis = {}  # pivot bit -> (row, rhs), each row's pivot is its highest set bit
    for row, r in zip(rows, rhs):
        while row:
            pivot = row.bit_length() - 1
            if pivot not in basis:
                basis[pivot] = (row, r)
                break
            brow, br = basis[pivot]
            row ^= brow
            r ^= br
    # Back-substitute from the lowest pivot up; free variables without a pivot stay 0.
    x = 0
    for pivot in sorted(basis):
        row, r = basis[pivot]
        rest = row & ~(1 << pivot)
        if (bin(rest & x).count("1") & 1) ^ r:
            x |= 1 << pivot
    return x


def match_picture(data, error, version, target, weight, function):
    """Pick pad bits and mask so data modules match `target` where `weight` says it matters most.

    target, weight, function: (n, n) arrays: desired dark value per module, how visible a
    mismatch would be (higher = solved first), and which modules are function patterns.
    Returns the (n, n) boolean dark matrix and the mask used.
    """
    err = E.normalize_errorlevel(error)
    bits, fixed = message_bits(data, err, version)
    data_idx = np.flatnonzero(~function.ravel())
    if len(bits) == fixed:  # message fills the symbol, nothing to choose
        m = build_matrix(bits, version, err, None)
        return m.astype(bool), None

    effects = _effects(bits, fixed, version, err, data_idx)
    nfree = effects.shape[0]
    # One int bitmask per data module: which free bits affect it.
    packed = np.packbits(effects.T, axis=1, bitorder="little")
    module_rows = [int.from_bytes(r.tobytes(), "little") for r in packed]

    order = np.argsort(-weight.ravel()[data_idx], kind="stable")
    want = target.ravel()[data_idx].astype(np.uint8)
    w = weight.ravel()[data_idx]

    best = None
    for mask in range(8):
        base = build_matrix(bits, version, err, mask)
        current = base.ravel()[data_idx]
        rhs = want ^ current  # which modules need flipping
        x = _solve([module_rows[k] for k in order], [int(rhs[k]) for k in order], nfree)
        flips = np.array([(x >> i) & 1 for i in range(nfree)], dtype=np.uint8)
        new_bits = bits.copy()
        new_bits[fixed:] ^= flips
        result = build_matrix(new_bits, version, err, mask)
        miss = (result.ravel()[data_idx] != want)
        score = float((w * miss).sum())
        if best is None or score < best[0]:
            best = (score, result, mask)
    return best[1].astype(bool), best[2]
