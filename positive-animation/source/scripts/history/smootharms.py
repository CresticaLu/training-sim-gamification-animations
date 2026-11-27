import sys, os
S=sys.argv[1]; SIG=float(sys.argv[2]); sys.path.insert(0,S)
from armlib import *
import numpy as np, cv2
NS,NT=30,7
def coords(a,side):
    m=arm_mask(a,side); d=geodesic(m,side); L=max(d.max(),1)
    dt=cv2.distanceTransform(m.astype(np.uint8),cv2.DIST_L2,3)
    ys,xs=np.nonzero(m&(d>=0)); dd=d[ys,xs]
    nsl=int(L)+1
    cxm=np.zeros(nsl); cym=np.zeros(nsl); cnt=np.zeros(nsl)
    np.add.at(cxm,dd,xs); np.add.at(cym,dd,ys); np.add.at(cnt,dd,1)
    ok=cnt>0; cxm[ok]/=cnt[ok]; cym[ok]/=cnt[ok]; idx=np.arange(nsl)
    cxm=np.interp(idx,idx[ok],cxm[ok]); cym=np.interp(idx,idx[ok],cym[ok])
    k=cv2.getGaussianKernel(15,4).ravel()
    cxs=np.convolve(np.pad(cxm,7,mode='edge'),k,'valid'); cys=np.convolve(np.pad(cym,7,mode='edge'),k,'valid')
    tx=np.gradient(cxs); ty=np.gradient(cys); nrm=np.hypot(tx,ty)+1e-6; tx/=nrm; ty/=nrm
    nx,ny=-ty,tx
    px=(xs-cxs[dd])*nx[dd]+(ys-cys[dd])*ny[dd]
    hw=np.zeros(nsl); np.maximum.at(hw,dd,np.abs(px)); hw=np.maximum(hw,1)
    t=np.clip(px/hw[dd],-1,1); s=np.clip(dd/L,0,1)
    return ys,xs,s,t,dt[ys,xs]
def tex(a,ys,xs,s,t):
    cs=np.clip(s*NS-0.5,0,NS-1); ct=np.clip((t+1)/2*NT-0.5,0,NT-1)
    sb=np.minimum((s*NS).astype(int),NS-1); tb=np.minimum(((t+1)/2*NT).astype(int),NT-1)
    T=np.full((NS,NT,3),np.nan,np.float32); cols=a[ys,xs]
    for i in range(NS):
        for j in range(NT):
            sel=(sb==i)&(tb==j)
            if sel.sum()>=4: T[i,j]=cols[sel].mean(0)
    # fill gaps: along t then along s
    for i in range(NS):
        ok=~np.isnan(T[i,:,0])
        if ok.any():
            for c in range(3): T[i,:,c]=np.interp(np.arange(NT),np.arange(NT)[ok],T[i,ok,c])
    okr=~np.isnan(T[:,0,0])
    for j in range(NT):
        for c in range(3): T[:,j,c]=np.interp(np.arange(NS),np.arange(NS)[okr],T[okr,j,c])
    T=cv2.GaussianBlur(T,(0,0),sigmaX=0.8,sigmaY=0.8,borderType=cv2.BORDER_REPLICATE)
    return T
def sample(D,s,t):
    cs=np.clip(s*NS-0.5,0,NS-1); ct=np.clip((t+1)/2*NT-0.5,0,NT-1)
    i0=np.floor(cs).astype(int).clip(0,NS-2); j0=np.floor(ct).astype(int).clip(0,NT-2)
    fs=(cs-i0)[:,None]; ft=(ct-j0)[:,None]
    return (D[i0,j0]*(1-fs)*(1-ft)+D[i0+1,j0]*fs*(1-ft)+D[i0,j0+1]*(1-fs)*ft+D[i0+1,j0+1]*fs*ft)
path=['k1','12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9']
imgs=[load(f'{S}/fig5/k1_fixed.png')]+[load(f'{S}/fig5/f/{n}.png') for n in path[1:]]
out=[a.copy() for a in imgs]
def gk(sig):
    r=int(np.ceil(sig*3)); x=np.arange(-r,r+1); k=np.exp(-x**2/(2*sig**2)); return k/k.sum()
k=gk(SIG); r=len(k)//2
for side in 'LR':
    C=[coords(a,side) for a in imgs]
    TX=np.stack([tex(a,*c[:4]) for a,c in zip(imgs,C)])      # F,NS,NT,3
    pad=np.concatenate([np.repeat(TX[:1],r,0),TX,np.repeat(TX[-1:],r,0)])
    TF=np.stack([(pad[i:i+len(k)]*k[:,None,None,None]).sum(0) for i in range(len(TX))])
    TF[0]=TX[0]; TF[-1]=TX[-1]
    for f,(a,c) in enumerate(zip(imgs,C)):
        ys,xs,s,t,dtv=c
        dmap=sample(TF[f]-TX[f],s,t)
        w=np.clip(dtv/3.0,0,1)[:,None]
        out[f][ys,xs]+=dmap*w
os.makedirs(f'{S}/fig6/f',exist_ok=True)
for n,a in zip(path,out):
    a=np.clip(a,0,255).astype(np.uint8)
    Image.fromarray(a).save(f'{S}/fig6/k1_fixed.png' if n=='k1' else f'{S}/fig6/f/{n}.png')
# frames not on the path: returns are copies of forward frames; waves 10-12 follow w9
import shutil
for r_,f_ in (('r23e','23e'),('r23d','23d'),('r23b','23b'),('r12d','12d'),('r12a','12a')):
    shutil.copy(f'{S}/fig6/f/{f_}.png',f'{S}/fig6/f/{r_}.png')
for n in ['w10','w11','w12']:
    shutil.copy(f'{S}/fig5/f/{n}.png',f'{S}/fig6/f/{n}.png')
# measure again
imgs2=[load(f'{S}/fig6/k1_fixed.png')]+[load(f'{S}/fig6/f/{n}.png') for n in path[1:]]
for side in 'LR':
    T2=[]
    for a in imgs2:
        c=coords(a,side); T2.append(tex(a,*c[:4]))
    row=[]
    for i in range(len(path)-1):
        d=np.abs(T2[i+1]-T2[i]).mean(); row.append(round(float(d),1))
    print(side,'mean change between consecutive frames (k1->12a ... 23e->w9):',row)
