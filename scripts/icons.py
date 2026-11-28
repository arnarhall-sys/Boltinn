# Býr til tákn appsins (fótbolti á grænum velli)
import math
from PIL import Image, ImageDraw
S=1024;im=Image.new('RGB',(S,S),(15,90,51));d=ImageDraw.Draw(im,'RGBA')
d.rounded_rectangle([120,120,S-120,S-120],radius=60,outline=(255,255,255,70),width=14)
d.line([S//2,120,S//2,S-120],fill=(255,255,255,70),width=14)
cx=cy=S//2
d.ellipse([cx-300,cy-300,cx+300,cy+300],fill=(255,255,255))
def pent(x,y,r,rot):
    d.polygon([(x+r*math.cos(math.radians(rot+72*i)),y+r*math.sin(math.radians(rot+72*i))) for i in range(5)],fill=(13,19,16))
pent(cx,cy,95,-90)
for a in range(5):
    ang=math.radians(-90+72*a+36);x=cx+250*math.cos(ang);y=cy+250*math.sin(ang)
    pent(x,y,70,-90+72*a+36+36)
    d.line([cx+95*math.cos(ang),cy+95*math.sin(ang),x,y],fill=(13,19,16),width=12)
for s,n in [(180,'apple-touch-icon.png'),(192,'icon-192.png'),(512,'icon-512.png')]:
    im.resize((s,s),Image.LANCZOS).save(n)
