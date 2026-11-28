import sys, io, os, math
sys.path.insert(0,'.')
import smooth, smooth2, anim
from anim import fmt
import numpy as np
from PIL import Image
OUT=sys.argv[1] if len(sys.argv)>1 else None; N=120; FPS=30
E=np.eye(5)
WIND=0.55*E[1]+0.45*E[2]          # arm cocks back/down a little from the 2.3 pose
OVER=1.35*E[2]-0.35*E[1]          # swings past the 2.3 pose (same direction as 2.2 -> 2.3)
KN=[(0.30,E[0],1),(0.75,E[1],0),(1.30,E[2],1),(1.52,WIND,1),(1.66,OVER,0),(2.05,E[3],0),(2.65,E[4],1)]
T_REL=1.62; T_FLY=0.95; Y_PEAK=50.0; SPIN=360.0
def wvec(t):
    T=[k[0] for k in KN]; V=[k[1] for k in KN]; Z=[k[2] for k in KN]
    if t<=T[0]: w=V[0].copy()
    elif t>=T[-1]: w=V[-1].copy()
    else:
        k=max(i for i in range(len(T)-1) if T[i]<=t); h=T[k+1]-T[k]; s=(t-T[k])/h
        h00=2*s**3-3*s**2+1; h10=s**3-2*s**2+s; h01=-2*s**3+3*s**2; h11=s**3-s**2
        m0=np.zeros(5) if Z[k] or k==0 else (V[k+1]-V[k-1])/(T[k+1]-T[k-1])
        m1=np.zeros(5) if Z[k+1] or k+1==len(T)-1 else (V[k+2]-V[k])/(T[k+2]-T[k])
        w=h00*V[k]+h01*V[k+1]+h10*h*m0+h11*h*m1
    if t>3.70:
        bb=min(1,(t-3.70)/0.30); bb=bb*bb*(3-2*bb); w=w*(1-bb)+E[0]*bb
    return w
R3=smooth.POSE['b3']; REST3=anim.POSE['b3']['2.1']
rel=tuple(wvec(T_REL)@R3); x0,y0,r0=rel; x1,y1,r1=REST3
fall=y1-Y_PEAK; rise=y0-Y_PEAK; ratio=math.sqrt(rise/fall); tp=T_FLY*ratio/(1+ratio); tf=T_FLY-tp
g=2*fall/tf**2
print('release pose',[round(v,1) for v in rel],'g',round(g),'tp',round(tp,2))
def c_pose(t,wT):
    if t<T_REL: return tuple(wT@R3)
    tt=t-T_REL; s=tt/T_FLY
    if s>=1: return REST3
    return (x0+(x1-x0)*s, Y_PEAK+0.5*g*(tt-tp)**2, r0+(r1+SPIN-r0)*s)
WT=[wvec(i/FPS) for i in range(N)]
REST2=tuple(np.array(anim.POSE['b2']['2.1'],float))
def bezier(x1,y1,x2,y2):
    def f(u):
        if u<=0: return 0.0
        if u>=1: return 1.0
        lo,hi=0.0,1.0
        for _ in range(40):
            s=(lo+hi)/2; x=3*(1-s)**2*s*x1+3*(1-s)*s*s*x2+s**3
            if x<u: lo=s
            else: hi=s
        s=(lo+hi)/2
        return 3*(1-s)**2*s*y1+3*(1-s)*s*s*y2+s**3
    return f
ease_out=bezier(0.30,0.35,0.20,1.0)
ease_in=bezier(0.45,0.0,0.20,1.0)
def face_w(t):
    turn_in=ease_out(min(1,max(0,(t-0.10)/0.70)))
    turn_out=ease_in(min(1,max(0,(t-2.75)/1.05)))
    side=turn_in*(1-turn_out)
    return (1-side)*E[1]+side*E[0]
TORSO_C=np.array([[160.58,116.64],[160.59,116.64],[153.53,116.39],[160.59,116.64],[160.58,116.64]])
TORSO_A=np.array([180.0,180.0,175.7,180.0,180.0])
def follow(wT): return (wT@TORSO_C, TORSO_C[0], float(wT@TORSO_A-180.0))
BROW_LOW=3.0; BROW_HIGH=-2.0
def swing_ext(t):
    return min(1.0,max(0.0,(wvec(t)[2]-0.45)/(1.35-0.45))) if t>=1.5 else 0.0
def brow_up(t):
    e=lambda u: u*u*(3-2*u)
    ext=max([swing_ext(x) for x in np.arange(1.5,min(t,1.95)+1e-9,1/300)] or [0.0]) if t>=1.5 else 0.0
    return ext*(1-e(min(1,max(0,(t-1.95)/0.40))))
def brow_dy(t):
    up=brow_up(t)
    return BROW_LOW*(1-up)+BROW_HIGH*up
LEG_LEAN=1.0
def front_amt(t):
    return 1-ease_out(min(1,max(0,(t-0.10)/0.70)))*(1-ease_in(min(1,max(0,(t-2.75)/1.05))))
BOT_X=np.array([160.71,160.71,161.97,160.71,160.71])
LEAN_K=0.6
def leg_dx_of(wT): return LEAN_K*float(wT@TORSO_A-180.0)
def upper_shift(wT): return leg_dx_of(wT)-float(wT@BOT_X-BOT_X[0])
x0+=upper_shift(wvec(T_REL))
T_LAND=T_REL+T_FLY
PIV_A=(279.7,298.0); PIV_B=(284.5,244.0); PIV_C=(281.4,191.5)
def react(t):
    tt=t-T_LAND
    if tt<=0: return dict(dyB=0,dyC=0,thA=0,thB=0,thC=0)
    win=1.0 if tt<0.45 else (lambda u: 1-u*u*(3-2*u))(min(1.0,(tt-0.45)/0.45))
    ph=lambda lag: max(0.0,tt-lag)
    jolt=lambda amp,lag=0.0: amp*math.exp(-ph(lag)/0.05)*math.sin(2*math.pi*ph(lag)/0.10)
    sway=lambda amp,lag: amp*math.exp(-ph(lag)/0.16)*math.sin(2*math.pi*ph(lag)/0.42)
    return dict(dyB=win*jolt(2.2),dyC=win*jolt(1.2,0.015),thA=win*sway(0.35,0.0),thB=win*sway(0.9,0.02),thC=win*sway(1.3,0.04))
def scene(wT,p3,wF,bd=0.0,fr=0.0,t=0.0):
    if anim.STAGE is None: anim.STAGE=anim.stage_svg()
    b1=anim.block_svg('b1',(*anim.REST['b1'],0),'k1_'); b2=anim.block_svg('b2',REST2,'k2_'); b3=anim.block_svg('b3',p3,'k3_')
    content=smooth.trophy(wT,wf=wF,follow=(lambda f:(f[0]+np.array([upper_shift(wT),0.0]),f[1],f[2]))(follow(wT)),brow_dy=bd,leg_dx=leg_dx_of(wT),front=fr,upper_dx=upper_shift(wT),arm_turn=1.0-fr)
    r=react(t)
    content+=(f'<g transform="rotate({fmt(r["thA"])} {PIV_A[0]} {PIV_A[1]})">'+b1+
              f'<g transform="translate(0 {fmt(r["dyB"])}) rotate({fmt(r["thB"])} {PIV_B[0]} {PIV_B[1]})">'+b2+
              f'<g transform="translate(0 {fmt(r["dyC"])}) rotate({fmt(r["thC"])} {PIV_C[0]} {PIV_C[1]})">'+b3+'</g></g></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{anim.W}" height="{anim.H}" viewBox="0 0 {anim.W} {anim.H}">'
            f'{anim.STAGE}<g transform="translate({anim.OFFSET[0]} {anim.OFFSET[1]})">{content}</g></svg>')
def frame_scene(i):
    t=i/FPS; p3=c_pose(t,WT[i])
    if t<T_REL: p3=(p3[0]+upper_shift(WT[i]),)+tuple(p3[1:])
    return scene(WT[i],p3,face_w(t),brow_dy(t),front_amt(t),t)
def main():
    frames=[]
    os.makedirs(anim.ROOT+'/frames27',exist_ok=True)
    for i in range(N):
        im=anim.render(frame_scene(i))
        bg=Image.new('RGBA',im.size,anim.BG+(255,)); bg.alpha_composite(im)
        rgb=bg.convert('RGB'); rgb.save(f'{anim.ROOT}/frames27/f{i:03d}.png'); frames.append(rgb)
    sample=Image.new('RGB',(anim.W,anim.H*30))
    for k,i in enumerate(range(0,N,4)): sample.paste(frames[i],(0,k*anim.H))
    pal=sample.quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    q=[f.quantize(palette=pal,dither=Image.Dither.NONE) for f in frames]
    durs=[3,3,4]*(N//3)
    def single(im):
        b=io.BytesIO(); im.save(b,format='GIF',optimize=False); return b.getvalue()
    first=single(q[0]); gct=3*2**((first[10]&7)+1); head=first[:13+gct]
    out=bytearray(head)+b'\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00'
    for im,d in zip(q,durs):
        data=single(im); assert data[13:13+gct]==head[13:13+gct]
        body=bytearray(data[13+gct:-1]); k=0
        while body[k]==0x21:
            k+=2
            while body[k]!=0: k+=body[k]+1
            k+=1
        out+=bytes([0x21,0xf9,0x04,0x04,d,0,0,0])+bytes(body[k:])
    out+=b'\x3b'; open(OUT,'wb').write(out); print('saved',len(out),'g',round(g),'tp',round(tp,2))

if __name__=='__main__':
    main()
