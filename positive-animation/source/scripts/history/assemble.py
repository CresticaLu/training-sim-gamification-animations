import math, os, sys, subprocess
from PIL import Image, ImageDraw, ImageFilter
import imageio_ffmpeg
S=sys.argv[1]; F=f"{S}/fig"
def load(n): return Image.open(f"{F}/{n}.png").convert("RGB")
names=['k1','k2','k3']+[f'12{c}' for c in 'abcde']+[f'23{c}' for c in 'abcde']+[f'w{i}' for i in range(1,9)]
IM={n:load(n) for n in names}
W,H=IM['k1'].size
L12=['k1','12a','12b','12c','12d','12e','k2']; L23=['k2','23a','23b','23c','23d','23e','k3']
def ease(x): x=min(max(x,0),1); return x*x*(3-2*x)
def trans(lst,n,rev=False):
    out=[]
    for i in range(1,n+1):
        idx=round(ease(i/n)*(len(lst)-1)); out.append(lst[idx])
    return out[::-1] if False else out
FPS=30; N=120
tl=[]  # (frame name, dy, sx, sy)
def add(n,dy=0,sx=1,sy=1): tl.append((n,dy,sx,sy))
for _ in range(12): add('k1')
for n in trans(L12,9): add(n)
for n in trans(L23,9): add(n)
for i in range(6):
    k=math.sin(math.pi*(i+0.5)/6); add('k3',0,1+0.05*k,1-0.07*k)
# jumps with waving arms
wave=[f'w{((2+i)%8)+1}' for i in range(37)]   # starts w3, ends w7 (both arms symmetric)
seq=['23e']+wave+['23e']
JH=95
n=len(seq); half=19
for i,fr in enumerate(seq):
    if i<half: u=i/half
    else: u=(i-half)/(n-half)
    dy=-JH*4*u*(1-u); v=1-abs(2*u-1)
    sy=1+0.05*v; sx=1-0.03*v
    if u>0.88: k=math.sin(math.pi*(u-0.88)/0.12); sy=1-0.05*k; sx=1+0.04*k
    add(fr,dy,sx,sy)
for i in range(8):
    k=math.sin(math.pi*(i+0.5)/8)*math.exp(-i*0.4); add('k3',0,1+0.04*k,1-0.06*k)
back23=[ 'k3','23e','23d','23c','23b','23a','k2']; back12=['k2','12e','12d','12c','12b','12a','k1']
for nme in trans(back23,9): add(nme)
for nme in trans(back12,9): add(nme)
while len(tl)<N: add('k1')
tl=tl[:N]
print("frames",len(tl))
GROUND=652
os.makedirs(f"{S}/out3",exist_ok=True)
def render(fr,dy,sx,sy):
    im=IM[fr]
    a=1/sx; e=1/sy; px=400
    im2=im.transform((W,H),Image.AFFINE,(a,0,px-px*a,0,e,GROUND-GROUND*e-dy*e),resample=Image.BICUBIC,fillcolor=(255,255,255))
    h=-dy; k=1-min(h/130,1)*0.5
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(sh)
    d.ellipse((400-150*k,GROUND+10-9*k,400+150*k,GROUND+10+9*k),fill=(150,120,60,int(46*k)))
    sh=sh.filter(ImageFilter.GaussianBlur(5))
    base=Image.new("RGBA",(W,H),(255,255,255,255)); base.alpha_composite(sh)
    # multiply character over shadowed bg (character image has white bg)
    from PIL import ImageChops
    return ImageChops.multiply(base.convert("RGB"),im2)
for i,(fr,dy,sx,sy) in enumerate(tl):
    render(fr,dy,sx,sy).save(f"{S}/out3/{i:03d}.png")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-framerate",str(FPS),"-i",f"{S}/out3/%03d.png","-c:v","libx264","-pix_fmt","yuv420p","-crf","14",f"{S}/trophy_guy_loop_v2.mp4"],check=True)
g=[Image.open(f"{S}/out3/{i:03d}.png").resize((480,480),Image.LANCZOS) for i in range(N)]
g[0].save(f"{S}/trophy_guy_loop_v2.gif",save_all=True,append_images=g[1:],duration=1000//FPS,loop=0,optimize=True)
sh=Image.new('RGB',(6*300,3*300),'white')
for k,i in enumerate([0,14,20,26,32,38,44,52,60,68,76,84,92,100,104,108,112,119]):
    sh.paste(Image.open(f"{S}/out3/{i:03d}.png").resize((300,300)),((k%6)*300,(k//6)*300))
sh.save(f"{S}/sheet7.png")
