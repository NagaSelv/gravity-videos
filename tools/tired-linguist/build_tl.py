"""Tired Linguist daily video builder for Gravity HSC, Orbitle, Wordle and Krillion.

From Day 5 (safe-zone layout, spec "hook" present): header 530 px with caption + mascot in the
260-520 band (nothing important above ~260, where the platforms put their buttons); layout "split"
stacks two crops of the recording (HUD + active block, then word labels + stack) so the play stays
full size and above the bottom overlay; opens on a 1.5 s animated hook card (= thumbnail/cover);
mascot reaction sounds mixed under the music ("mascot_sfx" gain).

python3 build_tl.py SPEC.json OUT.mp4
Spec: raw, day, label, layout ("scaled" = Gravity/Orbitle, recording at 0.72 centred;
"crop" = Wordle, recording 1:1 from the board down), card {name, sub, aside[], pill},
pieces [{s, e, speed|dur, cap}], notes [{dur, big[], small[]}], sfx (volume, 0 = none).
"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H, HDR = 1080, 1920, 260   # HDR is 530 for the Day 5+ layout (spec "hook")
HOFF = 0   # header "compact" (275, 21 Dec): HDR 380, header text and mascot moved up by 150
CREAM, NAVY, GREY = (250, 245, 233), (19, 32, 60), (72, 80, 107)
FR = '/home/claude/tl/fonts/Fraunces.ttf'
INTER = '/usr/share/fonts/opentype/inter/Inter-Regular.otf'
INTER_M = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
ENDCARD = '/home/claude/dl/end.png'
MASCOT_XY = (W - 220 - 22, 20)
MAXW = MASCOT_XY[0] - 66 - 24
MUSIC_SRC = '/home/claude/dl/day01_krillion.mp4'   # channel track, 61 s


def fr(size, wght=600, opsz=24):
    f = ImageFont.truetype(FR, size); f.set_variation_by_axes([opsz, wght, 0, 0]); return f


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(' '.join(map(str, cmd))); print(r.stderr[-2500:]); sys.exit(1)


def header_v2(label, cap, path):
    import mascot
    im = Image.new('RGB', (W, HDR), CREAM); d = ImageDraw.Draw(im)
    d.text((66, 266 - HOFF), label, font=ImageFont.truetype(INTER, 35), fill=GREY)
    lines = (cap.split('|') if cap else [])[:2]
    size = 64; maxw = mascot.XY[0] - 66 - 20
    while size > 44 and any(d.textlength(l, font=fr(size)) > maxw for l in lines):
        size -= 2
    for i, line in enumerate(lines):
        d.text((66, 318 - HOFF + 76 * i + (64 - size) // 2), line, font=fr(size), fill=NAVY)
    im.save(path)


def header(label, cap, path):
    im = Image.new('RGB', (W, HDR), CREAM); d = ImageDraw.Draw(im)
    d.text((66, 41), label, font=ImageFont.truetype(INTER, 35), fill=GREY)
    lines = (cap.split('|') if cap else [])[:2]
    size = 62   # leave room for the mascot in the top-right corner
    while size > 44 and any(d.textlength(l, font=fr(size)) > MAXW for l in lines):
        size -= 2
    for i, line in enumerate(lines):
        d.text((66, 93 + 73 * i + (62 - size) // 2), line, font=fr(size), fill=NAVY)
    im.save(path)


def logo():
    end = Image.open(ENDCARD).convert('RGB').crop((300, 520, 780, 1000))
    m = Image.new('L', end.size, 0); ImageDraw.Draw(m).ellipse((10, 10, 470, 470), fill=255)
    return Image.composite(end, Image.new('RGB', end.size, CREAM), m).resize((330, 330), Image.LANCZOS)


def opening_card(c, day, path):
    im = Image.new('RGB', (W, H), CREAM); im.paste(logo(), ((W - 330) // 2, 430)); d = ImageDraw.Draw(im)
    def centre(text, font, y, fill):
        b = d.textbbox((0, 0), text, font=font)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y - b[1]), text, font=font, fill=fill)
    o = 230  # logo offset; Day 1 positions (ink tops): day 622, name 788, sub 884, aside 1020, pill 1170
    centre(f'day {day}', fr(148), 622 + o, NAVY)
    centre(c['name'], fr(83, 500), 788 + o, GREY)
    if c.get('sub'):
        centre(c['sub'], fr(56, 500), 884 + o, GREY)
    for i, line in enumerate(c.get('aside', [])):
        centre(line, ImageFont.truetype(INTER, 43), 1020 + o + 62 * i, GREY)
    pf = ImageFont.truetype(INTER_M, 31); pt = c['pill']
    tw = d.textlength(pt, font=pf); px0 = (W - tw) / 2 - 40
    d.rounded_rectangle((px0, 1170 + o, W - px0, 1250 + o), 40, fill=NAVY)
    centre(pt, pf, 1170 + o + 24, (255, 255, 255))
    im.save(path)


HOOK_MASCOT = 500, (290, 640)


def hook_card(c, h, day, path):
    """Day 5+ opening: big mascot mid-reaction + hook line; inside the centre 3:4, below the top buttons."""
    im = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(im)
    def centre(text, font, y, fill):
        b = d.textbbox((0, 0), text, font=font)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y - b[1]), text, font=font, fill=fill)
    centre(f'day {day}', fr(150), 290, NAVY)
    centre(c['name'], fr(80, 500), 466, GREY)
    if c.get('sub'):
        centre(c['sub'], fr(52, 500), 562, GREY)
    y = 1180
    for line in h['lines']:
        centre(line, fr(68), y, NAVY); y += 86
    y += 22
    for line in h.get('aside', []):
        centre(line, ImageFont.truetype(INTER, 42), y, GREY); y += 58
    y += 30
    pf = ImageFont.truetype(INTER_M, 31); pt = c['pill']
    tw = d.textlength(pt, font=pf); px0 = (W - tw) / 2 - 40
    d.rounded_rectangle((px0, y, W - px0, y + 80), 40, fill=NAVY)
    centre(pt, pf, y + 24, (255, 255, 255))
    im.save(path)


def hook_clip(c, h, day, wd):
    import mascot
    sz, (x, y) = HOOK_MASCOT
    hook_card(c, h, day, f'{wd}/hook.png')
    mascot.render([], h['dur'], f'{wd}/hook_m.mp4', size=sz, start=h['pose'], t_start=h.get('pose_t', 0.4))
    out = f'{wd}/c_hook.mp4'
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30', '-t', f"{h['dur']}", '-i', f'{wd}/hook.png',
         '-i', f'{wd}/hook_m.mp4', '-filter_complex',
         f'[1:v]setpts=PTS-STARTPTS[m];[0:v][m]overlay={x}:{y},scale=1080:1920,setsar=1,format=yuv420p[v]',
         '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', '-t', f"{h['dur']}", out])
    return out, h['dur']


def note_card(path, big, small, play=None):
    # from Day 12: short notes (one insight + one tie-back) get larger type
    short = len(big) + len(small) <= 3
    bs, bl, ss, sl = (74, 92, 44, 60) if short else (66, 82, 38, 54)
    im = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(im)
    total = 60 + len(big) * bl + 40 + len(small) * sl; y = (H - total) // 2
    d.text((96, y), "linguist's note", font=ImageFont.truetype(INTER, 34), fill=GREY); y += 70
    for line in big:
        d.text((96, y), line, font=fr(bs), fill=NAVY); y += bl
    y += 40
    for line in small:
        d.text((96, y), line, font=ImageFont.truetype(INTER, ss), fill=GREY); y += sl
    if play:   # own-game panel, as on Thread videos (spec "end_play")
        import coldopen; coldopen.play_panel(im, play)
    im.save(path)


def main(spec_path, out):
    global HDR, HOFF
    sp = json.load(open(spec_path)); raw = sp['raw']
    wd = os.path.splitext(out)[0] + '_build'; os.makedirs(wd, exist_ok=True)
    co = sp.get('coldopen')
    v2 = 'hook' in sp or bool(co)
    global MAXW
    if v2:
        HDR = 530 if sp.get('header', 'v2') == 'v2' else 260
        if sp.get('header') == 'compact':   # v2 header, 150 px shorter: more room for the game
            HDR, HOFF = 380, 150
            import mascot as _m
            sp.setdefault('mascot_xy', [_m.XY[0], _m.XY[1] - HOFF])
        sp['open_s'] = co['dur'] + co['rewind'].get('dur', 0.6) if co else sp['hook']['dur']
        if HDR == 260:
            MAXW = W - 66 - 50   # mascot isn't in the header, so captions can use the full width
    def split_filter(crops, k, bg):
        # [[y0, y1], ...] crops of the recording stacked at scale k, centred, padded to the game area
        n = len(crops); sw = round(1080 * k / 2) * 2
        chains = [f"[c{i}]crop=1080:{b - a}:0:{a},scale={sw}:{round((b - a) * k / 2) * 2}[k{i}]" for i, (a, b) in enumerate(crops)]
        if n == 1:
            return chains[0].replace('[c0]', '').replace('[k0]', '') + f",pad={W}:{H - HDR}:(ow-iw)/2:0:{bg}"
        return (f"split={n}" + ''.join(f'[c{i}]' for i in range(n)) + ';' + ';'.join(chains) + ';'
                + ''.join(f'[k{i}]' for i in range(n)) + f"vstack=inputs={n},pad={W}:{H - HDR}:(ow-iw)/2:0:{bg}")
    if sp['layout'] == 'split':
        gfilter = split_filter(sp['crops'], sp.get('scale', 0.72), sp.get('pad', '0x0A0A16'))
    elif sp['layout'] == 'scaled':
        y0 = sp.get('raw_y', 95); sh = 2400 - y0; sw = round(1080 * (H - HDR) / sh / 2) * 2
        bg = sp.get('pad', '0x0A0A16')
        gfilter = f"crop=1080:{sh}:0:{y0},scale={sw}:{H - HDR},pad={W}:{H - HDR}:(ow-iw)/2:0:{bg}"
    else:
        gfilter = f"crop=1080:{H - HDR}:0:{sp.get('raw_y', 513)}"
    headers, vfiles, afiles = {}, [], []
    vol = sp.get('sfx', 0)

    def still(img, dur, name):
        f = f'{wd}/{name}.mp4'
        run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30', '-t', f'{dur}', '-i', img,
             '-vf', 'scale=1080:1920,setsar=1,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast',
             '-crf', '18', '-r', '30', f])
        return f, dur

    if co:
        import coldopen, mascot
        accent = tuple(sp.get('accent', NAVY))
        rw = co['rewind']
        (header_v2 if HDR in (530, 380) else header)(sp['label'], '|'.join(rw.get('lines', ['rewind.', 'how I got here.'])),
                                               f'{wd}/hdr_rw.png')
        def game_fn(rawf):   # same layout as the pieces ('scaled' or 'split')
            bg = Image.new('RGB', (W, H - HDR), tuple(int(sp.get('pad', '0x0A0A16')[i:i + 2], 16) for i in (2, 4, 6)))
            if sp['layout'] == 'split':
                k = sp.get('scale', 0.72); y = 0
                for a, b in sp['crops']:
                    g = rawf.crop((0, a, 1080, b)); g = g.resize((round(1080 * k), round((b - a) * k)), Image.LANCZOS)
                    bg.paste(g, ((W - g.width) // 2, y)); y += g.height
                return bg
            y0 = sp.get('raw_y', 95); sh = 2400 - y0; sw = round(1080 * (H - HDR) / sh / 2) * 2
            g = rawf.crop((0, y0, 1080, 2400)).resize((sw, H - HDR), Image.LANCZOS)
            bg.paste(g, ((W - sw) // 2, 0)); return bg
        parts = [(coldopen.render_coldopen(co, accent, f'{wd}/c_cold.mp4',
                                           sp.get('thumb') if co.get('style') == 'thumb' else None), co['dur']),
                 (coldopen.render_rewind(co, raw, 0, f'{wd}/hdr_rw.png', f'{wd}/c_rewind.mp4', header_h=HDR,
                                         game_fn=game_fn, end_xy=sp.get('mascot_xy'),
                                         end_size=sp.get('mascot_size')), rw.get('dur', 0.6))]
    elif v2:
        parts = [hook_clip(sp['card'], sp['hook'], sp['day'], wd)]
    else:
        opening_card(sp['card'], sp['day'], f'{wd}/open.png')
        parts = [still(f'{wd}/open.png', sp.get('open_s', 3.0), 'c_open')]
    for i, p in enumerate(sp['pieces']):
        if p['cap'] not in headers:
            headers[p['cap']] = f'{wd}/hdr{len(headers):02d}.png'; (header_v2 if v2 and HDR in (530, 380) else header)(sp['label'], p['cap'], headers[p['cap']])
        s, e = p['s'], p['e']; dur = p.get('dur') or (e - s) / p.get('speed', 1); speed = (e - s) / dur
        f = f'{wd}/seg{i:02d}.mp4'
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{s:.3f}', '-t', f'{e - s:.3f}', '-i', raw,
             '-loop', '1', '-i', headers[p['cap']], '-filter_complex',
             f"[0:v]setpts=(PTS-STARTPTS)/{speed:.5f},fps=30,"
             f"{split_filter(p['crops'], p.get('scale', sp.get('scale', 1.0)), sp.get('pad', '0x0A0A16')) if p.get('crops') else gfilter}[g];[1:v]fps=30,format=yuv420p[h];"
             f"[h][g]vstack,trim=duration={dur:.3f},setsar=1,format=yuv420p[v]",
             '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', f])
        parts.append((f, dur, s, speed))
    for j, n in enumerate(sp.get('notes', [])):
        note_card(f'{wd}/note{j}.png', n['big'], n['small'], sp.get('end_play'))
        parts.append(still(f'{wd}/note{j}.png', n['dur'], f'c_note{j}'))
    if sp.get('end_line'):
        import coldopen
        parts.append(still(coldopen.end_card(ENDCARD, sp['end_line'], f'{wd}/end.png', sp.get('end_play')), sp.get('end_s', 2.5), 'c_end'))
    else:
        parts.append(still(ENDCARD, sp.get('end_s', 2.5), 'c_end'))
    with open(f'{wd}/list.txt', 'w') as fh:
        fh.writelines(f"file '{p[0]}'\n" for p in parts)
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{wd}/list.txt', '-c', 'copy',
         f'{wd}/silent.mp4'])
    if sp.get('mascot', True):
        import mascot
        n_open = 2 if co else 1
        t, t0, events = sp.get('open_s', 3.0), None, []
        for p in parts[n_open:]:
            if len(p) == 4:
                if t0 is None:
                    t0 = t; events.append((0.0, 'asleep'))
            t += p[1]
        t, t1, k = sp.get('open_s', 3.0), None, 0
        for p in parts[n_open:]:
            if len(p) == 4:
                pc = sp['pieces'][k]; k += 1
                if pc.get('react'):
                    events.append((t - t0 + pc.get('react_at', 0.0), pc['react']))
                for ra, rp in pc.get('reacts', []):
                    events.append((t - t0 + ra, rp))
                t1 = t + p[1]
            t += p[1]
        mxy = tuple(sp['mascot_xy']) if sp.get('mascot_xy') else (mascot.XY if v2 else MASCOT_XY)
        msz = sp.get('mascot_size', mascot.OUTSZ)
        if v2:
            events.insert(1, (0.35, 'one eye open'))
            mascot.render(events, t1 - t0, f'{wd}/mascot.mp4', size=msz)
        else:
            mascot.render(events, t1 - t0, f'{wd}/mascot.mp4', size=220)
        mascot_fx = [(t0 + et, pz) for et, pz in events if pz in mascot.REACTIONS]
        if co:
            mascot_fx = [(0.05, co['pose']), (co['dur'], 'rewind')] + mascot_fx
        elif v2:
            mascot_fx = [(0.05, sp['hook']['pose'])] + mascot_fx
        mk = Image.new('L', (msz * 4, msz * 4), 0); ImageDraw.Draw(mk).ellipse((6, 6, msz * 4 - 6, msz * 4 - 6), fill=255)
        mk.resize((msz, msz), Image.LANCZOS).save(f'{wd}/mascot_mask.png')   # round, so no cream corners on dark
        run(['ffmpeg', '-v', 'error', '-y', '-i', f'{wd}/silent.mp4', '-i', f'{wd}/mascot.mp4',
             '-loop', '1', '-t', f'{t1 - t0:.3f}', '-i', f'{wd}/mascot_mask.png', '-filter_complex',
             f"[2:v]format=gray[mk];[1:v][mk]alphamerge,setpts=PTS-STARTPTS+{t0:.3f}/TB[m];[0:v][m]overlay={mxy[0]}:{mxy[1]}:"
             f"enable='between(t,{t0:.3f},{t1 - 0.02:.3f})':eof_action=pass,format=yuv420p[v]",
             '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', '30', f'{wd}/silent_m.mp4'])
        os.replace(f'{wd}/silent_m.mp4', f'{wd}/silent.mp4')
    total = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                  f'{wd}/silent.mp4'], capture_output=True, text=True).stdout)
    # sound effects: only from normal-speed pieces, hushed, placed at their output time
    inputs, filters, t = [], [], 0.0
    for p in parts:
        if len(p) == 4 and vol > 0 and abs(p[3] - 1) < 0.01:
            k = len(filters)
            inputs += ['-ss', f'{p[2]:.3f}', '-t', f'{p[1]:.3f}', '-i', raw]
            filters.append(f"[{k + 2}:a]aresample=44100,aformat=channel_layouts=stereo,volume={vol},"
                           f"adelay={int(t * 1000)}|{int(t * 1000)}[s{k}]")
        t += p[1]
    music = (f"[1:a]atrim=0:{total:.3f},aresample=44100,aformat=channel_layouts=stereo,"
             f"afade=t=out:st={total - 2:.3f}:d=2[m]")
    if filters:
        mix = ''.join(f'[s{k}]' for k in range(len(filters)))
        fc = music + ';' + ';'.join(filters) + f";[m]{mix}amix=inputs={len(filters) + 1}:normalize=0:duration=first[a]"
    else:
        fc = music.replace('[m]', '[a]')
    if v2 and sp.get('mascot', True) and sp.get('mascot_sfx', 0.22) > 0:
        mascot.sfx_track(mascot_fx, total, f'{wd}/mfx.wav', gain=sp.get('mascot_sfx', 0.22))
        k = len(filters); inputs += ['-i', f'{wd}/mfx.wav']
        filters.append(f"[{k + 2}:a]aresample=44100,aformat=channel_layouts=stereo[s{k}]")
        mix = ''.join(f'[s{j}]' for j in range(len(filters)))
        fc = music + ';' + ';'.join(filters) + f";[m]{mix}amix=inputs={len(filters) + 1}:normalize=0:duration=first[a]"
    run(['ffmpeg', '-v', 'error', '-y', '-i', f'{wd}/silent.mp4', '-stream_loop', '-1', '-i', MUSIC_SRC, *inputs,
         '-filter_complex', fc, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
         '-shortest', '-movflags', '+faststart', out])
    if sp.get('thumb'):
        import coldopen
        coldopen.render_thumb(sp['thumb'], tuple(sp.get('accent', NAVY)), out.replace('.mp4', '_thumb.png'))
    elif v2:
        run(['ffmpeg', '-v', 'error', '-y', '-ss', str(sp['hook'].get('thumb_t', 0.0)), '-i', f'{wd}/c_hook.mp4',
             '-frames:v', '1', out.replace('.mp4', '_thumb.png')])
    else:
        Image.open(f'{wd}/open.png').save(out.replace('.mp4', '_thumb.png'))
    print('done', out, round(total, 2), 's')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
