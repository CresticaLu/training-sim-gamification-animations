import sys, os, shutil
S=sys.argv[1]; sys.path.insert(0,S)
from armlib import *
import numpy as np, cv2
SRC='fig13'; DST='fig15'
path=['k1','12a','12b','12c','12d','12e','23a','23b','23c']
# desired strength of the pale outer edge (outer-vs-inner blue-channel gap) for each frame: a smooth glide, no dip
TARGET={'12a':15.5,'12b':11.8,'12c':8.5,'12d':7.0,'12e':12.5,'23a':22.0,'23b':29.5}
VEC=np.array([0.21,0.75,1.0],np.float32)
def sstep(x,a,b):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def info(a,side):
    m=arm_mask(a,side); dt=cv2.distanceTransform(m.astype(np.uint8),cv2.DIST_L2,3)
    ys,xs=np.nonzero(m)
    edge=246 if side=='L' else 552
    dx=np.abs(xs-edge).astype(np.float32)
    r=dx/np.percentile(dx,99.5)
    phi=sstep(r,0.45,0.95)
    return ys,xs,phi,dt[ys,xs]
def gap(a,ys,xs,phi,dtv):
    w=(dtv>=3).astype(np.float32); B=a[ys,xs,2]
    o=(phi*w*B).sum()/max((phi*w).sum(),1e-6); i=((1-phi)*w*B).sum()/max(((1-phi)*w).sum(),1e-6)
    return o-i
def load_f(n): return load(f'{S}/{SRC}/k1_fixed.png' if n=='k1' else f'{S}/{SRC}/f/{n}.png')
os.makedirs(f'{S}/{DST}/f',exist_ok=True)
res={}
for n in path:
    a=load_f(n)
    if n in TARGET:
        for side in 'LR':
            ys,xs,phi,dtv=info(a,side)
            for it in range(4):
                g=gap(a,ys,xs,phi,dtv); d=TARGET[n]-g
                a[ys,xs]+= (d*phi*np.clip(dtv/3.0,0,1))[:,None]*VEC[None,:]
    res[n]=[gap(a,*info(a,s)) for s in 'LR']
    Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(f'{S}/{DST}/k1_fixed.png' if n=='k1' else f'{S}/{DST}/f/{n}.png')
# every other frame is copied unchanged from the previous stage
for fn in os.listdir(f'{S}/{SRC}/f'):
    nm=fn[:-4]
    if nm not in path: shutil.copy(f'{S}/{SRC}/f/{fn}',f'{S}/{DST}/f/{fn}')
for r_,f_ in (('r23e','23e'),('r23d','23d'),('r23b','23b'),('r12d','12d'),('r12a','12a')):
    shutil.copy(f'{S}/{DST}/f/{f_}.png',f'{S}/{DST}/f/{r_}.png')
print('pale-outer-edge strength (L, R):')
for n in path: print(f'  {n:4s} {res[n][0]:6.1f} {res[n][1]:6.1f}')
