import math, os, sys, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import imageio_ffmpeg
S=sys.argv[1]
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
IM={n:Image.open(f"{S}/fig17/f/{n}.png").convert("RGB") for n in names}
IM['k1']=Image.open(f"{S}/fig17/k1.png").convert("RGB")
W,H=IM['k1'].size

# ---- gentle wave: the raised arms rotate a few degrees about the shoulders (real rotation, so no ghosting) ----
import sys; sys.path.insert(0,S)
import numpy as np, cv2
from armlib import arm_mask
SQUASH=0.5            # scale of ALL squash & stretch (1.0 = the previous amount)
WAVE_DEG=5.0          # peak rotation of each arm (the old flap was about 17 degrees)
WAVE_PERIOD=32        # frames per cycle = one flap per jump (the old flap did 4 per jump)
CUP_L,CUP_R=241,551   # arm pixels are only taken strictly outside the cup edge (243.6 / 547.8)
_w9=np.asarray(IM['w9']).astype(np.uint8)
_cols=np.arange(W)[None,:]
def _arm_layers():
    base=_w9.copy(); layers={}
    for side,piv in (('L',(250.0,248.0)),('R',(548.0,248.0))):
        m=arm_mask(_w9.astype(np.float32),side)
        m&=(_cols<=CUP_L) if side=='L' else (_cols>=CUP_R)
        m=cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
        m&=(_cols<=CUP_L+1) if side=='L' else (_cols>=CUP_R-1)
        spr=np.full_like(_w9,255); spr[m]=_w9[m]
        # carry the root under the cup so the arm stays attached while it rotates
        if side=='L': spr[:,CUP_L+1:290]=spr[:,CUP_L:CUP_L+1]
        else:         spr[:,512:CUP_R]=spr[:,CUP_R:CUP_R+1]
        base[m]=255
        layers[side]=(spr,piv)
    return base,layers
_BASE,_LAYERS=_arm_layers()
def wave_img(deg):
    out=_BASE.copy()
    for side,sgn in (('L',+1),('R',-1)):
        spr,piv=_LAYERS[side]
        M=cv2.getRotationMatrix2D(piv,sgn*deg,1.0)
        rot=cv2.warpAffine(spr,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255))
        bg=(out.min(2)>=252)                               # the arms sit behind the cup: only draw where it is still background
        take=bg&(rot.min(2)<255)
        out[take]=np.minimum(out[take],rot[take])
    return Image.fromarray(out)
FPS=60
tl=[]
def add(n,dy=0,sx=1,sy=1,rep=1,face=None):
    for _ in range(rep): tl.append((n,dy,sx,sy,face))
add('k1',rep=15)
for n in ['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e']: add(n,rep=2)
for i in range(10):
    k=math.sin(math.pi*(i+0.5)/10); add('w9',0,1+SQUASH*0.05*k,1-SQUASH*0.07*k)
JH=95; n=32; half=32                              # ONE jump (32 frames = 0.53s, same speed and height as before)
for i in range(n):
    fr=('wave',round(WAVE_DEG*(0.5-0.5*math.cos(2*math.pi*i/WAVE_PERIOD)),3))
    u=i/half if i<half else (i-half)/(n-half)
    dy=-JH*4*u*(1-u); v=1-abs(2*u-1); sy=1+SQUASH*0.05*v; sx=1-SQUASH*0.03*v
    if u>0.88:
        k=math.sin(math.pi*(u-0.88)/0.12); sy=1-SQUASH*0.05*k; sx=1+SQUASH*0.04*k
    add(fr,dy,sx,sy)
# --- arms start lowering at touch-down: slow start, then speeding up, using every in-between pose in reverse
R=['w9','23e','23d','23c','23b','23a','12e','12d','12c','12b','12a','k1']
D=34                                              # 0.57 s (the raise takes 0.33 s)
seq=[]
for i in range(D):
    t=(i+1)/D
    sp=0.5*t**1.6+0.5*(t*t*(3-2*t))               # eases in (slow start); gentle landing at the end
    idx=int(round(sp*(len(R)-1)))
    k=math.sin(math.pi*(min(i,11)+0.5)/12)*math.exp(-min(i,11)*0.35) if i<12 else 0.0     # landing squash while the arms start down
    FACE_DELAY=0.40                                # the face waits until the arms are 40% of the way down
    tf=max(0.0,(t-FACE_DELAY)/(1-FACE_DELAY))
    spf=0.5*tf**1.6+0.5*(tf*tf*(3-2*tf))
    fidx=int(round(spf*(len(R)-1)))
    add(R[idx],0,1+SQUASH*0.04*k,1-SQUASH*0.06*k,face=R[fidx])
    seq.append((R[idx],R[fidx]))
print('descent (arms/face):',' '.join(f'{a}/{b}' for a,b in seq))
add('k1',rep=30)
N=len(tl); print("frames",N,"seconds",round(N/FPS,2))
GROUND=683
os.makedirs(f"{S}/out18",exist_ok=True)
def getim(fr):
    if isinstance(fr,tuple): return wave_img(fr[1])
    return IM[fr]
def render(fr,dy,sx,sy,face=None):
    import numpy as np
    im=getim(fr)
    if face is not None and face!=fr:            # face taken from a different pose (it changes later than the arms)
        im=im.copy(); box=(294,105,507,319); im.paste(IM[face].crop(box),box)
    a=1/sx; e=1/sy; px=400
    im2=im.transform((W,H),Image.AFFINE,(a,0,px-px*a,0,e,GROUND-GROUND*e-dy*e),resample=Image.BICUBIC,fillcolor=(255,255,255))
    h=-dy; k=1-min(h/130,1)*0.5
    # soft contact shadow on the ground, centred just below the feet
    sh=Image.new("L",(W,H),0); d=ImageDraw.Draw(sh)
    cy=GROUND+4
    d.ellipse((400-148*k,cy-11*k,400+148*k,cy+11*k),fill=int(70*k))
    sh=sh.filter(ImageFilter.GaussianBlur(5))
    # never draw the shadow over the character: mask it out where the character is
    ch=np.asarray(im2).astype(np.float32)
    cm=np.clip((255-ch.min(2))/25.0,0,1)
    cm=np.asarray(Image.fromarray((cm*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)/255
    sa=np.asarray(sh).astype(np.float32)/255*(1-cm)
    base=np.stack([255-sa*(255-150),255-sa*(255-120),255-sa*(255-60)],-1)   # warm gold-brown shadow tint
    out=base*ch/255.0
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8))
for i,(fr,dy,sx,sy,fc) in enumerate(tl): render(fr,dy,sx,sy,fc).save(f"{S}/out18/{i:03d}.png")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-framerate",str(FPS),"-i",f"{S}/out18/%03d.png","-c:v","libx264","-preset","slow","-tune","animation","-pix_fmt","yuv420p","-crf","12",f"{S}/trophy_guy_loop_v17.mp4"],check=True)
import numpy as np
g=[Image.open(f"{S}/out18/{i:03d}.png").resize((480,480),Image.LANCZOS) for i in range(0,N,2)]
mont=Image.new("RGB",(480*4,480*3))
for k,i in enumerate(range(0,len(g),max(1,len(g)//12))):
    if k>=12: break
    mont.paste(g[i],((k%4)*480,(k//4)*480))
pal=mont.quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
bm=np.array([[0,32,8,40,2,34,10,42],[48,16,56,24,50,18,58,26],[12,44,4,36,14,46,6,38],[60,28,52,20,62,30,54,22],
             [3,35,11,43,1,33,9,41],[51,19,59,27,49,17,57,25],[15,47,7,39,13,45,5,37],[63,31,55,23,61,29,53,21]],float)/64.0-0.5
tile=np.tile(bm,(60,60))[:480,:480,None]
def gifq(im):
    arr=np.clip(np.asarray(im).astype(float)+tile*7.0,0,255).astype(np.uint8)
    return Image.fromarray(arr).quantize(palette=pal,dither=Image.Dither.NONE)
gq=[gifq(im) for im in g]
gq[0].save(f"{S}/trophy_guy_loop_v17.gif",save_all=True,append_images=gq[1:],duration=1000//30,loop=0,optimize=False,disposal=1)
ids=[0,16,20,24,28,32,36,40,46,60,80,100,118,126,134,140,146,160]
sh=Image.new('RGB',(6*300,3*300),'white')
for k,i in enumerate(ids): sh.paste(Image.open(f"{S}/out18/{min(i,N-1):03d}.png").resize((300,300)),((k%6)*300,(k//6)*300))
sh.save(f"{S}/sheet26.png")
