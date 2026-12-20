"""ReInspect public install icons, without photographs or operational data."""
from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parents[1]
svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#F95700"/><path d="M19 45V24l13-8 13 8v21H19zm8 0V32h10v13" fill="none" stroke="#111315" stroke-width="3.5" stroke-linejoin="round"/><path d="m37 21 4 4 8-8" fill="none" stroke="#111315" stroke-width="3.5" stroke-linecap="round"/></svg>'
(root/'resident-app/public/logo.svg').write_text(svg)
for size in [192,512]:
 im=Image.new('RGB',(size,size),'#F95700');d=ImageDraw.Draw(im);s=size/64
 d.line([(19*s,45*s),(19*s,24*s),(32*s,16*s),(45*s,24*s),(45*s,45*s),(19*s,45*s)],fill='#111315',width=max(1,int(3.5*s)),joint='curve')
 d.line([(27*s,45*s),(27*s,32*s),(37*s,32*s),(37*s,45*s)],fill='#111315',width=max(1,int(3.5*s)))
 d.line([(37*s,21*s),(41*s,25*s),(49*s,17*s)],fill='#111315',width=max(1,int(3.5*s)),joint='curve')
 im.save(root/'resident-app/public'/f'icon-{size}.png')
