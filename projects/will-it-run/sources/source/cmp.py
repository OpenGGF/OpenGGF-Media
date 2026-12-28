"""cmp.py: each u- take against its t- take. Only Sonic and his face may differ; the sound must match."""
import sys,glob,hashlib,numpy as np
from PIL import Image
C='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/cap/'
for t in sys.argv[1:]:
    a=sorted(glob.glob(f'{C}t-{t}/frames/*.png')); b=sorted(glob.glob(f'{C}u-{t}/frames/*.png')); m=np.zeros((224,400),int); n=0; big=0
    for x,y in list(zip(a,b))[::7]:
        p,q=(np.asarray(Image.open(f).convert('RGB').resize((400,224),0)) for f in (x,y)); d=(p!=q).any(2); m+=d; n+=d.any(); big=max(big,int(d.sum()))
    ys,xs=np.where(m); h=lambda f:hashlib.sha256(open(f,'rb').read()).hexdigest()[:10]
    print(t,len(a),len(b),'frames that differ',n,'of',len(a[::7]),'most px',big,'area x',(xs.min(),xs.max()) if len(xs) else None,'y',(ys.min(),ys.max()) if len(ys) else None,'sound same',h(f'{C}t-{t}/sfx.wav')==h(f'{C}u-{t}/sfx.wav'))
