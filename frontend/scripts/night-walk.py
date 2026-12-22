"""Night Walk · original 32-bar Yappo loop. No samples. Python, numpy, scipy, ffmpeg."""
import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

rate = 32000
beat = 60 / 96
size = round(32 * 4 * beat * rate)
random = np.random.default_rng(763)
mix = np.zeros((2, size))
tau = np.pi * 2

# Root and close voicings for the electric piano.
chords = {
    "Eb9": (39, (55, 58, 62, 65)), "Eb6": (39, (55, 60, 65, 70)),
    "Ab9": (32, (55, 60, 63, 70)), "Ab6": (32, (53, 60, 63, 70)),
    "Gm7": (31, (53, 58, 62, 67)), "Cm9": (36, (55, 58, 62, 63)),
    "Fm9": (41, (56, 60, 63, 67)), "B13": (34, (56, 60, 62, 67)),
    "F13": (41, (57, 60, 63, 67)), "C7": (36, (52, 58, 62, 67)),
    "Bb6": (34, (53, 58, 62, 67)), "Bbs": (34, (56, 60, 63, 65)),
}
progression = """
Eb9 Ab9 Gm7 Cm9 Fm9 B13 Eb6 Bbs
Eb9 Ab6 Gm7 C7 Fm9 B13 Eb9 Eb6
Ab9 Bb6 Gm7 Cm9 Ab6 Gm7 F13 Bbs
Eb9 Ab9 Gm7 Cm9 Fm9 B13 Eb6 Bbs
""".split()
# Time within each bar in beats, MIDI note. Rests leave room for app sounds.
phrases = [
    [(1, 67), (1.5, 70), (2.5, 74), (3, 72)], [(0, 70), (2.5, 67), (3, 63)],
    [(1.5, 65), (2, 67), (3, 70)], [(0, 62), (1, 63)],
    [(0.5, 65), (1.5, 68), (2, 72), (3.5, 70)], [(0, 67), (2, 65), (2.5, 62)],
    [(0, 63), (0.5, 67), (1.5, 70), (2.5, 72)], [],
    [(1, 67), (1.5, 70), (2.5, 74), (3, 77)], [(0, 75), (2, 72), (2.5, 70), (3.5, 67)],
    [(1, 65), (1.5, 67), (2.5, 70)], [(0, 72), (1.5, 70), (2, 67), (3.5, 64)],
    [(0, 65), (1.5, 68), (2.5, 72)], [(0, 74), (1, 70), (1.5, 67), (3, 65)],
    [(0, 63), (2.5, 58), (3, 62)], [(0, 63)],
    [(2, 63), (2.5, 67), (3, 70)], [(0.5, 65), (1.5, 62), (3.5, 65)],
    [(0, 67), (1.5, 62)], [(0, 63), (2, 67), (2.5, 70)],
    [(0, 72), (1.5, 75), (3, 72)], [(0, 70), (1.5, 67), (2.5, 65)],
    [(0.5, 69), (1.5, 72), (2, 75), (3.5, 72)], [(0, 70)],
    [(1, 67), (1.5, 70), (2.5, 74), (3, 72)], [(0, 70), (2, 75), (3, 72)],
    [(0.5, 70), (1.5, 67), (2, 65)], [(0, 63), (1, 62), (2, 60)],
    [(0.5, 65), (1.5, 68), (2, 72)], [(0, 70), (1.5, 67), (2, 65), (3.5, 62)],
    [(0, 63), (1, 67), (1.5, 70)], [(1, 65), (2.5, 63), (3, 62)],
]


def place(at, signal, pan=0):
    # Circular timeline, including the releases of the last chord.
    n = round((at + (.053 if at % 1 == .5 else 0)) * beat * rate) % size
    signal[-160:] *= np.linspace(1, 0, 160)
    for channel, pos in enumerate((-1, 1)):
        wave = signal * np.sqrt((1 + pos * pan) / 2)
        count = min(len(wave), size - n)
        mix[channel, n:n+count] += wave[:count]
        mix[channel, :len(wave)-count] += wave[count:]


def play(at, key, sound, strength, pan, length):
    t = np.arange(round(length * rate)) / rate
    f = 440 * 2 ** ((key - 69) / 12)
    phase = tau*f*t
    if sound == "keys":
        # Felt attack, slightly detuned tines and a soft tremolo.
        amp = (1-np.exp(-110*t))*np.exp(-1.32*t)*(.93+.07*np.cos(22*t))
        hit = .65*np.exp(-6*t)*np.sin(2.004*phase)
        wave = .59*np.sin(phase+hit) + .41*np.sin(.9981*phase+hit) + .16*np.sin(2*phase)
    elif sound == "bell":
        amp = (1-np.exp(-125*t))*np.exp(-2.2*t)
        wave = np.sin(phase+.17*np.sin(31*t)*t) + .24*np.sin(2.001*phase)*np.exp(-t)
        wave += .15*np.sin(3.035*phase)*np.exp(-5*t) + .1*np.sin(4.21*phase)*np.exp(-10*t)
    else:
        amp = (1-np.exp(-71*t))*np.exp(-2.3*t)
        wave = np.sin(phase) + .33*np.sin(2*phase) + .135*np.sin(3*phase)*np.exp(-4*t)
    place(at, wave*amp*strength*random.uniform(.93, 1.06), pan)


def brush(at, loudness, cymbal):
    t = np.arange(round(.29*rate))/rate
    noise = random.normal(0, 1, len(t))
    band = (5500, 10300) if cymbal else (600, 4600)
    rustle = sosfilt(butter(2, band, fs=rate, btype="bandpass", output="sos"), noise)
    if not cymbal:
        rustle += np.sin(tau*415*t)*np.exp(-42*t)
    place(at, loudness*rustle*(1-np.exp(-670*t))*np.exp((-36 if cymbal else -24)*t), .31 if cymbal else -.16)


for bar, (chord, tune) in enumerate(zip(progression, phrases, strict=True)):
    base = bar * 4
    low, notes = chords[chord]
    bridge = 16 <= bar < 24
    for i, key in enumerate(notes):
        at = base + (i*.5 if bridge else i*.022)
        play(at, key, "keys", .145, (i-1.6)*.33, 2.8)
        if not bridge and bar % 4 != 3 and i in (0, 2, 3):
            play(base+2.56+i*.015, key, "keys", .058, (1.5-i)*.3, 1.25)
    for j, (delay, key) in enumerate(tune):
        play(base+delay, key, "bell", .133 if j else .165, .16*np.sin(bar*1.17+j), 2)
    play(base, low, "bass", .31, 0, 1.85)
    if bar % 4 != 3:
        play(base+(2 if bridge else 2.5), low+(12 if bar % 2 else 7), "bass", .143, 0, .92)
    if 3 < bar < 16 or 19 < bar < 30:
        for i in range(4):
            brush(base+i+.5, .033 if i % 2 else .024, True)
        for i in (1, 3):
            brush(base+i+.038, .046 if i == 1 else .053, False)
        t = np.arange(round(.32*rate))/rate
        kick = np.sin(tau*(58*t-1.5*np.exp(-47*t)))*np.exp(-16*t)*(1-np.exp(-190*t))
        place(base, .24*kick)
        if bar % 4 != 3:
            place(base+2.5, .149*kick)

# A short room with different early reflections in each ear. Fold all tails back at the seam.
for channel in mix:
    t = np.arange(round(2.5*rate))/rate
    room = random.normal(0, 1, len(t))*np.exp(-3.3*t)*(t > .027)
    room = sosfilt(butter(2, (220, 5600), fs=rate, btype="bandpass", output="sos"), room)
    room /= np.linalg.norm(room)
    wet = fftconvolve(channel, room)
    channel += .18*wet[:size]
    channel[:len(wet)-size] += .18*wet[size:]
mix = np.tanh(mix * 2)
mix *= .69 / np.max(np.abs(mix))
target = Path(__file__).resolve().parents[1] / "public/music/night-walk.mp3"
target.parent.mkdir(exist_ok=True, parents=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate), "-ac", "2",
                "-i", "-", "-c:a", "libmp3lame", "-b:a", "96k", "-metadata", "title=Night Walk",
                "-metadata", "artist=Yappo", str(target)], input=mix.T.astype("<f4").tobytes(), check=True)
