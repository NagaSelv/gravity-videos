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
    gap = 46
    for side, ex in ((-1, CX - gap), (1, CX + gap)):
        e = eyes
        if e == 'one':
            e = 'closed' if side < 0 else 'open'
        if e == 'closed':
            d.arc((ex - 30, CY - 34, ex + 30, CY + 10), 25, 155, fill=CREAM, width=14)
        elif e == 'happy':
            d.arc((ex - 30, CY - 14, ex + 30, CY + 34), 200, 340, fill=CREAM, width=14)
        elif e == 'x':
            d.line((ex - 20, CY - 20, ex + 20, CY + 20), fill=CREAM, width=13)
            d.line((ex - 20, CY + 20, ex + 20, CY - 20), fill=CREAM, width=13)
        elif e == 'side':
            d.chord((ex - 30, CY - 32, ex + 30, CY + 34), 0, 180, fill=CREAM)
            d.ellipse((ex - 12 + pdx, CY - 2, ex + 12 + pdx, CY + 22), fill=NAVY)
            d.line((ex - 32, CY + 1, ex + 32, CY - 4), fill=CREAM, width=8)
        else:  # open / wide
            rx, ry, pr = (32, 43, 11) if e == 'wide' else (28, 38, 13)
            d.ellipse((ex - rx, CY - ry, ex + rx, CY + ry), fill=CREAM)
            d.ellipse((ex - pr + pdx, CY - pr + pdy, ex + pr + pdx, CY + pr + pdy), fill=NAVY)
        if brows:
            d.arc((ex - 30, CY - 96, ex + 30, CY - 50), 200, 340, fill=CREAM, width=8)
    if mouth == 'line':
        d.line((CX - 16, CY + 92, CX + 16, CY + 92), fill=CREAM, width=12)
    elif mouth == 'flat':
        d.line((CX - 26, CY + 96, CX + 30, CY + 86), fill=CREAM, width=12)
    elif mouth == 'o':
        d.ellipse((CX - 18, CY + 76, CX + 18, CY + 120), fill=CREAM)
    elif mouth == 'smile':
        d.chord((CX - 48, CY + 50, CX + 48, CY + 140), 0, 180, fill=CREAM)
    elif mouth == 'wave':
        d.line([(CX - 45 + i * 15, CY + 100 + (11 if i % 2 else -11)) for i in range(7)], fill=CREAM, width=10)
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


def frame(pose, tp, tsw, fi=0):
    bg = Image.new('RGB', (S, S), CREAM); db = ImageDraw.Draw(bg); db.ellipse((12, 12, S - 12, S - 12), fill=BG)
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
        sy *= 1 + 0.015 * math.sin(2 * math.pi * tp / 2.4)
        blink = (tp % 2.6) > 2.45
        layer = char_layer(eyes='closed' if blink else 'one', mouth='line', pdx=-7, pdy=8)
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
    return out.resize((OUTSZ, OUTSZ), Image.LANCZOS)


HOLD = {'sitting up': 2.0, 'side-eye': 2.0, 'falling over': 2.8, 'jumping': 2.2, 'sweating': 99, 'one eye open': 99,
        'asleep': 99, 'yawn': 99}


def track(events, total, fps=30, rest='one eye open'):
    """events: sorted [(t, pose)]. Transient poses fall back to `rest` after HOLD seconds."""
    seq = []; cur, since, sw = 'asleep', 0.0, -9.0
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


def render(events, total, out, fps=30):
    seq = track(events, total, fps)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OUTSZ}x{OUTSZ}',
                          '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14',
                          '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for n, (pose, tp, tsw) in enumerate(seq):
        p.stdin.write(frame(pose, tp, tsw, n).tobytes())
    p.stdin.close(); p.wait()


if __name__ == '__main__':
    import sys
    poses = ['asleep', 'one eye open', 'sitting up', 'side-eye', 'falling over', 'jumping', 'sweating', 'yawn']
    ev = [(i * 3.0, p) for i, p in enumerate(poses)]
    render(ev, 24.0, sys.argv[1] if len(sys.argv) > 1 else '/home/claude/mascot/demo.mp4')


XY = (1080 - OUTSZ - 22, 20)   # top-right of the header band


def apply(silent, pieces, durs, t0, wd):
    """Overlay the mascot on `silent` in place. pieces = spec pieces (with optional react/react_at),
    durs = their output durations, t0 = output time where the first piece starts."""
    events, t = [(0.0, 'asleep')], 0.0
    for p, d in zip(pieces, durs):
        if p.get('react'):
            events.append((t + p.get('react_at', 0.0), p['react']))
        t += d
    render(events, t, f'{wd}/mascot.mp4')
    tmp = silent.replace('.mp4', '_m.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', f'{wd}/mascot.mp4', '-filter_complex',
                    f"[1:v]setpts=PTS-STARTPTS+{t0:.3f}/TB[m];[0:v][m]overlay={XY[0]}:{XY[1]}:"
                    f"enable='between(t,{t0:.3f},{t0 + t - 0.02:.3f})':eof_action=pass,format=yuv420p[v]",
                    '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', tmp],
                   check=True)
    import os; os.replace(tmp, silent)
