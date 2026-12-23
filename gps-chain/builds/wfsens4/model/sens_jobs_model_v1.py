# sens_jobs_model_v1.py (build wfsens3): the answers of the sensor jobs EMA and PEAK in plain Python (integers, arithmetic shifts), independent of the S-Core program. State carried by the caller like the batch script does.
M32 = 0xFFFFFFFF
def s24(w): v = w & 0xFFFFFF; return v - 0x1000000 if v & 0x800000 else v
def s32(v): v &= M32; return v - (1 << 32) if v & 0x80000000 else v
def ema(word, state, shift):
    """state = (Y, n); returns (answer word, new state)"""
    Y, n = state; X = s24(word) * 16
    Y = X if n == 0 else s32(Y + ((X - Y) >> shift))
    y = (Y + 8) >> 4
    return ((word & 0xFF000000) | (y & 0xFFFFFF)) & M32, (Y, 1)
def peak(word, state, shift=0):
    P, n = state; x = s24(word)
    if n == 0: P = x
    else:
        D = P - (P >> 6); P = x if x >= D else D
    return ((word & 0xFF000000) | (P & 0xFFFFFF)) & M32, (P, 1)
