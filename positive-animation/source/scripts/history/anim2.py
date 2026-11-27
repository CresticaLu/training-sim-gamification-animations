import numpy as np, cv2, math, sys, os
from PIL import Image, ImageFilter, ImageDraw
S=sys.argv[1]
def load(n):
    a=cv2.cvtColor(cv2.imread(f"{S}/src2/{n}"),cv2.COLOR_BGR2RGB).astype(np.float32)
    al=np.clip((255-a[...,2])/125,0,1)
    rgb=np.clip(np.where(al[...,None]>0.02,(a-255*(1-al[...,None]))/np.maximum(al[...,None],0.02),a),0,255)
    return rgb,al
K=[load(f"k{i}.png") for i in (1,2,3)]
H,W=K[0][1].shape
yy,xx=np.mgrid[0:H,0:W]
LX,RX=247,553
PIV={'L':(252.,243.),'R':(548.,243.)}
# ---- body (from k3), arms cut, face features removed
rgb3,al3=K[2]
body_al=al3.copy(); body_al[:, :LX]=0; body_al[:, RX:]=0
body_rgb=rgb3.copy()
fb=(300,120,500,310)
def feats(i):
    rgb,al=K[i]
    crop=np.clip(rgb[fb[1]:fb[3],fb[0]:fb[2]],0,255).astype(np.uint8)
    # composite on white for fair compare
    pix=rgb[fb[1]:fb[3],fb[0]:fb[2]]*al[fb[1]:fb[3],fb[0]:fb[2],None]+255*(1-al[fb[1]:fb[3],fb[0]:fb[2],None])
    med=np.asarray(Image.fromarray(pix.astype(np.uint8)).filter(ImageFilter.MedianFilter(51))).astype(np.float32)
    med[:164-fb[1]]=255
    d=np.sqrt(((pix-med)**2).sum(-1))
    a=np.clip((d-12)/60,0,1)
    full=np.zeros((H,W),np.float32); full[fb[1]:fb[3],fb[0]:fb[2]]=a
    col=np.zeros((H,W,3),np.float32); col[fb[1]:fb[3],fb[0]:fb[2]]=np.clip(med+(pix-med)/np.maximum(a[...,None],0.05),0,255)
    return full,col,d,med
FE=[feats(i) for i in range(3)]
# clean body face using k3 features
d3,med3=FE[2][2],FE[2][3]
m=cv2.GaussianBlur(cv2.dilate((d3>12).astype(np.uint8),np.ones((9,9),np.uint8)).astype(np.float32),(0,0),2)
reg=body_rgb[fb[1]:fb[3],fb[0]:fb[2]]
body_rgb[fb[1]:fb[3],fb[0]:fb[2]]=reg*(1-m[...,None])+med3*m[...,None]
body_al[:165,fb[0]:fb[2]]=0
# feature classes (brow orange vs dark)
def split(i):
    rgb,al=K[i]
    pix=rgb*al[...,None]+255*(1-al[...,None])
    G=np.full((H,W),255,np.float32); G[fb[1]:fb[3],fb[0]:fb[2]]=pix[fb[1]:fb[3],fb[0]:fb[2],1]
    core=G<150
    cls=np.where(G>110,2,1)*core
    inv=(~core).astype(np.uint8)
    dist,idx=cv2.distanceTransformWithLabels(inv,cv2.DIST_L2,3,labelType=cv2.DIST_LABEL_PIXEL)
    lut=np.zeros(idx.max()+1,np.int32); lut[idx[core]]=cls[core]
    full=lut[idx]
    brow=np.clip((192-G)/(192-128),0,1)*(full==2)
    dark=np.clip((192-G)/(192-92),0,1)*(full==1)
    # features only near cores
    near=cv2.dilate(core.astype(np.uint8),np.ones((9,9),np.uint8)).astype(bool)
    return (brow*near).astype(np.float32),(dark*near).astype(np.float32)
FS=[split(i) for i in range(3)]
BROW=np.array([190,128,57],np.float32); DARK=np.array([144,91,35],np.float32)
# ---- arm masks
core=cv2.dilate((body_al>0.1).astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
core[:, :LX]=False; core[:, RX:]=False  # core only inside body columns...
bodyfull=(al3>0.1)&~((xx<LX)|(xx>=RX))
bodyfull=cv2.dilate(bodyfull.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
def arm_mask(i,side):
    al=K[i][1]; m=(al>0.05)&~bodyfull&(yy<470)
    m&=(xx<400) if side=='L' else (xx>=400)
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8)).astype(bool)
    return al*m
def extend_col(i,mask):
    rgb=K[i][0]; valid=(mask>0.5)
    inv=(~valid).astype(np.uint8)
    dist,lab=cv2.distanceTransformWithLabels(inv,cv2.DIST_L2,3,labelType=cv2.DIST_LABEL_PIXEL)
    ys,xs=np.nonzero(valid); lut=np.zeros((lab.max()+1,2),int)
    # label -> a pixel coordinate of that label
    lab_valid=lab[valid]; lut[lab_valid,0]=ys; lut[lab_valid,1]=xs
    return rgb[lut[lab,0],lut[lab,1]]
ARM={}
for i in range(3):
    for s in 'LR':
        mk=arm_mask(i,s); ARM[(i,s)]=(mk,extend_col(i,mk))
def rot(img,deg,piv,interp=cv2.INTER_LINEAR):
    M=cv2.getRotationMatrix2D(piv,deg,1.0)
    return cv2.warpAffine(img,M,(W,H),flags=interp,borderMode=cv2.BORDER_REPLICATE if img.ndim==3 else cv2.BORDER_CONSTANT)
def iou(a,b):
    a=a>0.5;b=b>0.5; return (a&b).sum()/max((a|b).sum(),1)
ANG={}
for (p,q) in ((0,1),(1,2)):
    for s in 'LR':
        best=max(range(-170,171,2),key=lambda th:iou(rot(ARM[(p,s)][0],th,PIV[s]),ARM[(q,s)][0]))
        ANG[(p,q,s)]=best
print("angles",ANG)
def sdf(m):
    b=(m>0.5).astype(np.uint8)
    if b.sum()==0: return np.full((H,W),-60,np.float32)
    di=cv2.distanceTransform(b,cv2.DIST_L2,5); do=cv2.distanceTransform(1-b,cv2.DIST_L2,5)
    return (di-do).astype(np.float32)
def sdf_lerp(a,b,t):
    s=(1-t)*sdf(a)+t*sdf(b)
    return np.clip(0.5+s,0,1)
def over(dst_rgb,dst_a,src_rgb,src_a):
    oa=src_a+dst_a*(1-src_a)
    orgb=(src_rgb*src_a[...,None]+dst_rgb*(dst_a*(1-src_a))[...,None])/np.maximum(oa,1e-4)[...,None]
    return orgb,oa
def circle(piv,r,sc=1):
    m=np.zeros((H,W),np.float32); cv2.circle(m,(int(piv[0]),int(piv[1])),r,1.0,-1,cv2.LINE_AA); return m
def ease(x): x=min(max(x,0),1); return x*x*(3-2*x)
# cap over body for k2-left arm
diff=np.abs(K[1][0]*K[1][1][...,None]-K[0][0]*K[0][1][...,None]).sum(-1)
cap_m=((diff>40)&(xx>=LX-5)&(xx<290)&(yy>195)&(yy<295)&(bodyfull|(xx<LX+6))).astype(np.float32)
cap_m=cv2.GaussianBlur(cap_m,(0,0),1)
def compose(pose):
    """pose: dict arms:{L:(mask,col),R:...}, feat:(brow,dark), cap:w"""
    rgb=np.zeros((H,W,3),np.float32); al=np.zeros((H,W),np.float32)
    for s in 'LR':
        mk,col=pose['arms'][s]
        # joint cap
        cp=circle(PIV[s],28)
        rgb,al=over(rgb,al,col,np.maximum(mk,0)*1.0)
        rgb,al=over(rgb,al,col,cp*pose['capon'][s])
    rgb,al=over(rgb,al,body_rgb,body_al)
    rgb,al=over(rgb,al,np.broadcast_to(BROW,(H,W,3)),pose['feat'][0])
    rgb,al=over(rgb,al,np.broadcast_to(DARK,(H,W,3)),pose['feat'][1])
    if pose.get('cap',0)>0.01:
        rgb,al=over(rgb,al,K[1][0],cap_m*pose['cap']*K[1][1])
    return rgb,al

N=48
def centerline(mask,ext,side):
    m=(mask>0.5).astype(np.uint8)
    x0,x1=(LX-4,LX) if side=='L' else (RX,RX+4)
    seed=np.zeros_like(m); seed[:300,x0:x1]=m[:300,x0:x1]
    dist=np.full((H,W),-1,np.int32); dist[seed>0]=0
    cur=seed.copy(); step=0; k1=np.ones((3,3),np.uint8); kc=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    while True:
        step+=1
        nx=cv2.dilate(cur,kc if step%2 else k1)&m
        new=(nx>0)&(dist<0)
        if not new.any(): break
        dist[new]=step; cur=nx
        if step>1200: break
    dt=cv2.distanceTransform(m,cv2.DIST_L2,5)
    pts=[];th=[]
    for d in range(0,dist.max()+1):
        ys,xs=np.nonzero(dist==d)
        if len(ys)==0: continue
        pts.append((xs.mean(),ys.mean())); th.append(2*dt[ys,xs].max())
    pts=np.array(pts,np.float32); th=np.array(th,np.float32)
    # smooth
    def sm(v):
        k=cv2.getGaussianKernel(15,4).ravel()
        pad=np.concatenate([np.repeat(v[:1],7,0),v,np.repeat(v[-1:],7,0)])
        return np.stack([np.convolve(pad[:,j],k,'valid') for j in range(v.shape[1])],1) if v.ndim==2 else np.convolve(pad,k,'valid')
    pts=sm(pts); th=sm(th)
    seg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    u=np.linspace(0,seg[-1],N)
    P=np.stack([np.interp(u,seg,pts[:,0]),np.interp(u,seg,pts[:,1])],1)
    T=np.interp(u,seg,th)
    C=np.array([ext[int(np.clip(y,0,H-1)),int(np.clip(x,0,W-1))] for x,y in P],np.float32)
    # smooth colour along the arm
    C=sm(C)
    return P,T,C
CL={}
for i in range(3):
    for sd in 'LR':
        mk,ext=ARM[(i,sd)]; CL[(i,sd)]=centerline(mk,ext,sd)
def to_param(P):
    d=np.diff(P,axis=0); L=np.linalg.norm(d,axis=1); A=np.unwrap(np.arctan2(d[:,1],d[:,0]))
    return P[0].copy(),L,A
def from_param(p0,L,A):
    P=[p0]
    for l,a in zip(L,A): P.append(P[-1]+l*np.array([math.cos(a),math.sin(a)]))
    return np.array(P,np.float32)
SS=2
def render_tube(P,T,C):
    # extend root 30px into body
    d=P[0]-P[1]; d/=np.linalg.norm(d)+1e-6
    P=np.vstack([P[0]+d*30,P]); T=np.r_[T[0],T]; C=np.vstack([C[0],C])
    seg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    M=np.zeros((H*SS,W*SS),np.uint8); Cc=np.zeros((H*SS,W*SS,3),np.uint8)
    n=int(seg[-1]/1.0)+1
    for u in np.linspace(0,seg[-1],n):
        x=np.interp(u,seg,P[:,0]);y=np.interp(u,seg,P[:,1]);r=np.interp(u,seg,T)/2
        col=tuple(int(np.interp(u,seg,C[:,j])) for j in range(3))
        c=(int(round(x*SS)),int(round(y*SS)))
        cv2.circle(M,c,max(1,int(round(r*SS))),255,-1)
        cv2.circle(Cc,c,max(1,int(round(r*SS))),col,-1)
    m=cv2.resize(M,(W,H),interpolation=cv2.INTER_AREA).astype(np.float32)/255
    c=cv2.resize(Cc,(W,H),interpolation=cv2.INTER_AREA).astype(np.float32)/np.maximum(m[...,None],1e-3) if False else None
    Cs=cv2.resize(Cc.astype(np.float32),(W,H),interpolation=cv2.INTER_AREA)
    # un-premultiply (colour drawn only inside shape)
    mm=cv2.resize((M>0).astype(np.float32),(W,H),interpolation=cv2.INTER_AREA)
    col=Cs/np.maximum(mm[...,None],1e-3)
    return m,col
def ease_(x): return ease(x)
def pair_pose(p,q,u):
    arms={};capon={}
    for s in 'LR':
        P0,T0,C0=CL[(p,s)]; P1,T1,C1=CL[(q,s)]
        a0,L0,A0=to_param(P0); a1,L1,A1=to_param(P1)
        # unwrap A1 relative to A0
        A1=A1+2*math.pi*np.round((A0.mean()-A1.mean())/(2*math.pi))
        pp=(1-u)*a0+u*a1; LL=(1-u)*L0+u*L1; AA=(1-u)*A0+u*A1
        P=from_param(pp,LL,AA); T=(1-u)*T0+u*T1; C=(1-u)*C0+u*C1
        mk,col=render_tube(P,T,C)
        if p!=q:
            wp=1-ease(u/0.07); wq=ease((u-0.93)/0.07)
            for wgt,(sm_,sc_) in ((wp,ARM[(p,s)]),(wq,ARM[(q,s)])):
                if wgt>0.003:
                    nm=(1-wgt)*mk+wgt*sm_
                    col=((1-wgt)*mk[...,None]*col+wgt*sm_[...,None]*sc_)/np.maximum(nm[...,None],1e-3)
                    mk=nm
        else:
            mk,col=ARM[(p,s)]
        arms[s]=(mk,col); capon[s]=0.0
    br=sdf_lerp(FS[p][0],FS[q][0],u); dk=sdf_lerp(FS[p][1],FS[q][1],u)
    capw=0
    if p==1: capw=max(0,1-u*2.5)
    if q==1: capw=max(0,1-(1-u)*2.5)
    return dict(arms=arms,feat=(br,dk),capon=capon,cap=capw)
def keypose(i): return pair_pose(i,i,0.0)
def wave_pose(angdeg):
    arms={};capon={}
    for s in 'LR':
        mk,col=ARM[(2,s)]; a=angdeg if s=='L' else -angdeg
        arms[s]=(rot(mk,a,PIV[s]),rot(col,a,PIV[s])); capon[s]=0.0
    return dict(arms=arms,feat=(FS[2][0],FS[2][1]),capon=capon,cap=0)
# ---- timeline
FPS=30;DUR=4.0
J=[(1.15,0.65),(1.8,0.65)]
JEND=J[-1][0]+J[-1][1]
GROUND=683
def state(t):
    if t<0.35: return keypose(0)
    if t<0.65: return pair_pose(0,1,ease((t-0.35)/0.3))
    if t<0.95: return pair_pose(1,2,ease((t-0.65)/0.3))
    if t<JEND+0.25:
        env=ease((t-1.2)/0.1)*(1-ease((t-JEND-0.0)/0.2))
        ang=env*26*math.sin(2*math.pi*4.0*(t-1.2))
        return wave_pose(ang)
    if t<2.95: return pair_pose(1,2,1-ease((t-(JEND+0.25))/0.3))
    if t<3.25: return pair_pose(0,1,1-ease((t-2.95)/0.3))
    return keypose(0)
def body_motion(t):
    dy=0;sx=sy=1
    if 0.95<=t<1.15:
        k=math.sin(math.pi*(t-0.95)/0.2); sy=1-0.07*k; sx=1+0.05*k
    for st,ln in J:
        if st<=t<st+ln:
            u=(t-st)/ln; dy=-68*4*u*(1-u); v=1-abs(2*u-1); sy=1+0.05*v; sx=1-0.03*v
            if u>0.85:
                k=math.sin(math.pi*(u-0.85)/0.15); sy=1-0.05*k; sx=1+0.04*k
    if JEND<=t<JEND+0.25:
        k=math.sin(math.pi*(t-JEND)/0.25)*math.exp(-(t-JEND)*4); sy=1-0.06*k; sx=1+0.04*k
    return dy,sx,sy
def frame(t):
    rgb,al=compose(state(t))
    L=Image.fromarray(np.dstack([np.clip(rgb,0,255),al*255]).astype(np.uint8),"RGBA")
    dy,sx,sy=body_motion(t)
    px,py=400,GROUND; a_=1/sx; e=1/sy
    L=L.transform((W,H),Image.AFFINE,(a_,0,px-px*a_,0,e,py-py*e-dy*e-28),resample=Image.BICUBIC)
    bg=Image.new("RGBA",(W,H),(255,255,255,255))
    h=-dy; k=1-min(h/120,1)*0.5
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(sh); rw=150*k; rh=10*k
    d.ellipse((400-rw,GROUND+34-rh,400+rw,GROUND+34+rh),fill=(150,120,60,int(46*k)))
    sh=sh.filter(ImageFilter.GaussianBlur(5)); bg.alpha_composite(sh); bg.alpha_composite(L)
    return bg.convert("RGB")
if __name__=="__main__":
    os.makedirs(f"{S}/frames2",exist_ok=True)
    n=int(FPS*DUR)
    for i in range(n): frame(i/FPS).save(f"{S}/frames2/{i:03d}.png")
    print(n)
