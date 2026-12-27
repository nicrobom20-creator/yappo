"""Window Seat. Original loop for Yappo lessons, rendered without samples."""
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

RATE = 32000
BEAT = .75
# Bass, three piano voices. Four beats per bar, twelve bars plus a variation.
HARMONY = [
    (41, 52, 57, 60), (45, 55, 59, 64), (38, 53, 57, 60), (43, 53, 58, 62),
    (46, 53, 57, 62), (45, 52, 55, 60), (43, 53, 58, 64), (48, 52, 58, 62),
    (38, 53, 60, 64), (41, 52, 57, 60), (46, 53, 57, 60), (48, 53, 55, 62),
]
# A sparse response above the chords, with space for listening.
MELODY = {
    0: [(1.5, 64), (2.25, 67)], 1: [(0.5, 71)], 2: [(2, 69), (2.75, 65)],
    4: [(1, 62), (2.5, 69)], 6: [(0.5, 65), (1.25, 64)], 7: [(2, 62)],
    9: [(2.5, 67), (3.25, 64)], 10: [(.75, 65)], 12: [(1, 69), (2.75, 67)],
    13: [(1.5, 64)], 15: [(2, 62), (3, 65)], 16: [(.75, 69), (2.5, 72)],
    17: [(1, 67)], 19: [(.5, 64), (2, 62)], 20: [(1, 65)], 22: [(2.5, 60)],
}
SIZE = round(8 * len(HARMONY) * BEAT * RATE)
mix = np.zeros(SIZE)
rng = np.random.default_rng(413)


def play(at, note, volume, decay, bass=False):
    """Felt keys with a muted attack and a slowly beating second string."""
    t = np.arange(round(RATE * decay * 5)) / RATE
    phase = 2 * np.pi * 440 * 2 ** ((note - 69) / 12) * t
    attack = .046 if bass else .018
    envelope = (1 - np.exp(-t / attack)) * np.exp(-t / decay)
    tone = (.73 * np.sin(phase) + .27 * np.sin(phase * 1.002)
            + (.31 * np.sin(phase * 2.001) + .12 * np.sin(phase * 3.009)) * np.exp(-t * 3))
    signal = tone * envelope * volume
    signal[-1200:] *= np.linspace(1, 0, 1200)
    start = round(at * BEAT * RATE)
    mix[(np.arange(len(signal)) + start) % SIZE] += signal


for bar, (bass, low, middle, high) in enumerate(HARMONY * 2):
    start = bar * 4
    play(start, bass, .25, 1.35, bass=True)
    order = [low, high, middle] if bar % 3 == 0 else [middle, low, high]
    for i, key in enumerate(order):
        play(start + (.055, .57, 1.02)[i] + rng.uniform(-.015, .015), key, .135, 1.32)
    if bar % 4 not in (2, 3):
        play(start + 2.56, low, .08, .58)
    for offset, key in MELODY.get(bar, []):
        play(start + offset, key, .11, .77)

# Wrap the room tail around the loop. Mono keeps both transfer and decoded memory small.
clock = np.arange(RATE * 3) / RATE
room = rng.normal(size=len(clock)) * np.exp(-2.8 * clock) * (clock > .04)
room = sosfilt(butter(2, (170, 2600), fs=RATE, btype="bandpass", output="sos"), room)
wet = fftconvolve(mix, room / np.linalg.norm(room))
mix += .21 * wet[:SIZE]
mix[:len(wet)-SIZE] += .21 * wet[SIZE:]
mix *= .64 / np.max(np.abs(mix))
target = Path(__file__).resolve().parents[1] / "public/music/window-seat.mp3"
target.parent.mkdir(parents=True, exist_ok=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "1",
                "-i", "-", "-c:a", "libmp3lame", "-b:a", "64k", "-metadata", "title=Window Seat",
                "-metadata", "artist=Yappo", str(target)], input=mix.astype("<f4").tobytes(), check=True)
