import numpy as np, cv2
from PIL import Image
H=W=800
yy,xx=np.mgrid[0:H,0:W]
LX,RX=246,552
def load(path): return np.asarray(Image.open(path).convert('RGB')).astype(np.float32)
def arm_mask(a,side):
    # non-white pixels outside the torso columns, above the legs
    nw=(a.min(2)<246)
    m=nw&(yy<470)
    m&=(xx<LX) if side=='L' else (xx>=RX)
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    # keep component touching the torso edge
    n,lab,stats,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    keep=np.zeros_like(m)
    edge=(LX-6,LX) if side=='L' else (RX,RX+6)
    for c in range(1,n):
        r=lab==c
        if r[:, edge[0]:edge[1]].any() and stats[c,cv2.CC_STAT_AREA]>200: keep|=r.astype(np.uint8)
    return keep.astype(bool)
def geodesic(mask,side):
    m=mask.astype(np.uint8)
    seed=np.zeros_like(m)
    x0,x1=(LX-5,LX) if side=='L' else (RX,RX+5)
    seed[:340,x0:x1]=m[:340,x0:x1]
    dist=np.full((H,W),-1,np.int32); dist[seed>0]=0
    cur=seed.copy(); step=0
    kc=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3)); k1=np.ones((3,3),np.uint8)
    while True:
        step+=1
        nx=cv2.dilate(cur,kc if step%2 else k1)&m
        new=(nx>0)&(dist<0)
        if not new.any() or step>1500: break
        dist[new]=step; cur=nx
    return dist

def texture(a,side,NS=30,NT=5):
    """colour of the arm in (arclength fraction s, cross position t) bins. t=-1 outer/top edge .. +1 inner/bottom edge (consistent side)."""
    m=arm_mask(a,side); d=geodesic(m,side); L=max(d.max(),1)
    ys,xs=np.nonzero(m&(d>=0))
    dd=d[ys,xs]
    # centreline by slice mean
    nsl=int(L)+1
    cxm=np.zeros(nsl); cym=np.zeros(nsl); cnt=np.zeros(nsl)
    np.add.at(cxm,dd,xs); np.add.at(cym,dd,ys); np.add.at(cnt,dd,1)
    ok=cnt>0; cxm[ok]/=cnt[ok]; cym[ok]/=cnt[ok]
    idx=np.arange(nsl)
    cxm=np.interp(idx,idx[ok],cxm[ok]); cym=np.interp(idx,idx[ok],cym[ok])
    k=cv2.getGaussianKernel(15,4).ravel()
    cxs=np.convolve(np.pad(cxm,7,mode='edge'),k,'valid'); cys=np.convolve(np.pad(cym,7,mode='edge'),k,'valid')
    tx=np.gradient(cxs); ty=np.gradient(cys); nrm=np.hypot(tx,ty)+1e-6; tx/=nrm; ty/=nrm
    # normal = tangent rotated +90deg (screen coords)
    nx,ny=-ty,tx
    px=(xs-cxs[dd])*nx[dd]+(ys-cys[dd])*ny[dd]
    # half-width per slice
    hw=np.zeros(nsl)
    np.maximum.at(hw,dd,np.abs(px)); hw=np.maximum(hw,1)
    t=np.clip(px/hw[dd],-1,1)
    s=np.clip(dd/L,0,1)
    sb=np.minimum((s*NS).astype(int),NS-1); tb=np.minimum(((t+1)/2*NT).astype(int),NT-1)
    T=np.full((NS,NT,3),np.nan,np.float32)
    cols=a[ys,xs]
    for i in range(NS):
        for j in range(NT):
            sel=(sb==i)&(tb==j)
            if sel.sum()>=4: T[i,j]=cols[sel].mean(0)
    return T
