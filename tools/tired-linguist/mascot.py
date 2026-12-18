"""The Tired Linguist mascot: the logo's 't' with a face, animated in code.

frame(pose, tp, tsw) -> 220x220 RGB image (cream outside the circle)
  pose: asleep | one eye open | sitting up | side-eye | falling over | jumping | sweating | yawn
  tp:   seconds since this pose started
  tsw:  seconds since the last pose change (drives the squash on switching)
track(events, total, gameplay=(t0, t1)) -> list of (pose, tp, tsw) per frame at 30 fps
render(events, total, out_mp4) writes a 220x220 30 fps video of the mascot.
"""
import math, subprocess
from PIL import Image, ImageDraw, ImageFont
import numpy as np

S = 960; OUTSZ = 220
BG = (218, 225, 237); CREAM = (250, 245, 233); NAVY = (19, 32, 60); PALE = (190, 200, 220)
MUSTARD = (236, 186, 72); CORAL = (232, 140, 118); MUSTARD_D = (200, 140, 30)
FR = '/home/claude/tl/fonts/Fraunces.ttf'
_fonts = {}


def font(sz):
    sz = max(8, int(sz))
    if sz not in _fonts:
        f = ImageFont.truetype(FR, sz); f.set_variation_by_axes([30, 800, 100, 0]); _fonts[sz] = f
    return _fonts[sz]


_m = Image.new('L', (1400, 1400), 0); ImageDraw.Draw(_m).text((200, 0), 't', font=font(900), fill=255)
T = _m.crop(_m.getbbox()); TW, TH = T.size
_a = np.array(T) > 128; _xs = np.where(_a[int(TH * 0.62)])[0]
X0, Y0 = (S - TW) // 2 - 30, (S - TH) // 2 + 30
CX = X0 + (_xs.min() + _xs.max()) // 2; CY = Y0 + int(TH * 0.52)   # face centre
BASE = (X0 + TW // 2, Y0 + TH)                                       # feet
CENTRE = (X0 + TW // 2, Y0 + TH // 2)
GY = 700
_MASK = Image.new('L', (S, S), 0); ImageDraw.Draw(_MASK).ellipse((12, 12, S - 12, S - 12), fill=255)
_TPAINT = Image.new('RGBA', T.size, NAVY + (255,))


def mix(c, a):  # NAVY-ish colour faded into the background by alpha a
    return tuple(int(BG[i] + (c[i] - BG[i]) * a) for i in range(3))


def star(d, x, y, r, col=NAVY):
    d.polygon([(x, y - r * 2), (x + r * .45, y - r * .45), (x + r * 2, y), (x + r * .45, y + r * .45),
               (x, y + r * 2), (x - r * .45, y + r * .45), (x - r * 2, y), (x - r * .45, y - r * .45)], fill=col)


def face(d, eyes='closed', mouth=None, pdx=0, pdy=0, brows=False, mouth_h=1.0):
    gap = 54
    for side, ex in ((-1, CX - gap), (1, CX + gap)):
        e = eyes
        if e == 'one':
            e = 'closed' if side < 0 else 'open'
        if e == 'closed':
            d.arc((ex - 38, CY - 40, ex + 38, CY + 14), 25, 155, fill=CREAM, width=19)
        elif e == 'happy':
            d.arc((ex - 38, CY - 18, ex + 38, CY + 40), 200, 340, fill=CREAM, width=19)
        elif e == 'x':
            d.line((ex - 26, CY - 26, ex + 26, CY + 26), fill=CREAM, width=18)
            d.line((ex - 26, CY + 26, ex + 26, CY - 26), fill=CREAM, width=18)
        elif e == 'side':
            d.chord((ex - 38, CY - 40, ex + 38, CY + 42), 0, 180, fill=CREAM)
            d.ellipse((ex - 16 + pdx, CY - 2, ex + 16 + pdx, CY + 28), fill=NAVY)
            d.line((ex - 42, CY + 2, ex + 40, CY - 10), fill=CREAM, width=12)
        elif e == 'squint':      # focused: narrowed eyes, pupils peeking
            d.ellipse((ex - 40, CY - 17, ex + 40, CY + 17), fill=CREAM)
            d.ellipse((ex - 15 + pdx, CY - 15, ex + 15 + pdx, CY + 15), fill=NAVY)
            d.line((ex - 44, CY - 30, ex + 40, CY - 20 if ex < CX else CY - 30), fill=CREAM, width=12)   # angled brows
        elif e == 'half':        # unimpressed: heavy lids
            d.chord((ex - 37, CY - 44, ex + 37, CY + 46), 0, 180, fill=CREAM)
            d.ellipse((ex - 15 + pdx, CY + 2, ex + 15 + pdx, CY + 32), fill=NAVY)
            d.line((ex - 40, CY + 1, ex + 40, CY + 1), fill=CREAM, width=10)
        else:  # open / wide
            rx, ry, pr = (40, 54, 14) if e == 'wide' else (35, 47, 17)
            d.ellipse((ex - rx, CY - ry, ex + rx, CY + ry), fill=CREAM)
            d.ellipse((ex - pr + pdx, CY - pr + pdy, ex + pr + pdx, CY + pr + pdy), fill=NAVY)
        if brows:
            d.arc((ex - 36, CY - 112, ex + 36, CY - 58), 200, 340, fill=CREAM, width=12)
    if mouth == 'line':
        d.line((CX - 20, CY + 98, CX + 20, CY + 98), fill=CREAM, width=16)
    elif mouth == 'flat':
        d.line((CX - 34, CY + 104, CX + 38, CY + 90), fill=CREAM, width=16)
    elif mouth == 'o':
        d.ellipse((CX - 24, CY + 76, CX + 24, CY + 132), fill=CREAM)
    elif mouth == 'smile':
        d.chord((CX - 58, CY + 50, CX + 58, CY + 156), 0, 180, fill=CREAM)
    elif mouth == 'wave':
        d.line([(CX - 45 + i * 15, CY + 100 + (11 if i % 2 else -11)) for i in range(7)], fill=CREAM, width=14)
    elif mouth == 'small':
        d.arc((CX - 30, CY + 70, CX + 30, CY + 112), 20, 160, fill=CREAM, width=13)
    elif mouth == 'frown':
        d.arc((CX - 30, CY + 92, CX + 30, CY + 134), 200, 340, fill=CREAM, width=13)
    elif mouth == 'side':
        d.line((CX - 6, CY + 100, CX + 34, CY + 94), fill=CREAM, width=13)
    elif mouth == 'yawn':
        h = 10 + 84 * mouth_h
        d.ellipse((CX - 30, CY + 103 - h / 2, CX + 30, CY + 103 + h / 2), fill=CREAM)


def char_layer(**kw):
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); im.paste(_TPAINT, (X0, Y0), T)
    face(ImageDraw.Draw(im), **kw); return im


def place(layer, sx=1.0, sy=1.0, ang=0.0, dx=0.0, dy=0.0, pivot=BASE):
    """Scale about pivot, rotate (degrees, CCW) about pivot, then translate."""
    th = math.radians(ang); c, s = math.cos(th), math.sin(th)
    # inverse map: q = pivot + S^-1 R^-1 (p - pivot - D); screen y points down, so CCW uses these signs
    a, b = c / sx, -s / sx
    d_, e = s / sy, c / sy
    px, py = pivot[0] + dx, pivot[1] + dy
    cc = pivot[0] - (a * px + b * py); f = pivot[1] - (d_ * px + e * py)
    return layer.transform((S, S), Image.AFFINE, (a, b, cc, d_, e, f), resample=Image.BICUBIC)


def ease_in(x):
    return x * x


def cue_colour(pose, tp):
    """Circle colour: mustard flash on good news, coral on a fall, otherwise pale blue."""
    if pose == 'hopeful':
        a = 0.5 * max(0.0, 1 - tp / 1.0); c = MUSTARD
        return tuple(int(BG[i] + (c[i] - BG[i]) * a) for i in range(3))
    if pose in ('sitting up', 'jumping'):
        a = 1.0 if tp < 0.25 else max(0.0, 1 - (tp - 0.25) / (0.9 if pose == 'sitting up' else 1.6))
        c = MUSTARD
    elif pose == 'falling over':
        a = 0.0 if tp < 0.7 else max(0.0, 1 - (tp - 0.7) / 1.4); c = CORAL
    else:
        return BG
    a *= 0.85
    return tuple(int(BG[i] + (c[i] - BG[i]) * a) for i in range(3))


def frame(pose, tp, tsw, fi=0, size=None):
    size = size or OUTSZ
    bg = Image.new('RGB', (S, S), CREAM); db = ImageDraw.Draw(bg); db.ellipse((12, 12, S - 12, S - 12), fill=cue_colour(pose, tp))
    front = []  # callables drawing over the character
    sx = sy = 1.0; ang = dx = dy = 0.0; pivot = BASE
    if tsw < 0.2:   # squash on switching
        f = math.sin(math.pi * tsw / 0.2); sy *= 1 - 0.12 * f; sx *= 1 + 0.08 * f

    def zz(phase0, x, y, big=1.0):
        def draw(d):
            for k in range(2):
                ph = (phase0 + k * 0.5) % 1
                col = mix(NAVY, math.sin(math.pi * ph))
                d.text((x + ph * 70, y - ph * 170), 'z', font=font((70 + 50 * ph) * big), fill=col)
        return draw

    if pose == 'asleep':
        sy *= 1 + 0.025 * math.sin(2 * math.pi * tp / 2.4)
        layer = char_layer(eyes='closed')
        front.append(zz(tp / 1.8, X0 + TW + 20, Y0 + 150))
    elif pose == 'one eye open':
        # idle loop (8 s): one eye watching, glances about, both eyes open, nods off and jerks awake
        sy *= 1 + 0.015 * math.sin(2 * math.pi * tp / 2.4)
        c = tp % 8.0
        if c < 2.0:
            layer = char_layer(eyes='one', mouth='line', pdx=-7, pdy=8)
        elif c < 3.6:
            look = -16 if c < 2.8 else 16
            layer = char_layer(eyes='closed' if 3.3 < c < 3.42 else 'open', mouth='line', pdx=look, pdy=4)
        elif c < 5.2:
            layer = char_layer(eyes='half', mouth='flat', pdx=-6)
        elif c < 6.6:                       # nodding off
            k = min(1.0, (c - 5.2) / 1.2); ang = -10 * k; dy = 18 * k
            layer = char_layer(eyes='closed', mouth=None)
            front.append(zz((c - 5.2) / 1.4, X0 + TW + 20, Y0 + 150, 0.7))
        elif c < 7.0:                       # jerks awake
            k = (c - 6.6) / 0.4; dy = -40 * math.sin(math.pi * k)
            layer = char_layer(eyes='wide', mouth='o')
        else:
            layer = char_layer(eyes='one', mouth='line', pdx=-7, pdy=8)
    elif pose == 'thinking':
        # eyes up and to the side, mouth pushed over, dots appear one by one, slow sway
        ang = 4 * math.sin(2 * math.pi * tp / 3.0)
        layer = char_layer(eyes='open', mouth='side', pdx=12, pdy=-16)
        n = 1 + int(tp / 0.45) % 4
        front.append(lambda d, n=n: [d.ellipse((X0 + TW + 10 + 52 * i - 17, Y0 + 70 - 17, X0 + TW + 10 + 52 * i + 17, Y0 + 70 + 17),
                                               fill=NAVY) for i in range(min(n, 3))])
    elif pose == 'focused':
        # squints, leans in towards the play
        k = min(1.0, tp / 0.3); ang = -6 * k; sx *= 1 + 0.04 * k
        look = 10 * math.sin(2 * math.pi * tp / 2.2)
        blink = 2.0 < tp % 3.4 < 2.12
        layer = char_layer(eyes='closed' if blink else 'squint', mouth='flat', pdx=look)
    elif pose == 'unimpressed':
        # heavy lids, small frown, slow deflate
        k = min(1.0, tp / 0.5); sy *= 1 - 0.05 * k
        layer = char_layer(eyes='half', mouth='frown', pdx=10)
    elif pose == 'hopeful':
        # perks up: small hop, eyes up, little smile, one sparkle
        dy = -45 * math.sin(math.pi * min(1.0, tp / 0.3)) if tp < 0.3 else 0
        layer = char_layer(eyes='open', mouth='small', pdy=-10, brows=True)
        r = 20 * (0.6 + 0.4 * abs(math.sin(tp * 6)))
        front.append(lambda d, r=r: star(d, X0 + TW + 40, Y0 + 60, r, MUSTARD_D))
    elif pose == 'sitting up':
        if tp < 0.35:
            dy = -70 * math.sin(math.pi * tp / 0.35)
        elif tp < 0.5:
            sy *= 1 - 0.06 * math.sin(math.pi * (tp - 0.35) / 0.15)
        blink = 1.6 < tp % 3.0 < 1.72
        layer = char_layer(eyes='closed' if blink else 'open', brows=True, mouth='o', pdy=-6)
        k = min(1.0, tp / 0.18); bump = 1 + 0.25 * math.sin(math.pi * min(1.0, tp / 0.3))
        front.append(lambda d, k=k, b=bump: d.text((X0 + TW + 30, Y0 - 40 + (1 - k) * 60), '!',
                                                    font=font(230 * k * b), fill=NAVY))
    elif pose == 'side-eye':
        k = min(1.0, tp / 0.3)
        ang = -9 * k   # leans away from the screen
        blink = 1.2 < tp < 1.45
        layer = char_layer(eyes='closed' if blink else 'side', mouth='flat', pdx=-16 * k)
    elif pose == 'falling over':
        if tp < 0.25:
            ang = 7 * math.sin(2 * math.pi * tp / 0.125); layer = char_layer(eyes='wide', mouth='o')
        else:
            k = min(1.0, (tp - 0.25) / 0.45); ang = 84 * ease_in(k); pivot = CENTRE
            dx, dy = 30 * k, (GY - 190 - CENTRE[1]) * k
            land = tp - 0.7
            if 0 < land < 0.35:
                dy -= 28 * abs(math.sin(math.pi * land / 0.35)) * (1 - land / 0.35)
            layer = char_layer(eyes='x' if land > 0 else 'wide', mouth='o')
        db.line((170, GY + 14, 790, GY + 14), fill=PALE, width=10)
        if tp > 0.7:
            g = min(1.0, (tp - 0.7) / 0.3); fade = max(0.0, 1 - (tp - 1.3) / 0.8) if tp > 1.3 else 1.0
            for (px, py, rr) in ((730, GY - 20, 34), (775, GY - 40, 22), (680, GY - 46, 20)):
                r = rr * g; db.ellipse((px - r, py - r, px + r, py + r), fill=mix((176, 188, 210), fade))
            for i, (stx, sty, r) in enumerate(((230, 420, 16), (300, 370, 22), (200, 500, 14))):
                rr = r * (0.6 + 0.4 * abs(math.sin(tp * 5 + i)))
                front.append(lambda d, a=stx, b=sty, c=rr: star(d, a, b, c))
    elif pose == 'jumping':
        hop, ph = int(tp / 0.5), (tp % 0.5) / 0.5
        h = 0.0
        if hop < 3:
            h = 130 * (1 - 0.2 * hop) * math.sin(math.pi * ph)
            ang = (6 if hop % 2 else -6) * math.sin(math.pi * ph)
            if ph < 0.12 or ph > 0.88:
                sy *= 0.92; sx *= 1.05
        dy = -h
        sw = (TW - 80) * (1 - h / 400)
        db.ellipse((BASE[0] - sw / 2, BASE[1] + 22, BASE[0] + sw / 2, BASE[1] + 52), fill=PALE)
        layer = char_layer(eyes='happy', mouth='smile')
        for i, (stx, sty, r) in enumerate(((180, 330, 22), (800, 280, 26), (170, 620, 16), (810, 560, 18))):
            rr = r * (0.55 + 0.45 * abs(math.sin(tp * 6 + i * 1.3)))
            front.append(lambda d, a=stx, b=sty, c=rr: star(d, a, b, c))
    elif pose == 'sweating':
        dx = 4 if fi % 2 else -4
        layer = char_layer(eyes='wide', mouth='wave')
        def drops(d, tp=tp):
            for k, (x, s) in enumerate(((X0 + TW + 50, 1.0), (X0 + TW + 110, 0.7))):
                ph = (tp * 0.9 + k * 0.45) % 1
                y = Y0 + 110 + ph * 200; r = 30 * s; a = math.sin(math.pi * ph)
                d.ellipse((x - r, y - r, x + r, y + r), fill=mix(CREAM, a), outline=mix(NAVY, a), width=7)
                d.polygon([(x - r * .92, y - r * .4), (x, y - r * 2.3), (x + r * .92, y - r * .4)], fill=mix(CREAM, a))
                d.line([(x - r * .95, y - r * .35), (x, y - r * 2.3), (x + r * .95, y - r * .35)],
                       fill=mix(NAVY, a), width=7)
        front.append(drops)
    elif pose == 'yawn':
        if tp < 0.8:
            mh = tp / 0.8
        elif tp < 1.4:
            mh = 1.0
        else:
            mh = max(0.0, 1 - (tp - 1.4) / 0.4)
        sy *= 1 - 0.05 * min(1.0, tp / 0.8) + (0.025 * math.sin(2 * math.pi * tp / 2.4) if tp > 1.8 else 0)
        layer = char_layer(eyes='closed', mouth='yawn' if mh > 0.02 else None, mouth_h=mh)
        if tp > 1.6:
            front.append(zz((tp - 1.6) / 1.8, X0 + TW + 20, Y0 + 150))
    else:
        raise ValueError(pose)
    bg.paste(c := place(layer, sx, sy, ang, dx, dy, pivot), (0, 0), c)
    dfront = ImageDraw.Draw(bg)
    for fn in front:
        fn(dfront)
    out = Image.composite(bg, Image.new('RGB', (S, S), CREAM), _MASK)
    return out.resize((size, size), Image.LANCZOS)


HOLD = {'sitting up': 2.0, 'side-eye': 2.0, 'falling over': 2.8, 'jumping': 2.2, 'sweating': 99, 'one eye open': 99,
        'asleep': 99, 'yawn': 99, 'thinking': 99, 'focused': 99, 'unimpressed': 2.2, 'hopeful': 1.8}


def track(events, total, fps=30, rest='one eye open', start='asleep', t_start=0.0):
    """events: sorted [(t, pose)]. Transient poses fall back to `rest` after HOLD seconds."""
    seq = []; cur, since, sw = start, -t_start, -9.0
    ev = sorted(events); i = 0
    for n in range(int(round(total * fps))):
        t = n / fps
        while i < len(ev) and ev[i][0] <= t:
            if ev[i][1] != cur:
                cur, since, sw = ev[i][1], ev[i][0], ev[i][0]
            else:
                since = ev[i][0]
            i += 1
        if t - since > HOLD[cur]:
            cur, since, sw = rest, t, t
        seq.append((cur, t - since, t - sw))
    return seq


def render(events, total, out, fps=30, size=None, **kw):
    size = size or OUTSZ
    seq = track(events, total, fps, **kw)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{size}x{size}',
                          '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14',
                          '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for n, (pose, tp, tsw) in enumerate(seq):
        p.stdin.write(frame(pose, tp, tsw, n, size).tobytes())
    p.stdin.close(); p.wait()


if __name__ == '__main__':
    import sys
    poses = ['asleep', 'one eye open', 'sitting up', 'side-eye', 'falling over', 'jumping', 'sweating', 'yawn']
    ev = [(i * 3.0, p) for i, p in enumerate(poses)]
    render(ev, 24.0, sys.argv[1] if len(sys.argv) > 1 else '/home/claude/mascot/demo.mp4')


# Safe-zone layout (from Day 5): below the platforms' top-right buttons (~290 px on Shorts),
# right of the caption block, clear of the right-hand action rail (starts ~y 840 on TikTok).
OUTSZ = 240
XY = (1080 - OUTSZ - 34, 282)
REACTIONS = ('sitting up', 'side-eye', 'falling over', 'jumping', 'sweating', 'yawn', 'unimpressed', 'hopeful')


def apply(silent, pieces, durs, t0, wd, xy=None, size=None, round_mask=False):
    """Overlay the mascot on `silent` in place. pieces = spec pieces (with optional react/react_at),
    durs = their output durations, t0 = output time where the first piece starts.
    Returns [(absolute time, pose)] for the reaction sound effects."""
    xy = xy or XY; size = size or OUTSZ
    events, t = [(0.0, 'asleep'), (0.35, 'one eye open')], 0.0
    for p, d in zip(pieces, durs):
        if p.get('react'):
            events.append((t + p.get('react_at', 0.0), p['react']))
        for ra, rp in p.get('reacts', []):
            events.append((t + ra, rp))
        t += d
    render(events, t, f'{wd}/mascot.mp4', size=size)
    tmp = silent.replace('.mp4', '_m.mp4')
    mask_in, mask_f = [], ''
    if round_mask:   # round corners for a mascot drawn over the game (not over the cream header)
        from PIL import Image as _I, ImageDraw as _D
        big = _I.new('L', (size * 4, size * 4), 0); _D.Draw(big).ellipse((4, 4, size * 4 - 5, size * 4 - 5), fill=255)
        big.resize((size, size), _I.LANCZOS).save(f'{wd}/mascot_mask.png')
        mask_in = ['-loop', '1', '-i', f'{wd}/mascot_mask.png']
        mask_f = "[mm];[2:v]format=gray[ma];[mm]format=rgba[mr];[mr][ma]alphamerge"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', f'{wd}/mascot.mp4', *mask_in, '-filter_complex',
                    f"[1:v]setpts=PTS-STARTPTS+{t0:.3f}/TB{mask_f}[m];[0:v][m]overlay={xy[0]}:{xy[1]}:"
                    f"enable='between(t,{t0:.3f},{t0 + t - 0.02:.3f})':eof_action=pass,format=yuv420p[v]",
                    '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', tmp],
                   check=True)
    import os; os.replace(tmp, silent)
    return [(t0 + et, pose) for et, pose in events if pose in REACTIONS]


# ---------- reaction sound effects (synthesised; quiet, under the music) ----------
SR = 44100


def _tone(f0, f1, dur, decay=8.0, shape='sine', vib=0.0):
    t = np.arange(int(dur * SR)) / SR
    f = f0 + (f1 - f0) * t / dur + (vib * np.sin(2 * np.pi * 18 * t) if vib else 0)
    ph = 2 * np.pi * np.cumsum(f) / SR
    w = np.sin(ph) if shape == 'sine' else np.sign(np.sin(ph)) * 0.3 + np.sin(ph) * 0.7
    env = np.exp(-decay * t) * np.minimum(1, t / 0.004)
    return w * env


def sfx_clip(pose):
    if pose == 'sitting up':          # pop
        return 0.9 * _tone(380, 980, 0.09, 30)
    if pose == 'side-eye':            # two dry wood ticks
        a = 0.6 * _tone(1400, 1300, 0.035, 90); z = np.zeros(int(0.11 * SR))
        return np.concatenate([a, z, 0.45 * _tone(1100, 1000, 0.035, 90)])
    if pose == 'falling over':        # wobble, then a soft thud
        wob = 0.35 * _tone(520, 300, 0.25, 4, vib=60)
        gap = np.zeros(int(0.45 * SR))
        n = int(0.3 * SR); noise = np.random.default_rng(1).normal(0, 1, n) * np.exp(-25 * np.arange(n) / SR)
        thud = 1.0 * _tone(110, 55, 0.3, 14) + 0.15 * noise
        return np.concatenate([wob, gap, thud])
    if pose == 'jumping':             # three boings, matching the three hops
        out = np.zeros(int(1.5 * SR))
        for k in range(3):
            b = (0.75 - 0.15 * k) * _tone(260, 620, 0.18, 9, vib=40); i0 = int(k * 0.5 * SR)
            out[i0:i0 + len(b)] += b
        return out
    if pose == 'hopeful':             # small rising blip
        return 0.5 * _tone(520, 760, 0.08, 25)
    if pose == 'unimpressed':         # low flat 'hmph'
        return 0.45 * _tone(210, 170, 0.18, 12)
    if pose == 'sweating':            # little gulp
        return 0.6 * _tone(700, 320, 0.14, 16)
    if pose == 'yawn':                # slow sigh
        return 0.3 * _tone(480, 230, 0.9, 2.5)
    if pose == 'rewind':              # tape scrub: falling chirps over a little hiss (cold-open rewind)
        out = np.zeros(int(0.65 * SR))
        for k in range(7):
            c = 0.35 * _tone(1500 - 120 * k, 900 - 80 * k, 0.06, 30); i0 = int(k * 0.08 * SR)
            out[i0:i0 + len(c)] += c
        n = len(out); out += np.random.default_rng(2).normal(0, 0.05, n) * np.minimum(1, np.arange(n)[::-1] / (0.1 * SR))
        return out
    return np.zeros(1)


def sfx_track(events, total, path, gain=0.22):
    """events: [(t, pose)] -> mono wav of the reaction sounds."""
    import wave
    out = np.zeros(int(total * SR) + SR)
    for t, pose in events:
        c = sfx_clip(pose); i0 = int(t * SR); out[i0:i0 + len(c)] += c[:len(out) - i0]
    out = np.clip(out * gain, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767).astype('<i2').tobytes())
