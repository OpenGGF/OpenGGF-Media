import sys; sys.path.insert(0,'/home/farrell/code/projects/OpenGGF/tools/media')
import numpy as np, promo_kit as pk
T='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/cap/'
def onset(x):
    hop=480; n=len(x)//hop; m=x[:n*hop].mean(1).reshape(n,hop); w=np.hanning(1024)
    pad=np.concatenate([x.mean(1),np.zeros(1024)]); S=np.array([np.abs(np.fft.rfft(pad[i*hop:i*hop+1024]*w)) for i in range(n)]); L=np.log1p(60*S); d=np.maximum(0,np.diff(L,axis=0)).sum(1); return np.concatenate([[0],d])
def fit(f,t0,t1,lo,hi):
    x=pk.read_wav(T+f)[t0*800:t1*800]; o=onset(x); o=o-np.convolve(o,np.ones(50)/50,'same'); t=np.arange(len(o))*.01
    best=[]
    for bpm in np.arange(lo,hi,.05):
        z=(o*np.exp(-2j*np.pi*t*bpm/60)).sum(); best.append((abs(z),bpm,(np.angle(z)/(2*np.pi)*-1)%1*60/bpm))
    best.sort(reverse=True); out=[]
    for b in best:
        if all(abs(b[1]-q[1])>2 for q in out): out.append(b)
        if len(out)==5: break
    print(f,[(round(a),round(b,2),round(c,3)) for a,b,c in out])
fit('m-e1m1/music.wav',134,3300,60,300); fit('m-hero/music.wav',2076,4300,60,300); fit('m-e1m8/music.wav',300,2900,60,300)
