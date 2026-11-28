import sys; sys.path.insert(0,sys.argv[1])
from armlib import *
import numpy as np, cv2
S=sys.argv[1]
C0=np.array([0.831,0.631,0.298])*255; C1=np.array([0.851,0.749,0.380])*255; C2=np.array([0.882,0.808,0.518])*255
POS=np.array([0.087,0.712,1.0])
def grad(t):
    t=np.clip(t,0,1)[:,None]
    out=np.where(t<POS[0],C0,
        np.where(t<POS[1],C0+(C1-C0)*((t-POS[0])/(POS[1]-POS[0])),
                 C1+(C2-C1)*((t-POS[1])/(POS[2]-POS[1]))))
    return out
def model(p,xs,ys):
    cx,cy,la,lb,th=p; a=np.exp(la); b=np.exp(lb)
    c,s=np.cos(th),np.sin(th)
    u=((xs-cx)*c+(ys-cy)*s)/a; v=(-(xs-cx)*s+(ys-cy)*c)/b
    return grad(np.sqrt(u*u+v*v))
def interior_pts(a,side,nmax=5000):
    m=arm_mask(a,side); dt=cv2.distanceTransform(m.astype(np.uint8),cv2.DIST_L2,3)
    ys,xs=np.nonzero(m&(dt>=4))
    if len(ys)>nmax:
        idx=np.random.RandomState(1).choice(len(ys),nmax,replace=False); ys,xs=ys[idx],xs[idx]
    return xs.astype(float),ys.astype(float),a[ys.astype(int),xs.astype(int)]
def loss(p,xs,ys,cols): 
    return float(np.sqrt(((model(p,xs,ys)-cols)**2).mean()))
def fit(xs,ys,cols,init_list):
    best=None
    for p0 in init_list:
        p=np.array(p0,float); step=np.array([20,20,0.25,0.25,0.4]); f=loss(p,xs,ys,cols)
        for it in range(300):
            improved=False
            for k in range(5):
                for sgn in (1,-1):
                    q=p.copy(); q[k]+=sgn*step[k]; fq=loss(q,xs,ys,cols)
                    if fq<f: p,f=q,fq; improved=True
            if not improved:
                step*=0.6
                if step[0]<0.3: break
        if best is None or f<best[1]: best=(p,f)
    return best
if __name__=='__main__':
    frames={'k1':'fig/k1.png','12a':'fig4/f/12a.png','12b':'fig4/f/12b.png','12c':'fig4/f/12c.png','12d':'fig4/f/12d.png','12e':'fig4/f/12e.png',
            '23a':'fig4/f/23a.png','23c':'fig4/f/23c.png','23e':'fig4/f/23e.png','w9':'fig4/f/w9.png'}
    print('frame  side  rms   cx     cy    a     b    theta(deg)')
    for n,p in frames.items():
        a=load(f'{S}/{p}')
        for side in 'LR':
            xs,ys,cols=interior_pts(a,side)
            cxm,cym=xs.mean(),ys.mean()
            inits=[(cxm,cym,np.log(60),np.log(60),0),(246 if side=='L' else 552,235,np.log(100),np.log(100),0),(cxm,cym,np.log(120),np.log(60),0.8),(cxm,cym,np.log(120),np.log(60),-0.8)]
            pbest,f=fit(xs,ys,cols,inits)
            print(f'{n:5s}  {side}   {f:5.2f}  {pbest[0]:6.1f} {pbest[1]:6.1f} {np.exp(pbest[2]):6.1f} {np.exp(pbest[3]):6.1f} {np.degrees(pbest[4])%180:6.1f}')
