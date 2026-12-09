"""PRO X 2 equaliser frames: builds the same 5-report write G HUB sends, for any gains (-12..+12 dB per band).
Decoded from captures: 5 peaking bands (80/240/750/2200/6600 Hz, Q=2), coefficients as 24-bit values (x/2^23, b1 and a1 stored halved),
sent twice (44.1 kHz block, then 48 kHz block); sets are ordered by gain, highest first; the first set's numerator is scaled by a
constant and a trailing value carries the cascade's overall gain."""
import json, math, os

FCS = (80, 240, 750, 2200, 6600)
Q = 2.0
C0 = 0x6B9022      # first-set numerator scale
T0 = 311951        # trailer value at 0 dB
_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "headset_eq.json")

def _clip(v):
    return max(-(1 << 23), min((1 << 23) - 1, int(round(v))))

def _band(fc, g, fs):
    A = 10 ** (g / 40); w = 2 * math.pi * fc / fs; al = math.sin(w) / (2 * Q); c = math.cos(w)
    n = 1 + al * A; d = 1 + al / A
    return n / d, [1.0, -c / n, (1 - al * A) / n], [-c / d, (1 - al / A) / d]

def _block(gains, fs):
    order = sorted(range(5), key=lambda i: -gains[i])
    vals, prod = [], 1.0
    for k, i in enumerate(order):
        b0, b, a = _band(FCS[i], gains[i], fs)
        prod *= b0
        scale = C0 if k == 0 else 2 ** 23
        vals += [_clip(x * scale) for x in b] + [_clip(x * 2 ** 23) for x in a]
    vals.append(_clip(T0 * prod))
    return vals

def _put(st, q, v):
    v &= 0xFFFFFF
    st[q], st[q + 1], st[q + 3] = (v >> 8) & 0xFF, v >> 16, v & 0xFF

def _positions(st, q, n):
    pos = []
    while len(pos) < n:
        if st[q + 2] == 0: pos.append(q); q += 4
        else: q += 1
    return pos, q

def build(gains, to_dac=False):
    """Returns the five 64-byte reports (bytes) for these five gains (whole dB)."""
    if len(gains) != 5 or any(not -12 <= g <= 12 for g in gains):
        raise ValueError("five gains between -12 and 12")
    gains = [int(g) for g in gains]
    chunks = [bytes.fromhex(c) for c in json.load(open(_DATA))["flat"]]
    st = bytearray(b"".join(c[3:3 + c[1]] for c in chunks))
    del st[122]; del st[61]
    p1, q = _positions(st, 46, 26)
    j = st.find(bytes([0x35, 0x00, 0x05, 0x00]), q)
    p2, _ = _positions(st, j + 4, 26)
    for g_i, g in enumerate(gains):
        st[11 + 4 * g_i] = g & 0xFF
    for pos, fs in ((p1, 44100), (p2, 48000)):
        for q_, v in zip(pos, _block(gains, fs)):
            _put(st, q_, v)
    if to_dac:
        st[9] = 0x80
    st.insert(61, 0); st.insert(122, 0)
    out, o = [], 0
    for c in chunks:
        n = c[1]
        out.append(bytes(c[:3]) + bytes(st[o:o + n]) + bytes(64 - 3 - n)); o += n
    return out
