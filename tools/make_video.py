#!/usr/bin/env python3
"""Daily High Score Challenge video for Gravity! The Word Game.

Usage: python3 make_video.py RECORDING.mp4 "24 NOV 2026" caps.json OUT.mp4 [WORKDIR] [--music FILE] [--sfx] [--hook hook.json]

--hook hook.json: open on a hook frame instead of the title card (for TikTok): a still of the play screen at
  RECORDING time "t", the best-drop line ringed in gold with a "find" tag (e.g. "1 WORD TO FIND"), and a big
  speech bubble. hook.json: {"t": 40.0, "text": "ONE WORD FOR THE|+300 BONUS...", "sub": "CAN YOU SEE IT?",
  "emoji": "\U0001F62D", "find": "1 WORD TO FIND", "dur": 3.0}. Shown for "dur" s (default 3; captions start then).
--speed speed.json: speed ramps, [[start, end, factor], ...] in RECORDING time (e.g. [[28, 51.5, 3]]): long
  thinking stretches play fast with a ">> 3X" badge; everything else at normal speed. Captions and the hook's
  "t" stay in RECORDING time and are remapped. Keep ~1 s of normal speed before each drop.

--music FILE: replace the soundtrack with FILE (looped, faded), e.g. assets/gravity-arcade.m4a, our own
  composition (tools/compose_music.py). Without --sfx the recording's audio is dropped entirely (use this when
  the recording has the game's music in it: the Pixabay/Tunetank track gets YouTube Content ID claims).
--sfx: with --music, keep the recording's audio too (for recordings made with the game's music OFF, so only
  the sound effects remain), mixed over the new music.

caps.json: [{"s": 3.0, "e": 7.6, "text": "Line one|Line *gold* two"}, ...]
  s/e are seconds in the RECORDING's timeline (the opening card covers 0-3 s).
Layout: 1080x1920. Title band (y 40-150), caption box (y 170-400), board 712x1480 at (184,420).
The recording (1080x2400 phone capture) is cropped to 1080x2245 from y=100 (drops the status bar
and gesture bar). Its own audio (game music + sound effects) is the soundtrack; the results screen
is held 4 s after the recording ends, then the closing card plays for 4 s over assets/music-tail.m4a.
"""
import json, os, random, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda n: os.path.join(HERE, 'assets', n)
BUNGEE = A('Bungee-Regular.ttf')
POPPINS = A('Poppins-Bold.ttf')
GOLD = (253, 196, 69); BLUE = (200, 227, 251); WHITE = (255, 255, 255)
W, H = 1080, 1920

def dur(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', path]).decode().strip())

def starfield(seed, n=260):
    im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / (H - 1); d.line([(0, y), (W, y)], fill=(round(10 + 8 * t), round(10 + 12 * t), round(24 + 28 * t)))
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.uniform(0, W), r.uniform(0, H); s = r.choice([.8, 1, 1, 1.3, 1.8, 2.3]); a = r.randint(110, 255)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(a, a, min(255, a + 15)))
    return im

def text(d, cx, y, s, size, col, sh=5):
    f = ImageFont.truetype(BUNGEE, size); w = d.textlength(s, font=f)
    while w > W - 80:
        size -= 2; f = ImageFont.truetype(BUNGEE, size); w = d.textlength(s, font=f)
    d.text((cx - w / 2 + sh * .5, y + sh), s, font=f, fill=(3, 5, 15)); d.text((cx - w / 2, y), s, font=f, fill=col)

def put_icon(im, size, y):
    ic = Image.open(A('title-frame.png')).convert('RGB').crop((390, 520, 690, 820)).resize((size, size), Image.LANCZOS)
    m = Image.new('L', (size, size), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, size - 1, size - 1], radius=size // 5, fill=255)
    im.paste(ic, ((W - size) // 2, y), m.filter(ImageFilter.GaussianBlur(1.2)))

def cards(date, wd):
    bg = Image.new('RGB', (W, H), (12, 11, 24)); d = ImageDraw.Draw(bg); r = random.Random(3)
    for _ in range(160):
        x, y = r.uniform(0, W), r.uniform(0, H); s = r.choice([.8, 1, 1.3, 1.8]); a = r.randint(90, 220)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(a, a, min(255, a + 15)))
    text(d, W / 2, 40, 'HIGH SCORE CHALLENGE', 54, WHITE, 5); text(d, W / 2, 112, date, 36, GOLD, 4)
    bg.save(f'{wd}/bg.png')
    o = starfield(1); d = ImageDraw.Draw(o); put_icon(o, 260, 520)
    text(d, W / 2, 860, 'GRAVITY!', 120, WHITE, 8); text(d, W / 2, 1010, 'HIGH SCORE CHALLENGE', 58, GOLD, 5)
    text(d, W / 2, 1090, date, 46, BLUE, 4); text(d, W / 2, 1290, '10 BLOCKS. 3 TRIES.', 44, WHITE, 4)
    text(d, W / 2, 1350, 'WATCH MY BEST TRY', 44, WHITE, 4); o.save(f'{wd}/open.png')
    c = starfield(2); d = ImageDraw.Draw(c); put_icon(c, 220, 380)
    text(d, W / 2, 660, 'WE KNOW YOU', 78, WHITE, 6); text(d, W / 2, 755, 'CAN DO BETTER.', 78, GOLD, 6)
    text(d, W / 2, 940, 'A NEW HIGH SCORE CHALLENGE', 42, WHITE, 4); text(d, W / 2, 995, 'EVERY DAY...', 42, WHITE, 4)
    text(d, W / 2, 1090, '...AND SO MUCH MORE', 50, GOLD, 5)
    text(d, W / 2, 1170, 'ORBITLE · RISING FLOORS', 36, BLUE, 3); text(d, W / 2, 1220, 'RANKS · SPACE STYLES', 36, BLUE, 3)
    text(d, W / 2, 1370, 'GRAVITY! THE WORD GAME', 48, WHITE, 4); text(d, W / 2, 1440, 'FREE ON GOOGLE PLAY', 48, GOLD, 4)
    c.save(f'{wd}/close.png')

EMOJI = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'

def emoji_img(ch, size):
    f = ImageFont.truetype(EMOJI, 109)
    im = Image.new('RGBA', (160, 160), (0, 0, 0, 0)); ImageDraw.Draw(im).text((80, 80), ch, font=f, anchor='mm', embedded_color=True)
    return im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)

def hook_card(rec, hk, date, wd):
    """Hook opening: the play screen at hk['t'] with the best-drop line ringed and a speech bubble."""
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(hk['t']), '-i', rec, '-frames:v', '1',
                    '-vf', 'crop=1080:2245:0:100', f'{wd}/hookframe.png'], check=True)
    k = 1920 / 2245; bw = round(1080 * k); bx = (W - bw) // 2
    im = starfield(5).convert('RGBA')
    fr = Image.open(f'{wd}/hookframe.png').convert('RGBA').resize((bw, 1920), Image.LANCZOS)
    im.alpha_composite(fr, (bx, 0))
    dim = Image.new('RGBA', (W, H), (5, 6, 18, 70)); im.alpha_composite(dim)
    d = ImageDraw.Draw(im)
    # ring the "Best possible drop N words" line (y 418-462 in the phone frame)
    y0, y1 = (410 - 100) * k - 6, (468 - 100) * k + 6; x0, x1 = bx + 20 * k, bx + 790 * k
    d.rounded_rectangle([x0, y0, x1, y1], radius=18, outline=GOLD, width=6)
    if hk.get('find'):
        f = ImageFont.truetype(BUNGEE, 46); tw = d.textlength(hk['find'], font=f)
        tx, ty = (W - tw - 44) / 2, 574  # just under the waiting block, so its letters stay visible
        d.rounded_rectangle([tx, ty, tx + tw + 44, ty + 76], radius=38, fill=GOLD)
        d.text((tx + 22, ty + 12), hk['find'], font=f, fill=(20, 18, 40))
    # speech bubble
    lines = hk['text'].split('|'); size = 76; f = ImageFont.truetype(BUNGEE, size)
    while max(d.textlength(l, font=f) for l in lines) > 860:
        size -= 2; f = ImageFont.truetype(BUNGEE, size)
    sub = hk.get('sub'); fs = ImageFont.truetype(BUNGEE, 54)
    lh = size + 18; bh = lh * len(lines) + (80 if sub else 0) + 90
    bwid = max([d.textlength(l, font=f) for l in lines] + ([d.textlength(sub, font=fs)] if sub else [])) + 120
    cx, top = W / 2, 760
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle([cx - bwid / 2 + 10, top + 16, cx + bwid / 2 + 10, top + bh + 16], radius=48, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10))); d = ImageDraw.Draw(im)
    d.rounded_rectangle([cx - bwid / 2, top, cx + bwid / 2, top + bh], radius=48, fill=WHITE, outline=GOLD, width=8)
    d.polygon([(cx - 40, top + bh - 4), (cx + 50, top + bh - 4), (cx - 10, top + bh + 90)], fill=WHITE)
    d.line([(cx - 40, top + bh + 2), (cx - 10, top + bh + 90), (cx + 50, top + bh + 2)], fill=GOLD, width=8)
    y = top + 45
    for l in lines:
        w = d.textlength(l, font=f); d.text((cx - w / 2, y), l, font=f, fill=(20, 18, 40)); y += lh
    if sub:
        w = d.textlength(sub, font=fs); d.text((cx - w / 2, y + 10), sub, font=fs, fill=(214, 120, 0))
    if hk.get('emoji'):
        e = emoji_img(hk['emoji'], 190); im.alpha_composite(e, (int(cx + bwid / 2 - 130), int(top - 120)))
    # small date tag above the bubble
    t = f'HIGH SCORE CHALLENGE · {date}'; ft = ImageFont.truetype(BUNGEE, 34); tw = d.textlength(t, font=ft)
    d.rounded_rectangle([cx - tw / 2 - 26, top - 92, cx + tw / 2 + 26, top - 30], radius=30, fill=(20, 22, 48, 235), outline=(90, 200, 230), width=3)
    d.text((cx - tw / 2, top - 84), t, font=ft, fill=GOLD)
    im.convert('RGB').save(f'{wd}/open.png')

def atempo(k):
    out = []
    while k > 2.0:
        out.append('atempo=2.0'); k /= 2.0
    out.append(f'atempo={k:.4f}'); return ','.join(out)

def speed_ramp(rec, ramps, D, wd):
    """Re-time the recording: ramps [[s, e, k]] play k times faster. Returns (path, map_fn, fast intervals)."""
    ramps = sorted(ramps); segs = []; t = 0.0
    for a, b, k in ramps:
        if a > t: segs.append((t, a, 1.0))
        segs.append((a, min(b, D), float(k))); t = min(b, D)
    if t < D: segs.append((t, D, 1.0))
    segs = [g for g in segs if g[1] - g[0] > 0.05]
    outt = 0.0; starts = []; fast = []; parts = []
    for i, (a, b, k) in enumerate(segs):
        part = f'{wd}/seg{i:02d}.mp4'; parts.append(part)
        vf = f'fps=30,setpts=(PTS-STARTPTS)/{k}'; af = 'asetpts=PTS-STARTPTS' + (f',{atempo(k)}' if k != 1 else '')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-to', str(b), '-i', rec, '-vf', vf, '-af', af,
                        '-r', '30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-c:a', 'aac', '-ar', '44100',
                        '-ac', '2', '-b:a', '192k', part], check=True)
        starts.append(outt); seglen = dur(part)
        if k != 1: fast.append((round(outt, 3), round(outt + seglen, 3), k))
        outt += seglen
    with open(f'{wd}/segs.txt', 'w') as fh:
        fh.write(''.join(f"file '{p_}'\n" for p_ in parts))
    out = f'{wd}/retimed.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{wd}/segs.txt', '-c', 'copy', out], check=True)
    lens = [dur(p_) for p_ in parts]
    def m(x):
        for (a, b, k), st, L in zip(segs, starts, lens):
            if x <= b: return round(st + min((max(x, a) - a) / k, L), 3)
        return round(outt, 3)
    return out, m, fast

def badge(text_, wd):
    f = ImageFont.truetype(BUNGEE, 44); im = Image.new('RGBA', (300, 90), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    w = d.textlength(text_, font=f)
    d.rounded_rectangle([0, 0, w + 44, 76], radius=38, fill=(20, 22, 48, 225), outline=GOLD, width=4)
    d.text((22, 10), text_, font=f, fill=GOLD); im.crop((0, 0, int(w + 46), 80)).save(f'{wd}/badge.png')

def captions(caps, wd):
    for i, c in enumerate(caps):
        lines = c['text'].split('|'); size = 48; font = ImageFont.truetype(POPPINS, size)
        im = Image.new('RGBA', (W, 230), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        segs = lambda l: [(p.strip('*'), p.startswith('*')) for p in re.split(r'(\*[^*]+\*)', l) if p]
        widths = lambda: [sum(d.textlength(t, font=font) for t, _ in segs(l)) for l in lines]
        ws = widths()
        while max(ws) + 70 > 1040:
            size -= 2; font = ImageFont.truetype(POPPINS, size); ws = widths()
        bw, bh = max(ws) + 70, 64 * len(lines) + 40; x0, y0 = (W - bw) / 2, (230 - bh) / 2
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=28, fill=(20, 22, 48, 225), outline=(90, 200, 230, 255), width=3)
        y = y0 + 20
        for l, w in zip(lines, ws):
            x = (W - w) / 2
            for t, g in segs(l):
                d.text((x, y), t, font=font, fill=GOLD if g else WHITE); x += d.textlength(t, font=font)
            y += 64
        im.save(f'{wd}/cap_{i:02d}.png')

def main():
    args = sys.argv[1:]; music = None; sfx = '--sfx' in args
    if '--sfx' in args: args.remove('--sfx')
    hook = None
    if '--hook' in args:
        i = args.index('--hook'); hook = json.load(open(args[i + 1])); del args[i:i + 2]
    ramps = None
    if '--speed' in args:
        i = args.index('--speed'); ramps = json.load(open(args[i + 1])); del args[i:i + 2]
    if '--music' in args:
        i = args.index('--music'); music = args[i + 1]; del args[i:i + 2]
    rec, date, capsf, out = args[:4]
    wd = args[4] if len(args) > 4 else os.path.dirname(os.path.abspath(out))
    os.makedirs(wd, exist_ok=True)
    caps = json.load(open(capsf)); D = dur(rec); fast = []
    if hook:
        cards(date, wd); hook_card(rec, hook, date, wd)
    if ramps:
        rec, mp, fast = speed_ramp(rec, ramps, D, wd); D = dur(rec)
        caps = [dict(c, s=mp(c['s']), e=mp(c['e'])) for c in caps]
        badge('>> FAST', wd)
    hold, endc = 4.0, 4.0
    T = round(D + hold + endc, 2); close_at = round(D + hold, 2); tail_at = max(0, D - 1.2)
    if not hook: cards(date, wd)
    captions(caps, wd)
    od = float(hook.get('dur', 3.0)) if hook else 3.0
    inp = ['-loop', '1', '-framerate', '30', '-i', f'{wd}/bg.png', '-i', rec,
           '-loop', '1', '-framerate', '30', '-i', f'{wd}/open.png', '-loop', '1', '-framerate', '30', '-i', f'{wd}/close.png',
           ] + (['-stream_loop', '-1', '-i', music] if music else ['-i', A('music-tail.m4a')])
    for i in range(len(caps)):
        inp += ['-loop', '1', '-framerate', '30', '-t', str(T + 1), '-i', f'{wd}/cap_{i:02d}.png']
    if fast:
        inp += ['-loop', '1', '-framerate', '30', '-t', str(T + 1), '-i', f'{wd}/badge.png']
    f = [f"[1:v]fps=30,crop=1080:2245:0:100,scale=712:1480:flags=lanczos,setsar=1,tpad=stop_mode=clone:stop_duration={hold + endc + 1}[g]",
         f"[0:v][g]overlay=184:420,trim=0:{T}[b0]"]
    prev = 'b0'
    for i, c in enumerate(caps):
        s, e = c['s'], c['e']
        f.append(f"[{5 + i}:v]format=rgba,fade=t=in:st={s}:d=0.25:alpha=1,fade=t=out:st={e - 0.25}:d=0.25:alpha=1[c{i}]")
        f.append(f"[{prev}][c{i}]overlay=0:170:enable='between(t,{s},{e})'[b{i + 1}]"); prev = f'b{i + 1}'
    if fast:
        en = '+'.join(f'between(t,{a},{b})' for a, b, _ in fast)
        f.append(f"[{prev}][{5 + len(caps)}:v]overlay=(W-w)/2:1000:enable='{en}'[bf]"); prev = 'bf'
    f += [f"[2:v]format=rgba,fade=t=out:st={od - 0.5}:d=0.5:alpha=1,trim=0:{od}[o]",
          f"[{prev}][o]overlay=0:0:eof_action=pass[bo]",
          f"[3:v]format=rgba,fade=t=in:st=0:d=0.6:alpha=1,trim=0:{endc + 0.1},setpts=PTS+{close_at}/TB[cl]",
          f"[bo][cl]overlay=0:0:eof_action=pass,trim=0:{T},format=yuv420p[v]",
          ] + (([f"[4:a]aformat=sample_rates=44100:channel_layouts=stereo,atrim=0:{T},asetpts=PTS-STARTPTS,volume={0.55 if sfx else 1.0},afade=t=in:d=0.5,afade=t=out:st={T - 2.5}:d=2.5[m]"]
                + ([f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,afade=t=in:d=0.3,afade=t=out:st={tail_at}:d=1.2[s]",
                    f"[s][m]amix=inputs=2:duration=longest:normalize=0,atrim=0:{T}[a]"] if sfx else ["[m]anull[a]"]))
               if music else [
          f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,afade=t=in:d=0.3,afade=t=out:st={tail_at}:d=1.2[a1]",
          f"[4:a]aformat=sample_rates=44100:channel_layouts=stereo,atrim=0:{T - tail_at},asetpts=PTS-STARTPTS,afade=t=in:d=1.0,afade=t=out:st={max(0.5, T - tail_at - 2.0)}:d=2.0,adelay={int(tail_at * 1000)}|{int(tail_at * 1000)}[a2]",
          f"[a1][a2]amix=inputs=2:duration=longest:normalize=0,atrim=0:{T}[a]"])
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inp + ['-filter_complex', ';'.join(f), '-map', '[v]', '-map', '[a]',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac', '-b:a', '160k',
                    '-movflags', '+faststart', out], check=True)
    print(out, T)

if __name__ == '__main__':
    main()
