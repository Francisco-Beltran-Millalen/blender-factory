# After fit_low_poly.py: checks the meshes, saves work/proto/fit.blend and renders the faces. From models/: blender -b --factory-startup --python research/prototypes/fit_save.py
import bpy,json,os,bmesh,math
from mathutils import Vector,Matrix
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
d=json.load(open('work/proto/fit.json')); COL={'skin':(.62,.55,.49,1),'lips':(.50,.32,.29,1),'nostril':(.30,.20,.17,1),'eyeball white':(.93,.92,.88,1),'eyeball iris':(.25,.38,.35,1),'eyeball pupil':(.03,.03,.03,1),'wire':(.05,.05,.05,1)}; mats={}
for n,c in COL.items(): mats[n]=bpy.data.materials.new(n); mats[n].diffuse_color=c; mats[n].roughness=.8
slot=list(COL); HI={v:int(k) for k,v in d['head_id'].items()}
def bad(P,f):
    a,b,c,e=[Vector(P[i]) for i in f]; k=lambda x,y,z,w:(y-x).cross(z-x).normalized().dot((z-x).cross(w-x).normalized()); return max(k(a,b,c,e),k(b,c,e,a))<0
obs=[]; back=set(d['lid_back'])
for k,(n,P) in enumerate(d['races'].items()):
    print('T',n,'folded whichever way the quad is cut:',[(d['part'][i],[HI.get(k,k) for k in f]) for i,f in enumerate(d['faces']) if len(f)==4 and bad(P,f)])
    me=bpy.data.meshes.new(n); me.from_pydata(P,[],d['faces'])
    body={i for f,m in zip(d['faces'],d['part']) if not m.startswith(('head','eyeball')) for i in f}; print('T',n,'welded by the mirror:',[i for i in sorted(body) if 1e-5<abs(P[i][0])<.002])
    for m in slot: me.materials.append(mats[m])
    for p,part in zip(me.polygons,d['part']): p.material_index=slot.index(part[5:] if part in('head lips','head nostril') else part if part in slot else 'skin')
    bm=bmesh.new(); bm.from_mesh(me); lay=[bm.verts[i] for i in back] if not bm.verts.ensure_lookup_table() else 0
    ok=set(lay); eb={v for f in bm.faces if slot[f.material_index].startswith('eyeball') for v in f.verts}
    print('T',n,len(bm.verts),len(bm.faces),'non manifold',sum(len(e.link_faces)>2 for e in bm.edges),'open edges besides seam, eye socket and eyeball',sum(e.is_boundary and max(abs(v.co.x) for v in e.verts)>1e-4 and not set(e.verts)<=ok and not set(e.verts)<=eb for e in bm.edges))
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS'); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me)
    o=bpy.data.objects.new(n,me); o.location.x=k*1.2; o.modifiers.new('Mirror','MIRROR').use_clip=True; bpy.context.scene.collection.objects.link(o); obs.append(o)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('work/proto/fit.blend'))
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sc.render.film_transparent=False
for o in obs:      # head only, crown at the same height
    P=d['races'][o.name]; t=max(p[2] for p in P); keep={i for f,m in zip(d['faces'],d['part']) if m.startswith(('head','eyeball')) or m=='neck' for i in f}; base=min(P[i][2] for i in d['throat'])-.02*t
    bm=bmesh.new(); bm.from_mesh(o.data); pts={tuple(round(c,5) for c in P[i]) for i in keep}
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if tuple(round(c,5) for c in v.co) not in pts],context='VERTS'); bm.to_mesh(o.data); o.data.transform(Matrix.Translation((0,.06*t/1.7,-t+.12)))
def cam(c,size,rx,ry,name):
    cm=bpy.data.cameras.new('c'); cm.type='ORTHO'; cm.ortho_scale=size; co=bpy.data.objects.new('c',cm); sc.collection.objects.link(co); co.location=(c[0],-5,c[1]); co.rotation_euler=(math.pi/2,0,0); sc.camera=co; sc.render.resolution_x,sc.render.resolution_y=rx,ry; sc.render.filepath=os.path.abspath('work/proto/'+name); bpy.ops.render.render(write_still=True)
for a,n in((0,'f'),(-38,'q'),(-90,'s')):
    for k,o in enumerate(obs): o.location=(k*.30,0,0); o.rotation_euler.z=math.radians(a)
    cam((.60,-.01),1.5,2000,440,f'faces_{n}.png')
o=obs[0]
for x in obs[1:]: x.hide_render=True
w=o.copy(); w.data=o.data.copy(); sc.collection.objects.link(w); m=w.modifiers.new('w','WIREFRAME'); m.thickness=.0005; m.use_replace=True; m.material_offset=0
w.data.materials.clear(); w.data.materials.append(mats['wire'])
for n,a,c,s in(('nose',-35,(.02,-.035),.085),('eye',-15,(.03,.012),.075),('ear',-75,(-.005,-.0),.085)):
    for x in(o,w): x.location=(0,0,0); x.rotation_euler.z=math.radians(a)
    v=Vector({'nose':(0,-.10,-.02),'eye':(.03,-.08,.012),'ear':(.075,.015,-.003)}[n]); v=Matrix.Rotation(math.radians(a),3,'Z')@v
    cam((v.x,v.z),s,700,700,f'close_{n}.png')
