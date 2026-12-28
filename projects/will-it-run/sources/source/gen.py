"""Builds the showcase's timeline: spec TOML (1 beat = 1 output frame) and the music bed, from the takes.
Songs change only where the film does: Emerald Hill, then Doom's E1M1 from the melt, Green Hill from the frame the
Sonic look is switched on (that take's own music), Death Egg from the last melt. Cuts sit on each song's grid."""
import sys; sys.path.insert(0,'/home/farrell/code/projects/OpenGGF/tools/media')
import json, numpy as np, promo_kit as pk
R='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW'; C=R+'/cap/'
SCRIPT=('SCRIPTED INPUT','Level and weapon cheats on'); DEMO=lambda n:('RECORDED DEMO',f'DEMO{n} from the shareware WAD')
G1=60*60/220.05; G2=12.0; G3=60*60/290.7
E1,GH,DE=101,2075,225                     # song start ticks in the music takes
M0=204                                         # the melt: Doom starts
g1=lambda k:round(M0+(134+.267*60-E1)%G1+G1*k)
segs=[]; t=0
def seg(until,src,start,tag='',line='',label=None,full=False,trans='cut',wf=16,**kw):
    global t
    segs.append(dict(f0=t,f1=until,src=src,start=start,tag=tag,line=line,label=label,full=full,trans=trans,wf=wf,kw=kw)); t=until
seg(M0,'ehz',46,full=True,freeze_tail=True,comment=True)
c0=round((134+.267*60-E1)/G1)*0
seg(g1(6),'d2doom',166,label=DEMO(2),full=True,trans='melt',wf=64)
seg(g1(13),'d2sonic',1166+g1(6)-M0,label=DEMO(2),full=True,trans='sweep',wf=26)
t=g1(22); CARD=(g1(13),g1(22))
seg(g1(38),'e1m1',18,'DOOM, AS A MOD','The whole shareware episode',SCRIPT)
seg(g1(55),'d1a',30,"ID'S OWN DEMO",'Recorded in the 90s, still in sync',DEMO(1))
seg(g1(73),'d1a',30+g1(55)-g1(38),'MEGA DRIVE SOUND','Its songs, on FM, PSG and drums',DEMO(1),sfx_join=True)
TOG=g1(86); h=274-(TOG-g1(73))
seg(TOG+50,'hero',h,'OPTIONS','Turn on the Sonic look',SCRIPT)
seg(TOG+50+264,'hero',h+TOG+50-g1(73),'GREEN HILL','Every level is now a Sonic zone',SCRIPT,sfx_join=True)
seg(t+240,'e1m2',100,'CHEMICAL PLANT','Zombies are Motobugs',SCRIPT)
seg(t+228,'d2sonic',2,'ANGEL ISLAND','Demons are Rhinobots',DEMO(2))
seg(t+216,'d1sonic',14,'HYDROCITY','Imps are Coconuts',DEMO(1),sfx_gain=1.25)
# the mod's own shotgun noise plays only in the Sonic look (shots.py: takes frames 284, 348, 411, 474)
seg(t+288,'d1sonic',230,'THE SHOTGUN','Its sound is an old OpenGGF bug',DEMO(1),sfx_join=True,sfx_gain=1.25,duck=True)
seg(t+216,'d3sonic',224,'LAVA REEF','Sergeants are Crabmeat',DEMO(3),freeze_tail=True)
D0=t; g3=lambda k:round(D0+1+G3*k)
seg(g3(10),'e1m8',380-330,label=SCRIPT,full=True,trans='melt',wf=60)
seg(g3(31),'e1m8',2090-330,'DEATH EGG','Two Mecha Sonics guard the end',SCRIPT,full=True)
seg(g3(52),'e1m8',2090-330+g3(31)-g3(10),label=SCRIPT,full=True,sfx_join=True)
seg(g3(69),'e1m8',2090-330+g3(52)-g3(10),full=True,sfx_join=True,punch=True)
END=t; TOTAL=END+300
print('M0',M0,'card',CARD,'toggle',TOG,'dez',D0,'end',END,'=',END/60)
for s in segs: print(s['f0'],s['f1'],s['f1']-s['f0'],s['src'],s['start'],s['tag'])
# --- music bed
bed=np.zeros((TOTAL*800+48000,2),np.float32)
def lay(path,src,at,until,gain,fin=.004,fout=.02):
    x=pk.read_wav(path)[src*800:(src+until-at)*800].copy(); n=len(x); a,b=int(fin*48000),int(fout*48000)
    x[:a]*=np.linspace(0,1,a)[:,None]; x[-b:]*=np.linspace(1,0,b)[:,None]; bed[at*800:at*800+n]+=x*10**(gain/20)
lay(C+'t-ehz/audio.wav',46,0,M0,9.0)
lay(C+'m-e1m1/music.wav',E1,M0,TOG+1,15.7)
lay(C+'m-hero/music.wav',GH,TOG+1,D0,13.0)
lay(C+'m-e1m8/music.wav',DE,D0,TOTAL+30,13.1)
for s in segs:                                  # the shotgun beat: the song steps back so the gun is heard
    if s['kw'].get('duck'):
        a,b=s['f0']*800,s['f1']*800; r=9600; e=np.ones(b-a+2*r); q=10**(-7/20); e[:r]=np.linspace(1,q,r); e[r:-r]=q; e[-r:]=np.linspace(q,1,r); bed[a-r:b+r]*=e[:,None]
pk.write_wav(R+'/spec/bed.wav',bed*.5)
# --- spec
q=lambda v: json.dumps(v,ensure_ascii=False)
o=[f'''# Mod showcase: Will It Run? (27 December 2026). Written by gen.py; 1 beat = 1 output frame.
day = 27
bonus = true
bonus_label = "WILL IT RUN?"
bonus_size = 196
bonus_size_9_16 = 150
file_tag = "will-it-run"
feature = "Will It Run?"
kicker = "OPENGGF 0.8 EXAMPLE MOD"
card_title = "Mod Showcase"
card_sub = "Doom, as an OpenGGF mod"
card_after = 3
out_16x9 = "../out/will-it-run-16x9.mp4"
out_9x16 = "../out/will-it-run-9x16.mp4"
intro_beats = {CARD[1]-CARD[0]}
exit_beats = 270
workers = 4
linear_audio = true
lufs = -15.0
true_peak = -1.5
shot_margin = 0

[card_faces]
a = "{R}/spec/face-doom.png"
b = "{R}/spec/face-sonic.png"
box = [184, 193, 218, 223]
at = 62
dur = 40

[exit]
line1 = "IN OPENGGF"
line2 = "0.8"
date = "OUT NOW"
disclaimer = "An example mod. Fan-made and free. Not affiliated with SEGA or id Software. Bring your own ROMs and Doom WAD."

[music]
bed = "bed.wav"
bpm = 3600.0
first = 0.0
gain = 1.0
fade_out = 0.8
sfx_gain = 0.62
sfx_fade_ms = 16
duck_db = 0.0

[stingers]
intro = "../hs/audio/s2-sfx-bc-paced.wav"
intro_frame = 2
intro_gain = 0.9
exit = "../hs/audio/s2-sfx-c3-paced.wav"
exit_gain = 0.9

[[cue]]
frame = {M0-2}
path = "/mnt/LinuxBulk/Media/Project-Captures/OGGF/will-it-run-2026-12-24/dpcm-shotgun.wav"
gain = 0.62
''']
# 9:16 window: 216 source px at 5x, a left edge per beat that holds what the caption names (picked with hs/ruler.py)
WX={('e1m1',18):104,('d1a',30):50,('d1a',308):50,('hero',62):68,('hero',324):68,('e1m2',100):60,('d2sonic',2):150,('d1sonic',14):60,('d1sonic',230):60,('d3sonic',224):120,('e1m8',1760):96,('e1m8',2020):96,('e1m8',2280):96}
wx=lambda s:WX.get((s['src'],s['start']),92)
take=dict(ehz='t-ehz',d2doom='t-d2-doom',d2sonic='x-d2-sonic',e1m1='t-e1m1',d1a='t-d1a-doom',hero='x-hero',e1m2='x-e1m2',d1sonic='u-d1-sonic',d3sonic='u-d3-sonic',e1m8='u-e1m8')
import glob
for k,v in take.items():
    n=len(glob.glob(f'{C}{v}/frames/*.png')); o.append(f'[sources.{k}]\nframes = "{C}{v}/frames"\noffset = 0\nscale = 1\nshots = [[0, {n}]]\nshot_margin = 0'+('' if k=='ehz' else f'\nsfx = "{C}{v}/sfx.wav"')+'\n')
for s in segs:
    full=s['full']; kw=s['kw']; o.append('[[segment]]\nkind = '+q('single' if full else 'framed')+f'\nbeats = {s["f1"]-s["f0"]}')
    if s['trans']!='cut': o.append(f'transition = "{s["trans"]}"\nwipe_frames = {s["wf"]}')
    if s['tag']: o.append(f'tag = {q(s["tag"])}\nline = {q(s["line"])}')
    if full: o.append('caption_anchor_16_9 = "top"')
    for k in ('sfx_join','freeze_tail'):
        if kw.get(k): o.append(k+' = true')
    if 'sfx_gain' in kw: o.append(f'sfx_gain = {kw["sfx_gain"]}')
    if kw.get('comment'): o.append('comment = { from = 8, pos_16_9 = [960, 760], pos_9_16 = [540, 372] }')
    ehz=s['src']=='ehz'
    o.append(f'  [[segment.clip]]\n  source = "{s["src"]}"\n  start = {s["start"]}\n  cam = [200, 112]\n  zoom = 4.8\n  win_v = '+('[[36, 0, 266, 224]]' if ehz else f'[[{wx(s)}, 8, {wx(s)+216}, 192], [40, 192, 360, 224]]')+'\n  win_y = 524\n  win_gap = 4')
    if s['label']:
        a,b=s['label']; o.append(f'  [[segment.overlay]]\n  kind = "label"\n  text = {q(a)}\n  sub = {q(b)}\n  colour = "navy"\n  size = 30\n  size_9_16 = 50\n  sub_9_16 = {q(b if a[0]=="S" else "From the shareware WAD")}\n  pos_16_9 = [-40, {40}]\n  pos_9_16 = [-116, 200]'+(f'\n  from = {s["wf"]}' if s['trans']=='melt' else ''))
    if kw.get('punch'):
        for i,(w,d,c,y,yv) in enumerate((('DOOM RUNS.',14,'white',330,280),('SONIC SHOULD HAVE.',62,'yellow',520,420))):
            o.append(f'  [[segment.overlay]]\n  kind = "text"\n  text = {q(w)}\n  colour = "{c}"\n  italic = true\n  size = 190\n  size_9_16 = {150 if c=="white" else 104}\n  enter = "slam"\n  dur = 6\n  from = {d}\n  until_end = 16\n  pos_16_9 = ["centre", {y}]\n  pos_9_16 = ["centre", {yv}]')
def big(a,b,w,c,y,yv,sz=230,sv=170): o.append(f'[[overlay]]\nkind = "text"\ntext = {q(w)}\ncolour = "{c}"\nitalic = true\nsize = {sz}\nsize_9_16 = {sv}\nenter = "slam"\ndur = 6\nrange = [{a}, {b}]\npos_16_9 = ["centre", {y}]\npos_9_16 = ["centre", {yv}]')
big(M0+46,g1(6)+4,'SÍ.','white',300,396,230,176); big(g1(6)+22,g1(13)-4,'Y CON SONIC.','yellow',300,410,210,150)
open(R+'/spec/will-it-run.toml','w').write('\n'.join(o)+'\n')
