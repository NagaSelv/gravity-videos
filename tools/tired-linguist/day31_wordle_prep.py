"""Day 31 special (Wordle in one): builds a composite 'recording' (wall of past REACT openers, staged
tile-by-tile reveal from the real frames, confetti, replay, stats) for build_tl.py, plus the extra sound track.
python3 day31_wordle_prep.py SRC.mp4 OUTDIR; then build_tl.py; then mix OUTDIR/extra.wav in at +3.6 s (0.8), music at 0.12 from 17.3 to 19.02 s."""
import subprocess, sys, math, random, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
SRC, OUT = sys.argv[1:3]
W, H, Y0, GH, FPS = 1080, 2400, 420, 1390, 30
BG = (17, 17, 17); G = (83, 141, 78); Y = (181, 159, 59); X = (58, 58, 60)
IB = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'; IM = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
F = lambda s, p=IB: ImageFont.truetype(p, s)
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', SRC, '-t', '13', '-vf', 'fps=30', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
src = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
def S(t):
    a = src[min(len(src) - 1, max(0, round(t * 30)))].copy(); a[390:535, 0:34] = BG; return a
WALL = [(1, '.G..Y'), (2, '.YY..'), (4, '.G...'), (5, 'Y...Y'), (6, '.YYG.'), (7, 'Y....'), (9, '....G'), (16, '...G.'), (19, '..Y.Y'),
        (20, 'YYY..'), (21, '..Y..'), (22, 'Y....'), (23, 'YYY.Y'), (25, '.G...'), (26, '.....'), (27, '.Y...'), (28, '.G...'), (29, '.YY..'), (30, '....G')]
pops = [0.35]
for i in range(18): pops.append(pops[-1] + max(0.14, 0.46 - 0.03 * i))
LAST = pops[-1] + 0.55
A = 7.4; B = A + 3.0
FL = [B + .2, B + 1.0, B + 1.8, B + 2.6, B + 4.4]; SF = [3.88, 4.18, 4.48, 4.78, 5.10]   # output start / source start of each flip
SNAP = FL[4] + .62; D = SNAP + 3.6; E_ = D + 2.7; END = E_ + 6.2
TX = [(78, 264), (264, 447), (447, 630), (630, 816), (816, 1002)]
def cell(i): return (540 * (i // 10), 24 + 106 * (i % 10))
def wall(t):
    im = Image.new('RGB', (W, GH), BG); d = ImageDraw.Draw(im)
    for i in range(20):
        x, y = cell(i); tp = pops[i] if i < 19 else LAST
        if t < tp: continue
        day, code = WALL[i] if i < 19 else (31, None)
        d.text((x + 16, y + 24), f'day {day}', font=F(25, IM), fill=(150, 150, 155) if i < 19 else (255, 255, 255))
        k = min(1, (t - tp) / .12)
        for j in range(5):
            bx = x + 110 + j * 84; h = int(78 * k); by = y + (78 - h) // 2
            if code:
                d.rectangle((bx, by, bx + 78, by + h), fill={'G': G, 'Y': Y, '.': X}[code[j]])
                if k == 1: d.text((bx + 39, y + 40), 'REACT'[j], font=F(46), fill='white', anchor='mm')
            else:
                p = .5 + .5 * math.sin((t - tp) * 7); c = int(90 + 165 * p)
                d.rectangle((bx, y, bx + 78, y + 78), outline=(c, c, c), width=4)
                d.text((bx + 39, y + 40), '?', font=F(46), fill=(c, c, c), anchor='mm')
    return im
def cam(a, cx, cy, z):
    """a: full raw frame; camera centred on (cx, cy) placed at 36% of the game area, zoom z"""
    w, h = W / z, GH / z; x = cx - w / 2; y = cy - h * .36
    a = np.vstack([np.full((600, W, 3), BG, np.uint8), a]); pil = Image.fromarray(a)
    big = Image.new('RGB', (W + 1200, pil.height), BG); big.paste(pil, (600, 0))
    return big.transform((W, GH), Image.AFFINE, (1 / z, 0, x + 600, 0, 1 / z, y + 600), Image.BICUBIC)
ease = lambda u: (lambda v: v * v * (3 - 2 * v))(max(0, min(1, u)))
FULLC = (540, Y0 + GH * .36, 1.0)
def row_only(a, top=535):
    a = a.copy(); a[:top] = BG; return a
def staged(t):
    a = row_only(S(3.7)); a[728:] = S(3.7)[728:]
    for j, (x0, x1) in enumerate(TX):
        st = SF[j] - .12 + max(0, min(.62, (t - FL[j]) * .85))
        if t < FL[j]: continue
        a[540:728, x0:x1] = S(min(st, 5.5))[540:728, x0:x1] if t < FL[j] + .72 else S(5.5)[540:728, x0:x1]
    j = max([k for k in range(5) if t >= FL[k] - .25] or [0]); prev = max(0, j - 1)
    cx = lambda k: (TX[k][0] + TX[k][1]) / 2
    u = ease((t - (FL[j] - .25)) / .25); x = cx(prev) + (cx(j) - cx(prev)) * u; z = 2.2
    if t < FL[0]: u = ease((t - B) / .2); x = 540 + (cx(0) - 540) * u; z = 1 + 1.2 * u; return cam(a, x, FULLC[1] + (636 - FULLC[1]) * u, z)
    if t > FL[3] + .7: z = 2.2 + .5 * ease((t - FL[3] - .7) / 1.0)
    return cam(a, x, 636, z)
random.seed(31)
CONF = [(random.uniform(200, 880), random.uniform(-520, 520), random.uniform(-1500, -500), random.choice([G, Y, (255, 255, 255), (138, 62, 196), (232, 140, 118)]),
         random.uniform(12, 24), random.uniform(-9, 9), random.uniform(0, .5)) for _ in range(170)]
def confetti(im, t):
    d = ImageDraw.Draw(im)
    for x, vx, vy, c, s, w, dl in CONF:
        q = t - dl
        if q < 0: continue
        px = x + vx * q; py = 330 + vy * q + 1150 * q * q
        if py > GH: continue
        a = w * q; ca, sa = math.cos(a), math.sin(a); hw, hh = s, s * .5 * abs(math.cos(a * 1.7)) + 2
        d.polygon([(px + u * hw * ca - v * hh * sa, py + u * hw * sa + v * hh * ca) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))], fill=c)
def win(t):
    q = t - SNAP; a = S(5.62 + q * .75); a[:432] = BG
    z = 1 + 1.2 * (1 - ease(q / .16)); sh = 16 * math.exp(-q * 7) * math.sin(q * 70)
    im = cam(a, 540 + sh, 636 + (FULLC[1] - 636) * ease(q / .16), z); d = ImageDraw.Draw(im)
    if q > .5:   # stamp
        k = 1 + .8 * (1 - ease((q - .5) / .14)); f = F(int(250 * k))
        d.rounded_rectangle((250, 430, 830, 780), 40, fill=BG); d.text((540, 600), '1/6', font=f, fill='white', anchor='mm')
    confetti(im, q); return im
def replay(t):
    a = S(3.75 + (t - D)); a[:432] = BG
    im = cam(a, 540, FULLC[1], 1.0); d = ImageDraw.Draw(im)
    d.rounded_rectangle((390, 500, 690, 570), 35, fill=X); d.text((540, 535), 'real speed', font=F(34, IM), fill='white', anchor='mm'); return im
def stats(t):
    q = t - E_; a = S(12.0); a[:470] = np.where(True, a[471, 540], 0) if False else a[:470]
    a[:535, :34] = a[700, 3]
    keys = [(0, 540, 960, 1.0), (1.5, 540, 960, 1.0), (1.9, 800, 830, 1.9), (3.7, 800, 830, 1.9), (4.1, 420, 1560, 1.35), (9, 420, 1560, 1.35)]
    for (t0, *k0), (t1, *k1) in zip(keys, keys[1:]):
        if t0 <= q <= t1: u = ease((q - t0) / (t1 - t0)); return cam(a, *[p + (r - p) * u for p, r in zip(k0, k1)])
def frame(t):
    if t < A: return wall(t)
    if t < B: a = S(1.0 + (t - A) * .9); a[:432] = BG; return cam(a, *FULLC)
    if t < SNAP: return staged(t)
    if t < D: return win(t)
    if t < E_: return replay(t)
    return stats(t)
if __name__ == '__main__':
    full = Image.new('RGB', (W, H), BG)
    if len(sys.argv) > 3:
        for t in map(float, sys.argv[3].split(',')): frame(t).save(f'{OUT}/f{t:05.2f}.png')
    else:
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', f'{OUT}/comp.mp4'], stdin=subprocess.PIPE)
        for n in range(int(END * FPS) + 3):
            full.paste(frame(min(n / FPS, END)), (0, Y0)); p.stdin.write(full.tobytes())
        p.stdin.close(); p.wait()
    # thumbnail key frame: the solved row with the letters hidden
    k = Image.fromarray(S(5.5)); d = ImageDraw.Draw(k); d.rectangle((0, 0, W, 546), fill=BG)
    for x0, x1 in TX:
        c = (x0 + x1) // 2; d.rectangle((c - 60, 575, c + 60, 700), fill=k.getpixel((c - 70, 565))); d.text((c, 638), '?', font=F(110), fill='white', anchor='mm')
    k.save(f'{OUT}/key.png')
    # extra sounds: pop per flop, rising note per green, heartbeat before the T, chord on the solve
    sr = 44100; au = np.zeros(int((END + 1) * sr))
    def add(t, s): i = int(t * sr); au[i:i + len(s)] += s[:len(au) - i]
    def tone(f, dur, dec, g): x = np.arange(int(dur * sr)) / sr; return g * np.exp(-x * dec) * (np.sin(2 * np.pi * f * x) + .3 * np.sin(4 * np.pi * f * x)) * np.minimum(1, x * 400)
    for i, t in enumerate(pops): add(t, tone(190 - 3 * i, .12, 40, .22))
    for j, f in enumerate((392, 440, 494, 587)): add(FL[j] + .33, tone(f, .8, 5, .22))
    def thump(): x = np.arange(int(.25 * sr)) / sr; return .5 * np.exp(-x * 18) * np.sin(2 * np.pi * (75 * x - 60 * x * x))
    for b in (.95, 1.13, 1.55, 1.73): add(FL[3] + b - .15, thump())
    for f in (392, 494, 587, 784): add(SNAP, tone(f, 2.2, 2.2, .15))
    add(SNAP, thump() * 1.3); add(SNAP + .5, thump())
    w = wave.open(f'{OUT}/extra.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(au, -1, 1) * 32000).astype('<i2').tobytes()); w.close()
    print(dict(A=A, B=B, FL=FL, SNAP=SNAP, D=D, E=E_, END=END, LAST=LAST))
