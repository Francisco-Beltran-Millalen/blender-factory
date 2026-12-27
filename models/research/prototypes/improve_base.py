# Brings to every race of base/body.blend what the goblin taught us: feet with toes, a third finger joint, eyelids, brow, nostrils.
# From models/: blender -b --factory-startup --python research/prototypes/improve_base.py [-- output.blend]
# Reads base/body.blend and goblin/versions/goblin_base_2026-12-24.blend, writes base/body_v2.blend. Never overwrites a file.
import bpy,os,sys,math
from collections import defaultdict
from mathutils import Vector
arg=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
SRC=os.path.abspath('base/body.blend'); GOB=os.path.abspath('goblin/versions/goblin_base_2026-12-24.blend'); OUT=os.path.abspath(arg[0] if arg else 'base/body_v2.blend')
if os.path.exists(OUT): print('REFUSED',OUT,'exists and may hold hand work; move it away first'); sys.stdout.flush(); os._exit(1)
smooth=lambda x:(lambda t:t*t*(3-2*t))(max(0,min(1,x)))
def loop(faces):
    "vertices of the open edge of a patch, in order"
    d={}
    for f in faces:
        for a,b in zip(f,f[1:]+f[:1]): d[a,b]=1
    nx={a:b for a,b in d if (b,a) not in d}; o=[min(nx)]
    while nx[o[-1]]!=o[0]: o.append(nx[o[-1]])
    assert len(o)==len(nx),'the patch has more than one edge'
    return o
# 1. the goblin's foot: every face below the ankle ring
bpy.ops.wm.open_mainfile(filepath=GOB); g=bpy.data.objects['Goblin'].data
GF=[list(p.vertices) for p in g.polygons if p.center.z<.1 and p.center.x>.05]; used=sorted({i for f in GF for i in f}); GP={i:g.vertices[i].co.copy() for i in used}; GR=loop(GF); assert len(GR)==8
# 2. the base: a position per race, faces with material and part
bpy.ops.wm.open_mainfile(filepath=SRC); me=bpy.data.objects['human'].data; NAMES=list(me['parts']); at=me.attributes['part'].data
P={k.name:[d.co.copy() for d in k.data] for k in me.shape_keys.key_blocks}; RACES=list(P)
F=[(list(p.vertices),p.material_index,at[p.index].value) for p in me.polygons]; part=lambda f:NAMES[f[2]]
def new(pos):
    for r in RACES: P[r].append(pos[r])
    return len(P[RACES[0]])-1
# 3. feet: same place, length, width and height as the race's own foot; the ankle ring does not move
FOOT=NAMES.index('foot'); own=[f[0] for f in F if part(f)=='foot']; skin=next(f[1] for f in F if part(f)=='foot'); BR=loop(own); assert len(BR)==8
def frame(pts,ring):
    y0,y1=min(p.y for p in pts),max(p.y for p in pts); L=y1-y0; mid=lambda q:(min(p.x for p in q)+max(p.x for p in q))/2
    heel=[p for p in pts if p.y>y1-L*.3]; toe=[p for p in pts if p.y<y0+L*.3]; w=max(p.x for p in toe)-min(p.x for p in toe); wh=max(p.x for p in heel)-min(p.x for p in heel)
    return dict(y0=y0,L=L,heel=mid(heel),toe=mid(toe),w=w,wh=wh,z0=min(p.z for p in pts),z=sum(p.z for p in ring)/len(ring))
A=frame(list(GP.values()),[GP[i] for i in GR]); ids=sorted({i for f in own for i in f}); place={r:{} for r in RACES}
for r in RACES:
    b=frame([P[r][i] for i in ids],[P[r][i] for i in BR]); q={}
    for i,p in GP.items():
        t=(p.y-A['y0'])/A['L']; c=A['toe']+(A['heel']-A['toe'])*t; k=(b['w']/A['w'])*(1-smooth(t))+(b['wh']/A['wh'])*smooth(t)
        q[i]=Vector((b['toe']+(b['heel']-b['toe'])*t+(p.x-c)*k,b['y0']+t*b['L'],b['z0']+(p.z-A['z0'])*(b['z']-b['z0'])/(A['z']-A['z0'])))
    if r==RACES[0]: turn=min(range(8),key=lambda s:sum((q[GR[j]]-P[r][BR[(j+s)%8]]).length for j in range(8)))
    pull={GR[j]:P[r][BR[(j+turn)%8]]-q[GR[j]] for j in range(8)}
    for i,p in q.items():
        w={j:1/max((p-q[j]).length,1e-5)**2 for j in GR}; s=sum(w.values()); d=sum((pull[j]*x for j,x in w.items()),Vector())/s; h=(p.z-b['z0'])/(b['z']-b['z0'])
        place[r][i]=p+(pull[i] if i in pull else d*smooth((h-.35)/.6))
ix={GR[j]:BR[(j+turn)%8] for j in range(8)}
for i in used:
    if i not in ix: ix[i]=new({r:place[r][i] for r in RACES})
F=[f for f in F if part(f)!='foot']+[([ix[i] for i in f],skin,FOOT) for f in GF]
# 4. fingers: one ring more between the middle joint and the tip, so a hand can close round a handle
val=defaultdict(set)
for f,_,_ in F:
    for a,b in zip(f,f[1:]+f[:1]): val[a].add(b); val[b].add(a)
caps=[f[0] for f in F if part(f) in('hand finger','hand thumb') and all(len(val[i])==3 for i in f[0])]; cut={}
for c in caps:
    for v in c: u=(val[v]-set(c)).pop(); cut[v]=(u,new({r:P[r][v].lerp(P[r][u],.48) for r in RACES}))
G=[]
for f,m,p in F:
    e=[i for i in range(len(f)) if f[i] in cut and f[(i+1)%len(f)] in cut and cut[f[i]][0]==f[i-1] and cut[f[(i+1)%len(f)]][0]==f[(i+2)%len(f)]] if len(f)==4 and f not in caps else []
    if e: i=e[0]; a,b,ub,ua=[f[(i+k)%4] for k in range(4)]; na,nb=cut[a][1],cut[b][1]; G+=[([a,b,nb,na],m,p),([na,nb,ub,ua],m,p)]
    else: G.append((f,m,p))
F=G
# 5. eyes and nose. Millimetres on the human, (out, back, up); the other races scale them with the width of their eye
FACE={}
def move(ids_,d):
    for i in ids_: FACE[i]=d
move([401,416],(0,-1.0,-.4)); move([400,417],(0,-.8,-.2)); move([610,611],(0,-.2,-1.2)); move([609,612],(0,-.2,-.9))        # upper lid: lower, and its edge thicker
move([513,514],(0,1.2,.5)); move([511,515],(0,1.0,.4))                                                                         # the fold goes in
move([431,432],(0,-2.2,-1.4)); move([430],(0,-1.6,-.8)); move([425],(0,-1.4,-1.0)); move([369,391],(0,-2.0,-.6)); move([367],(0,-1.0,-.4))   # the brow comes out over it
move([419,422,615,605],(0,-.3,.7))                                                                                             # lower lid closer to the iris
move([601],(.4,-.8,-1.0)); move([602],(1.0,1.6,-1.2)); move([603],(-.3,1.6,-1.0)); move([604],(-.5,-.8,-.8))                            # nostril, wider
wide=lambda r:(P[r][423]-P[r][421]).length; W0=wide('human')
for r in RACES:
    k=wide(r)/W0/1000
    for i,d in FACE.items(): P[r][i]=P[r][i]+Vector(d)*k
# 6. the edge of the upper lid is dark: it draws the eye from far away
mats=list(me.materials); lash=bpy.data.materials.new('lash'); lash.diffuse_color=(.035,.022,.018,1); mats.append(lash); up={400,401,416,417,423,609,610,611,612,613,421,608}
F=[(f,len(mats)-1 if part((f,m,p))=='head lid' and set(f)<=up else m,p) for f,m,p in F]
for m in mats:
    if m.name=='nostril': m.diffuse_color=(.045,.018,.015,1)
    m.use_nodes=True; n=next((x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED'),None)
    if n: n.inputs['Base Color'].default_value=m.diffuse_color; n.inputs['Roughness'].default_value=.85
# 7. one mesh, one shape key per race
used=sorted({i for f,_,_ in F for i in f}); k={i:n for n,i in enumerate(used)}
nm=bpy.data.meshes.new('body_v2'); nm.from_pydata([P['human'][i] for i in used],[],[[k[i] for i in f] for f,_,_ in F]); [nm.materials.append(m) for m in mats]; nm['parts']=NAMES
t=nm.attributes.new('part','INT','FACE')
for p,d,(f,m,q) in zip(nm.polygons,t.data,F): p.material_index=m; d.value=q
h=bpy.data.objects['human']; h.shape_key_clear(); h.data=nm
for r in RACES:
    key=h.shape_key_add(name=r,from_mix=False)
    for d,i in zip(key.data,used): d.co=P[r][i]
for i,r in enumerate(RACES): o=bpy.data.objects[r]; o.data=nm; o.active_shape_key_index=i; o.show_only_shape_key=True
bpy.data.meshes.remove(me); nm.name='body'; bpy.data.orphans_purge(do_recursive=True); assert not nm.validate()
bpy.ops.wm.save_as_mainfile(filepath=OUT); print('SAVED',OUT,'vertices',len(used),'triangles',sum(len(f)-2 for f,_,_ in F)*2,'fingers cut',len(caps))
