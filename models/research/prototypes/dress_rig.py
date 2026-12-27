# Bones, weights, cloth chains and the glb of a dressed character. Runs inside accessories.py, from models/:
#   blender -b --factory-startup --python research/prototypes/accessories.py -- races rig
#   blender -b --factory-startup --python research/prototypes/accessories.py -- goblin-v14 wizard rig
# Writes godot/characters/<name>.glb and <name>_cloth.json, and work/rigged/<name>/<name>_game.blend.
import json,itertools
from mathutils.interpolate import poly_3d_calc
CLIPS=['idle-loop','walk-loop','jog-loop','run-loop','jog-turn','jog-pivot','jog-back-loop','strafe-left-loop']; GOBLIN='../animation/personajes/goblin/goblin_v14.blend'
CLOTH=T_CLOTH      # stiffness, drag, gravity, radius of every kind of chain
CHAINS={'skirt':[0,45,90,135,180],'hair':[95,137,180]}; HOLDER={'skirt':'Hips','hair':'Head'}
flip=lambda n:n.replace('Left','\0').replace('Right','Left').replace('\0','Right') if ('Left' in n or 'Right' in n) else n
mir=lambda p:Vector((-p.x,p.y,p.z))
def top4(w):
    w=dict(sorted(w.items(),key=lambda x:-x[1])[:4]); t=sum(w.values()); return {b:x/t for b,x in w.items()} if t else {}
# ── 1. skeleton of a shape: the model's own bones, or ours with the names Godot knows
def skeleton(r):
    vs=sorted({i for k,l in enumerate(LIMB) if l!='skip' for i in F[k]})
    def moved(p,limbs):      # a joint keeps its place inside the ring of vertices around it
        own=sorted({i for k,l in enumerate(LIMB) if l in limbs for i in F[k]},key=lambda i:(P[REF][i]-p).length)[:16]; mid=abs(p.x)<1e-5
        a,b=[sum((Q[i] for i in own),Vector())/len(own) for Q in(P[REF],P[r])]; s=sum((P[r][i]-b).length for i in own)/sum((P[REF][i]-a).length for i in own); q=b+(p-a)*s
        if mid: q.x=0
        return q
    j={n:moved(J[n],l) for n,l in dict(hip=('leg','torso'),knee=('leg',),ankle=('leg','foot'),shoulder=('arm',),elbow=('arm',),wrist=('arm','hand'),neck=('neck','torso'),head=('neck','head')).items()}
    ft=[P[r][i] for k,l in enumerate(LIMB) if l=='foot' for i in F[k]]; toe=min(p.y for p in ft); back=j['ankle'].y; low=LOW[r]; sx=lambda y:sum(p.x for p in ft if abs(p.y-y)<.05)/max(1,sum(abs(p.y-y)<.05 for p in ft))
    ball=Vector((sx(back+(toe-back)*.62),back+(toe-back)*.62,low+(j['ankle'].z-low)*.28)); tip_=Vector((sx(toe),toe,ball.z*.7+low*.3)); hd=(j['wrist']-j['elbow']).normalized(); hl=max((P[r][i]-j['wrist']).dot(hd) for k,l in enumerate(LIMB) if l=='hand' for i in F[k])
    H=lambda t:Vector((0,j['hip'].y+(j['neck'].y-j['hip'].y)*t,j['hip'].z+(j['neck'].z-j['hip'].z)*t)); cr=Vector((0,j['head'].y,TOP[r])); cl=Vector((j['shoulder'].x*.2,j['neck'].y,j['neck'].z-(j['neck'].z-j['hip'].z)*.06))
    b=[('Root',None,Vector(),Vector((0,0,.2))),('Hips','Root',H(0),H(.23)),('Spine','Hips',H(.23),H(.56)),('Chest','Spine',H(.56),H(1)),('Neck','Chest',H(1),j['head']),('Head','Neck',j['head'],cr)]
    side=[('Shoulder','Chest',cl,j['shoulder']),('UpperArm','Shoulder',j['shoulder'],j['elbow']),('LowerArm','UpperArm',j['elbow'],j['wrist']),('Hand','LowerArm',j['wrist'],j['wrist']+hd*hl),('UpperLeg','Hips',j['hip'],j['knee']),('LowerLeg','UpperLeg',j['knee'],j['ankle']),('Foot','LowerLeg',j['ankle'],ball),('Toes','Foot',ball,tip_)]
    names_={s[0] for s in side}
    for s,m in(('Left',lambda p:p),('Right',mir)): b+=[(s+n,s+p if p in names_ else p,m(h),m(t)) for n,p,h,t in side]
    return b
def make_rig(name,bones):
    a=bpy.data.armatures.new(name); o=bpy.data.objects.new(name,a); sc.collection.objects.link(o); add_bones(o,bones); return o
def add_bones(o,bones):
    vl=bpy.context.view_layer; o.hide_set(False); [x.select_set(False) for x in vl.objects]; vl.objects.active=o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); eb=o.data.edit_bones
    for n,p,h,t in bones:
        e=eb.new(n); e.head,e.tail=h,t; d=(t-h).normalized(); e.align_roll(Vector((0,-1,0)) if n=='Root' else Vector((0,0,1)) if abs(d.z)<.75 else Vector((0,1,0))); e.use_deform=n!='Root'
        if p: e.parent=eb[p]; e.use_connect=(eb[p].tail-h).length<1e-5 and p!='Root'
    bpy.ops.object.mode_set(mode='OBJECT')
# ── 2. weights of the skin
def both(pos,faces,mats_=None):
    "the whole mesh from its half: positions, faces, and which half vertex each one is"
    n=len(pos); twin={i:i for i in range(n) if abs(pos[i].x)<1e-5}; V=[p.copy() for p in pos]; src=[(i,False) for i in range(n)]
    for i in range(n):
        if i not in twin: twin[i]=len(V); V.append(mir(pos[i])); src.append((i,True))
    return V,[list(f) for f in faces]+[[twin[i] for i in reversed(f)] for f in faces],src
def mesh_object(name,V,faces,mi,mats_,W_,rig):
    used=sorted({i for f in faces for i in f}); ix={i:k for k,i in enumerate(used)}; m=bpy.data.meshes.new(name); m.from_pydata([V[i] for i in used],[],[[ix[i] for i in f] for f in faces]); o=bpy.data.objects.new(name,m); sc.collection.objects.link(o)
    for x in mats_: m.materials.append(x)
    for p,k in zip(m.polygons,mi): p.material_index=k
    gs={}
    for i in used:
        for b,w in W_[i].items():
            if b not in gs: gs[b]=o.vertex_groups.new(name=b)
            gs[b].add([ix[i]],w,'REPLACE')
    o.modifiers.new('Armature','ARMATURE').object=rig; o.parent=rig; return o
def heat(rig):
    "Blender's automatic weights on the whole closed skin, the loose islands to the head; made once and shared by every shape"
    skn=[k for k in range(len(F)) if root(F[k][0])==main]; V,fs,src=both(P[REF],[F[k] for k in skn]); used=sorted({i for f in fs for i in f}); ix={i:k for k,i in enumerate(used)}
    m=bpy.data.meshes.new('h'); m.from_pydata([V[i] for i in used],[],[[ix[i] for i in f] for f in fs]); o=bpy.data.objects.new('h',m); sc.collection.objects.link(o); vl=bpy.context.view_layer; [x.select_set(False) for x in vl.objects]; o.select_set(True); rig.select_set(True); vl.objects.active=rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO'); g=[x.name for x in o.vertex_groups]; w=[{} for _ in P[REF]]; none=[]
    for i in used:
        if i<len(P[REF]):
            w[i]=top4({g[e.group]:e.weight for e in m.vertices[ix[i]].groups if e.weight>.01})
            if not w[i]: none.append(i)
            if SEAM(P[REF][i]): a=w[i]; w[i]=top4({b:(a.get(b,0)+a.get(flip(b),0))/2 for b in set(a)|{flip(x) for x in a}})
    ok=[i for i in used if i<len(w) and w[i]]
    for i in none: w[i]=w[min(ok,key=lambda q:(P[REF][q]-P[REF][i]).length)]
    for i in range(len(w)):
        if not w[i]: w[i]={'Head':1.}
    bpy.data.objects.remove(o); print('A weights by heat; vertices it could not reach:',len(none)); return w
def at_skin(p):
    q,n,kf,_=SKIN[REF].find_nearest(p); f=F[SKF[kf]]; c=poly_3d_calc([P[REF][i] for i in f],q); w=defaultdict(float)
    for i,x in zip(f,c):
        for b,y in SW[i].items(): w[b]+=x*y
    return top4(w)
# ── 3. cloth: chains of bones shared by every layer that hangs, so the layers move together
def cloth(r):
    "bones, and for every hanging vertex its weights"
    out=[]; ends={}
    for kind,angles in CHAINS.items():
        ps=[OUT[n] for n in WEAR[r] if any(h[0]==kind for h in OUT[n].hung.values())]
        if not ps: continue
        lead=max(ps,key=lambda s:(max(h[1] for h in s.hung.values()),max(h[2] for h in s.hung.values()))); last=max(h[2] for s in ps for h in s.hung.values()); size=(3 if last>1.2 else 2) if kind=='skirt' else 2; rows=sorted({h[2] for h in lead.hung.values()})
        first={i:lead.v[i][r] for i in range(lead.npatch)}; tops=[]
        def at(a,row):
            q=sorted((h[1],i) for i,h in lead.hung.items() if h[2]==row)
            if row is None: q=sorted({(h[1],lead.par[i]) for i,h in lead.hung.items() if h[2]==rows[0]})
            for (x,i),(y,k) in zip(q,q[1:]):
                if x<=a<=y: return lead.v[i][r].lerp(lead.v[k][r],(a-x)/max(y-x,1e-6))
            return lead.v[q[0][1] if a<q[0][0] else q[-1][1]][r]
        for a in angles:
            line=[at(a,None)]+[at(a,x) for x in rows]; t=[0]+rows; js=[]
            for k in range(size+1):
                g=last*k/size; g=min(g,t[-1]); m=next(m for m in range(1,len(t)) if t[m]>=g-1e-9); js.append(line[m-1].lerp(line[m],(g-t[m-1])/(t[m]-t[m-1])))
            if a in(0,180):
                for p in js: p.x=0
            for s,m in ([('',lambda p:p.copy())] if a in(0,180) else [('Left',lambda p:p.copy()),('Right',mir)]):
                ns=[f'{s}{kind.title()}{a}_{k+1}' for k in range(size)]; out+=[(n,ns[k-1] if k else HOLDER[kind],m(js[k]),m(js[k+1])) for k,n in enumerate(ns)]; ends[ns[0]]=(kind,ns,(js[-1]-js[-2]).length)
        CL[kind]=(angles,size,last)
    return out,ends
def hung(h):
    kind,a,t=h; angles,size,last=CL[kind]; w=defaultdict(float); x=clamp(t/last)*size-.5; lv={0:1.} if x<=0 else {size-1:1.} if x>=size-1 else {int(x):1-x%1,int(x)+1:x%1}; a=clamp(a,angles[0],angles[-1]); k=max(0,min(len(angles)-2,sum(a>=y for y in angles)-1)); u=(a-angles[k])/(angles[k+1]-angles[k])
    for q,z in((angles[k],1-u),(angles[k+1],u)):
        for l,y in lv.items():
            if z*y>.02: w[('' if q in(0,180) else 'Left')+f'{kind.title()}{q}_{l+1}']+=z*y
    return top4(w)
def piece_weights(s):
    W_=[]
    stud=None
    for i in range(len(s.v)):
        k=i
        while k not in s.hung and k in s.par: k=s.par[k]
        if k in s.hung: W_.append(hung(s.hung[k]))
        elif k<s.npatch: W_.append(at_skin(s.base[k]))
        else: stud=stud or at_skin(s.v[k][REF]); W_.append(stud)      # a buckle is hard: one weight for all of it
    return W_
def both_weights(src,W_): return [{flip(b):x for b,x in W_[i].items()} if m else W_[i] for i,m in src]
# ── 4. what the cloth must not go through
def colliders(r,bones,ends,rig):
    B_={b.name:(b.head_local.copy(),b.tail_local.copy()) for b in rig.data.bones}; joints=[(rig.data.bones[n].tail_local.copy(),k) for k,ns,_ in ends.values() for n in ns]; out=[]
    want=[x for k in {e[0] for e in ends.values()} for x in ((['Shoulder','UpperArm'],['arm','torso'],'hair'),) if k=='hair']
    for names_,limbs,kind in want:
        for n in names_:
            a,b=B_['Left'+n]; own=[P[r][i] for k,l in enumerate(LIMB) if l in limbs for i in F[k]]; ds=sorted(dist(p,a,b) for p in own if .15<(p-a).dot(b-a)/(b-a).length_squared<.85)
            if not ds: continue
            rad=ds[int(len(ds)*.3)]+mm(r,8); free=min(min(dist(q,a,b),dist(mir(q),a,b)) for q,k in joints if k==kind)-mm(r,CLOTH[kind]['radius'])-.001; rad=max(.01,min(rad,free))
            for s in('Left','Right'): out.append(dict(bone=s+n,kind=kind,radius=round(rad,4),length=round((b-a).length,4)))
    return out
def legs(r,rig):
    "how thick a leg is with its cloth on: the skirt opens for it"
    out=[]
    for s in('Left','Right'):
        for n in('UpperLeg','LowerLeg'):
            b=rig.data.bones['Left'+n]; a,e=b.head_local,b.tail_local; ds=sorted(dist(P[r][i],a,e) for i in {i for k,l in enumerate(LIMB) if l=='leg' for i in F[k]} if .3<(P[r][i]-a).dot(e-a)/(e-a).length_squared<.95); out.append(dict(bone=s+n,radius=round(ds[int(len(ds)*.8)]+mm(r,CLOTH['skirt']['room']),4),length=round((e-a).length,4)))
    return out
# ── 5. held things in the right hand: the grip across the palm, the tip towards the thumb
def hold(rig,s,name,r):
    o=mesh_object(name,[p[r]*S_[r] for p in s.v],s.f,s.m,[mat(c,COL[c]) for c in s.cols],[{} for _ in s.v],rig); o.modifiers.clear(); b=rig.data.bones['RightHand']; y=(b.tail_local-b.head_local).normalized(); th=J['thumb']; hand=[P[REF][i] for k,l in enumerate(LIMB) if l=='hand' for i in F[k]]
    d=mir(th)-mir(J['wrist']); hd=mir(J['wrist']-J['elbow']).normalized(); d=(d-hd*d.dot(hd)).normalized(); d=(d-y*d.dot(y)).normalized(); z=y.cross(d); palm=b.head_local+y*b.length*T_GRIP
    o.parent_type='BONE'; o.parent_bone='RightHand'; M=Matrix((-y,d,(-y).cross(d))).transposed().to_4x4(); M.translation=palm; bpy.context.view_layer.update(); o.matrix_world=rig.matrix_world@M
    if 'edge' in T[name]: o['filo_desde_y'],o['filo_hasta_y']=[x/1000*S_[r] for x in T[name]['edge']]
    return o
# ── 6. the goblin's clips on another body, only to see the weights move
def borrowed():
    path=W+'goblin_clips.json'
    if os.path.exists(path) and os.path.getmtime(path)>os.path.getmtime(GOBLIN): return json.load(open(path))
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(GOBLIN)); g=bpy.data.objects['GoblinRig']; g['seguir_rig_de_control']=0; ns=[b.name for b in g.data.bones if b.name in BODYBONES]; d={'rest':{n:[list(x) for x in g.data.bones[n].matrix_local] for n in ns},'clips':{}}; [setattr(t,'mute',True) for t in g.animation_data.nla_tracks]
    for o in bpy.data.objects:
        if o.type=='MESH': o.hide_viewport=True
    for c in CLIPS:
        a=bpy.data.actions[c]; g.animation_data.action=a; g.animation_data.action_slot=g.animation_data.action_slot or a.slots[0]; fr=[]
        for f in range(int(a.frame_range[0]),int(a.frame_range[1])+1): bpy.context.scene.frame_set(f); fr.append({n:[round(x,5) for x in (*g.pose.bones[n].matrix.to_quaternion(),*g.pose.bones[n].matrix.translation)] for n in ns})
        d['clips'][c]=fr
    json.dump(d,open(path,'w')); return d
def lend(rig,d):
    from mathutils import Quaternion
    rest={n:Matrix(m) for n,m in d['rest'].items()}; order=[b for b in rig.data.bones if b.name in rest]; mine={b.name:b.matrix_local.copy() for b in order}; hs_=mine['Hips'].translation.z/rest['Hips'].translation.z; rig.animation_data_create()
    ali={n:(mine[n].to_3x3()@Vector((0,1,0))).rotation_difference(rest[n].to_3x3()@Vector((0,1,0))) for n in mine}; gq={n:rest[n].to_quaternion() for n in rest}; mq={n:mine[n].to_quaternion() for n in mine}
    for c,frames in d['clips'].items():
        act=bpy.data.actions.new(c); act.use_fake_user=True; rig.animation_data.action=act; data=defaultdict(list)
        for fr in frames:
            pose={}
            for b in order:
                n=b.name; v=fr[n]; q=Quaternion(v[:4])@gq[n].inverted()@ali[n]@mq[n]; p=b.parent; base=(pose[p.name]@mine[p.name].inverted()@mine[n]) if p else mine[n]
                t=base.translation.copy()
                if n=='Root': t=Vector(v[4:])*hs_
                if n=='Hips': t=Vector(v[4:])*hs_; t.x=v[4]*hs_
                M=q.to_matrix().to_4x4(); M.translation=t; pose[n]=M; L=base.inverted()@M; lq=L.to_quaternion(); old=data[n,'r'][-1] if data[n,'r'] else lq
                if old.dot(lq)<0: lq.negate()
                data[n,'r'].append(lq); data[n,'l'].append(L.translation.copy())
        for (n,k),vals in data.items():
            if k=='l' and n not in('Root','Hips'): continue
            rig.pose.bones[n].rotation_mode='QUATERNION'
            for i in range(len(vals[0])):
                fc=act.fcurve_ensure_for_datablock(rig,f'pose.bones["{n}"].'+('rotation_quaternion' if k=='r' else 'location'),index=i); fc.keyframe_points.add(len(vals)); fc.keyframe_points.foreach_set('co',[z for f,x in enumerate(vals) for z in(f,x[i])]); fc.update()
        act.use_frame_range=True; act.frame_start,act.frame_end=0,len(frames)-1; act.use_cyclic=c.endswith('-loop'); t=rig.animation_data.nla_tracks.new(); t.name=c; t.strips.new(c,0,act); t.mute=True
    rig.animation_data.action=None
def glb(rig,obs,name):
    os.makedirs('godot/characters',exist_ok=True); vl=bpy.context.view_layer; [o.select_set(False) for o in vl.objects]
    for o in [rig]+obs: o.hide_set(False); o.select_set(True)
    vl.objects.active=rig; rig.data.bones['Root'].use_deform=True; sc.render.fps=60
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(f'godot/characters/{name}.glb'),export_format='GLB',use_selection=True,export_animations=True,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_optimize_animation_size=False,export_skins=True,export_yup=True,export_apply=True,export_def_bones=True); rig.data.bones['Root'].use_deform=False
BODYBONES={'Root','Hips','Spine','Chest','Neck','Head'}|{s+n for s in('Left','Right') for n in('Shoulder','UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot','Toes')}
OWNRIG=isinstance(B['joints']['hip'],str); clips=None if OWNRIG else borrowed(); SW=None
for r in R:
    CL={}; name=r+('_'+arg[1].replace(',','_') if want else '')
    if OWNRIG:      # the model's own file, in memory only: it is never saved
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(B['file'])); sc=bpy.context.scene; body=bpy.data.objects[B['object']]; rig=body.find_armature(); rig['seguir_rig_de_control']=0; g=[x.name for x in body.vertex_groups]; dfm={b.name for b in rig.data.bones if b.use_deform}
        SW=[top4({g[e.group]:e.weight for e in v.groups if g[e.group] in dfm}) for v in body.data.vertices]
        SW=[w or {'Hips':1.} for w in SW]
        for i,w in enumerate(SW):
            if SEAM(P[REF][i]): SW[i]=top4({b:(w.get(b,0)+w.get(flip(b),0))/2 for b in set(w)|{flip(x) for x in w}})
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
    mats={}
    if not OWNRIG:
        if SW is None: rig=make_rig('H',skeleton(REF)); SW=heat(rig); bpy.data.objects.remove(rig)
        rig=make_rig(r.title()+'Rig',skeleton(r))
    bones,ends=cloth(r); add_bones(rig,bones); gone=hidden(r); obs=[]
    if OWNRIG:
        import bmesh
        if keys and body.data.shape_keys: pass
        bm=bmesh.new(); bm.from_mesh(body.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[bm.faces[k] for k in gone],context='FACES'); bm.to_mesh(body.data); bm.free(); obs.append(body)
        for t in list(rig.animation_data.nla_tracks):
            if t.name not in CLIPS: rig.animation_data.nla_tracks.remove(t)
        rig.animation_data.action=None
    else:
        ks=[k for k in range(len(F)) if k not in gone]; V,fs,src=both(P[r],[F[k] for k in ks]); obs.append(mesh_object('Skin',V,fs,[FM[k] for k in ks]*2,[mat(n,c) for n,c in MATS],both_weights(src,SW),rig))
    for n in WEAR[r]:
        s=OUT[n]
        if 'on' in T[n]: V,fs,src=both([p[r] for p in s.v],s.f); obs.append(mesh_object(n,V,fs,s.m*2,[mat(n,T[n]['color']),mat('brass',COL['brass'])],both_weights(src,piece_weights(s)),rig))
        else: obs.append(hold(rig,s,n,r))
    for o in obs:      # flat colours reach Godot through the shader, not the viewport
        for m in o.data.materials:
            if m and o is not (body if OWNRIG else None): m.use_nodes=True; q=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED'); q.inputs['Base Color'].default_value=(*m.diffuse_color[:3],1); q.inputs['Roughness'].default_value=.85; m.use_backface_culling='kirt' not in o.name
    if not OWNRIG: lend(rig,clips)
    data=dict(chains=[dict(kind=k,root=ns[0],end=ns[-1],tip=round(l,4),**{a:(round(b*S_[r]/1000,4) if a=='radius' else b) for a,b in CLOTH[k].items() if a!='room'}) for k,ns,l in ends.values()],colliders=colliders(r,bones,ends,rig),legs=legs(r,rig))
    os.makedirs('godot/characters',exist_ok=True); json.dump(data,open(f'godot/characters/{name}_cloth.json','w'),indent=1); glb(rig,obs,name)
    if not OWNRIG:
        os.makedirs(W+f'../rigged/{name}',exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(W+f'../rigged/{name}/{name}_game.blend'))
        json.dump(dict(name=name,rig=rig.name,control=rig.name[:-3]+'Control',export_objects=[rig.name]+[o.name for o in obs],huesos_guia=['Root'],foot=dict(heel_back=round(.05*S_[r],3),ball_fwd=round(.13*S_[r],3)),springs=dict(chains=[ns for _,ns,_ in ends.values()])),open(W+f'../rigged/{name}/personaje.json','w'),indent=1)
    print('A rigged',name,'| bones',len([b for b in rig.data.bones if b.use_deform])+1,'| cloth chains',len(ends),'| colliders',len(data['colliders']))
