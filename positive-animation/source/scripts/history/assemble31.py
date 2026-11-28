import math, os, sys, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import imageio_ffmpeg
S=sys.argv[1]
names=['12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9','w10','w11','w12','r23e','r23d','r23b','r12d','r12a']
IM={n:Image.open(f"{S}/fig17/f/{n}.png").convert("RGB") for n in names}
IM['k1']=Image.open(f"{S}/fig17/k1.png").convert("RGB")
W,H=IM['k1'].size

# ---- gentle wave: the raised arms rotate a few degrees about the shoulders (real rotation, so no ghosting) ----
import sys; sys.path.insert(0,S)
import numpy as np, cv2
from armlib import arm_mask
SQUASH=0.5            # scale of ALL squash & stretch (1.0 = the previous amount)
WAVE_DEG=5.0          # peak rotation of each arm (the old flap was about 17 degrees)
WAVE_PERIOD=32        # frames per cycle = one flap per jump (the old flap did 4 per jump)
CUP_L,CUP_R=241,551   # arm pixels are only taken strictly outside the cup edge (243.6 / 547.8)
_w9=np.asarray(IM['w9']).astype(np.uint8)
_cols=np.arange(W)[None,:]
def _arm_layers():
    base=_w9.copy(); layers={}
    for side,piv in (('L',(250.0,248.0)),('R',(548.0,248.0))):
        m=arm_mask(_w9.astype(np.float32),side)
        m&=(_cols<=CUP_L) if side=='L' else (_cols>=CUP_R)
        m=cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
        m&=(_cols<=CUP_L+1) if side=='L' else (_cols>=CUP_R-1)
        spr=np.full_like(_w9,255); spr[m]=_w9[m]
        # carry the root under the cup so the arm stays attached while it moves
        if side=='L': spr[:,CUP_L+1:290]=spr[:,CUP_L:CUP_L+1]
        else:         spr[:,512:CUP_R]=spr[:,CUP_R:CUP_R+1]
        # remove the arm from the base picture, and REBUILD the clean cup edge (+ its soft rim) in the rows where the arm joined,
        # so nothing of the old arm is left behind when the arm slides up
        band=slice(232,252) if side=='L' else slice(540,560)
        rows=np.where(m[:, (CUP_L-3 if side=='L' else CUP_R):(CUP_L+2 if side=='L' else CUP_R+4)].any(1))[0]
        r0,r1=int(rows.min())-4,int(rows.max())+4
        top=base[r0-8,band].astype(np.float32); bot=base[r1+8,band].astype(np.float32)
        for y in range(r0,r1+1):
            f=(y-r0)/max(r1-r0,1); base[y,band]=np.clip(top*(1-f)+bot*f,0,255).astype(np.uint8)
        outside=m.copy(); outside[:,band]=False
        base[outside]=255
        layers[side]=(spr,piv)
    return base,layers
_BASE,_LAYERS=_arm_layers()
def _edge_model():
    # for the soft cup-edge pixels next to the arms: coverage A (0..1), cup colour C and shadow factor S, so they can be
    # blended OVER the arm (arm behind the cup) instead of over white
    model={}
    for side,cols,ref in (('L',slice(236,246),252),('R',slice(546,559),543)):
        p=_BASE[:,cols].astype(np.float32); cref=_BASE[:,ref].astype(np.float32)
        den=cref[:,0]-cref[:,2]; ok=den>20
        A=np.clip((p[...,0]-p[...,2])/np.where(ok,den,1.0)[:,None],0,1)*ok[:,None]
        bg=(p-A[...,None]*cref[:,None,:])/np.maximum(1-A,1e-3)[...,None]
        S_=np.ones_like(A)                                   # the cup's drop shadow only shows against white, never over the arm
        model[side]=(cols,A,cref,S_)
    return model
_EDGE=_edge_model()
def _blend_edges(out,rotated):
    for side in 'LR':
        cols,A,cref,S_=_EDGE[side]
        arm=rotated[side][:,cols].astype(np.float32)
        present=(arm.min(2)<250)&(A<0.98)
        blend=A[...,None]*cref[:,None,:]+(1-A[...,None])*(S_[...,None]*arm)
        seg=out[:,cols].astype(np.float32); seg[present]=blend[present]
        out[:,cols]=np.clip(seg,0,255).astype(np.uint8)
    return out
def wave_img(deg):
    out=_BASE.copy()
    for side,sgn in (('L',+1),('R',-1)):
        spr,piv=_LAYERS[side]
        M=cv2.getRotationMatrix2D(piv,sgn*deg,1.0)
        rot=cv2.warpAffine(spr,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255))
        bg=(out.min(2)>=252)                               # the arms sit behind the cup: only draw where it is still background
        take=bg&(rot.min(2)<255)
        out[take]=np.minimum(out[take],rot[take])
    return Image.fromarray(out)
FPS=60
DITHER=4.0            # ordered-dither strength (7.0 looked the same but cost ~20% more bytes)
GIF_PX=400            # GIF size (30 fps, one shared 255-colour palette, fixed ordered dither)
tl=[]
def add(n,dy=0,sx=1,sy=1,rep=1,face=None):
    for _ in range(rep): tl.append((n,dy,sx,sy,face))
# ---- no jumping: the arms go up twice --------------------------------------------------------------------------
F=['k1','12a','12b','12c','12d','12e','23a','23b','23c','23d','23e','w9']     # rest -> arms straight up
def glide(poses,D,mode='io'):
    """pick one pose per video frame along `poses`; 'io' = ease in and out, 'in' = slow start then speeding up"""
    out=[]
    for i in range(D):
        t=(i+1)/D
        sp=t*t*(3-2*t) if mode=='io' else 0.5*t**1.6+0.5*(t*t*(3-2*t))
        out.append(poses[int(round(sp*(len(poses)-1)))])
    return out
UP='w9'
add('k1',rep=8)                                   # short rest at the start of the loop
# raise + first pump as ONE continuous motion (no stop at the raised pose): rest -> arms up -> straight on up to the pump peak
ss=lambda t: t*t*(3-2*t)
D1=30; F1=0.80                                    # the first 80% of the (eased) motion is the journey to the raised pose, the rest is the extra reach
for i in range(D1):
    t=(i+1)/D1; p=ss(t)
    if p<=F1: add(F[int(round(p/F1*(len(F)-1)))])
    else:
        q=(p-F1)/(1-F1); L=1-(1-q)**2                # keeps the speed through the join, slows only as it reaches the peak
        add(('arms',round(L,4)),0,1-0.006*L,1+0.012*L,face=UP)
add(('arms',1.0),0,1-0.006,1+0.012,face=UP,rep=2)                      # top of the first pump
for i in range(15):                               # settle back to the raised pose
    t=(i+1)/15; L=1-ss(t); add(('arms',round(L,4)),0,1-0.006*L,1+0.012*L,face=UP)
add(UP,rep=2,face=UP)
# ---- two celebratory arm pumps: arms drop down-and-out a little, then snap back up -------------------------
# ---- two celebratory pumps: from the raised position the arms reach even higher, then settle back to raised ----
def pump(up=7,top=2,down=15,gap=2):
    ss=lambda t: t*t*(3-2*t)                      # smoothstep: starts and ends gently
    for i in range(up):                           # fast but smooth up: gentle start, quick middle, soft arrival at the top
        t=(i+1)/up; L=ss(t)
        add(('arms',round(L,4)),0,1-0.006*L,1+0.012*L,face=UP)
    for _ in range(top): add(('arms',1.0),0,1-0.006,1+0.012,face=UP)
    for i in range(down):                         # slower, softer settle back to the raised pose (about 2x the way up)
        t=(i+1)/down; L=1-ss(t)
        add(('arms',round(L,4)),0,1-0.006*L,1+0.012*L,face=UP)
    add(UP,rep=gap,face=UP)
# ---- second pump goes straight into the lowering: no settle at the raised pose, no hold -----------------------
for i in range(7):                                # up (fast but smooth)
    t=(i+1)/7; L=ss(t)
    add(('arms',round(L,4)),0,1-0.006*L,1+0.012*L,face=UP)
add(('arms',1.0),0,1-0.006,1+0.012,face=UP,rep=2)                      # top of the second pump
# one continuous descent: peak -> through the raised pose -> down to rest (slow start, speeding up, gentle landing).
# the face keeps its smile for the first part and changes later than the arms.
R=['w9','23e','23d','23c','23b','23a','12e','12d','12c','12b','12a','k1']
D=46; FA=0.26                                     # 46 frames (0.77 s); the first 26% of the eased motion is the reach coming back down
seq=[]
for i in range(D):
    t=(i+1)/D
    p=0.5*t**1.6+0.5*ss(t)
    if p<=FA:
        L=1-p/FA; add(('arms',round(L,4)),0,1-0.006*L,1+0.012*L,face=UP); seq.append('lift')
    else:
        q=(p-FA)/(1-FA)
        idx=int(round(q*(len(R)-1)))
        tf=max(0.0,(q-0.40)/0.60); spf=0.5*tf**1.6+0.5*ss(tf)             # face waits until the arms are 40% of the way down
        fidx=int(round(spf*(len(R)-1)))
        add(R[idx],face=R[fidx]); seq.append(f'{R[idx]}/{R[fidx]}')
add('k1',rep=10)                                  # short rest / loop point
N=len(tl); print("frames",N,"seconds",round(N/FPS,2))
GROUND=683
os.makedirs(f"{S}/out33",exist_ok=True)
ARM_RISE=32.0      # px the arms travel up at the top of a pump (on top of the raised pose)
ARM_STRETCH=0.10   # extra vertical stretch of the arms at the top of a pump (about the shoulder)
def arm_img(level):
    dy=ARM_RISE*level; sc=1+ARM_STRETCH*level
    out=_BASE.copy(); rotated={}
    for side in 'LR':
        spr,piv=_LAYERS[side]; py=piv[1]
        M=np.float32([[1,0,0],[0,sc,py*(1-sc)-dy]])
        rot=cv2.warpAffine(spr,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255))
        rotated[side]=rot
        bg=(out.min(2)>=252); take=bg&(rot.min(2)<255)
        out[take]=np.minimum(out[take],rot[take])
    return Image.fromarray(_blend_edges(out,rotated))

# ---- subtle eyebrow motion: the brows lift a few pixels with the arms and fall back with them ----------------------
BROW_RISE=4.0                                      # px (800px frame) the brows are lifted at the top of a pump; about half of that at the raised pose
FBOX=(294,105,507,319)                             # face rectangle
_BG=np.asarray(Image.open(f"{S}/fig17/face_bg.png").convert("RGB")).astype(np.float32)   # face background without brows/eyes/mouth
BROWCOL=np.array([186,117,44],np.float32)       # exact brow colour of the Figma frames (0.729, 0.459, 0.173)
def brow_alpha(face):
    """soft mask of the two eyebrows only. Shapes are classified as a whole (orange brow vs dark-brown eye/mouth), so the soft
    edge pixels of the eyes can never be mistaken for brow."""
    G=face[...,1]
    core=(G<150).astype(np.uint8)
    n,lab=cv2.connectedComponents(core,connectivity=8)
    brow=np.zeros(core.shape,np.uint8)
    for c in range(1,n):
        reg=lab==c
        if reg.sum()<40: continue
        if np.median(G[reg&(G<140)] if (reg&(G<140)).any() else G[reg])>110: brow|=reg.astype(np.uint8)     # orange = brow, dark = eyes / mouth
    zone=cv2.dilate(brow,np.ones((7,7),np.uint8))>0                       # brow shape plus its soft edge
    a=np.clip((192-G)/(192-128),0,1)*zone
    return a.astype(np.float32)
def brow_level(fr,face):
    """0 at rest, 0.5 at the raised pose, 1 at the top of a pump (tied to the arms; during the final lowering it follows the face)"""
    if isinstance(fr,tuple) and fr[0]=='arms': return 0.5+0.5*fr[1]
    name=face if face is not None else fr
    return 0.5*F.index(name)/(len(F)-1) if name in F else 0.5
def lift_brows(im,px):
    x0,y0,x1,y1=FBOX
    a=np.asarray(im).astype(np.float32); f=a[y0:y1,x0:x1]; bg=_BG[y0:y1,x0:x1]
    al=brow_alpha(f)
    zone=cv2.dilate((al>0.02).astype(np.uint8),np.ones((13,13),np.uint8))>0
    resid=((np.abs(f-bg).sum(2)>6)&zone).astype(np.float32)               # everything of the brow incl. its soft drop shadow
    ald=cv2.GaussianBlur(np.maximum(resid,cv2.dilate(al,np.ones((5,5),np.uint8))),(0,0),0.6)
    base=f*(1-ald[...,None])+bg*ald[...,None]       # face with the brows (and their shadow) taken out
    M=np.float32([[1,0,0],[0,1,-px]])
    als=cv2.warpAffine(al,M,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
    out=base*(1-als[...,None])+BROWCOL*als[...,None]
    a[y0:y1,x0:x1]=out
    return Image.fromarray(np.clip(a,0,255).astype(np.uint8))
def getim(fr):
    if isinstance(fr,tuple) and fr[0]=='arms': return arm_img(fr[1])
    if isinstance(fr,tuple): return wave_img(fr[1])
    return IM[fr]
def render(fr,dy,sx,sy,face=None):
    import numpy as np
    im=getim(fr)
    if face is not None and face!=fr:            # face taken from a different pose (it changes later than the arms)
        im=im.copy(); box=(294,105,507,319); im.paste(IM[face].crop(box),box)
    _lv=brow_level(fr,face)
    if _lv>0.01: im=lift_brows(im,BROW_RISE*_lv)
    a=1/sx; e=1/sy; px=400
    im2=im.transform((W,H),Image.AFFINE,(a,0,px-px*a,0,e,GROUND-GROUND*e-dy*e),resample=Image.BICUBIC,fillcolor=(255,255,255))
    h=-dy; k=1-min(h/130,1)*0.5
    # soft contact shadow on the ground, centred just below the feet
    sh=Image.new("L",(W,H),0); d=ImageDraw.Draw(sh)
    cy=GROUND+4
    d.ellipse((400-148*k,cy-11*k,400+148*k,cy+11*k),fill=int(70*k))
    sh=sh.filter(ImageFilter.GaussianBlur(5))
    # never draw the shadow over the character: mask it out where the character is
    ch=np.asarray(im2).astype(np.float32)
    cm=np.clip((255-ch.min(2))/25.0,0,1)
    cm=np.asarray(Image.fromarray((cm*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)/255
    sa=np.asarray(sh).astype(np.float32)/255*(1-cm)
    base=np.stack([255-sa*(255-150),255-sa*(255-120),255-sa*(255-60)],-1)   # warm gold-brown shadow tint
    out=base*ch/255.0
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8))
for i,(fr,dy,sx,sy,fc) in enumerate(tl): render(fr,dy,sx,sy,fc).save(f"{S}/out33/{i:03d}.png")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-framerate",str(FPS),"-i",f"{S}/out33/%03d.png","-c:v","libx264","-preset","slow","-tune","animation","-pix_fmt","yuv420p","-crf","12",f"{S}/trophy_guy_loop_v32.mp4"],check=True)
import numpy as np
g=[Image.open(f"{S}/out33/{i:03d}.png").resize((GIF_PX,GIF_PX),Image.LANCZOS) for i in range(0,N,2)]
mont=Image.new("RGB",(GIF_PX*4,GIF_PX*3))
for k,i in enumerate(range(0,len(g),max(1,len(g)//12))):
    if k>=12: break
    mont.paste(g[i],((k%4)*GIF_PX,(k//4)*GIF_PX))
pal=mont.quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
bm=np.array([[0,32,8,40,2,34,10,42],[48,16,56,24,50,18,58,26],[12,44,4,36,14,46,6,38],[60,28,52,20,62,30,54,22],
             [3,35,11,43,1,33,9,41],[51,19,59,27,49,17,57,25],[15,47,7,39,13,45,5,37],[63,31,55,23,61,29,53,21]],float)/64.0-0.5
tile=np.tile(bm,(GIF_PX//8+1,GIF_PX//8+1))[:GIF_PX,:GIF_PX,None]
def gifq(im):
    arr=np.clip(np.asarray(im).astype(float)+tile*DITHER,0,255).astype(np.uint8)
    return Image.fromarray(arr).quantize(palette=pal,dither=Image.Dither.NONE)
gq=[gifq(im) for im in g]
gq[0].save(f"{S}/trophy_guy_loop_v32.gif",save_all=True,append_images=gq[1:],duration=1000//30,loop=0,optimize=False,disposal=1)
ids=[0,16,20,24,28,32,36,40,46,60,80,100,118,126,134,140,146,160]
sh=Image.new('RGB',(6*300,3*300),'white')
for k,i in enumerate(ids): sh.paste(Image.open(f"{S}/out33/{min(i,N-1):03d}.png").resize((300,300)),((k%6)*300,(k//6)*300))
sh.save(f"{S}/sheet41.png")
