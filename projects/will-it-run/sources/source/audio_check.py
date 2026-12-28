"""Balance per beat (LUFS of the mix, bed and effects) plus level jumps at the song changes."""
import subprocess,re,sys
from concurrent.futures import ThreadPoolExecutor as P
W='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/hs/work/will-it-run/'
F=dict(mix=W+'16x9/promo-audio.wav',bed=W+'audio/bed-ducked.wav',sfx=W+'audio/sfx-layer.wav')
B=[('ehz+comment',0,204),('doom melt',204,318),('sonic sweep',318,433),('card',433,580),('e1m1',580,842),('demo1',842,1120),('music beat',1120,1415),('options doom',1415,1627),('sonic on',1629,1677),('green hill',1677,1941),('chem plant',1941,2181),('angel island',2181,2409),('hydrocity',2409,2625),('shotgun',2625,2913),('lava reef',2913,3129),('dez door',3129,3254),('dez fight',3254,3514),('rings lost',3514,3774),('punch',3774,3984),('exit',3984,4254)]
def l(a):
    f,x,y=a; e=subprocess.run(['ffmpeg','-hide_banner','-nostats','-ss',str(x/60),'-t',str((y-x)/60),'-i',f,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
    return re.findall(r'I:\s+(-?[\d.]+|-inf) LUFS',e)[-1],re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS',e)[-1]
with P(6) as p: r=list(p.map(l,[(F[k],a,b) for _,a,b in B for k in F]))
for i,(n,a,b) in enumerate(B): print(f'{n:14}',*(f'{k} {r[3*i+j][0]:>6}/{r[3*i+j][1]:>6}' for j,k in enumerate(F)))
