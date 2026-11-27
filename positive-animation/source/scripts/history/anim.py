import numpy as np, math, sys
from PIL import Image, ImageFilter, ImageDraw
S=sys.argv[1]
def load(n):
    a=np.asarray(Image.open(f"{S}/src/{n}").convert("RGB")).astype(float)
    B=a[...,2]
    al=np.clip((255-B)/125,0,1)
    rgb=np.where(al[...,None]>0.02,(a-255*(1-al[...,None]))/np.maximum(al[...,None],0.02),a)
    rgb=np.clip(rgb,0,255)
    return np.dstack([rgb,al*255]).astype(np.uint8)
F1=load("f1.png"); F2=load("f2.png")
H,W=F1.shape[:2]
def img(a): return Image.fromarray(a)
def colmask(x0,x1,y0=0,y1=H):
    m=np.zeros((H,W),bool); m[y0:y1,x0:x1]=True; return m
LX,RX=247,553
# body from F1 with arm columns removed (everything outside body columns above feet level)
body=F2.copy()
out=colmask(0,LX)|colmask(RX,W)
body[out,3]=0
# rest arms (F1, behind body) and raised arms (F2, behind body)
def arm(F,left,ov=60):
    a=F.copy(); m=colmask(0,LX+ov) if left else colmask(RX-ov,W)
    m&=colmask(0,W,0,460)
    a[~m,3]=0; return img(a)
rest_L,rest_R=arm(F1,True),arm(F1,False)
up_L,up_R=arm(F2,True,8),arm(F2,False,8)
# face features: remove features from body via median, extract features from both frames
from PIL import ImageFilter as IF
fb=(300,120,500,310)
def feat(F):
    crop=Image.fromarray(F[fb[1]:fb[3],fb[0]:fb[2],:3],"RGB")
    med=np.asarray(crop.filter(IF.MedianFilter(51))).astype(float)
    pix=F[fb[1]:fb[3],fb[0]:fb[2],:3].astype(float)
    d=np.sqrt(((pix-med)**2).sum(-1))
    a=np.clip((d-12)/60,0,1)
    col=np.clip(med+(pix-med)/np.maximum(a[...,None],0.05),0,255)
    col=np.where(a[...,None]>0.05,col,pix)
    A=np.zeros((H,W,4),np.uint8)
    A[fb[1]:fb[3],fb[0]:fb[2],:3]=col.astype(np.uint8)
    A[fb[1]:fb[3],fb[0]:fb[2],3]=(a*255).astype(np.uint8)
    return A,d,med
f1A,d1,med1=feat(F1); f2A,d2,med2=feat(F2)
# clean body: replace pixels near F2 features with median
from PIL import ImageFilter as IF2
m=(d2>12).astype(np.uint8)*255
m=np.asarray(Image.fromarray(m).filter(IF2.MaxFilter(9)).filter(IF2.GaussianBlur(2))).astype(float)/255
# body face region is also hiding F1 features? body is F2-based so only F2 features matter
reg=body[fb[1]:fb[3],fb[0]:fb[2],:3].astype(float)
reg=reg*(1-m[...,None])+med2*m[...,None]
body[fb[1]:fb[3],fb[0]:fb[2],:3]=reg.astype(np.uint8)
body[:165,fb[0]:fb[2],3]=0
face1=img(f1A); face2=img(f2A)
bodyI=img(body)
GROUND=683
def ease(x): x=min(max(x,0),1); return x*x*(3-2*x)
def smile_amt(t): return ease((t-0.55)/0.15) - ease((t-3.2)/0.15)
def arms_amt(t): return ease((t-1.1)/0.1) - ease((t-3.1)/0.12)
FPS=30; DUR=4.0
JUMPS=[(1.35,0.55),(1.9,0.55),(2.45,0.55)]  # start, length
def pose(t):
    dy=0; sx=sy=1
    # anticipation squat before first jump
    if 1.0<=t<1.35:
        k=math.sin(math.pi*(t-1.0)/0.35); sy=1-0.07*k; sx=1+0.05*k
    for st,ln in JUMPS:
        if st<=t<st+ln:
            u=(t-st)/ln; dy=-95*4*u*(1-u)
            v=1-abs(2*u-1)  # 0 at ground, 1 at apex
            sy=1+0.05*v; sx=1-0.03*v
            if u>0.85: k=(u-0.85)/0.15; sy=1-0.06*math.sin(math.pi*k)*0.8; sx=1+0.04*math.sin(math.pi*k)
    # landing settle after last jump
    t3=JUMPS[-1][0]+JUMPS[-1][1]
    if t3<=t<t3+0.25:
        k=math.sin(math.pi*(t-t3)/0.25)*math.exp(-(t-t3)*4); sy=1-0.06*k; sx=1+0.04*k
    return dy,sx,sy
def frame(t):
    s=smile_amt(t); a=arms_amt(t)
    wave_on=ease((t-1.3)/0.15)-ease((t-3.05)/0.1)
    ang=wave_on*28*math.sin(2*math.pi*3.3*(t-1.3))
    L=Image.new("RGBA",(W,H),(0,0,0,0))
    def put(layer,alpha,rot,piv):
        if alpha<=0.003: return
        l=layer.rotate(rot,resample=Image.BICUBIC,center=piv) if rot else layer
        if alpha<1:
            arr=np.array(l); arr[...,3]=(arr[...,3]*alpha).astype(np.uint8); l=Image.fromarray(arr,"RGBA")
        L.alpha_composite(l)
    pL,pR=(250,235),(550,235)
    put(rest_L,1-a,0,pL); put(rest_R,1-a,0,pR)
    put(up_L,a,ang,pL); put(up_R,a,-ang,pR)
    L.alpha_composite(bodyI)
    for fimg,w in ((face1,1-min(s,1)),(face2,min(s,1))):
        if w>0.003:
            arr=np.array(fimg); arr[...,3]=(arr[...,3]*w).astype(np.uint8)
            L.alpha_composite(Image.fromarray(arr))
    dy,sx,sy=pose(t)
    # squash/stretch about feet centre
    px,py=400,GROUND
    a_=1/sx; e=1/sy
    c=px-px*a_; f=py-py*e-dy*e
    L=L.transform((W,H),Image.AFFINE,(a_,0,c,0,e,f),resample=Image.BICUBIC)
    bg=Image.new("RGBA",(W,H),(255,255,255,255))
    # ground shadow
    h=-dy; k=1-min(h/120,1)*0.5
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(sh)
    rw=150*k; rh=10*k
    d.ellipse((400-rw,GROUND+6-rh,400+rw,GROUND+6+rh),fill=(150,120,60,int(46*k)))
    sh=sh.filter(ImageFilter.GaussianBlur(5))
    bg.alpha_composite(sh); bg.alpha_composite(L)
    return bg.convert("RGB")
if __name__=="__main__":
    n=int(FPS*DUR); frames=[frame(i/FPS) for i in range(n)]
    import os; os.makedirs(f"{S}/frames",exist_ok=True)
    for i,f in enumerate(frames): f.save(f"{S}/frames/{i:03d}.png")
    print(n)
