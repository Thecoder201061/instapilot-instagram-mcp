"""Generate two silent motion studies as local editing fixtures."""
import subprocess
import numpy as np
from . import media, strategy
from .core import Post
from datetime import datetime,timedelta


def motion(path,scene):
    if path.exists():
        return
    w,h = 432,768
    y,x = np.mgrid[-h//2:h//2,-w//2:w//2].astype('float32')/w
    process = subprocess.Popen(media.ff()+['-f','rawvideo','-s',f'{w}x{h}','-r','30','-pix_fmt','rgb24',
        '-i','-','-c:v','libx264','-threads','3','-crf','15','-pix_fmt','yuv420p',str(path)],stdin=subprocess.PIPE)
    palette = np.array([[12,8,34],[30,17,88],[119,62,247],[250,140,185],[255,226,165],[255,248,230]],dtype='float32')
    if scene:
        palette = np.array([[6,20,28],[2,59,68],[31,163,146],[148,225,113],[249,251,177],[255,255,236]],dtype='float32')
    for frame in range(100):
        t = frame/30
        u = x+.24*np.sin(y*3+t)+.09*np.cos(6*y-t)
        v = y+.32*np.cos(x*4-.6*t)
        z = np.hypot(u,v) if scene else u+.28*np.sin(v*4-t)
        a = np.sin(14*z-2*t+np.sin(6*v+t))*.37+np.sin(4*u+2*v+t)*.24+.39
        a = np.clip(a*5,0,4.999)
        i = a.astype(int)
        rgb = palette[i]+(palette[i+1]-palette[i])*(a-i)[...,None]
        process.stdin.write(rgb.astype('uint8').tobytes())
    process.stdin.close()
    if process.wait():
        raise RuntimeError('Could not generate demo')


def demo(m):
    if m.live:
        raise ValueError('Run demo in demo mode only')
    import shutil
    from .paths import RESOURCES
    for i in range(2):
        name = f'study{i}.mp4'
        src = RESOURCES/'assets'/name
        if not (m.assets/name).exists() and src.is_file():
            shutil.copyfile(src,m.assets/name)
        motion(m.assets/name,i)
    edit = media.Edit(clips=[media.Clip(name=f'study{i}.mp4',seconds=3) for i in range(2)],
                      captions=[media.Cue(start=.2,end=2.9,text='01   /   DUSK'),
                                media.Cue(start=3.1,end=5.8,text='02   /   TIDE')])
    output = media.render(m.assets,edit)['asset']
    cover = media.cover(m.assets,output,1,'Dusk or tide?')
    now = datetime.now(m.zone)
    m.schedule([Post(kind='reel',files=[output],caption='Two moods in six seconds. Which one is yours?',when='now'),
                Post(kind='photo',files=[cover],caption='Dusk or tide?',when=(now+timedelta(days=1)).isoformat()),
                Post(kind='story',files=[output],when=(now+timedelta(days=2)).isoformat())])
    strategy.refresh(m,12)
    m.sync()
    return {'render':output,'cover':cover,'run':m.tick()}
