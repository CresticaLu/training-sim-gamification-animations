import math, os, sys, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import imageio_ffmpeg
S=sys.argv[1]
IM={'k1':Image.open(f"{S}/fig/k1.png").convert("RGB")}
for j in range(1,16): IM[f'r{j}']=Image.open(f"{S}/fig2/f/raise{j:02d}.png").convert("RGB")
for i in range(1,4): IM[f'p{i}']=Image.open(f"{S}/fig2/f/ramp{i}.png").convert("RGB")
for k in range(1,17): IM[f'w{k}']=Image.open(f"{S}/fig2/f/wave{k:02d}.png").convert("RGB")
W,H=IM['k1'].size
FPS=60
tl=[]
def add(n,dy=0,sx=1,sy=1): tl.append((n,dy,sx,sy))
for _ in range(15): add('k1')
for j in range(1,16): add(f'r{j}')
add('r15')                                   # end of raise (arms up)
for i in range(10):                          # anticipation crouch
    k=math.sin(math.pi*(i+0.5)/10); add('r15',0,1+0.05*k,1-0.07*k)
for i in (1,2,3): add(f'p{i}')               # settle into wave range
JH=95; n=73; half=36
for i in range(n):                           # two jumps, waving every frame
    fr=f'w{((4+i)%16)+1}'
    u=i/half if i<half else (i-half)/(n-half)
    dy=-JH*4*u*(1-u); v=1-abs(2*u-1); sy=1+0.05*v; sx=1-0.03*v
    if u>0.88:
        k=math.sin(math.pi*(u-0.88)/0.12); sy=1-0.05*k; sx=1+0.04*k
    add(fr,dy,sx,sy)
for i in (3,2,1): add(f'p{i}')
for i in range(12):                          # landing settle
    k=math.sin(math.pi*(i+0.5)/12)*math.exp(-i*0.35); add('r15',0,1+0.04*k,1-0.06*k)
for j in range(15,0,-1): add(f'r{j}')        # arms back down
add('k1')
for _ in range(30): add('k1')                # rest (loop point)
N=len(tl); print("frames",N,"seconds",N/FPS)
GROUND=652
os.makedirs(f"{S}/out4",exist_ok=True)
def render(fr,dy,sx,sy):
    im=IM[fr]; a=1/sx; e=1/sy; px=400
    im2=im.transform((W,H),Image.AFFINE,(a,0,px-px*a,0,e,GROUND-GROUND*e-dy*e),resample=Image.BICUBIC,fillcolor=(255,255,255))
    h=-dy; k=1-min(h/130,1)*0.5
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(sh)
    d.ellipse((400-150*k,GROUND+10-9*k,400+150*k,GROUND+10+9*k),fill=(150,120,60,int(46*k)))
    sh=sh.filter(ImageFilter.GaussianBlur(5))
    base=Image.new("RGBA",(W,H),(255,255,255,255)); base.alpha_composite(sh)
    return ImageChops.multiply(base.convert("RGB"),im2)
for i,(fr,dy,sx,sy) in enumerate(tl): render(fr,dy,sx,sy).save(f"{S}/out4/{i:03d}.png")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-framerate",str(FPS),"-i",f"{S}/out4/%03d.png","-c:v","libx264","-pix_fmt","yuv420p","-crf","14",f"{S}/trophy_guy_loop_v3.mp4"],check=True)
g=[Image.open(f"{S}/out4/{i:03d}.png").resize((480,480),Image.LANCZOS) for i in range(0,N,2)]
g[0].save(f"{S}/trophy_guy_loop_v3.gif",save_all=True,append_images=g[1:],duration=1000//30,loop=0,optimize=True)
ids=[0,16,20,24,28,31,36,48,60,70,90,100,110,130,150,160,170,177]
sh=Image.new('RGB',(6*300,3*300),'white')
for k,i in enumerate(ids[:18]): sh.paste(Image.open(f"{S}/out4/{min(i,N-1):03d}.png").resize((300,300)),((k%6)*300,(k//6)*300))
sh.save(f"{S}/sheet10.png")
