# One picture per part of the face: CC0 ruler, ours, ours with wire. From models/, after fit_low_poly.py:
# blender -b --factory-startup --python research/prototypes/face_sheet.py -- [race] [ids]      ids writes the vertex numbers of low_poly_head.py
import bpy,json,os,sys,math,bmesh
from mathutils import Vector,Matrix
arg=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []; ids='ids' in arg; race=next((a for a in arg if a!='ids' and '=' not in a),'human')
D=json.load(open('work/proto/fit.json')); P=D['races'][race]; L=D['landmark']
COL={'skin':(.62,.55,.49,1),'lips':(.50,.32,.29,1),'nostril':(.30,.20,.17,1),'eyeball white':(.93,.92,.88,1),'eyeball iris':(.25,.38,.35,1),'eyeball pupil':(.03,.03,.03,1),'ink':(.03,.03,.03,1)}; slot=list(COL)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; M=[]
for n,c in COL.items(): m=bpy.data.materials.new(n); m.diffuse_color=c; m.roughness=.8; M.append(m)
def mesh(P,F,mi,x,smooth=False,wire=0,mirror=True):
    me=bpy.data.meshes.new('m'); me.from_pydata(P,[],F)
    for m in M: me.materials.append(m)
    for p,k in zip(me.polygons,mi): p.material_index=k
    bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS'); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me)
    if smooth: me.shade_smooth()
    o=bpy.data.objects.new('m',me); sc.collection.objects.link(o)
    if mirror: o.modifiers.new('x','MIRROR')
    if wire: w=o.modifiers.new('w','WIREFRAME'); w.thickness=wire; w.use_replace=True
    o['slot']=x; return o
keep=[(f,m) for f,m in zip(D['faces'],D['part']) if m.startswith(('head','eyeball')) or m=='neck']; F=[f for f,_ in keep]; mi=[slot.index(m[5:] if m in('head lips','head nostril') else m if m in slot else 'skin') for _,m in keep]
R=D['ruler']; obs=[mesh(R['races'][race],R['faces'],[0]*len(R['faces']),0,True,0,False),mesh(P,F,mi,1),mesh(P,F,mi,2),mesh(P,F,[len(slot)-1]*len(F),2,wire=.00035)]
txt=[]
if ids:
    for k,i in D['head_id'].items():
        c=bpy.data.curves.new('t','FONT'); c.body=k; c.size=.0022; c.align_x='CENTER'; c.materials.append(M[-1]); o=bpy.data.objects.new('t',c); sc.collection.objects.link(o); txt.append((o,Vector(P[i])))
cm=bpy.data.cameras.new('c'); cm.type='ORTHO'; co=bpy.data.objects.new('c',cm); sc.collection.objects.link(co); sc.camera=co; co.rotation_euler=(math.pi/2,0,0); co.location=(0,-9,0)
mid=lambda *k: sum((Vector(P[L[i]]) for i in k),Vector())/len(k); H=max(p[2] for p in P)-P[L['chin']][2]; H/=.22
def view(name,c,turns,size,tilt=0):
    size*=H; out=[]
    for a in turns:
        Rm=Matrix.Rotation(math.radians(tilt),4,'X')@Matrix.Rotation(math.radians(a),4,'Z'); cc=Rm@c
        for o in obs: o.matrix_world=Matrix.Translation((o['slot']*size,0,0)-0*cc)@Matrix.Translation(-cc)@Rm if False else Matrix.Translation(Vector((o['slot']*size,0,0))-cc)@Rm
        for o,p in txt: q=Rm@p; o.matrix_world=Matrix.Translation(Vector((2*size,-.004,0))-cc+q)@Matrix.Rotation(math.pi/2,4,'X')
        cm.ortho_scale=3*size; co.location.x=size; sc.render.resolution_x,sc.render.resolution_y=1500,500; sc.render.filepath=os.path.abspath(f'work/proto/part_{name}_{a}.png'); bpy.ops.render.render(write_still=True)
ONLY=[a[5:] for a in arg if a.startswith('only=')]
if ONLY: _v=view; view=lambda n,*a: _v(n,*a) if n in ONLY[0].split(',') else None
view('ear',mid('ear_top','ear_bottom'),(-90,-35,-150),.085)
view('mouth',mid('mouth'),(0,-45,-90),.07)
view('nose',mid('nose_base','nose_root')*.5+mid('nose_tip')*.5,(0,-45,-90),.075); view('nose_under',mid('nose_base'),(0,),.05,-50)
view('eye',mid('eye_inner','eye_outer'),(0,-45,-90),.06)
view('face',mid('nose_root'),(0,-40,-90),.27)
view('jaw',mid('chin')+Vector((0,.045,0)),(0,-45,-90),.17); view('jaw_under',mid('chin')+Vector((0,.045,0)),(0,-35),.17,-40)
