"""Droop animation: one droop, a hold, a smooth return.  usage: build_droop.py <work_dir> <out_basename>
Every frame is drawn from the REAL vector layers of the three Figma keyframes (see vecrender.py): the cup moves, the arms,
eyes, brows and mouth are interpolated vertex by vertex and bezier handle by bezier handle. No cross-fades, no optical flow.
u = 0 keyframe 1 (rest), 1 keyframe 2, 2 keyframe 3 (deepest). The face follows the body with a short lag."""
import os, sys, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
import imageio_ffmpeg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vecrender as VR
S=sys.argv[1]; OUT=sys.argv[2]; os.makedirs(f"{S}/frames",exist_ok=True)
W=H=800; FPS=60; GROUND=683; GIF_PX=400; DITHER=4.0; SC=4
sm=lambda t: t*t*t*(t*(6*t-15)+10)      # smootherstep
REST0,DROOP,HOLD,RESET,REST1=3,36,45,52,12    # one slow droop, a hold, a slow smooth return
BROW_LAG,BROW_HW=2,4                          # the eyebrows lead: they follow the body by only 2 frames (smoothed over +-4)
FACE_LAG,FACE_HW=7,5                          # eyes and mouth follow 7 frames behind the body (smoothed over +-5), i.e. after the brows
u=[0.0]*REST0
for i in range(DROOP): u.append(2.0*sm((i+1)/DROOP))      # rest -> mid -> deep in ONE continuous move
u+=[2.0]*HOLD
for i in range(RESET): u.append(2.0*(1-sm((i+1)/RESET)))
u+=[0.0]*REST1
N=len(u); print("frames",N,"seconds",round(N/FPS,3))
# face parts: the body curve, delayed, then smoothed with a raised-cosine window (compact support, so each is exactly back at rest at the end)
def lagged(lag,hw):
    kern=np.array([0.5+0.5*np.cos(np.pi*k/(hw+1)) for k in range(-hw,hw+1)]); kern/=kern.sum()
    ud=np.array([u[max(i-lag,0)] for i in range(N)]); pad=np.concatenate([np.full(hw,ud[0]),ud,np.full(hw,ud[-1])])
    return [0.0 if x<1e-9 else float(x) for x in np.convolve(pad,kern,mode='valid')]
ub=lagged(BROW_LAG,BROW_HW)      # eyebrows
uf=lagged(FACE_LAG,FACE_HW)      # eyes + mouth
# on the way down the brows lead; on the way back up they move together with the eyes (switch in the middle of the hold, where both are at the deepest pose)
SWITCH=REST0+DROOP+HOLD//2
assert abs(ub[SWITCH]-2.0)<1e-6 and abs(uf[SWITCH]-2.0)<1e-6
ub=[ub[i] if i<SWITCH else uf[i] for i in range(N)]
assert N==148 and u[0]==0 and u[-1]==0 and uf[-1]==0 and ub[-1]==0 and all(b>=f-1e-9 for b,f in zip(ub[:44],uf[:44]))
# the legs are 75.5 + 15 (stroke) tall from y=246 -> feet bottom at 336.5 in the 400px frame; shift so the feet sit on y=683 of 800
SHIFT=(GROUND+0.5)/2-336.5
cache={}
def render(i):
    key=(round(u[i],5),round(ub[i],5),round(uf[i],5))
    if key in cache: return cache[key]
    layers=VR.body_layers(u[i])
    for parts,uu in ((('eyes','mouth'),uf[i]),(('brows',),ub[i])):   # brows are drawn on top of the eyes, as in Figma
        dy=VR.cup_y(u[i])-VR.cup_y(uu)       # each part follows the cup but runs on its own timing
        for L in VR.face_layers(uu,parts): L['pts']=L['pts']+np.array([0.0,dy]); layers.append(L)
    rgb,_=VR.draw(layers,SC=SC,bg=1.0)
    rgb=np.roll(rgb,int(round(SHIFT*SC)),axis=0)
    out=cv2.resize(rgb,(W,H),interpolation=cv2.INTER_AREA)
    cache[key]=np.clip(out*255+0.5,0,255).astype(np.uint8); return cache[key]
def shadow(im):
    sh=Image.new("L",(W,H),0); d=ImageDraw.Draw(sh); cy=GROUND+4
    d.ellipse((400-148,cy-11,400+148,cy+11),fill=70); sh=sh.filter(ImageFilter.GaussianBlur(5))
    ch=im.astype(np.float32); cm=np.clip((255-ch.min(2))/25.0,0,1)
    cm=np.asarray(Image.fromarray((cm*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)/255
    sa=np.asarray(sh).astype(np.float32)/255*(1-cm)       # never over the character
    base=np.stack([255-sa*(255-150),255-sa*(255-120),255-sa*(255-60)],-1)
    return Image.fromarray(np.clip(base*ch/255.0,0,255).astype(np.uint8))
for i in range(N): shadow(render(i)).save(f"{S}/frames/{i:03d}.png")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-framerate",str(FPS),"-i",f"{S}/frames/%03d.png","-c:v","libx264","-preset","slow","-tune","animation","-pix_fmt","yuv420p","-crf","12",f"{S}/{OUT}.mp4"],check=True)
# ---- GIF: 400x400, 30 fps (every 2nd frame), one shared palette, fixed ordered dither, delays 3,3,4 cs -------------
g=[Image.open(f"{S}/frames/{i:03d}.png").resize((GIF_PX,GIF_PX),Image.LANCZOS) for i in range(0,N,2)]
mont=Image.new("RGB",(GIF_PX*4,GIF_PX*3))
for k in range(12): mont.paste(g[k*len(g)//12],((k%4)*GIF_PX,(k//4)*GIF_PX))
pal=mont.quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
bm=np.array([[0,32,8,40,2,34,10,42],[48,16,56,24,50,18,58,26],[12,44,4,36,14,46,6,38],[60,28,52,20,62,30,54,22],
             [3,35,11,43,1,33,9,41],[51,19,59,27,49,17,57,25],[15,47,7,39,13,45,5,37],[63,31,55,23,61,29,53,21]],float)/64.0-0.5
tile=np.tile(bm,(GIF_PX//8+1,GIF_PX//8+1))[:GIF_PX,:GIF_PX,None]
def gifq(im):
    arr=np.clip(np.asarray(im).astype(float)+tile*DITHER,0,255).astype(np.uint8)
    return Image.fromarray(arr).quantize(palette=pal,dither=Image.Dither.NONE)
gq=[gifq(im) for im in g]
dur=[(30,30,40)[i%3] for i in range(len(gq))]      # centiseconds 3,3,4 -> exactly 30 fps on average
gq[0].save(f"{S}/{OUT}.gif",save_all=True,append_images=gq[1:],duration=dur,loop=0,optimize=False,disposal=1)
ids=list(range(0,N,N//18))[:18]
sh=Image.new('RGB',(6*300,3*300),'white')
for k,i in enumerate(ids): sh.paste(Image.open(f"{S}/frames/{i:03d}.png").resize((300,300)),((k%6)*300,(k//6)*300))
sh.save(f"{S}/sheet.png")
