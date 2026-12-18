"""Record the demo calendar, its filters and the real FFmpeg export."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import subprocess
from PIL import Image

root=Path.cwd()
out=root/'docs'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    page=b.new_page(viewport={'width':1200,'height':820})
    page.goto((root/'overview-demo.html').as_uri())
    assert page.locator('article').count()==3
    page.screenshot(path=out/'dashboard.png',full_page=True)
    frames=[]
    for value in ['', 'queued', 'simulated','']:
        page.select_option('select',value)
        assert page.locator('article:visible').count()=={'':3,'queued':2,'simulated':1}[value]
        page.screenshot(path='/tmp/view.png')
        frames.append(Image.open('/tmp/view.png').convert('RGB').resize((840,574)))
    frames[0].save(out/'demo.gif',save_all=True,append_images=frames[1:],duration=[1800,1550,1550,900],loop=0)
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    b.close()
video=next((root/'assets').glob('reel_*.mp4'))
subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(video),'-an','-vf','scale=450:800','-c:v','libx264','-crf','23','-movflags','+faststart',str(out/'reel.mp4')],check=True)
subprocess.run(['ffmpeg','-loglevel','error','-y','-ss','1','-i',str(out/'reel.mp4'),'-frames:v','1',str(out/'poster.jpg')],check=True)
