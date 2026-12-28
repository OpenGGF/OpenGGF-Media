"""Third patch to the private renderer: a fuller 9:16. The tag and the source label share a row at y 200, the line under
them is sized to the full 900 px (one line up to 124, else two at 96), the comment card and the exit small print follow."""
p='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/hs/house_style.py'; s=open(p).read()
def r(a,b):
    global s; assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
r('''        self.tag = tag_img(tag, ts) if tag else None
        self.lines = [T(ln, ls) for ln in (wrap(line, ls, mw, max_lines=ml) if line else [])]
''','''        self.big916 = geo.fmt == "9x16" and kind in ("single", "framed")
        if self.big916:
            self.x0, self.y0, ts = 60, 218, 54
            fit = next((q for q in range(124, 90, -2) if line and T(line, q).shape[1] <= 900), None)
            ls, mw, ml = (fit, 900, 1) if fit else (96, 900, 2)
        self.tag = tag_img(tag, ts) if tag else None
        self.lines = [T(ln, ls) for ln in (wrap(line, ls, mw, max_lines=ml) if line else [])]
''')
r('''            y_line = y_tag + tag_h
            if self.top_shade:''','''            y_line = y_tag + tag_h
            if self.big916:                              # the line block sits centred between the tag row and the picture
                y_line = 402 - sum(im.shape[0] - 24 for im in self.lines) / 2 - 8
            if self.top_shade:''')
r('''            y += im.shape[0] - 14


class Fixed''','''            y += im.shape[0] - (24 if self.big916 else 14)


class Fixed''')
r("k = 1.0 if not portrait else 1.08","k = 1.0 if not portrait else 0.98")
r("dl = [disc] if not v else wrap(disc, 36, 940, BODY, 3)","dl = [disc] if not v else wrap(disc, 42, 900, BODY, 4)")
r("self.disc = [text(d, BODY, 34 if not v else 36,","self.disc = [text(d, BODY, 34 if not v else 42,")
open(p,'w').write(s)
g='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/gen.py'; s=open(g).read()
r("win_v = '+('[[70, 0, 330, 224]]' if ehz else '[[70, 0, 330, 192], [0, 192, 400, 224]]')+f'\\n  win_y = {330 if ehz else 520}\\n  win_gap = 4')",
  "win_v = '+('[[36, 0, 266, 224]]' if ehz else f'[[{wx(s)}, 8, {wx(s)+216}, 192], [40, 192, 360, 224]]')+'\\n  win_y = 524\\n  win_gap = 4')")
r("take=dict(","# 9:16 window: 216 source px at 5x, a left edge per beat that holds what the caption names (picked with hs/ruler.py)\nWX={('e1m1',18):104,('d1a',30):50,('d1a',308):50,('hero',62):68,('hero',324):68,('e1m2',100):60,('d2sonic',2):150,('d1sonic',14):60,('d1sonic',230):60,('d3sonic',224):120,('e1m8',1760):96,('e1m8',2020):96,('e1m8',2280):96}\nwx=lambda s:WX.get((s['src'],s['start']),92)\ntake=dict(")
r("size = 30\\n  size_9_16 = 34\\n  pos_16_9 = [-40, {40}]\\n  pos_9_16 = [\"centre\", 1470]'","size = 30\\n  size_9_16 = 50\\n  sub_9_16 = {q(b if a[0]==\"S\" else \"From the shareware WAD\")}\\n  pos_16_9 = [-40, {40}]\\n  pos_9_16 = [-116, 200]'")
r("pos_9_16 = [540, 1370]","pos_9_16 = [540, 372]")
r("('DOOM RUNS.',14,'white',330,300),('SONIC SHOULD HAVE.',62,'yellow',520,420)","('DOOM RUNS.',14,'white',330,280),('SONIC SHOULD HAVE.',62,'yellow',520,420)")
r("size_9_16 = 128\\n  enter","size_9_16 = {150 if c==\"white\" else 104}\\n  enter")
r("'white',300,360); big(g1(6)+22,g1(13)-4,'Y CON SONIC.','yellow',300,360,210,160)","'white',300,400,230,210); big(g1(6)+22,g1(13)-4,'Y CON SONIC.','yellow',300,410,210,150)")
open(g,'w').write(s)
