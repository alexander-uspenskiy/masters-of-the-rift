"""Gives a take from compose.py the size of a cinema mix: deeper bass, a wider orchestra, bass kept in the middle.

  uv run --with numpy --with scipy python tools/music/master.py <take.wav> <out.wav> [bass dB] [width]

Only the difference between left and right is widened, so a phone with one speaker hears the same balance as before.
Prints the width above 200 Hz: about 1 is as wide as an orchestra gets, and past that it sounds hollow.
"""
import subprocess, sys
import numpy as np
from scipy.io import wavfile

src, out = sys.argv[1:3]
bass, width = (list(map(float, sys.argv[3:5])) + [2.0, 1.0][len(sys.argv) - 3:])[:2]
R = 44100
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "2", "-ar", str(R), "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, "<f4").reshape(-1, 2).astype(np.float64)
mid, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2
f = np.fft.rfftfreq(len(x), 1 / R) + 1e-9
low = 1 / (1 + (f / 85) ** 4)                                 # 1 in the deep bass, 0 above it
rumble = 1 / (1 + (24 / f) ** 6)                              # nothing below what a speaker can play
wide = 1 / (1 + (180 / f) ** 4)                               # 0 in the bass, 1 above it
mid = np.fft.irfft(np.fft.rfft(mid) * 10 ** (bass * low / 20) * rumble, len(x))
side = np.fft.irfft(np.fft.rfft(side) * (.5 + (width - .5) * wide) * rumble, len(x))
y = np.c_[mid + side, mid - side]
y *= .85 / np.abs(y).max()                                    # only a level change: loud peaks keep their shape
wavfile.write(out, R, y.astype(np.float32))
hi = f > 200
w = np.linalg.norm(np.fft.rfft(y[:, 0] - y[:, 1])[hi]) / np.linalg.norm(np.fft.rfft(y[:, 0] + y[:, 1])[hi])
print(f"{out}: width {w:.2f}")
