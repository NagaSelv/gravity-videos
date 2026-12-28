import sys,subprocess
PAGE,OUT=sys.argv.pop(1),sys.argv.pop(1)
from playwright.sync_api import sync_playwright
stills=[float(x) for x in sys.argv[1:]]
with sync_playwright() as p:
    b=p.chromium.launch(args=['--allow-file-access-from-files']);pg=b.new_page(viewport={'width':1080,'height':1920})
    pg.goto('file:///home/claude/tk1/'+PAGE);pg.evaluate("Promise.all([...document.fonts].map(f=>f.load()))");pg.wait_for_timeout(300)
    if stills:
        for t in stills: pg.evaluate(f"draw({t})");pg.screenshot(path=f's{t}.png')
    else:
        f=subprocess.Popen('ffmpeg -v error -y -f image2pipe -c:v mjpeg -framerate 30 -i - -vf format=yuv420p -c:v libx264 -crf 17 -preset veryfast'.split()+[OUT],stdin=subprocess.PIPE)
        for n in range(435): pg.evaluate(f"draw({n/30})");f.stdin.write(pg.screenshot(type='jpeg',quality=92))
        f.stdin.close();assert f.wait()==0
    b.close()
