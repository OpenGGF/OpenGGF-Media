"""ruler.py OUT ID:from-to-step...: take frames at 1:1 with source-x ticks every 20 px, to choose 9:16 windows"""
import sys
from PIL import Image, ImageDraw
CAP="/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/cap/"; fr=[]
for a in sys.argv[2:]:
    n,r=a.split(":"); x,y,z=map(int,r.split("-")); fr+=[(n,f) for f in range(x,y,z)]
C=6; o=Image.new("RGB",(C*404,-(-len(fr)//C)*(238))); d=ImageDraw.Draw(o)
for i,(n,f) in enumerate(fr):
    im=Image.open(f"{CAP}{n}/frames/{f:05d}.png").convert("RGB"); x,y=i%C*404,i//C*238; o.paste(im,(x,y+12)); d.text((x+2,y),f"{n[2:]} {f}",fill=(255,255,0))
    for t in range(0,400,20): d.line((x+t,y+12+(180 if t%100 else 150),x+t,y+12+192),fill=(255,255,255) if t%100 else (255,0,255))
o.save(sys.argv[1])
