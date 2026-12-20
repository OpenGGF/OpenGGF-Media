#!/usr/bin/env python3
"""Check the look at explicit edit frames, or at intervals in the decoded master."""
import argparse,math
from edit import *
def sheet(dest,frames,width=432,cols=3,path=None):
    h=round(width*9/16)
    im=Image.new('RGB',(width*cols,(h+20)*math.ceil(len(frames)/cols)),(9,15,30))
    d=ImageDraw.Draw(im); font=face('title',17)
    if path:
        vc=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    for j,f in enumerate(frames):
        s=next(s for s in SHOT if s.start<=f<s.end)
        if path:
            if vc.get(1)!=f:vc.set(1,f)
            ok,v=vc.read()
            if not ok:raise ValueError(f)
            src=Image.fromarray(cv2.cvtColor(v,cv2.COLOR_BGR2RGB))
        elif 'render_frame' in globals():src=render_frame(f)
        else:src=globals()[s.name](s,f)
        x=j%cols*width;y=j//cols*(h+20)
        im.paste(src.resize((width,h),BOX),(x,y+20))
        d.text((x+3,y-2),f'{f}    {f/60:.2f} s    {s.name}    {s.clip} {s.source(f)}',font=font,fill=GOLD)
    (ROOT/'proof').mkdir(exist_ok=True)
    im.save(ROOT/'proof'/f'{dest}.png',compress_level=2)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('name');ap.add_argument('frames')
    ap.add_argument('--width',type=int,default=432);ap.add_argument('--columns',type=int,default=3)
    ap.add_argument('--movie',type=Path)
    a=ap.parse_args();fs=[]
    for spec in a.frames.split(','):
        if ':' in spec:fs.extend(range(*map(int,spec.split(':'))))
        else:fs.append(int(spec))
    sheet(a.name,fs,a.width,a.columns,a.movie)
