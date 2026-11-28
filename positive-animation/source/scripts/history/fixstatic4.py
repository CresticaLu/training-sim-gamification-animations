import sys, os
S=sys.argv[1]
import numpy as np, cv2
from PIL import Image
H=W=800; yy,xx=np.mgrid[0:H,0:W]
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
ld=lambda p: np.asarray(Image.open(p).convert('RGB')).astype(np.float32)
K1=ld(f'{S}/fig16/k1_fixed.png')
F={n:ld(f'{S}/fig16a/f/{n}.png') for n in names}
# ---- static torso/leg mask (hard, taken straight from the rest frame)
cx,cy,R=398.5,345.5,154.5
dist=np.sqrt((xx-cx)**2+(yy-cy)**2)
face=(yy>=105)&(yy<=318)&(xx>=294)&(xx<=506)
top_y=int(np.where(K1[:,305].min(1)<240)[0].min())          # top edge of the cup (away from the brows)
print('cup top edge row',top_y)
torso=((yy>=top_y+2)&(yy<=346)&(xx>=250)&(xx<=548))|((yy>346)&(dist<=R-2)&(xx>=250)&(xx<=548))
legs=(yy>=446)&(xx>=250)&(xx<=550)&(dist>=R-2)
static=(torso|legs)&~face
# ---- clean face background from the rest frame (features removed, no light bleed from the white above the cup)
G1=K1[...,1]
bg=K1.copy()
featmask=cv2.dilate(((G1<190)&face).astype(np.uint8),np.ones((7,7),np.uint8))>0
xs=np.arange(291,510)
XR=1+0
for y in range(top_y-4,top_y+28):                # rim rows: smooth fit through the clean (feature-free) pixels of each row
    clean=~featmask[y,xs]
    if clean.sum()>=30:
        for c in range(3):
            co=np.polyfit(xs[clean],K1[y,xs[clean],c],3)
            bg[y,xs,c]=np.polyval(co,xs)
    else:
        l=K1[y,290:293].mean(0); r=K1[y,508:511].mean(0); fx=(xs-291)/218.0
        bg[y,xs]=l[None,:]*(1-fx[:,None])+r[None,:]*fx[:,None]
bg[(yy<top_y-4)&face]=255
LIM=top_y+28
fm=((G1<183)&face&(yy>=LIM)).astype(np.uint8)
fm=cv2.dilate(fm,np.ones((9,9),np.uint8)); fm[:LIM]=0
inp=cv2.inpaint(bg.astype(np.uint8),fm,6,cv2.INPAINT_TELEA).astype(np.float32)
bg[fm>0]=inp[fm>0]
def feature_alpha(a):
    G=np.where(face,a[...,1],255)
    core=(G<183).astype(np.uint8)
    m=cv2.dilate(core,np.ones((5,5),np.uint8)).astype(np.float32)
    m=cv2.GaussianBlur(m,(0,0),1.0)
    return np.clip(m*1.0,0,1)*face
os.makedirs(f'{S}/fig17/f',exist_ok=True)
def build(a):
    out=a.copy()
    m=feature_alpha(a)[...,None]
    fc=bg*(1-m)+a*m
    out[face]=fc[face]
    out[static]=K1[static]
    return out
# the rest frame itself, with the face re-composited the same way so it matches the others exactly
os.makedirs(f'{S}/fig17',exist_ok=True)
Image.fromarray(np.clip(bg,0,255).astype(np.uint8)).save(f'{S}/fig17/face_bg.png')   # clean face background (no brows/eyes/mouth) for the eyebrow motion
Image.fromarray(np.clip(build(K1),0,255).astype(np.uint8)).save(f'{S}/fig17/k1.png')
for n in names: Image.fromarray(np.clip(build(F[n]),0,255).astype(np.uint8)).save(f'{S}/fig17/f/{n}.png')
# ---- report: how much do consecutive poses differ in the parts that should be static?
imgs=[ld(f'{S}/fig17/k1.png')]+[ld(f'{S}/fig17/f/{n}.png') for n in ['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9']]
bodystatic=static
print('static region: max |diff| between k1 and every other frame ->',max(float(np.abs(a-imgs[0])[bodystatic].max()) for a in imgs[1:]))
nf=[np.abs(imgs[i+1]-imgs[i]).sum(2)/3 for i in range(len(imgs)-1)]
print('mean diff outside arms/face between consecutive poses (was ~1.1):',[round(float(d[(xx>=250)&(xx<=548)&~face&(yy>=170)].mean()),3) for d in nf])
