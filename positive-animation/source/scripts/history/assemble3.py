import math, os, sys, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import imageio_ffmpeg
S=sys.argv[1]
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
IM={n:Image.open(f"{S}/fig3/f/{n}.png").convert("RGB") for n in names}
IM['k1']=Image.open(f"{S}/fig/k1.png").convert("RGB")
W,H=IM['k1'].size
FPS=60
tl=[]
def add(n,dy=0,sx=1,sy=1,rep=1):
    for _ in range(rep): tl.append((n,dy,sx,sy))
add('k1',rep=15)
for n in ['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e']: add(n,rep=2)
for i in range(10):
    k=math.sin(math.pi*(i+0.5)/10); add('w9',0,1+0.05*k,1-0.07*k)
JH=95; poses=['w9','w10','w11','w12']*4; hold=4; n=len(poses)*hold; half=n//2
for i in range(n):
    fr=poses[i//hold]
    u=i/half if i<half else (i-half)/(n-half)
    dy=-JH*4*u*(1-u); v=1-abs(2*u-1); sy=1+0.05*v; sx=1-0.03*v
    if u>0.88:
        k=math.sin(math.pi*(u-0.88)/0.12); sy=1-0.05*k; sx=1+0.04*k
    add(fr,dy,sx,sy)
for i in range(12):
    k=math.sin(math.pi*(i+0.5)/12)*math.exp(-i*0.35); add('w9',0,1+0.04*k,1-0.06*k)
for nme in ['r23e','r23d','r23b','r12d','r12a']: add(nme,rep=2)
add('k1',rep=30)
N=len(tl); print("frames",N,"seconds",round(N/FPS,2))
GROUND=652
os.makedirs(f"{S}/out5",exist_ok=True)
def render(fr,dy,sx,sy):
    im=IM[fr]; a=1/sx; e=1/sy; px=400
    im2=im.transform((W,H),Image.AFFINE,(a,0,px-px*a,0,e,GROUND-GROUND*e-dy*e),resample=Image.BICUBIC,fillcolor=(255,255,255))
    h=-dy; k=1-min(h/130,1)*0.5
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(sh)
    d.ellipse((400-150*k,GROUND+10-9*k,400+150*k,GROUND+10+9*k),fill=(150,120,60,int(46*k)))
    sh=sh.filter(ImageFilter.GaussianBlur(5))
    base=Image.new("RGBA",(W,H),(255,255,255,255)); base.alpha_composite(sh)
    return ImageChops.multiply(base.convert("RGB"),im2)
for i,(fr,dy,sx,sy) in enumerate(tl): render(fr,dy,sx,sy).save(f"{S}/out5/{i:03d}.png")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-framerate",str(FPS),"-i",f"{S}/out5/%03d.png","-c:v","libx264","-pix_fmt","yuv420p","-crf","14",f"{S}/trophy_guy_loop_v4.mp4"],check=True)
g=[Image.open(f"{S}/out5/{i:03d}.png").resize((480,480),Image.LANCZOS) for i in range(0,N,2)]
g[0].save(f"{S}/trophy_guy_loop_v4.gif",save_all=True,append_images=g[1:],duration=1000//30,loop=0,optimize=True)
ids=[0,16,20,24,28,32,36,40,46,60,80,100,118,126,134,140,146,160]
sh=Image.new('RGB',(6*300,3*300),'white')
for k,i in enumerate(ids): sh.paste(Image.open(f"{S}/out5/{min(i,N-1):03d}.png").resize((300,300)),((k%6)*300,(k//6)*300))
sh.save(f"{S}/sheet12.png")
