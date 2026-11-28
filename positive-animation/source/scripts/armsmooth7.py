import sys, os, shutil
S=sys.argv[1]; SIG=float(sys.argv[2]); sys.path.insert(0,S)
from armlib import *
import numpy as np, cv2
NS,NT=120,15
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
F={n:load(f'{S}/fig4/f/{n}.png') for n in names}
K1=load(f'{S}/fig/k1.png')
# --- legs from the rest frame (same as before)
cx,cy,R=398.5,345.5,154.5
dist=np.sqrt((xx-cx)**2+(yy-cy)**2)
reg=((yy>=446)&(xx>=250)&(xx<=550)).astype(np.float32)
wL=(reg*np.clip((dist-(R-6))/4.0,0,1)*np.clip((yy-446)/8.0,0,1))[...,None]
for n in names: F[n]=F[n]*(1-wL)+K1*wL
def mblur(v,valid,sig):
    num=cv2.GaussianBlur((v*valid).astype(np.float32),(0,0),sig); den=cv2.GaussianBlur(valid.astype(np.float32),(0,0),sig)
    return num/np.maximum(den,1e-4)
def coords(a,side):
    m=arm_mask(a,side); d=geodesic(m,side)
    valid=m&(d>=0)
    dt=cv2.distanceTransform(valid.astype(np.uint8),cv2.DIST_L2,3)
    ds=mblur(d.astype(np.float32),valid,4.0)
    ys,xs=np.nonzero(valid)
    L=max(np.percentile(ds[valid],99.8),1.0)
    s=np.clip(ds[ys,xs]/L,0,1)
    dd=d[ys,xs]; nsl=int(d.max())+1
    cxm=np.zeros(nsl); cym=np.zeros(nsl); cnt=np.zeros(nsl)
    np.add.at(cxm,dd,xs); np.add.at(cym,dd,ys); np.add.at(cnt,dd,1)
    ok=cnt>0; cxm[ok]/=cnt[ok]; cym[ok]/=cnt[ok]; idx=np.arange(nsl)
    cxm=np.interp(idx,idx[ok],cxm[ok]); cym=np.interp(idx,idx[ok],cym[ok])
    k=cv2.getGaussianKernel(21,5).ravel()
    cxs=np.convolve(np.pad(cxm,10,mode='edge'),k,'valid'); cys=np.convolve(np.pad(cym,10,mode='edge'),k,'valid')
    tx=np.gradient(cxs); ty=np.gradient(cys); nrm=np.hypot(tx,ty)+1e-6; tx/=nrm; ty/=nrm
    nx,ny=-ty,tx
    px=(xs-cxs[dd])*nx[dd]+(ys-cys[dd])*ny[dd]
    hw=np.zeros(nsl); np.maximum.at(hw,dd,np.abs(px)); hw=np.convolve(np.pad(np.maximum(hw,1),10,mode='edge'),k,'valid')
    t=np.clip(px/np.maximum(hw[dd],1),-1,1)
    tim=np.zeros((H,W),np.float32); tim[ys,xs]=t
    ts=mblur(tim,valid,2.5)[ys,xs]
    return ys,xs,s,ts,dt[ys,xs]
def tex(a,ys,xs,s,t,dtv):
    cs=s*(NS-1); ct=(t+1)/2*(NT-1)
    i0=np.floor(cs).astype(int).clip(0,NS-2); j0=np.floor(ct).astype(int).clip(0,NT-2); fs=cs-i0; ft=ct-j0
    w0=np.clip(dtv/3.0,0.05,1.0); cols=a[ys,xs]
    num=np.zeros((NS,NT,3),np.float32); den=np.zeros((NS,NT),np.float32)
    for di,dj,ww in ((0,0,(1-fs)*(1-ft)),(1,0,fs*(1-ft)),(0,1,(1-fs)*ft),(1,1,fs*ft)):
        wgt=ww*w0
        np.add.at(den,(i0+di,j0+dj),wgt)
        for c in range(3): np.add.at(num[...,c],(i0+di,j0+dj),wgt*cols[:,c])
    def nb(sx,sy):
        n=np.stack([cv2.GaussianBlur(num[...,c],(0,0),sigmaX=sx,sigmaY=sy,borderType=cv2.BORDER_REPLICATE) for c in range(3)],-1)
        d=cv2.GaussianBlur(den,(0,0),sigmaX=sx,sigmaY=sy,borderType=cv2.BORDER_REPLICATE)
        return n/np.maximum(d,1e-6)[...,None], d
    T,dn=nb(2.0,5.0); Tb,_=nb(5.0,16.0)
    return np.where((dn>0.4)[...,None],T,Tb)
def sample(D,s,t):
    cs=(s*(NS-1)).astype(np.float32); ct=((t+1)/2*(NT-1)).astype(np.float32)
    return cv2.remap(D.astype(np.float32),ct[None,:],cs[None,:],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[0]
def smooth_delta(d,ys,xs,sig=11.0):
    valid=np.zeros((H,W),bool); valid[ys,xs]=True
    D=np.zeros((H,W,3),np.float32); D[ys,xs]=d
    Ds=np.stack([mblur(D[...,c],valid,sig) for c in range(3)],-1)
    return Ds[ys,xs]
path=['k1','12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9']
imgs=[K1]+[F[n] for n in path[1:]]
out=[a.copy() for a in imgs]
def gk(sig):
    r=int(np.ceil(sig*3)); x=np.arange(-r,r+1); k=np.exp(-x**2/(2*sig**2)); return k/k.sum()
k=gk(SIG); r=len(k)//2
for side in 'LR':
    C=[coords(a,side) for a in imgs]
    TX=np.stack([tex(a,*c[:2],*c[2:]) if False else tex(a,c[0],c[1],c[2],c[3],c[4]) for a,c in zip(imgs,C)])
    # target textures: glide from the rest-frame shading to the "dark arc" shading over the first five poses,
    # then keep the remaining poses on their own (lightly smoothed) shading
    Tref=(TX[3]+TX[4]+TX[5])/3.0                       # 12c,12d,12e share the stretched-arc look
    wts=[0.0,0.12,0.30,0.55,0.80,1.0]                  # k1,12a,12b,12c,12d,12e
    TF=TX.copy()
    for i,wv in enumerate(wts):
        TF[i]=(1-wv)*TX[0]+wv*Tref
    tail=np.concatenate([Tref[None],TX[6:]])           # 12e (fixed) ... w9 (fixed)
    k2=gk(1.3); r2=len(k2)//2
    padt=np.concatenate([np.repeat(tail[:1],r2,0),tail,np.repeat(tail[-1:],r2,0)])
    tf=np.stack([(padt[i:i+len(k2)]*k2[:,None,None,None]).sum(0) for i in range(len(tail))])
    tf[0]=tail[0]; tf[-1]=tail[-1]
    TF[6:]=tf[1:]
    for f,(a,c) in enumerate(zip(imgs,C)):
        ys,xs,s,t,dtv=c
        w=np.clip(dtv/3.0,0,1)[:,None]
        if 1<=f<=5:      # early poses: remove render streaks with an in-arm blur (keeps the edge band), then glide the shading
            valid=np.zeros((H,W),bool); valid[ys,xs]=True
            blur=np.stack([mblur(out[f][...,c],valid,2.5) for c in range(3)],-1)
            wr=np.clip((dtv-5.0)/4.0,0,1)[:,None]
            own=out[f][ys,xs]; mixed=own*(1-wr)+blur[ys,xs]*wr
            dmap=smooth_delta(sample(TF[f]-TX[f],s,t),ys,xs)
            out[f][ys,xs]=mixed+dmap*w
        else:
            dmap=smooth_delta(sample(TF[f]-TX[f],s,t),ys,xs)
            out[f][ys,xs]+=dmap*w
os.makedirs(f'{S}/fig13/f',exist_ok=True)
for n,a in zip(path,out):
    a=np.clip(a,0,255).astype(np.uint8)
    Image.fromarray(a).save(f'{S}/fig13/k1_fixed.png' if n=='k1' else f'{S}/fig13/f/{n}.png')
for r_,f_ in (('r23e','23e'),('r23d','23d'),('r23b','23b'),('r12d','12d'),('r12a','12a')):
    shutil.copy(f'{S}/fig13/f/{f_}.png',f'{S}/fig13/f/{r_}.png')
for n in ['w10','w11','w12']:
    Image.fromarray(np.clip(F[n],0,255).astype(np.uint8)).save(f'{S}/fig13/f/{n}.png')
# consecutive change, measured with the same smooth coordinates
imgs2=[load(f'{S}/fig13/k1_fixed.png')]+[load(f'{S}/fig13/f/{n}.png') for n in path[1:]]
for side in 'LR':
    T2=[]
    for a in imgs2:
        c=coords(a,side); T2.append(tex(a,c[0],c[1],c[2],c[3],c[4]))
    print(side,[round(float(np.abs(T2[i+1]-T2[i]).mean()),2) for i in range(len(path)-1)])
imgs0=[K1]+[F[n] for n in path[1:]]
for side in 'LR':
    T0=[]
    for a in imgs0:
        c=coords(a,side); T0.append(tex(a,c[0],c[1],c[2],c[3],c[4]))
    print(side,'(before)',[round(float(np.abs(T0[i+1]-T0[i]).mean()),2) for i in range(len(path)-1)])
