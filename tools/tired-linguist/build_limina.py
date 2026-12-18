"""Tired Linguist · Limina (and Thread) daily video builder.

Thread (from Day 12): spec "game": "thread", "header_h": 600, every piece "diag": "NONE"
(no order strip; the game keeps its diagram in the middle of the screen).

From Day 5 (safe-zone layout): nothing important above y~260 (platform top buttons) and the
caption, order strip and mascot sit in the 260-650 band; gameplay crop starts at the guess row.
Opens on a 1.5 s animated hook card (big mascot reaction + hook line), which is also the
thumbnail/cover; reaction sound effects are mixed quietly under the music.

Layout matches Day 1: cream header band (day label, two-line caption, "order so far" strip),
gameplay below (raw recording cropped 1:1), opening card with logo (= thumbnail),
linguist's notes, Day 1 end card, channel music.
"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
CREAM = (250, 245, 233)
NAVY = (19, 32, 60)
GREY = (72, 80, 107)
STRIP = (230, 235, 243)
TILE_NAVY = (27, 33, 50)
HEADER_H = 650
RAW_Y = 800                      # recording crop top (the guess row; Day 5 recording)
FR = '/home/claude/tl/fonts/Fraunces.ttf'
INTER = '/usr/share/fonts/opentype/inter/Inter-Regular.otf'
OUT = '/home/claude/day02/build'
RAW = '/home/claude/day02/raw.mp4'
TILEFRAME = '/home/claude/day02/r530.png'
ENDCARD = '/home/claude/dl/end.png'
MUSIC_SRC = '/home/claude/dl/day01_krillion.mp4'
DAY, GAME = 2, 'limina'
os.makedirs(OUT, exist_ok=True)


def fraunces(size, wght=600, opsz=24):
    f = ImageFont.truetype(FR, size)
    f.set_variation_by_axes([opsz, wght, 0, 0])
    return f


def inter(size):
    return ImageFont.truetype(INTER, size)


# ---------- tiles & diagrams ----------
TILES, ARROW = {}, None   # only used by the Day 2 hand-built diagram states
if os.path.exists(TILEFRAME):
    src = Image.open(TILEFRAME).convert('RGB')
    TY0, TY1 = 2128, 2227
    TILES = {k: src.crop((x0, TY0, x0 + 99, TY1)) for k, x0 in
             {'A': 67, 'M': 244, 'S': 420, 'E': 596}.items()}
    ARROW = src.crop((166, TY0, 245, TY1))        # straight arrow, tile height


def recolour_bg(im, bg):
    """Swap the game's page background (~231,236,242) for our strip colour."""
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = px[x, y]
            if abs(r - 231) < 6 and abs(g - 236) < 6 and abs(b - 242) < 6:
                px[x, y] = bg
    return im


TILES = {k: recolour_bg(v.copy(), STRIP) for k, v in TILES.items()}
ARROW = recolour_bg(ARROW.copy(), STRIP) if ARROW else None


def linear(letters):
    w = len(letters) * 99 + (len(letters) - 1) * 79
    im = Image.new('RGB', (w, 99), STRIP)
    x = 0
    for i, L in enumerate(letters):
        im.paste(TILES[L], (x, 0)); x += 99
        if i < len(letters) - 1:
            im.paste(ARROW, (x, 0)); x += 79
    return im


def curve(d, p0, p3, width=5):
    (x0, y0), (x3, y3) = p0, p3
    mx = (x0 + x3) / 2
    pts = []
    for i in range(41):
        t = i / 40
        x = (1-t)**3*x0 + 3*(1-t)**2*t*mx + 3*(1-t)*t**2*mx + t**3*x3
        y = (1-t)**3*y0 + 3*(1-t)**2*t*y0 + 3*(1-t)*t**2*y3 + t**3*y3
        pts.append((x, y))
    d.line(pts[:-4], fill=TILE_NAVY, width=width, joint='curve')
    ax, ay = pts[-1]; bx, by = pts[-5]
    import math
    ang = math.atan2(ay - by, ax - bx)
    s = 18
    d.polygon([(ax, ay),
               (ax - s*math.cos(ang) + s*0.55*math.sin(ang), ay - s*math.sin(ang) - s*0.55*math.cos(ang)),
               (ax - s*math.cos(ang) - s*0.55*math.sin(ang), ay - s*math.sin(ang) + s*0.55*math.cos(ang))],
              fill=TILE_NAVY)


def branched(nodes, edges, scale=0.72):
    """nodes: {letter: (col, row)}, rows 0/1 (0.5 = middle)."""
    t = int(99 * scale); gapx = int(79 * scale * 1.25); gapy = 16
    cols = max(c for c, r in nodes.values()) + 1
    w = cols * t + (cols - 1) * gapx
    h = 2 * t + gapy
    im = Image.new('RGB', (w, h), STRIP)
    d = ImageDraw.Draw(im)
    pos = {}
    for L, (c, r) in nodes.items():
        x = c * (t + gapx); y = int(r * (t + gapy))
        im.paste(TILES[L].resize((t, t), Image.LANCZOS), (x, y)); pos[L] = (x, y)
    for a, b in edges:
        (xa, ya), (xb, yb) = pos[a], pos[b]
        p0 = (xa + t - 2, ya + t / 2); p3 = (xb - 3, yb + t / 2)
        if abs(p0[1] - p3[1]) < 2:
            d.line([p0, (p3[0] - 16, p3[1])], fill=TILE_NAVY, width=5)
            d.polygon([(p3[0], p3[1]), (p3[0] - 18, p3[1] - 10), (p3[0] - 18, p3[1] + 10)], fill=TILE_NAVY)
        else:
            curve(d, p0, p3)
    return im


STATES = {'S0': None, 'NONE': None}
if TILES:
    STATES.update({
        'S1': linear('AS'),
        'S2': branched({'A': (0, 0.5), 'E': (1, 0), 'S': (1, 1)}, [('A', 'E'), ('A', 'S')]),
        'S3': branched({'A': (0, 0.5), 'E': (1, 0), 'M': (1, 1), 'S': (2, 1)},
                       [('A', 'E'), ('A', 'M'), ('M', 'S')]),
        'S4': linear('AMSE'),
    })


# ---------- header band ----------
def header(caption, state, path):
    im = Image.new('RGB', (W, HEADER_H), CREAM)
    d = ImageDraw.Draw(im)
    import mascot
    if state == 'NONE':   # Thread: the game's own diagram stays on screen in the play, no strip
        ly, cy = (266, 318) if not FULL else (HEADER_H - 202, HEADER_H - 158)
        d.text((66, ly), f'day {DAY} · {GAME}', font=inter(35), fill=GREY)
        lines = (caption.split('|') if caption else [])[:2]
        size = 64; maxw = (mascot.XY[0] if not FULL else W - 40) - 66 - 20
        while size > 44 and any(d.textlength(l, font=fraunces(size)) > maxw for l in lines):
            size -= 2
        for i, line in enumerate(lines):
            d.text((66, cy + 76 * i + (64 - size) // 2), line, font=fraunces(size), fill=NAVY)
        im.save(path); return
    d.text((66, 266), f'day {DAY} · {GAME}', font=inter(35), fill=GREY)
    lines = (caption.split('|') if caption else [])[:2]
    size = 64   # leave room for the mascot on the right
    maxw = mascot.XY[0] - 66 - 20
    while size > 44 and any(d.textlength(l, font=fraunces(size)) > maxw for l in lines):
        size -= 2
    for i, line in enumerate(lines):
        d.text((66, 318 + 76 * i + (64 - size) // 2), line, font=fraunces(size), fill=NAVY)
    box_y0, box_h = 478, 164
    dia = STATES[state]
    if dia is None:
        txt = 'order so far: nothing yet.'
        tw = d.textlength(txt, font=inter(30))
        d.rounded_rectangle((44, box_y0 + 22, 44 + tw + 80, box_y0 + 132), 26, fill=STRIP)
        d.text((84, box_y0 + 58), txt, font=inter(30), fill=GREY)
    else:
        lab = 'order so far'
        bw = dia.width + 52
        d.rounded_rectangle((44, box_y0, 44 + bw, box_y0 + box_h), 28, fill=STRIP)
        d.text((70, box_y0 + 8), lab, font=inter(24), fill=GREY)
        im.paste(dia, (70, box_y0 + 38 + (box_h - 38 - dia.height) // 2))
    im.save(path)


# ---------- full-screen cards ----------
def opening_card(path, aside):
    im = Image.new('RGB', (W, H), CREAM)
    end = Image.open(ENDCARD).convert('RGB').crop((300, 520, 780, 1000))
    m = Image.new('L', end.size, 0); ImageDraw.Draw(m).ellipse((10, 10, 470, 470), fill=255)
    end = Image.composite(end, Image.new('RGB', end.size, CREAM), m).resize((330, 330), Image.LANCZOS)
    im.paste(end, ((W - 330) // 2, 430))
    d = ImageDraw.Draw(im)
    def centre(text, font, y, fill):
        b = d.textbbox((0, 0), text, font=font)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y - b[1]), text, font=font, fill=fill)
    # Day 1 metrics (+230 px for the logo): "day 1" top 642, "limina" top 808, aside 970/1032, pill 1190
    centre(f'day {DAY}', fraunces(148), 642 + 230, NAVY)
    centre(GAME, fraunces(83, 500), 808 + 230, GREY)
    for i, line in enumerate(aside):
        centre(line, inter(43), 970 + 230 + 62 * i, GREY)
    pf = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Medium.otf', 31); pt = 'spoiler warning · answer at the end'
    tw = d.textlength(pt, font=pf); px0 = (W - tw) / 2 - 40
    d.rounded_rectangle((px0, 1190 + 230, W - px0, 1270 + 230), 40, fill=NAVY)
    centre(pt, pf, 1190 + 230 + 24, (255, 255, 255))
    im.save(path)


HOOK_MASCOT = 500, (290, 600)

# Full layout (Thread from Day 24, decided 18 Dec): short header, the whole game area
# ("THREAD #N · GUESS N" line down to the bottom keyboard row) scaled to fit below it,
# on the page's own background; the mascot moves into the game area, right of the Guess button.
FULL = None            # None, or dict(crop=[y0, h], bg=(r,g,b), mascot_xy=(x,y), mascot_size=n)


def full_geom(crop):
    y0, h = crop; gh = H - HEADER_H
    sc = min(1.0, gh / h); gw = round(1080 * sc) // 2 * 2; ghh = round(h * sc) // 2 * 2
    return y0, h, gw, ghh, gh


def full_filter(crop):
    y0, h, gw, ghh, gh = full_geom(crop)
    c = '0x%02x%02x%02x' % tuple(FULL['bg'])
    return f"crop=1080:{h}:0:{y0},scale={gw}:{ghh},pad=1080:{gh}:{(1080 - gw) // 2}:0:color={c}"


def full_frame(rawf, crop=None):
    y0, h, gw, ghh, gh = full_geom(crop or FULL['crop'])
    g = rawf.crop((0, y0, 1080, y0 + h)).resize((gw, ghh), Image.LANCZOS)
    im = Image.new('RGB', (1080, gh), tuple(FULL['bg'])); im.paste(g, ((1080 - gw) // 2, 0))
    return im   # size, top-left on the hook card


def hook_card(path, hook):
    """Hook card background (the big mascot is overlaid as video). Everything sits inside the
    centre 3:4 (y 240-1680) so profile grids don't crop it, and below the top buttons."""
    im = Image.new('RGB', (W, H), CREAM)
    d = ImageDraw.Draw(im)
    def centre(text, font, y, fill):
        b = d.textbbox((0, 0), text, font=font)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y - b[1]), text, font=font, fill=fill)
    centre(f'day {DAY}', fraunces(150), 300, NAVY)
    centre(GAME, fraunces(80, 500), 478, GREY)
    for i, line in enumerate(hook['lines']):
        centre(line, fraunces(70), 1150 + 88 * i, NAVY)
    y = 1150 + 88 * len(hook['lines']) + 30
    for i, line in enumerate(hook.get('aside', [])):
        centre(line, inter(42), y + 58 * i, GREY)
    y += 58 * len(hook.get('aside', [])) + 40
    pf = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Medium.otf', 31); pt = 'spoiler warning · answer at the end'
    tw = d.textlength(pt, font=pf); px0 = (W - tw) / 2 - 40
    d.rounded_rectangle((px0, y, W - px0, y + 80), 40, fill=NAVY)
    centre(pt, pf, y + 24, (255, 255, 255))
    im.save(path)


def hook_clip(hook, out):
    """Hook card with the big mascot already mid-reaction (frame 0 = cover)."""
    import mascot
    sz, (x, y) = HOOK_MASCOT
    hook_card(f'{OUT}/hook.png', hook)
    dur = hook['dur']; t_in = hook.get('pose_t', 0.4)
    mascot.render([], dur, f'{OUT}/hook_m.mp4', size=sz, start=hook['pose'], t_start=t_in)
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30', '-t', f'{dur}', '-i', f'{OUT}/hook.png',
         '-i', f'{OUT}/hook_m.mp4', '-filter_complex',
         f'[1:v]setpts=PTS-STARTPTS[m];'   # mascot frames already have cream corners
         f'[0:v][m]overlay={x}:{y},scale=1080:1920,setsar=1,format=yuv420p[v]',
         '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', '-t', f'{dur}', out])
    return out


def note_card(path, big, small, play=None):
    im = Image.new('RGB', (W, H), CREAM)
    d = ImageDraw.Draw(im)
    # from Day 12: short notes (one insight + one tie-back) get larger type
    short = len(big) + len(small) <= 3
    bs, bl, ss, sl = (74, 92, 44, 60) if short else (66, 82, 38, 54)
    fb, fs = fraunces(bs), inter(ss)
    total = 60 + len(big) * bl + 40 + len(small) * sl
    y = (H - total) // 2
    d.text((96, y), "linguist's note", font=inter(34), fill=GREY); y += 70
    for line in big:
        d.text((96, y), line, font=fb, fill=NAVY); y += bl
    y += 40
    for line in small:
        d.text((96, y), line, font=fs, fill=GREY); y += sl
    if play:
        import coldopen; coldopen.play_panel(im, play)
    im.save(path)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(' '.join(cmd)); print(r.stderr[-2000:]); sys.exit(1)


def main(spec_path, out_path):
    global DAY, RAW, OUT
    spec = json.load(open(spec_path))
    global RAW_Y, HEADER_H, GAME
    HEADER_H = spec.get('header_h', HEADER_H); GAME = spec.get('game', GAME)
    DAY = spec.get('day', DAY); RAW = spec.get('raw', RAW); RAW_Y = spec.get('raw_y', RAW_Y)
    global FULL
    if spec.get('layout') == 'full':
        HEADER_H = spec.get('header_h', 330)
        crop = spec.get('crop', [380, 1680])
        bg = spec.get('bg')
        if not bg:   # sample the page background beside the panel, mid-recording
            b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '1', '-i', RAW, '-frames:v', '1', '-f', 'rawvideo',
                                '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
            bg = Image.frombytes('RGB', (1080, 2400), b).getpixel((6, crop[0] + 200))
        FULL = dict(crop=crop, bg=tuple(bg), mascot_xy=tuple(spec.get('mascot_xy', (884, 580))),
                    mascot_size=spec.get('mascot_size', 170))
    OUT = os.path.splitext(out_path)[0] + '_build'; os.makedirs(OUT, exist_ok=True)
    for k, d in spec.get('diagrams', {}).items():
        im = Image.open(d['img']).convert('RGB')
        im = recolour_bg(im, STRIP)
        h = d.get('h', 170); im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
        STATES[k] = im
    co = spec.get('coldopen')
    accent = tuple(spec.get('accent', NAVY))
    if 'hook' not in spec and not co:
        opening_card(f'{OUT}/open.png', spec['aside'])
    if 'hook' in spec:
        spec['open_s'] = spec['hook']['dur']
    if co:
        spec['open_s'] = co['dur'] + co['rewind'].get('dur', 0.6)
    hdr = {}
    for i, p in enumerate(spec['pieces']):
        key = (p['cap'], p['diag'])
        if key not in hdr:
            hdr[key] = f'{OUT}/hdr{len(hdr):02d}.png'; header(p['cap'], p['diag'], hdr[key])
    clips = []
    # opening card
    clips.append((f'{OUT}/open.png', spec['open_s']))
    seg_files = []
    for i, p in enumerate(spec['pieces']):
        s, e = p['s'], p['e']
        dur_out = p.get('dur') or (e - s) / p.get('speed', 1)
        f = f'{OUT}/seg{i:02d}.mp4'
        speed = (e - s) / dur_out
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{s:.3f}', '-t', f'{e - s:.3f}', '-i', RAW,
             '-loop', '1', '-i', hdr[(p['cap'], p['diag'])],
             '-filter_complex',
             f"[0:v]setpts=(PTS-STARTPTS)/{speed:.5f},fps=30,"
             + (full_filter(p.get('crop', FULL['crop'])) if FULL else f"crop=1080:{H - HEADER_H}:0:{p.get('raw_y', RAW_Y)}") + "[g];"
             f"[1:v]fps=30,format=yuv420p[h];[h][g]vstack,trim=duration={dur_out:.3f},setsar=1,format=yuv420p[v]",
             '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', f])
        seg_files.append(f)
    def still(img, dur, name):
        f = f'{OUT}/{name}.mp4'
        run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30', '-t', f'{dur}', '-i', img,
             '-vf', 'scale=1080:1920,setsar=1,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast',
             '-crf', '18', '-r', '30', f])
        return f
    if co:
        import coldopen
        header('|'.join(co['rewind'].get('lines', ['rewind.', 'how I got here.'])), co['rewind'].get('diag', 'S0'),
               f'{OUT}/hdr_rw.png')
        files = [coldopen.render_coldopen(co, accent, f'{OUT}/c_cold.mp4', spec.get('thumb') if co.get('style') == 'thumb' else None),
                 coldopen.render_rewind(co, RAW, RAW_Y, f'{OUT}/hdr_rw.png', f'{OUT}/c_rewind.mp4', header_h=HEADER_H,
                                       **(dict(game_fn=full_frame, end_xy=FULL['mascot_xy'], end_size=FULL['mascot_size']) if FULL else {}))] + seg_files
    elif 'hook' in spec:
        spec['open_s'] = spec['hook']['dur']
        files = [hook_clip(spec['hook'], f'{OUT}/c_hook.mp4')] + seg_files
    else:
        files = [still(f'{OUT}/open.png', spec['open_s'], 'c_open')] + seg_files
    for j, c in enumerate(spec.get('cards', [])):
        im = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(im)
        dia = recolour_bg(Image.open(c['img']).convert('RGB'), CREAM)
        dw = 880; dia = dia.resize((dw, round(dia.height * dw / dia.width)), Image.LANCZOS)
        y = (H - dia.height) // 2 - 120
        d.text((96, y - 150), c.get('label', ''), font=inter(34), fill=GREY)
        for i, line in enumerate(c.get('top', [])):
            d.text((96, y - 100 + 0 * i), line, font=fraunces(62), fill=NAVY)
        im.paste(dia, ((W - dw) // 2, y))
        yy = y + dia.height + 70
        for line in c.get('bottom', []):
            d.text((96, yy), line, font=fraunces(58), fill=NAVY); yy += 74
        im.save(f'{OUT}/card{j}.png')
        files.append(still(f'{OUT}/card{j}.png', c['dur'], f'c_card{j}'))
    for j, n in enumerate(spec['notes']):
        note_card(f'{OUT}/note{j}.png', n['big'], n['small'], spec.get('end_play'))
        files.append(still(f'{OUT}/note{j}.png', n['dur'], f'c_note{j}'))
    if spec.get('end_line'):
        import coldopen
        files.append(still(coldopen.end_card(ENDCARD, spec['end_line'], f'{OUT}/end.png', spec.get('end_play')), spec['end_s'], 'c_end'))
    else:
        files.append(still(ENDCARD, spec['end_s'], 'c_end'))
    with open(f'{OUT}/list.txt', 'w') as fh:
        fh.writelines(f"file '{f}'\n" for f in files)
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{OUT}/list.txt',
         '-c', 'copy', f'{OUT}/silent.mp4'])
    if spec.get('mascot', True):
        import mascot
        durs = [p.get('dur') or (p['e'] - p['s']) / p.get('speed', 1) for p in spec['pieces']]
        sfx_events = mascot.apply(f'{OUT}/silent.mp4', spec['pieces'], durs, spec['open_s'], OUT,
                                  **(dict(xy=FULL['mascot_xy'], size=FULL['mascot_size'], round_mask=True) if FULL else {}))
        if spec.get('hook', {}).get('sfx', True) and 'hook' in spec:
            sfx_events = [(0.05, spec['hook']['pose'])] + sfx_events
        if co:
            sfx_events = [(0.05, co['pose']), (co['dur'], 'rewind')] + sfx_events
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                'csv=p=0', f'{OUT}/silent.mp4'], capture_output=True, text=True).stdout)
    sfx = []
    if spec.get('mascot', True) and spec.get('sfx', True):
        mascot.sfx_track(sfx_events, dur, f'{OUT}/sfx.wav', gain=spec.get('sfx_gain', 0.22))
        sfx = ['-i', f'{OUT}/sfx.wav']
    amix = (f'[1:a]atrim=0:{dur:.3f},afade=t=out:st={dur - 2:.3f}:d=2,aresample=44100[mu];'
            + (f'[2:a]aresample=44100,pan=stereo|c0=c0|c1=c0[fx];[mu][fx]amix=inputs=2:duration=first:normalize=0[a]'
               if sfx else '[mu]anull[a]'))
    run(['ffmpeg', '-v', 'error', '-y', '-i', f'{OUT}/silent.mp4', '-stream_loop', '-1', '-i', MUSIC_SRC, *sfx,
         '-filter_complex', amix,
         '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest',
         '-movflags', '+faststart', out_path])
    # thumbnail = first frame (the hook card, mascot mid-reaction) or the old opening card
    thumb = out_path.replace('.mp4', '_thumb.png')
    if 'thumb' in spec:
        import coldopen
        coldopen.render_thumb(spec['thumb'], accent, thumb)
    elif 'hook' in spec:
        run(['ffmpeg', '-v', 'error', '-y', '-ss', str(spec['hook'].get('thumb_t', 0.0)), '-i', f'{OUT}/c_hook.mp4',
             '-frames:v', '1', thumb])
    else:
        Image.open(f'{OUT}/open.png').save(thumb)
    print('done', out_path, round(dur, 2), 's')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
