"""shots.py <take>...: frames where the mod's DPCM shotgun plays in a take's effects stem (matched filter, fast)."""
import sys, numpy as np
sys.path.insert(0,'/home/farrell/code/projects/OpenGGF/tools/media'); import promo_kit as pk
T='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW'
t=pk.read_wav('/mnt/LinuxBulk/Media/Project-Captures/OGGF/will-it-run-2026-12-24/dpcm-shotgun.wav').mean(1)[:9600]; t=t-t.mean()
for k in sys.argv[1:]:
    s=pk.read_wav(f'{T}/cap/{k}/sfx.wav').mean(1); N=1<<int(np.ceil(np.log2(len(s)+len(t))))
    c=np.fft.irfft(np.fft.rfft(s,N)*np.conj(np.fft.rfft(t,N)),N)[:len(s)-len(t)]
    e=np.r_[0,np.cumsum(s.astype(float)**2)]; q=c/np.sqrt(np.maximum(e[len(t):][:len(c)]-e[:len(c)],1e-6)*np.sum(t*t))
    hit=[]
    for i in np.argsort(-q)[:20000]:
        if q[i]<.6: break
        if all(abs(i-h)>8000 for h,_ in hit): hit.append((i,q[i]))
    print(k,'best',round(float(q.max()),2),[(round(h/800),round(float(v),2)) for h,v in sorted(hit)])
