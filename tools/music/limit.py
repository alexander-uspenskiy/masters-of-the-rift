"""A limiter for bass-heavy sound, shared by master.py, effects.py and the trailer.

A fast limiter turns the level down and up inside one wave of deep bass (20 ms or longer), and that is heard as crackle.
This one sees a peak coming, eases down over 60 ms and comes back over about half a second, so the shape of the wave is kept.
"""
import numpy as np
from scipy.ndimage import minimum_filter1d
from scipy.signal import resample_poly


def limit(x, ceiling=.8, rate=44100, ahead=.06, back=.45):
    """Returns the limited sound and its gain at each sample. x has one column per channel."""
    fine = np.abs(resample_poly(x, 4, 1, axis=0)).max(1)[:len(x) * 4].reshape(-1, 4).max(1)      # peaks between samples too
    need = np.minimum(1, ceiling / np.maximum(fine, 1e-9))
    hop = rate // 1000                                        # work in steps of about 1 ms, then smooth
    k = -(-len(need) // hop)
    env = np.pad(need, (0, k * hop - len(need)), constant_values=1).reshape(k, hop).min(1)
    a = int(ahead * 1000)
    held = minimum_filter1d(env, 2 * a + 1)
    up, g = np.exp(-1 / (back * 1000 / 3)), held.copy()
    for i in range(1, k):
        g[i] = min(held[i], 1 - (1 - g[i - 1]) * up)
    w = np.hanning(2 * a + 1)
    g = np.convolve(np.pad(g, a, mode="edge"), w / w.sum(), "valid")
    gain = np.interp(np.arange(len(x)), (np.arange(k) + .5) * hop, g)
    return x * gain[:, None], gain
