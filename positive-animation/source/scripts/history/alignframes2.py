import sys, os
S=sys.argv[1]
import numpy as np, cv2
from PIL import Image
H=W=800
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
ld=lambda p: np.asarray(Image.open(p).convert('RGB')).astype(np.float32)
K1=ld(f'{S}/fig13/k1_fixed.png')
LEV=190.0   # crossing level on the blue channel (white 255 -> gold ~120)
def cross(v):
    """sub-pixel position where profile v (along increasing index) first drops below LEV"""
    idx=np.where(v<LEV)[0]
    if len(idx)==0: return np.nan
    i=idx[0]
    if i==0: return 0.0
    return i-1+(v[i-1]-LEV)/(v[i-1]-v[i]+1e-6)
def measure(a):
    B=a[...,2]
    tops=[cross(B[:,x]) for x in list(range(262,290))+list(range(512,538))]
    T=float(np.nanmedian(tops))
    Ls=[];Rs=[]
    for y in range(172,346):
        l=cross(B[y,:400]); r=W-1-cross(B[y,::-1][:400])
        if 236<=l<=254: Ls.append(l)
        if 538<=r<=558: Rs.append(r)
    if len(Ls)<8 or len(Rs)<8: raise RuntimeError('not enough clean edge rows: %d %d'%(len(Ls),len(Rs)))
    return T,float(np.median(Ls)),float(np.median(Rs))
Tk,Lk,Rk=measure(K1); print('rest cup: top %.2f  left %.2f  right %.2f  width %.2f'%(Tk,Lk,Rk,Rk-Lk))
os.makedirs(f'{S}/fig13a/f',exist_ok=True)
for n in names:
    a=ld(f'{S}/fig13/f/{n}.png'); T,Lf,Rf=measure(a)
    s=(Rk-Lk)/(Rf-Lf); Cf=(Lf+Rf)/2; Ck=(Lk+Rk)/2
    # dst(k1 coords) -> src(frame coords)
    M=np.array([[1/s,0,Cf-Ck/s],[0,1/s,T-Tk/s]],np.float32)
    al=cv2.warpAffine(a,M,(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255))
    T2,L2,R2=measure(al)
    Image.fromarray(np.clip(al,0,255).astype(np.uint8)).save(f'{S}/fig13a/f/{n}.png')
    print(f'{n:5s} scale {s:.4f}  top {T:.2f}->{T2:.2f}  left {Lf:.2f}->{L2:.2f}  right {Rf:.2f}->{R2:.2f}')
