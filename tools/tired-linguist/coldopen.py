"""Tired Linguist · engagement-first opening (from Day 9).

Replaces the hook card with:
  1. a cold open (~3 s): the key moment of the play, frozen, with a challenge to the viewer, a large
     mascot already mid-reaction, the day/game label and (after `pill_at` s) the
     "comment your guess. answer at the end." pill that stands in for the spoiler warning;
  2. a rewind (~0.6 s): the recording scrubbed backwards to the start in the normal layout, with
     "how I got here." in the header, while the big mascot shrinks into its corner spot.
Also builds the separate thumbnail (key frame + big reaction + <=3 words + day/game tag in the
game's accent colour) and the end card with its extra line.

Frame 0 of the cold open is what TikTok shows as the cover, so it is designed to read like the
thumbnail (same frame, mascot pose and challenge), minus the corner tag.

Everything is drawn in PIL frame by frame and piped to ffmpeg, so the mascot can move and scale.
Spec fields (in the per-day spec):
  "coldopen": {"dur": 3.0, "pill_at": 1.4, "pose": "sweating", "pose_t": 0.6,
               "label": "day 9 · limina #40", "lines": [...], "sub": [...],
               "panel": {"img": ..., "label": "order so far", "w": 860},
               "rewind": {"dur": 0.6, "from": 81.0, "to": 0.0, "lines": ["rewind.", "how I got here."]}}
  "thumb": {"img": <key frame png>, "crop": [x0, y0, x1, y1], "words": ["what's", "the word?"],
            "pose": "sweating", "pose_t": 0.6, "tag": "day 9 · limina"}
  "accent": [r, g, b]          per-game accent colour
  "end_line": "day 10 tomorrow."
"""
import math, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import mascot

W, H = 1080, 1920
CREAM = (250, 245, 233)
NAVY = (19, 32, 60)
GREY = (72, 80, 107)
STRIP = (230, 235, 243)
FR = '/home/claude/tl/fonts/Fraunces.ttf'
INTER = '/usr/share/fonts/opentype/inter/Inter-Regular.otf'
INTER_M = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
INTER_B = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
CO_MASCOT = 400, (640, 300)          # size, top-left in the cold open (clear of top buttons and TikTok rail)
FPS = 30


def fraunces(size, wght=600, opsz=72):
    f = ImageFont.truetype(FR, size)
    f.set_variation_by_axes([opsz, wght, 0, 0])
    return f


def font(path, size):
    return ImageFont.truetype(path, size)


def recolour(im, bg, ref=(231, 236, 243), tol=8):
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = px[x, y]
            if abs(r - ref[0]) < tol and abs(g - ref[1]) < tol and abs(b - ref[2]) < tol:
                px[x, y] = bg
    return im


def circle_mask(size):
    m = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(m).ellipse((6, 6, size * 4 - 6, size * 4 - 6), fill=255)
    return m.resize((size, size), Image.LANCZOS)


def mascot_frames(pose, total, t_start=0.6, events=()):
    """[(pose, tp, tsw)] per frame for a held pose (plus any later events). Transient poses
    (sitting up, side-eye...) would fall back to rest after mascot.HOLD; keep them held."""
    hold = mascot.HOLD.get(pose, 99)
    ev = list(events)
    if hold < 99:
        k = 1
        while k * (hold - 0.3) - t_start < total:
            if k * (hold - 0.3) - t_start > 0:
                ev.append((k * (hold - 0.3) - t_start, pose))
            k += 1
    return mascot.track(ev, total, FPS, start=pose, t_start=t_start)


def pill(d, text, x0, y, f, fill, colour=(255, 255, 255), centre=False):
    tw = d.textlength(text, font=f)
    if centre:
        x0 = (W - tw) / 2 - 36
    d.rounded_rectangle((x0, y, x0 + tw + 72, y + 76), 38, fill=fill)
    d.text((x0 + 36, y + 20), text, font=f, fill=colour)


# ---------- cold open ----------
def coldopen_bg(co, accent):
    """Cream background, label, challenge lines, the key-moment panel, sub lines. Returns (img, pill_y)."""
    im = Image.new('RGB', (W, H), CREAM)
    d = ImageDraw.Draw(im)
    d.text((66, 300), co['label'], font=font(INTER_B, 38), fill=accent)
    y = 372
    size = co.get('size', 76)
    maxw = CO_MASCOT[1][0] - 66 - 10
    while size > 54 and any(d.textlength(l, font=fraunces(size)) > maxw for l in co['lines']):
        size -= 2
    for line in co['lines']:
        d.text((66, y), line, font=fraunces(size), fill=NAVY); y += int(size * 1.2)
    # key-moment panel
    p = co['panel']
    pim = recolour(Image.open(p['img']).convert('RGB'), STRIP)
    pw = p.get('w', 860); pim = pim.resize((pw, round(pim.height * pw / pim.width)), Image.LANCZOS)
    py0 = max(y + 40, CO_MASCOT[1][1] + CO_MASCOT[0] + 30)
    d.rounded_rectangle((44, py0, W - 44, py0 + pim.height + 110), 36, fill=STRIP)
    d.text((84, py0 + 26), p.get('label', ''), font=font(INTER_M, 30), fill=GREY)
    im.paste(pim, ((W - pw) // 2, py0 + 80))
    y = py0 + pim.height + 110 + 44
    for line in co.get('sub', []):
        d.text((66, y), line, font=font(INTER, 40), fill=GREY); y += 58
    return im, y + 24


def render_coldopen(co, accent, out, thumb=None):
    global CO_MASCOT
    if thumb is not None:     # from Day 9: the cold open IS the thumbnail, so frame 0 = the thumbnail/cover
        bg, sz, (mx, my) = render_thumb(thumb, accent, None, bare=True)
        CO_MASCOT = sz, (mx, my)
        with_pill = bg.copy(); d = ImageDraw.Draw(with_pill)
        fs = font(INTER_M, 34)
        y = co.get('ask_y', 1300)
        for line in co.get('sub', []):
            tw = d.textlength(line, font=fs)
            d.rounded_rectangle((44, y, 44 + tw + 72, y + 76), 38, fill=CREAM)
            d.text((80, y + 20), line, font=fs, fill=NAVY); y += 92
        pill(d, co.get('ask', 'comment your guess. answer at the end.'), 44, y, fs, NAVY)
    else:
        bg, pill_y = coldopen_bg(co, accent)
        with_pill = bg.copy()
        pill(ImageDraw.Draw(with_pill), co.get('ask', 'comment your guess. answer at the end.'), 66, pill_y,
             font(INTER_M, 34), NAVY)
        sz, (mx, my) = CO_MASCOT
    mask = circle_mask(sz)
    seq = mascot_frames(co['pose'], co['dur'], co.get('pose_t', 0.6))
    push = co.get('push', 0.0)     # from Day 12: slow push-in (e.g. 0.06 = 6% by the end); frame 0 stays = thumbnail
    cx, cy = co.get('push_centre', (W // 2, H // 2))
    p = _pipe(out)
    for n, (pose, tp, tsw) in enumerate(seq):
        fr = (with_pill if n / FPS >= co.get('pill_at', 1.4) else bg).copy()
        fr.paste(mascot.frame(pose, tp, tsw, n, sz), (mx, my), mask)
        if push and n:
            u = min(1.0, n / (co['dur'] * FPS)); z = 1 + push * (1 - (1 - u) ** 2)
            zw, zh = round(W * z), round(H * z)
            big = fr.resize((zw, zh), Image.LANCZOS)
            ox = min(max(round(cx * z - cx), 0), zw - W); oy = min(max(round(cy * z - cy), 0), zh - H)
            fr = big.crop((ox, oy, ox + W, oy + H))
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    bg.save(out.replace('.mp4', '_f0.png'))
    return out


# ---------- rewind ----------
def render_rewind(co, raw, raw_y, header_png, out, header_h=650, game_fn=None, end_xy=None, end_size=None):
    """game_fn(raw 1080x2400 frame) -> the game area (W x H-header_h) in that builder's layout;
    default = Limina's 1:1 crop from raw_y. end_xy/end_size = the corner mascot spot it shrinks into."""
    rw = co['rewind']; dur = rw.get('dur', 0.6); n = int(round(dur * FPS))
    hdr = Image.open(header_png).convert('RGB')
    # sample the recording backwards (ease-in: starts slow, then whips to the start)
    frames = []
    for i in range(n):
        u = (i / (n - 1)) ** 1.6
        t = rw['from'] + (rw.get('to', 0.0) - rw['from']) * u
        b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(t, 0):.3f}', '-i', raw, '-frames:v', '1',
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        rawf = Image.frombytes('RGB', (1080, 2400), b)
        frames.append(game_fn(rawf) if game_fn else rawf.crop((0, raw_y, 1080, raw_y + H - header_h)))
    sz0, (x0, y0) = CO_MASCOT
    sz1, (x1, y1) = end_size or mascot.OUTSZ, tuple(end_xy or mascot.XY)
    seq = mascot_frames(co['pose'], co['dur'] + dur, co.get('pose_t', 0.6))[int(co['dur'] * FPS):]
    p = _pipe(out)
    for i, g in enumerate(frames):
        u = i / (n - 1)
        # tape look: tint, a couple of horizontal tear lines
        g = ImageEnhance.Color(g).enhance(0.5)
        gd = ImageDraw.Draw(g)
        for k in range(3):
            yy = int((i * 97 + k * 431) % g.height)
            gd.rectangle((0, yy, W, yy + 6 + 4 * k), fill=(200, 205, 220))
        fr = Image.new('RGB', (W, H), CREAM)
        fr.paste(hdr, (0, 0)); fr.paste(g, (0, header_h))
        d = ImageDraw.Draw(fr)
        d.text((W - 210, H - 600), '◀◀', font=font(INTER_B, 64), fill=tuple(co['rewind'].get('arrow_fill', NAVY)))
        e = 1 - (1 - u) ** 2
        sz = int(round(sz0 + (sz1 - sz0) * e)); sz -= sz % 2
        x = int(x0 + (x1 - x0) * e); y = int(y0 + (y1 - y0) * e)
        pose, tp, tsw = seq[min(i, len(seq) - 1)]
        fr.paste(mascot.frame(pose, tp, tsw, i, sz), (x, y), circle_mask(sz))
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    return out


def _pipe(out):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                             '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                             '-pix_fmt', 'yuv420p', '-r', str(FPS), out], stdin=subprocess.PIPE)


# ---------- thumbnail ----------
def render_thumb(th, accent, out, bare=False):
    """Key frame filling the canvas (darkened), thin cream band with the day/game tag, big hook
    words, big mascot reaction in a lower corner. Hook and mascot stay inside y 240-1680."""
    src = Image.open(th['img']).convert('RGB')
    im = Image.new('RGB', (W, H), CREAM)
    if th.get('crops'):
        # pieces of the key frame placed at canvas y's (cuts out empty sky so the whole board fits)
        pad = tuple(int(th.get('pad', '0x0A0A16')[i:i + 2], 16) for i in (2, 4, 6))
        key = Image.new('RGB', (W, H - 120), pad)
        for c in th['crops']:
            y0, y1, cy = c[:3]; k = c[3] if len(c) > 3 else 1.0
            piece = src.crop((0, y0, 1080, y1))
            if k != 1.0:   # zoom in, keeping the centre
                piece = piece.resize((round(1080 * k), round((y1 - y0) * k)), Image.LANCZOS)
                ox = (piece.width - 1080) // 2; piece = piece.crop((ox, 0, ox + 1080, piece.height))
            key.paste(piece, (0, cy - 120))
    else:
        x0, y0, x1, y1 = th['crop']
        key = src.crop((x0, y0, x1, y1))
        scale = max(W / key.width, (H - 120) / key.height)
        key = key.resize((round(key.width * scale), round(key.height * scale)), Image.LANCZOS)
        ox = (key.width - W) // 2
        key = key.crop((ox, 0, ox + W, H - 120))
    key = ImageEnhance.Brightness(key).enhance(th.get('dim', 0.78))
    im.paste(key, (0, 120))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 120), fill=CREAM)
    d.rectangle((0, 116, W, 128), fill=accent)
    # tag (top band sits under the apps' buttons in the feed, but the thumbnail is shown bare)
    tag = th.get('tag', '')
    d.text((60, 36), tag, font=font(INTER_B, 44), fill=accent)
    # hook words on an accent slab
    fy = th.get('words_y', 300)
    f = fraunces(th.get('words_size', 132), 800, 144)
    for line in th['words']:
        tw = d.textlength(line, font=f)
        d.rounded_rectangle((44, fy - 6, 44 + tw + 64, fy + int(f.size * 1.08)), 26, fill=accent)
        d.text((76, fy - 6), line, font=f, fill=(255, 255, 255))
        fy += int(f.size * 1.2)
    # optional: outline the game's own hint (e.g. Gravity's "best possible drop 3 words")
    for r in th.get('highlight', []):
        d.rounded_rectangle(tuple(r), 18, outline=accent, width=7)
    # optional: the key element enlarged on a panel (e.g. Limina's order diagram)
    if th.get('panel'):
        pn = th['panel']
        pim = recolour(Image.open(pn['img']).convert('RGB'), STRIP)
        pw = pn.get('w', 900); pim = pim.resize((pw, round(pim.height * pw / pim.width)), Image.LANCZOS)
        py = pn.get('y', 700); px = (W - pw) // 2
        d.rounded_rectangle((px - 50, py - 50, px + pw + 50, py + pim.height + 50), 40, fill=STRIP,
                            outline=accent, width=6)
        im.paste(pim, (px, py))
    # big mascot, ~40% of the width, lower right, already mid-reaction
    sz = th.get('mascot_size', 440)
    pose = th['pose']
    seq = mascot_frames(pose, 2.0, th.get('pose_t', 0.6))
    k = int(th.get('pose_frame_t', 0.5) * FPS)
    m = mascot.frame(*seq[k], k, sz)
    mx, my = th.get('mascot_xy', (W - sz - 40, 1680 - sz))
    ring = Image.new('L', (sz + 24, sz + 24), 0)
    ImageDraw.Draw(ring).ellipse((0, 0, sz + 23, sz + 23), fill=255)
    im.paste(Image.new('RGB', ring.size, CREAM), (mx - 12, my - 12), ring)
    if bare:
        return im, sz, (mx, my)
    im.paste(m, (mx, my), circle_mask(sz))
    im.save(out)
    return out


# ---------- end card with one extra line ----------
def play_panel(im, play):
    """Own-game panel (game name + URL), same spot on the linguist's note and the end card."""
    d = ImageDraw.Draw(im)
    a, b = play[:2]
    # optional colours (game's own): play[2] panel fill, play[3] top-line colour, as [r, g, b]
    fill = tuple(play[2]) if len(play) > 2 else (232, 228, 244)
    acc = tuple(play[3]) if len(play) > 3 else (138, 62, 196)
    fa = font(INTER_B, 40); fb = fraunces(58, 600)
    wa = d.textlength(a, font=fa); wb = d.textlength(b, font=fb)
    bw = max(wa, wb) + 100; x0 = (W - bw) / 2
    d.rounded_rectangle((x0, 1540, x0 + bw, 1730), 36, fill=fill)
    d.text(((W - wa) / 2, 1568), a, font=fa, fill=acc)
    d.text(((W - wb) / 2, 1630), b, font=fb, fill=NAVY)


def end_card(endcard, line, out, play=None):
    """play = own-game line under the end line, e.g. ['play thread free', 'liminawordgame.com/thread']."""
    im = Image.open(endcard).convert('RGB')
    d = ImageDraw.Draw(im)
    if line:
        f = fraunces(60, 600)
        tw = d.textlength(line, font=f)
        d.text(((W - tw) / 2, 1400), line, font=f, fill=NAVY)
    if play:
        play_panel(im, play)
    im.save(out)
    return out
