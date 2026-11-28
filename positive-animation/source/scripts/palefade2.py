import sys, os, shutil
S=sys.argv[1]; sys.path.insert(0,S)
from armlib import *
import numpy as np, cv2
SRC='fig13'; DST='fig16'
VEC=np.array([0.28,0.64,1.0],np.float32)        # dark->pale colour direction measured on the arm (R,G,B per unit of blue)
def sstep(x,a,b):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def info(a,side):
    m=arm_mask(a,side); dt=cv2.distanceTransform(m.astype(np.uint8),cv2.DIST_L2,3)
    ys,xs=np.nonzero(m); edge=246 if side=='L' else 552
    dx=np.abs(xs-edge).astype(np.float32)
    r=dx/np.percentile(dx,99.5)
    phi=sstep(r,0.40,0.92)
    sel=(dx>=np.percentile(dx[dt[ys,xs]>=4],85))&(dt[ys,xs]>=4)     # the metric: outermost 15% of the arm by reach
    return ys,xs,phi,dt[ys,xs],sel
def metric(a,ys,xs,sel): return float(a[ys[sel],xs[sel],2].mean())
def ld(n): return load(f'{S}/{SRC}/k1_fixed.png' if n=='k1' else f'{S}/{SRC}/f/{n}.png')
names=['k1','12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9']
img={n:ld(n) for n in names}
cur={s:{n:metric(img[n],*(lambda t:(t[0],t[1],t[4]))(info(img[n],s))) for n in names} for s in 'LR'}
print('before (outer-15% blue):')
for s in 'LR': print(' ',s,[round(cur[s][n],1) for n in names[:8]])
# target valley: k1 -> minimum at 12c (about 11 units lower) -> back up to the existing 12e value
TG={}
for s_ in 'LR':
    k=cur[s_]['k1']; e=cur[s_]['12e']; a23=cur[s_]['23a']; m=k-11.0
    e2=e+0.3*(a23-e)                       # lift 12e a little so the climb into the hand-pale frames is even
    TG[s_]={'12a':k-0.30*(k-m),'12b':k-0.62*(k-m),'12c':m,'12d':m+0.5*(e2-m),'12e':e2}
os.makedirs(f'{S}/{DST}/f',exist_ok=True)
for n in names:
    a=img[n].copy()
    if n in TG['L']:
        for s in 'LR':
            ys,xs,phi,dtv,sel=info(a,s)
            for it in range(6):
                d=TG[s][n]-metric(a,ys,xs,sel)
                a[ys,xs]+=(d*phi*np.clip(dtv/3.0,0,1))[:,None]*VEC[None,:]/max(phi[sel].mean(),0.3)
    img[n]=a
    Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(f'{S}/{DST}/k1_fixed.png' if n=='k1' else f'{S}/{DST}/f/{n}.png')
for fn in os.listdir(f'{S}/{SRC}/f'):
    nm=fn[:-4]
    if nm not in names: shutil.copy(f'{S}/{SRC}/f/{fn}',f'{S}/{DST}/f/{fn}')
for r_,f_ in (('r23e','23e'),('r23d','23d'),('r23b','23b'),('r12d','12d'),('r12a','12a')):
    shutil.copy(f'{S}/{DST}/f/{f_}.png',f'{S}/{DST}/f/{r_}.png')
print('after (outer-15% blue), step between frames in brackets:')
for s in 'LR':
    v=[metric(img[n],*(lambda t:(t[0],t[1],t[4]))(info(img[n],s))) for n in names[:9]]
    print(' ',s,[round(x,1) for x in v]); print('    steps',[round(v[i+1]-v[i],1) for i in range(len(v)-1)])
