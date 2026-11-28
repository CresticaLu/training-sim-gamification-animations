import sys, os
sys.path.insert(0,sys.argv[1])
from armlib import *
import numpy as np, cv2
S=sys.argv[1]
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
F={n:load(f'{S}/fig4/f/{n}.png') for n in names}
F['k1']=load(f'{S}/fig/k1.png')
K1=F['k1']
# ---------- 1. legs: copy the rest frame's legs/feet into every frame ----------
cx,cy,R=398.5,345.5,154.5
dist=np.sqrt((xx-cx)**2+(yy-cy)**2)
reg=((yy>=446)&(xx>=250)&(xx<=550)).astype(np.float32)
wd=np.clip((dist-(R-6))/4.0,0,1)          # 0 inside torso, 1 outside, soft edge
wy=np.clip((yy-446)/8.0,0,1)
wL=(reg*wd*wy)[...,None]
for n in names:
    F[n]=F[n]*(1-wL)+K1*wL
# ---------- 2. arms: smooth gradient progression along the raise ----------
NB=40
def profile(a,side):
    m=arm_mask(a,side); d=geodesic(m,side); L=max(d.max(),1)
    dt=cv2.distanceTransform(m.astype(np.uint8),cv2.DIST_L2,3)
    inner=m&(dt>=4)&(d>=0)
    s=np.clip(d/L,0,1)
    P=np.full((NB,3),np.nan,np.float32)
    b=np.minimum((s*NB).astype(int),NB-1)
    for i in range(NB):
        sel=inner&(b==i)
        if sel.sum()>10: P[i]=a[sel].mean(0)
    ok=~np.isnan(P[:,0]); idx=np.arange(NB)
    for c in range(3): P[:,c]=np.interp(idx,idx[ok],P[ok,c])
    k=cv2.getGaussianKernel(9,1.6).ravel(); pad=np.pad(P,((4,4),(0,0)),mode='edge')
    P=np.stack([np.convolve(pad[:,c],k,'valid') for c in range(3)],1)
    return m,s,dt,P
path=['k1','12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9']
e_of={n:i/(len(path)-1) for i,n in enumerate(path)}
for n in ['w10','w11','w12']: e_of[n]=1.0
e_of.update({'r23e':e_of['23e'],'r23d':e_of['23d'],'r23b':e_of['23b'],'r12d':e_of['12d'],'r12a':e_of['12a']})
ends={}
for side in 'LR':
    ends[side]=(profile(K1,side)[3],profile(F['w9'],side)[3])
out={}
for n in ['k1']+names:
    a=F[n].copy(); e=e_of.get(n,0.0)
    for side in 'LR':
        m,s,dt,P=profile(a,side)
        P0,P1=ends[side]
        T=(1-e)*P0+e*P1
        delta=(T-P)                           # per-bin colour correction
        pos=s*(NB-1); lo=np.floor(pos).astype(int).clip(0,NB-2); fr=(pos-lo)[...,None]
        dmap=delta[lo]*(1-fr)+delta[lo+1]*fr
        w=np.clip(dt/3.0,0,1)[...,None]*m[...,None]
        a=a+dmap*w
    out[n]=np.clip(a,0,255)
os.makedirs(f'{S}/fig5/f',exist_ok=True)
for n,a in out.items():
    if n=='k1': continue
    Image.fromarray(a.astype(np.uint8)).save(f'{S}/fig5/f/{n}.png')
Image.fromarray(out['k1'].astype(np.uint8)).save(f'{S}/fig5/k1_fixed.png')
# ---------- report ----------
print('frame  legdiff-vs-rest  left-arm tip colour (last 15% of arm)')
for n in ['k1']+names:
    a=out[n]; m1=(yy>=470)&(xx>=270)&(xx<=530)&(K1.min(2)<235)
    ld=np.abs(a-K1)[m1].mean()
    m,s,dt,P=profile(a,'L'); tip=P[int(NB*.85):].mean(0).round(0).astype(int).tolist(); root=P[:int(NB*.2)].mean(0).round(0).astype(int).tolist()
    print(f'{n:5s} {ld:5.2f}  root={root} tip={tip}')
