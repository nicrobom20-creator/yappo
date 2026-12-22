"""Build the five animation loops with Blender 4.3 in background mode.

blender -b --python-exit-code 1 -P frontend/scripts/model-yappo.py -- /tmp/Yappo.blend
"""

import sys
from math import cos, pi, sin
from pathlib import Path

import bpy as b


if not b.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background mode with an output path after --")
output, = sys.argv[sys.argv.index("--") + 1:]
destination = Path(output).resolve()
if destination.suffix != ".blend" or destination.exists():
    raise ValueError("Choose a new .blend file")

sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import animate, arc, ball, root, s

s.cycles.samples = 20

green = '6ee424'
lime = 'cefb65'
leaf = '40bc3a'
mint = '12a875'
ink = '171839'
blue = '2460e7'
red = 'ff493e'
gold = 'ffb018'
body = root('Yappo', (0, 0, 0))
chest = root('Breath', (0, 0, 0), body)
head = root('Nod', (0, 0, 2.52), chest)
ball('Body', (0, 0, 1.19), (0.95, 0.75, 1.01), green, chest, taper=-0.13)
ball('Bib', (0, -0.46, 1.14), (0.723, 0.36, 0.78), lime, chest)
for i in [-1, 1]:
    ball('Leg', (0.418 * i, 0, 0.365), (0.172, 0.16, 0.3), 'ff8511', body)
    ball('Foot', (0.425 * i, -0.12, 0.19), (0.33, 0.38, 0.163), 'ff9e17', body)
    for j in [-1, 0, 1]:
        t = ball('Toe', (0.425 * i + 0.179 * j, -0.35, 0.174), (0.136, 0.323 - abs(j) * 0.04, 0.131), 'ffac1d', body)
        t.rotation_euler.z = 0.22 * j
for x, z in [(-0.205, 1.115), (0.205, 1.115), (0, 0.91)]:
    for side in (-1, 1):
        ball('Bib feathers', (x + side * 0.053, -0.8 + abs(x) * 0.089, z), (0.086, 0.042, 0.118), 'a8e83e', chest, side * 0.73, 0.1)
ball('Head', (0, 0, 0), (1.205, 0.948, 1.042), green, head, taper=-0.075)
arc('Headband', [(1.267 * cos(a * pi / 8), 0.048, 1.094 * sin(a * pi / 8) - 0.01) for a in range(9)], 0.115, blue, head)
for i, angle, z, length, col in [(-1, -0.54, 1.075, 0.325, 'ff8720'), (1, 0.66, 1.087, 0.34, red), (0, 0.25, 1.167, 0.425, 'ff563b')]:
    ball('Crest', (i * 0.214, -0.255 if not i else -0.186, z), (0.145, 0.118, length), col, head, angle, 0.29)
eyes = []
wings = []
for i in [-1, 1]:
    ball('Cushion', (i * 1.155, -0.008, -0.09), (0.218, 0.445, 0.49), ink, head)
    ball('Earphone', (i * 1.292, 0.002, -0.09), (0.243, 0.405, 0.447), red, head)
    ball('Ear plate', (i * 1.455, -0.019, -0.09), (0.099, 0.297, 0.318), 'fc7251', head)
    ball('Yappo dot', (i * 1.534, -0.037, -0.09), (0.039, 0.109, 0.115), gold, head)
    ball('Face', (i * 0.396, -0.703, -0.088), (0.597, 0.295, 0.644), 'c4f94d', head, i * 0.19)
    ball('Cheek', (i * 0.803, -0.907, -0.33), (0.148, 0.057, 0.086), 'ff8386', head, i * -0.15)
    for j in range(3):
        ball('Freckle', (i * (0.71 + j*.064), -0.972, -0.324-0.017*(j%2)), (.018,.012,.018), 'fff1a8', head)
    arc('Earband trim', [(i * 1.249, -.377, -.255), (i * 1.28, -.41, -.096), (i * 1.258, -.38, .067)], .022, 'ffbf30', head)
    eye = root('Blink', (i * 0.419, -0.93, 0.008), head)
    eyes.append(eye)
    ball('Eye white', (0, 0, 0), (0.349, 0.212, 0.412), 'fff9d9', eye)
    ball('Iris', (-i * 0.043, -0.155, 0.016), (0.258, 0.132, 0.307), '254481', eye)
    ball('Pupil', (-i * 0.043, -0.188, 0.039), (0.231, 0.129, 0.266), '141431', eye)
    ball('Catchlight', (-i * 0.043 - 0.079, -0.311, 0.142), (0.072, 0.037, 0.078), 'fffef3', eye)
    ball('Catchlight', (-i * 0.043 + 0.068, -0.314, -0.055), (0.036, 0.024, 0.036), 'fffef3', eye)
    ball('Iris gleam', (0.014-i*.043,-.27,-.191),(.073,.021,.029),'63ddf2',eye)
    arc('Brow', [(i * 0.278, -0.862, 0.49), (i * 0.397, -0.835, 0.551), (i * 0.532, -0.77, 0.545)], 0.047, '247641', head)
    wing = root('Wing', (0.792 * i, 0.042, 1.377), chest)
    wings.append(wing)
    ball('Coverts', (0, 0, -0.333), (0.339, 0.405, 0.57), leaf, wing, taper=0.14)
    for k in range(3):
        ball('Feather', (i * (-0.185 + 0.181 * k), -0.189, -0.567 + k * 0.072), (0.161, 0.197, 0.505 - k * 0.033), [mint, '18b969', '36c54d'][k], wing, (1 - k) * i * 0.12, 0.16)
    for k in range(2):
        ball('Wing tip', ((k-.5)*.212, -.389, -.432 + k*.025), (.092,.043,.115), '9af23c', wing, i * .12)
    ball('Feather', (0, -0.302, -0.259), (0.256, 0.117, 0.314), '63d629', wing, taper=0.18)

jaw = root('Jaw', (0, -1.03, -0.335), head)
gape = ball('Smile', (0, -1.174, -0.34), (0.247, 0.185, 0.16), '641a2b', head)
ball('Lower beak', (0, -0.131, -0.09), (0.238, 0.222, 0.174), 'ff8312', jaw, taper=0.35)
ball('Tongue', (0, -0.215, -0.004), (0.146, 0.145, 0.05), 'ff7778', jaw)
ball('Upper beak', (0, -1.158, -0.23), (0.305, 0.264, 0.217), 'ffbc13', head, taper=0.31)
for i in [-1, 1]:
    ball('Nostril', (0.103 * i, -1.379, -0.113), (0.026, 0.015, 0.018), 'cf670e', head)


def pose(name, t):
    a = 2 * pi * t
    chat = name == 'speak'
    listen = name == 'listen'
    cheer = name == 'joy'
    wave = name == 'wave'
    body.location.z = 0.24 * max(0, sin(a)) ** 2 if cheer else 0.0
    body.rotation_euler.z = -0.165 if not listen else 0.18
    chest.scale.z = 1 + 0.016 * sin(a)
    head.rotation_euler.y = (-0.19 if listen else 0.04) + 0.055 * cos(a)
    head.rotation_euler.x = 0.04 + 0.036 * sin(a * (2 if chat else 1))
    for i, eye in enumerate(eyes):
        eye.scale.z = 1 - 0.94 * max(0, 1 - abs(t - 0.75) * 12)
        sign = 2 * i - 1
        up = cheer or ((wave or chat) and i == 1)
        wings[i].rotation_euler.y = -sign * (2.09 + 0.26 * sin(2 * a) if up else 0.34 + 0.075 * sin(a))
        wings[i].rotation_euler.x = 0.28 if not up else -0.16
    opened = 0.17 * (0.5 + 0.5 * sin(a * 3)) if chat else 0.185 if cheer else 0.07
    jaw.location.z = -0.346 - opened
    gape.scale.z = 0.133 + opened * 0.67
    gape.location.z = -0.317 - opened * 0.48
    for ob in [jaw, gape, head, body, chest] + eyes + wings:
        for path in ('location', 'scale', 'rotation_euler'):
            ob.keyframe_insert(data_path=path)

animate(pose, destination)
