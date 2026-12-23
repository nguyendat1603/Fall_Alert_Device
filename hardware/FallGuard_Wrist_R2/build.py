from pathlib import Path
from uuid import uuid4
import math
def id():return f'(uuid "{uuid4()}")'
out=Path(__file__).resolve().parent
out.mkdir(exist_ok=True)
base=out/'FallGuard'
s='''(kicad_pcb (version 20240108) (generator "pcbnew")
(general (thickness 1.6)) (paper "A4")
(layers (0 "F.Cu" signal)(31 "B.Cu" signal)(36 "B.SilkS" user "B.Silkscreen")(37 "F.SilkS" user "F.Silkscreen")(38 "B.Mask" user)(39 "F.Mask" user)(44 "Edge.Cuts" user)(46 "B.CrtYd" user "B.Courtyard")(47 "F.CrtYd" user "F.Courtyard")(48 "B.Fab" user)(49 "F.Fab" user))
(setup (pad_to_mask_clearance 0))
'''
nets=['','GND','3V3','5VIN','BAT+','OUT+','SW+','SDA','SCL','BZ','KEY','BAT-','BOOST5']
for i,n in enumerate(nets):s+=f'(net {i} "{n}")\n'
def pt(x,y):return f'{100+x:.3f} {100+y:.3f}'
def text(t,x,y,z=.8):
 global s
 s+=f'(gr_text "{t}" (at {pt(x,y)}) (layer "F.SilkS") {id()} (effects (font (size {z} {z})(thickness 0.14))))\n'
for a,b,c in [((3,0),(50,0),None),((50,0),(53,3),(52.12132,.87868)),((53,3),(53,37),None),((53,37),(50,40),(52.12132,39.12132)),((50,40),(3,40),None),((3,40),(0,37),(.87868,39.12132)),((0,37),(0,3),None),((0,3),(3,0),(.87868,.87868))]:
 s+=('(gr_arc' if c else '(gr_line')+f'(start {pt(*a)})'+(f'(mid {pt(*c)})' if c else '')+f'(end {pt(*b)})(stroke(width 0.1)(type solid))(layer "Edge.Cuts"){id()})\n'
# Dimensions in mm, board coordinates, top surface z=0
models=out/'models'
models.mkdir(exist_ok=True)
black='171c25';blue='135c91';gold='e2ae4f';metal='bec8ce';white='eeeeec';dark='08090d'
def mesh(points,faces,color):
 global wrl
 rgb=' '.join(str(round(int(color[i:i+2],16)/255,4)) for i in [0,2,4])
 coords=', '.join(' '.join(f'{v/2.54:.5f}' for v in (x,-y,z)) for x,y,z in points)
 idx=', '.join(' '.join(map(str,f))+' -1' for f in faces)
 wrl+='Shape { appearance Appearance { material Material { diffuseColor '+rgb+' specularColor 0.23 0.23 0.23 shininess 0.4 } } geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ '+coords+' ] } coordIndex [ '+idx+' ] } }\n'
def prism(poly,z,h,c):
 n=len(poly)
 mesh([(x,y,j) for j in [z,z+h] for x,y in poly],[list(range(n)),list(reversed(range(n,2*n)))]+[[i,i+n,(i+1)%n+n,(i+1)%n] for i in range(n)],c)
def box(x,y,z,a,b,h,c):
 prism([(x+a*i/2,y+b*j/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],z,h,c)
def disc(x,y,z,r,h,c):
 prism([(x+r*math.cos(i*math.pi/24),y+r*math.sin(i*math.pi/24)) for i in range(48)],z,h,c)
def model(ref,pads):
 global wrl
 wrl='#VRML V2.0 utf8\n'
 if ref in ('U1','J1','J2','J3'):
  bottom=ref=='J2'
  for x,y in pads:
   box(x,y,-4.2 if bottom else 0,2.45,2.45,2.6,black)
   box(x,y,-6.1 if bottom else -2.4,.64,.64,6.9,metal)
   disc(x,y,-5.91 if bottom else 4.21,.87,.1,gold)
 if ref=='U1':
  box(7.62,9,2.6,18.1,22.5,1.6,black)
  box(7.62,.35,4.2,8.95,7,3.25,metal)
  box(7.62,-3.16,5.85,7.7,.06,2.35,dark)
  box(7.62,-3.21,5.85,6,.1,.45,black)
  box(7.62,11,4.2,5,5,.9,dark)
  box(7.62,18.9,4.2,6.4,2,1.3,'ac4031')
  for x in (4.9,10.34):
   box(x,6,4.2,3.4,2.6,1.2,metal);disc(x,6,5.4,.8,.5,black)
  for j in range(6):box(5+j,18.9,5.51,.25,1.9,.03,gold)
  for x in [2.6,12.64]:
   for y in [8.6,10.4,12.2,14]:box(x,y,4.2,1.45,.8,.62,metal)
  box(4.5,15.6,4.2,3.2,2.5,.9,gold)
 elif ref=='J1':
  box(6.2,8.89,2.6,15.8,20.8,1.6,blue)
  box(7.8,9,4.2,4,4,1,dark)
  for y in [1.2,16.58]:
   disc(11.6,y,4.21,1.9,.1,gold);disc(11.6,y,4.32,1.5,.08,black)
  for y in range(2,17,2):box(3.6,y,4.2,1.6,.85,.55,metal)
  box(12,9,4.2,3,4,1.3,black)
 elif ref=='J2':
  box(-5.08,-5.35,-5.8,13.6,14,1.6,'231c37')
  box(-5.08,-9,-7.45,3.6,5.6,1.65,black)
  box(-5.08,-9,-7.56,2.85,4.6,.11,'302736')
  for y,c in [(-10,'881f30'),(-8,'283336')]:box(-5.08,y,-7.6,2,1.5,.04,c)
  for x in [0,-10.16]:
   disc(x,-10,-5.91,1.65,.11,gold);disc(x,-10,-5.94,1.38,.03,dark)
  for x in [-7,-3]:box(x,-5,-4.2,2,3,1.05,black)
 elif ref=='J3':
  box(2.54,15.1,2.6,14,33.5,1.6,blue)
  disc(2.54,25,4.2,6.2,9.6,black);disc(2.54,25,13.8,1.45,.05,dark)
  disc(2.54,12,4.21,1.8,.05,gold);disc(2.54,12,4.27,1.5,.05,dark)
  box(2.54,6,4.2,3,2,1,black)
 elif ref=='SW1':
  box(3.25,2.25,0,6,6,3.5,black);box(3.25,2.25,3.5,6,6,.35,metal);disc(3.25,2.25,3.85,1.7,6,black)
  for x,y in pads:box(x,y,-2.6,.4,.55,4,metal)
 elif ref=='D1':
  for x,y in pads:disc(x,y,-2.3,.39,4,metal)
  box(3.81,0,1.2,7.62,.65,.65,metal)
  for a,b,c in [(1.21,6.41,black),(1.75,2.45,white)]:
   r=1.36 if c==black else 1.38
   p=[(x,r*math.cos(i*math.pi/18),1.55+r*math.sin(i*math.pi/18)) for x in (a,b) for i in range(36)]
   mesh(p,[list(range(36)),list(range(36,72))]+[[i,(i+1)%36,(i+1)%36+36,i+36] for i in range(36)],c)
 elif ref.startswith('C'):
  for x,y in pads:disc(x,y,-2.3,.22,4,metal)
  box(0,1.27,1,1.9,4.1,3.5,'cf7225')
 else:return ''
 (models/(ref+'.wrl')).write_text(wrl)
 return '(model "${KIPRJMOD}/models/'+ref+'.wrl" (offset(xyz 0 0 0))(scale(xyz 1 1 1))(rotate(xyz 0 0 0)))'

parts={}
rootid=str(uuid4())
symids={}

extra=''
def part(ref,v,x,y,nn,dx=2.54,dy=0,points=None,dr=1,sz=1.8):
 global s,extra
 hole=ref.startswith('H')
 s+=f'(footprint "FG:FG_{ref}" (layer "F.Cu"){id()}(at {pt(x,y)})\n'
 for k,t in [('Reference',ref),('Value',v)]:
  s+=f'(property "{k}" "{t}" (at 0 0)(layer "F.Fab") hide {id()} (effects(font(size 0.8 0.8)(thickness 0.12))))\n'
 parts[ref]=(v,nn)
 if not hole:
  symids[ref]=str(uuid4())
  s+=f'(path "/{symids[ref]}")\n'
 bounds={'U1':(-1.43,-2.25,16.67,20.25),'J1':(-1.7,-1.51,14.1,19.29),'J2':(-11.88,-12.35,1.72,1.65),'J3':(-4.46,-1.65,9.54,31.85),'SW1':(.25,-.75,6.25,5.25),'C1':(-.95,-.78,.95,3.32),'C3':(-.95,-.78,.95,3.32),'D1':(1.21,-1.38,6.41,1.38)}
 if ref in bounds:
  x0,y0,x1,y1=bounds[ref]
  side='B' if ref=='J2' else 'F'
  for layer,d in [('Fab',0),('CrtYd',.15)]:
   s+=f'(fp_rect (start {x0-d:.3f} {y0-d:.3f})(end {x1+d:.3f} {y1+d:.3f})(stroke(width 0.05)(type solid))(fill none)(layer "{side}.{layer}"){id()})\\n'.replace('\\n','\n')
 if hole:s+='(attr exclude_from_pos_files exclude_from_bom board_only)'
 for i,n in enumerate(nn):
  a,b=points[i] if points else (dx*i,dy*i)
  kind='"" np_thru_hole circle' if hole else f'"{i+1}" thru_hole '+('rect' if i==0 and ref!='U1' else 'circle')
  if not n and not hole:
   pre=str([5,6,7,8,9,10,20,21,0,0,0,4,3,2,1,0][i])+'-' if ref=='U1' else ''
   if ref in ('J1','J2'):pre=('INT' if ref=='J2' else ['XDA','XCL','AD0','INT'][i-4])+'-'
   n=len(nets);nets.append(f'unconnected-({ref}-{pre}Pad{i+1})')
   extra+=f'(net {n} "{nets[n]}")\n'
  net=f'(net {n} "{nets[n]}")' if n else ''
  s+=f'(pad {kind} (at {a:.3f} {b:.3f})(size {sz} {sz})(drill {dr})(layers "*.Cu" "*.Mask"){net}{id()})\n'
 s+=model(ref,points or [(i*dx,i*dy) for i in range(len(nn))] )+'\n)\n'
for i,(x,y) in enumerate([(24,2.5),(35,2.5),(3,37),(35,37)]):part('H'+str(i+1),'M2',x,y,[0],dr=2.3,sz=2.3)
part('U1','Tenstar ESP32-C3',2.5,2.8,[0,0,0,7,8,0,0,0,3,1,2,10,9,0,0,0],points=[(x,2.54*i) for x in [0,15.24] for i in range(8)])
part('J1','GY-521 MPU6050',21.5,7.5,[2,1,8,7,0,0,0,0],0,2.54)
part('J2','HW641 MAX30102 bottom',34.76,28.2,[2,1,8,7,0],-2.54)
part('J3','MH-FMD',43.06,5.7,[1,9,2])
part('SW1','Cancel',23,31.5,[10,10,1,1],points=[(0,0),(6.5,0),(0,4.5),(6.5,4.5)],dr=1.1)
part('C1','100n',37,12,[2,1],0,2.54)
part('C3','100n',19.5,31.5,[10,1],0,2.54)
part('J4','Switched 5V input',13.5,37,[12,1],dr=1.2,sz=2.1)
part('D1','1N5819',6,32,[3,12],7.62,dr=1.2,sz=2)
for t,x,y in [('USB ^',10,1.65),('U1 C3',10,9),('5V',15,2.8),('J1 IMU',28.5,9),('VCC',24.5,7.5),('J2 MAX BELOW',27.2,24.3),('VIN',37.5,28.2),('J3 MH-FMD',45,9),('G',43.06,3.55),('IO',45.6,3.55),('V',48.14,3.55),('SW1 CANCEL',26.25,30.05),('C1',37,10),('C3',19.5,29.3),('J4',9,37),('+5',13.5,35),('G',16.04,35),('K',6,30),('D1',10,30),('FG R2',29.5,2.5),('ANT',10,22)]:text(t,x,y)
s+=f'(gr_text "VIN" (at {pt(37.5,28.2)}) (layer "B.SilkS"){id()}(effects(font(size .8 .8)(thickness .14))(justify mirror)))\n'
s+=f'(gr_text "MAX30102 / SKIN" (at {pt(29,11)}) (layer "B.SilkS"){id()}(effects(font(size .85 .85)(thickness .14))(justify mirror)))\n'
def route(n,l,*p,w=.36):
 global s
 for a,b in zip(p,p[1:]):s+=f'(segment(start {pt(*a)})(end {pt(*b)})(width {w})(layer "{l}.Cu")(net {n}){id()})\n'
route(7,'B',(2.5,10.42),(9,10.42),(12.81,14.23),(18.8,14.23),(19.69,15.12),(21.5,15.12),w=.26)
route(7,'B',(21.5,15.12),(22.7,15.12),(27.14,19.56),(27.14,28.2))
route(8,'F',(2.5,12.96),(8,12.96),(11.81,9.15),(18.9,9.15),(19.3,9.55),(19.3,10.88),(21.5,12.58),w=.26)
route(8,'F',(21.5,12.58),(23,12.58),(29.68,19.26),(29.68,28.2))
route(2,'F',(17.74,7.88),(21.12,7.88),(21.5,7.5),(32.5,7.5),(37,12),w=.54)
route(2,'F',(37,12),(43.6,12),(48.14,7.46),(48.14,5.7),w=.54)
route(2,'F',(37,12),(34.5,14.5),(34.5,27.94),(34.76,28.2),w=.54)
route(9,'B',(17.74,12.96),(19.3,11.4),(19.3,6.4),(20,5.7),(39,5.7),(41,7.7),(43.6,7.7),(45.6,5.7))
route(10,'F',(17.74,10.42),(19.35,12.03),(19.35,31.35),(19.5,31.5),(23,31.5),(29.5,31.5))
route(3,'F',(6,32),(.85,26.85),(.85,2.1),(2.05,.9),(15.84,.9),(17.74,2.8),w=.7)
route(12,'F',(13.5,37),(13.5,32.12),(13.62,32),w=.8)
for l in 'FB':
 s+=f'(zone(net 1)(net_name "GND")(layer "{l}.Cu"){id()}(hatch edge 0.5)(connect_pads yes(clearance 0.3))(min_thickness 0.25)(fill yes(thermal_gap 0.35)(thermal_bridge_width 0.5))(polygon(pts '+''.join(f'(xy {pt(x,y)})' for x,y in [(2.5,.6),(50.5,.6),(52.4,2.5),(52.4,37.5),(50.5,39.4),(2.5,39.4),(.6,37.5),(.6,28),(15.5,28),(15.5,17),(.6,17),(.6,2.5)])+')))\n'
base.with_suffix('.kicad_pcb').write_text(s.replace('(gr_line',extra+'(gr_line',1)+')')

sch=f'(kicad_sch(version 20231120)(generator "eeschema")(uuid "{rootid}")(paper "A4")(lib_symbols\n'
body=''
def prop(k,v,x,y,hide=''):
 return f'(property "{k}" "{v}" (at {x} {y} 0)(effects(font(size 1.27 1.27)){hide}))'
for i,(ref,(v,nn)) in enumerate(parts.items()):
 if ref.startswith('H'):continue
 i-=4
 x=round(1.27*(20+51*(i%4)),2);y=round(1.27*[19,68,102,134][i//4],2)
 name='FG:'+ref
 sch+=f'(symbol "{name}"(pin_names(offset 1.016))(in_bom yes)(on_board yes)'+prop('Reference',ref,0,5.08)+prop('Value',v,0,2.54)+f'(symbol "{ref}_0_1"(rectangle(start -5.08 1.27)(end 5.08 {-2.54*len(nn)+1.27})(stroke(width 0.254)(type default))(fill(type background))))(symbol "{ref}_1_1"'
 body+=f'(symbol(lib_id "{name}")(at {x} {y} 0)(unit 1)(in_bom yes)(on_board yes)(uuid "{symids[ref]}")'+prop('Reference',ref,x,y-5.08)+prop('Value',v,x,y-2.54)+prop('Footprint','FG:FG_'+ref,x,y,' hide')
 for j,n in enumerate(nn):
  pin=str([5,6,7,8,9,10,20,21,'5V','G','3V3',4,3,2,1,0][j]) if ref=='U1' else str(j+1)
  if ref in ['J1','J2','J3','J4','D1']:pin={'J1':'VCC GND SCL SDA XDA XCL AD0 INT','J2':'VIN GND SCL SDA INT','J3':'GND IO VCC','J4':'5V GND','D1':'K A'}[ref].split()[j]
  sch+=f'(pin passive line(at 10.16 {-j*2.54:.2f} 180)(length 5.08)(name "{pin}"(effects(font(size 1 1))))(number "{j+1}"(effects(font(size 1 1)))))'
  body+=f'(pin "{j+1}"{id()})'
  pos=f'{x+10.16:.2f} {y+j*2.54:.2f}'
  if n:body0=f'(global_label "{nets[n]}" (shape bidirectional)(at {pos} 0)(effects(font(size 1.27 1.27))(justify left bottom)){id()})'
  else:body0=f'(no_connect(at {pos}){id()})'
  if j==0:links=''
  links+=body0
 sch+='))\n'
 body+=f'(instances(project "FallGuard"(path "/{rootid}" (reference "{ref}")(unit 1)))))'+links+'\n'
base.with_suffix('.kicad_sch').write_text(sch+')'+body+'(sheet_instances(path "/"(page "1"))))')

import re
(out/'FG.pretty').mkdir(exist_ok=True)
for f in re.findall(r'\(footprint "FG:FG_.*?\n\)',s,re.S):
 ref=f.split('"')[1].split(':')[1]
 f=re.sub(r'\(uuid "[^"]+"\)|\(net \d+ "[^"]*"\)','',f)
 f=re.sub(r'\(path "[^"]+"\)','',f)
 f=re.sub(r'\(at [^)]*\)','',f,count=1)
 (out/'FG.pretty'/(ref+'.kicad_mod')).write_text(f.replace('FG:FG_', 'FG_').replace('(layer "F.Cu")','(version 20240108)(generator "pcbnew")(layer "F.Cu")'))
(out/'FG.kicad_sym').write_text('(kicad_symbol_lib(version 20231120)(generator "kicad_symbol_editor")'+sch.split('(lib_symbols')[1].replace('"FG:', '"')+')')
for t,file in [('sym','FG.kicad_sym'),('fp','FG.pretty')]:
 (out/(t+'-lib-table')).write_text('('+t+'_lib_table\n  (version 7)\n  (lib (name "FG")(type "KiCad")(uri "$'+'{KIPRJMOD}/'+file+'")(options "")(descr "")))')
base.with_suffix('.kicad_pro').write_text('{"meta":{"filename":"FallGuard.kicad_pro","version":1},"board":{"design_settings":{"rules":{"min_clearance":0.2,"min_copper_edge_clearance":0.3,"min_track_width":0.2}}}}')
