import sys
sys.path.insert(0,'.')
import numpy as np
import smooth, anim
KEYS=smooth.KEYS
IDX={k:i for i,k in enumerate(KEYS)}
# (time_s, key, zero_tangent)  -- zero tangent = come to rest on that knot (a hold when two knots share a key)
TROPHY=[(0.30,'2.1',1),(0.75,'2.2',0),(1.25,'2.3',1),(2.75,'2.3',1),(3.05,'2.5',0),(3.50,'2.6',1)]
WAVE_HOLD=(1.25,2.75); WAVE_RAMP=0.25; WAVE_HZ=2.0; WAVE_CENTER=-16.0; WAVE_AMP=14.0

def wave(t):
    a,b=WAVE_HOLD
    if not (a<t<b): return 0.0
    r=min(1,(t-a)/WAVE_RAMP,(b-t)/WAVE_RAMP); r=r*r*(3-2*r)
    return float(r*(WAVE_CENTER+WAVE_AMP*np.sin(2*np.pi*WAVE_HZ*(t-a))))
# mode 1 = come to rest, 0 = smooth through, 2 = arrive at speed and stop (impact)
BLOCK2=[(0.25,'2.1',1),(0.45,'2.2',0),(0.85,'2.3',1),(1.30,'2.5',1),(1.70,'2.3',1),(2.15,'2.6',2)]
HOLD=(0.60,2.45); BREATH_PERIOD=1.2; BREATH_SCALE=(-0.0035,0.009); PIVOT=(172.0,295.0)

def breath(t):
    if not (HOLD[0]<t<HOLD[1]): return 0.0
    u=(t-HOLD[0])/(HOLD[1]-HOLD[0]); env=np.sin(np.pi*u)**2
    return float(env*np.sin(2*np.pi*(t-HOLD[0])/BREATH_PERIOD))
BLEND_BACK=(3.70,4.00)

def weights(knots,t):
    n=len(KEYS); w=np.zeros(n)
    T=[k[0] for k in knots]; I=[IDX[k[1]] for k in knots]; Z=[k[2] for k in knots]
    if t<=T[0]: w[I[0]]=1
    elif t>=T[-1]: w[I[-1]]=1
    else:
        k=max(i for i in range(len(T)-1) if T[i]<=t)
        h=T[k+1]-T[k]; s=(t-T[k])/h
        h00=2*s**3-3*s**2+1; h10=s**3-2*s**2+s; h01=-2*s**3+3*s**2; h11=s**3-s**2
        w[I[k]]+=h00; w[I[k+1]]+=h01
        if not Z[k] and 0<k:
            d=T[k+1]-T[k-1]; w[I[k+1]]+=h10*h/d; w[I[k-1]]-=h10*h/d
        if Z[k+1]==2:
            w[I[k+1]]+=h11; w[I[k]]-=h11
        elif not Z[k+1] and k+1<len(T)-1:
            d=T[k+2]-T[k]; w[I[k+2]]+=h11*h/d; w[I[k]]-=h11*h/d
    if t>BLEND_BACK[0]:
        b=min(1,(t-BLEND_BACK[0])/(BLEND_BACK[1]-BLEND_BACK[0])); b=b*b*(3-2*b)
        w=w*(1-b); w[0]+=b
    return w

def scene(wT,wB,b2over,b=0.0,arm=0.0):
    if anim.STAGE is None: anim.STAGE=anim.stage_svg()
    p3=tuple(wT@smooth.POSE['b3']); p2=tuple(wB@smooth.POSE['b2'])
    b1=anim.block_svg('b1',(*anim.REST['b1'],0),'k1_')
    b2=anim.block_svg('b2',p2,'k2_'); b3=anim.block_svg('b3',p3,'k3_')
    sx,sy=1+BREATH_SCALE[0]*b,1+BREATH_SCALE[1]*b
    tf=f'<g transform="translate({PIVOT[0]} {PIVOT[1]}) scale({sx:.5f} {sy:.5f}) translate({-PIVOT[0]} {-PIVOT[1]})">'
    b3=tf+b3+'</g>'
    content=tf+smooth.trophy(wT,arm=arm)+'</g>'+b1+(b3+b2 if b2over else b2+b3)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{anim.W}" height="{anim.H}" viewBox="0 0 {anim.W} {anim.H}">'
            f'{anim.STAGE}<g transform="translate({anim.OFFSET[0]} {anim.OFFSET[1]})">{content}</g></svg>')
