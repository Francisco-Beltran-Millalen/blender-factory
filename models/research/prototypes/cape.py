# A cape with Blender's cloth physics on the goblin, to see how it falls. Standing, jogging, running, stopping.
# From models/: blender -b --factory-startup --python research/prototypes/cape.py -- output.blend
# Reads goblin/versions/goblin_base_2026-12-24.blend and the rig and clips of goblin_v14.blend; never writes them, never overwrites the output.
import bpy,os,sys,math,time
from mathutils import Vector
from mathutils.bvhtree import BVHTree
arg=sys.argv[sys.argv.index('--')+1:]; OUT=os.path.abspath(arg[0])
if os.path.exists(OUT): print('REFUSED',OUT,'exists'); sys.stdout.flush(); os._exit(1)
RIG=os.path.abspath('../animation/personajes/goblin/goblin_v14.blend'); CLIPS=['idle-loop','jog-loop','run-loop','jog-stop']
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('goblin/versions/goblin_base_2026-12-24.blend')); sc=bpy.context.scene
for n in('Referencias','Revision'):
    c=bpy.data.collections.get(n)
    if c: [bpy.data.objects.remove(o) for o in list(c.objects)]; bpy.data.collections.remove(c)
with bpy.data.libraries.load(RIG) as (s,d): d.objects=['GoblinRig']; d.actions=list(CLIPS)
rig=d.objects[0]; sc.collection.objects.link(rig); act={a.name:a for a in d.actions}
if 'seguir_rig_de_control' in rig: rig['seguir_rig_de_control']=0.
for b in rig.pose.bones:      # the control rig stays behind: nothing may follow it
    for c in list(b.constraints):
        if getattr(c,'target',None) not in(None,rig): b.constraints.remove(c)
# 1. the model on the old rig
body=bpy.data.objects['Goblin']
for n in('Goblin','Ears','Tusks'):
    o=bpy.data.objects[n]
    for g in list(o.vertex_groups):
        if g.name.startswith('Left') and 'Right'+g.name[4:] not in o.vertex_groups: o.vertex_groups.new(name='Right'+g.name[4:])
    o.modifiers.new('Armature','ARMATURE').object=rig
# 2. the clips in a row, and the ground the goblin covers
ad=rig.animation_data or rig.animation_data_create(); [ad.nla_tracks.remove(t) for t in list(ad.nla_tracks)]; ad.action=None
PLAN=[('idle-loop',1,100,0),('jog-loop',92,190,8),('run-loop',182,330,8),('jog-stop',322,358,8),('idle-loop',350,440,8)]
for k,(c,a,b,mix) in enumerate(PLAN):
    t=ad.nla_tracks.new(); t.name=f'{k} {c}'; s=t.strips.new(c,a,act[c]); L=act[c].frame_range[1]-act[c].frame_range[0]; s.repeat=max(1,(b-a)/L) if c.endswith('loop') else 1; s.blend_in=mix; s.extrapolation='NOTHING' if k else 'HOLD'; s.blend_type='REPLACE'
    if k==len(PLAN)-1: s.extrapolation='HOLD_FORWARD'
way=bpy.data.objects.new('Recorrido',None); sc.collection.objects.link(way); way.empty_display_size=.2; way.hide_render=True
STEP={}      # how far the clip itself advances in each frame; taken out of the clip, or every loop would jump back
for c in CLIPS:
    ad.action=act[c]; ad.action_slot=ad.action_slot or act[c].slots[0]; [setattr(t,'mute',True) for t in ad.nla_tracks]; ys=[]
    for f in range(int(act[c].frame_range[0]),int(act[c].frame_range[1])+1): sc.frame_set(f); ys.append((rig.matrix_world@rig.pose.bones['Root'].matrix).translation.y)
    STEP[c]=[q-p for p,q in zip(ys,ys[1:])]; print('A clip',c,'advances',round(ys[-1]-ys[0],3),'m')
ad.action=None; [setattr(t,'mute',False) for t in ad.nla_tracks]
for c in CLIPS:
    for l in act[c].layers:
        for st in l.strips:
            for cb in st.channelbags:
                for fc in [x for x in cb.fcurves if x.data_path=='pose.bones["Root"].location']: cb.fcurves.remove(fc)
rig.pose.bones['Root'].location=(0,0,0); y=0
for f in range(1,441):
    way.location.y=y; way.keyframe_insert('location',index=1,frame=f); v=0
    for c,a,b,mix in PLAN:      # the same mixture as the strips
        if a<=f<=b: x=STEP[c][int(f-a)%len(STEP[c])]; k=min(1,(f-a)/mix) if mix else 1; v=v*(1-k)+x*k
    y+=v
for o in(rig,body,bpy.data.objects['Ears'],bpy.data.objects['Tusks']): o.parent=way
sc.render.fps=60; sc.frame_start,sc.frame_end=1,440
# 3. the cape: collar round the neck, over the shoulders, down to below the knee
rig.data.pose_position='REST'; sc.frame_set(1); dg=bpy.context.evaluated_depsgraph_get(); ev=body.evaluated_get(dg); m=ev.to_mesh(); rest=[ev.matrix_world@v.co for v in m.vertices]; fs=[tuple(p.vertices) for p in m.polygons]; T=BVHTree.FromPolygons(rest,fs); ev.to_mesh_clear()
arm=rig.pose.bones; M=rig.matrix_world; neck=M@arm['Neck'].head; sh=abs((M@arm['LeftUpperArm'].head).x-neck.x); foot=min(p.z for p in rest); knee=(M@arm['LeftLowerLeg'].head).z
COLS,ROWS=15,15; hem=foot+(knee-foot)*.62; GAP=.02; V=[]; F=[]
for r in range(ROWS):
    t=r/(ROWS-1); span=math.radians(166-52*min(1,t/.075)-44*min(1,t*1.8)); rx=.062+(sh+.035-.062)*min(1,t/.16)**.8+.05*t; ry=.066+.055*min(1,t/.16)+.075*t; z=neck.z+.022-(neck.z+.022-hem)*t
    if t<.16: z=neck.z+.022-.055*(t/.16)
    for c in range(COLS):
        a=span*(2*c/(COLS-1)-1); p=Vector((neck.x+math.sin(a)*rx,neck.y+math.cos(a)*ry,z))
        for _ in range(3):      # outside the body from the start, or the simulation begins inside it
            q,n,_i,ds=T.find_nearest(p)
            if (p-q).dot(n)<GAP: p=q+n*GAP
        V.append(p)
for _ in range(25):      # even cloth, or the spare folds bunch up on the shoulders
    W=[p.copy() for p in V]
    for r in range(1,ROWS-1):
        for c in range(COLS):
            i=r*COLS+c; nb=[W[i-COLS],W[i+COLS]]+([W[i-1],W[i+1]] if 0<c<COLS-1 else []); p=W[i].lerp(sum(nb,Vector())/len(nb),.5); q,n,_i,ds=T.find_nearest(p)
            if (p-q).dot(n)<GAP: p=q+n*GAP
            V[i]=p
for r in range(ROWS-1):
    for c in range(COLS-1): a=r*COLS+c; F.append((a,a+COLS,a+COLS+1,a+1))
me=bpy.data.meshes.new('Capa'); me.from_pydata([M.inverted()@p for p in V],[],F); cape=bpy.data.objects.new('Capa',me); sc.collection.objects.link(cape); me.materials.append(bpy.data.materials['mat_palette'])
uv=me.uv_layers.new(name='UVMap')
for p in me.polygons:
    rows={me.loops[i].vertex_index//COLS for i in p.loop_indices}
    for i in p.loop_indices: uv.data[i].uv=(.6875,.5) if 0 in rows else (.8125,.5)
cape.parent=rig; pin=cape.vertex_groups.new(name='Sujeta'); gn=[x.name for x in body.vertex_groups]; base=body.data.vertices; side=lambda n,left:n if left else n.replace('Left','Right')
for i in range(len(V)):
    r=i//COLS; w={0:1.,1:1.,2:.9,3:.45,4:.12}.get(r,0); p=V[i]; near=sorted(base,key=lambda v:(v.co-Vector((abs(p.x),p.y,p.z))).length)[:3]; sk={}
    for v in near:      # the weights of the skin under it, so the shoulder does not come through
        for e in v.groups:
            if gn[e.group]!='Mask' and not gn[e.group].endswith(('Head','LowerArm','Hand')): n=side(gn[e.group],p.x>=0); sk[n]=sk.get(n,0)+e.weight
    if abs(p.x)<.004: sk={'Chest':1.}
    for n,x in sk.items(): (cape.vertex_groups.get(n) or cape.vertex_groups.new(name=n)).add([i],x/sum(sk.values()),'REPLACE')
    # it rests on the shoulders and is let go little by little
    if w: pin.add([i],w,'REPLACE')
cape.modifiers.new('Armature','ARMATURE').object=rig
cl=cape.modifiers.new('Tela','CLOTH'); k=cl.settings; k.quality=8; k.mass=.25; k.air_damping=1.2; k.tension_stiffness=k.compression_stiffness=25; k.shear_stiffness=12; k.bending_stiffness=3; k.tension_damping=k.compression_damping=8; k.bending_damping=.8; k.vertex_group_mass='Sujeta'; k.pin_stiffness=1
q=cl.collision_settings; q.collision_quality=4; q.distance_min=.008; q.use_self_collision=False; cl.point_cache.frame_start,cl.point_cache.frame_end=1,440
so=cape.modifiers.new('Grosor','SOLIDIFY'); so.thickness=.006; so.offset=1
co=body.modifiers.new('Choca con la capa','COLLISION'); body.collision.thickness_outer=.012; body.collision.cloth_friction=8; body.collision.damping=.6
a,b=[M@me.vertices[i].co for i in(0,COLS-1)]; mid=(a+b)/2; hw=(a-b).length/2+.008; q,n,_i,ds=T.find_nearest(mid); mid=q+n*(GAP+.002)      # the clasp joins both ends of the collar
bx=[mid+Vector((x*hw,y,z*.011)) for y in(-.006,.008) for z in(-1,1) for x in(-1,1)]; bm_=bpy.data.meshes.new('Broche'); bm_.from_pydata([M.inverted()@p for p in bx],[],[(0,1,3,2),(5,4,6,7),(4,0,2,6),(1,5,7,3),(2,3,7,6),(4,5,1,0)]); pinb=bpy.data.objects.new('Broche',bm_); sc.collection.objects.link(pinb); bm_.materials.append(me.materials[0]); u=bm_.uv_layers.new(name='UVMap')
for d in u.data: d.uv=(.4375,.5)
pinb.parent=rig; pinb.vertex_groups.new(name='Chest').add(range(8),1,'REPLACE'); pinb.modifiers.new('Armature','ARMATURE').object=rig
rig.data.pose_position='POSE'      # cut on the resting body: the bones add the pose
# 4. bake into the file
t0=time.time(); 
with bpy.context.temp_override(scene=sc,object=cape,active_object=cape,point_cache=cl.point_cache): bpy.ops.ptcache.bake(bake=True)
print('A baked',cl.point_cache.is_baked,round(time.time()-t0,1),'s')
for o in bpy.data.objects:
    if o.type=='ARMATURE' and o.name in bpy.context.view_layer.objects: o.hide_render=True; o.hide_set(True)
cam=bpy.data.objects.new('Camara',bpy.data.cameras.new('Camara')); sc.collection.objects.link(cam); cam.parent=way; cam.data.lens=60; cam.location=(3.1,2.3,1.35); cam.rotation_euler=(cam.location-Vector((0,-.05,.76))).to_track_quat('Z','Y').to_euler(); sc.camera=cam
sc.frame_set(1); bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=OUT); print('A SAVED',OUT,'triangles',len(F)*2)
