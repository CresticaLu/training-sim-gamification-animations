import sys, io, glob
import numpy as np
from PIL import Image
FR=sys.argv[1]; OUT=sys.argv[2]; SPREAD=float(sys.argv[3]); N=120
files=sorted(glob.glob(FR+'/f*.png')); assert len(files)==N
frames=[Image.open(f).convert('RGB') for f in files]
W,H=frames[0].size
sample=Image.new('RGB',(W,H*40))
for k,i in enumerate(range(0,N,3)): sample.paste(frames[i],(0,k*H))
pal=sample.quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
PAL=pal.getpalette()[:765]+[0]*(768-len(pal.getpalette()[:765]))
P=np.array(PAL[:765],np.float32).reshape(255,3)
def bayer(n):
    if n==1: return np.zeros((1,1))
    b=bayer(n//2); return np.block([[4*b,4*b+2],[4*b+3,4*b+1]])
B=bayer(8); T=(B+0.5)/64-0.5
TH=np.tile(T,(H//8+1,W//8+1))[:H,:W]
p2=(P**2).sum(1)
def to_idx(rgb):
    x=rgb.astype(np.float32)+TH[...,None]*SPREAD
    x=x.reshape(-1,3); out=np.empty(len(x),np.uint8)
    for s in range(0,len(x),60000):
        c=x[s:s+60000]; d=p2[None,:]-2*c@P.T
        out[s:s+60000]=d.argmin(1)
    return out.reshape(H,W)
idx=[to_idx(np.asarray(f)) for f in frames]
durs=[3,3,4]*(N//3)
def single(arr):
    im=Image.fromarray(arr,'P'); im.putpalette(PAL)
    b=io.BytesIO(); im.save(b,format='GIF',optimize=False); return b.getvalue()
first=single(idx[0]); gct=3*2**((first[10]&7)+1); head=first[:13+gct]
out=bytearray(head)+b'\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00'
def strip(data):
    body=bytearray(data[13+gct:-1]); k=0
    while body[k]==0x21:
        k+=2
        while body[k]!=0: k+=body[k]+1
        k+=1
    assert body[k]==0x2c
    return body[k:]
for i,d in enumerate(durs):
    if i==0:
        out+=bytes([0x21,0xf9,0x04,0x04,d,0,0,0])+bytes(strip(first)); continue
    diff=idx[i]!=idx[i-1]
    if not diff.any(): l=t=0; sub=np.full((1,1),255,np.uint8)
    else:
        ys,xs=np.nonzero(diff); t,b=ys.min(),ys.max()+1; l,r=xs.min(),xs.max()+1
        sub=np.where(diff[t:b,l:r],idx[i][t:b,l:r],255).astype(np.uint8)
    data=single(sub); assert data[13:13+gct]==head[13:13+gct]
    body=strip(data); body[1:3]=int(l).to_bytes(2,'little'); body[3:5]=int(t).to_bytes(2,'little')
    out+=bytes([0x21,0xf9,0x04,0x05,d,0,255,0])+bytes(body)
out+=b'\x3b'; open(OUT,'wb').write(out); print('saved',OUT,len(out))
