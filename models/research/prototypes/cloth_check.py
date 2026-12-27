# Do the legs stay inside the skirt while the character moves in Godot? Reads the glb and the poses Godot computed. From models/:
#   blender -b --factory-startup --python research/prototypes/cloth_check.py -- <motion folder> human [picture]
import bpy,sys,json,struct,math
import numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
a=sys.argv[sys.argv.index('--')+1:]; D,name=a[0],a[1]; PIC='picture' in a
b=open(f'godot/characters/{name}.glb','rb').read(); n=struct.unpack('<I',b[12:16])[0]; g=json.loads(b[20:20+n]); bn=b[28+n:]
def acc(i):
    x=g['accessors'][i]; v=g['bufferViews'][x['bufferView']]; t={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[x['componentType']]; c={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[x['type']]; o=v.get('byteOffset',0)+x.get('byteOffset',0)
    return np.frombuffer(bn,t,x['count']*c,o).reshape(x['count'],c)
names=[x.get('name') for x in g['nodes']]; M={}
for nd in g['nodes']:
    if 'mesh' in nd and 'skin' in nd:
        sk=g['skins'][nd['skin']]; ib=acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1); js=[names[j] for j in sk['joints']]; V,J,W,F,C=[],[],[],[],[]; off=0
        for p in g['meshes'][nd['mesh']]['primitives']:
            at=p['attributes']; v=acc(at['POSITION']); V.append(v); J.append(acc(at['JOINTS_0'])); w=acc(at['WEIGHTS_0']).astype(float); W.append(w/w.sum(1,keepdims=True)); f=acc(p['indices']).reshape(-1,3)+off; F.append(f); off+=len(v); C+=[tuple(g['materials'][p['material']]['pbrMetallicRoughness'].get('baseColorFactor',(.55,.5,.4,1)))]*len(f)
        M[nd['name']]=dict(V=np.concatenate(V),J=np.concatenate(J),W=np.concatenate(W),F=np.concatenate(F),ib=ib,js=js,C=C)
def posed(m,pose): 
    B=np.stack([np.vstack([np.array(pose[j]).reshape(3,4),[0,0,0,1]]) if j in pose else np.eye(4) for j in m['js']])@m['ib']; h=np.c_[m['V'],np.ones(len(m['V']))]; return np.einsum('vkij,vj,vk->vi',B[m['J']],h,m['W'])[:,:3]
clips=json.load(open(f'{D}/{name}_motion.json'))
still=[c for c,q in clips.items() if c!='idle' and max(abs(np.array(p['LeftUpperLeg'])-np.array(q[0]['LeftUpperLeg'])).max() for p in q)<.02]
if still: sys.exit(f'BROKEN the legs do not move in {still}: the recording is wrong, nothing was measured')
def dominant(m): return [m['js'][j[np.argmax(w)]] for j,w in zip(m['J'],m['W'])]
for m in M.values(): m['dom']=dominant(m); m['hang']=np.array(['Skirt' in d for d in m['dom']])
S=max((m for m in M.values() if m['hang'].any()),key=lambda m:np.ptp(m['V'][m['hang']][:,0]),default=None)
def rigid(pose):      # the same cloth without springs: it only follows the bone that holds it
    q=dict(pose); H=np.vstack([np.array(pose['Hips']).reshape(3,4),[0,0,0,1]]); ibh=S['ib'][S['js'].index('Hips')]
    for k,j in enumerate(S['js']):
        if 'Skirt' in j: q[j]=(H@ibh@np.linalg.inv(S['ib'][k]))[:3].ravel().tolist()
    return q
if S:
    bottom=S['V'][S['hang']][:,1].min(); top=S['V'][S['hang']][:,1].max(); size=max(m['V'][:,1].max() for m in M.values())/1.69; LEG=[]
    for k,m in M.items():
        if m is S or m['hang'].any(): continue
        LEG.append((m,np.array([d[-3:]=='Leg' and bottom+.03*size<v[1]<top+.02 for d,v in zip(m['dom'],m['V'])])))
    def count(pose):
        P=posed(S,pose); bt=BVHTree.FromPolygons([Vector(p) for p in P],S['F'].tolist()); bad=tot=0; deep=0
        for m,s in LEG:
            if s.any():
                for p in posed(m,pose)[s]:
                    p=Vector(p); q,nn,_,d=bt.find_nearest(p); tot+=1
                    if d>.004*size and (p-q).dot(nn)>.6*d: bad+=1; deep=max(deep,d)
        return bad,tot,deep*1000/size
    LIMIT=5; broken=0
    for c,rows in clips.items():
        for w,f in(('springs',lambda p:p),('without',rigid)):
            r=[count(f(p)) for p in rows[::2]]; mean=100*sum(x[0] for x in r)/sum(x[1] for x in r); broken+=w=='springs' and mean>LIMIT; print(f'A {name:11s} {c:13s} {w}: {100*sum(x[0] for x in r)/sum(x[1] for x in r):5.1f} % of the leg outside, worst frame {100*max(x[0]/x[1] for x in r):5.1f} %, {max(x[2] for x in r):4.0f} mm')
    print('A' if not broken else 'BROKEN',name,broken,'clips with more than',LIMIT,'% of the leg outside the skirt')
if PIC:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; mats={}; col=0; shots=[('walk',.0),('walk',.25),('jog',.1),('jog',.35),('run',.1),('run',.35),('jog-pivot',.5)]
    held={nd['name'] for nd in g['nodes'] if 'mesh' in nd and 'skin' not in nd}
    for c,t in shots:
        pose=clips[c][int(t*len(clips[c]))]; root=np.array(pose['Root']).reshape(3,4); hx,hz=pose['Hips'][3],pose['Hips'][11]
        for row,ang in enumerate((35,125)):
            ca,sa=math.cos(math.radians(ang)),math.sin(math.radians(ang)); fwd=root[:,1]*0+root[:,2]; turn=math.atan2(fwd[0],fwd[2]); cr,sr=math.cos(-turn),math.sin(-turn)
            def put(P,F,C,nm):
                X=P[:,0]-hx; Z=P[:,2]-hz; X,Z=cr*X+sr*Z,-sr*X+cr*Z; X,Z=ca*X+sa*Z,-sa*X+ca*Z; m=bpy.data.meshes.new(nm); m.from_pydata([(x+col*1.25,-z,y-row*2.0) for x,y,z in zip(X,P[:,1],Z)],[],F.tolist())
                for k in C:
                    if k not in mats: mats[k]=bpy.data.materials.new('m'); mats[k].diffuse_color=k
                u=list(dict.fromkeys(C)); [m.materials.append(mats[k]) for k in u]
                for p,k in zip(m.polygons,C): p.material_index=u.index(k)
                sc.collection.objects.link(bpy.data.objects.new(nm,m))
            for k,m in M.items(): put(posed(m,pose),m['F'],m['C'],k)
            for nd in g['nodes']:
                if nd.get('name') in held:
                    par=next(x for x in g['nodes'] if g['nodes'].index(nd) in x.get('children',[])); q=nd.get('rotation',[0,0,0,1]); L=Matrix.LocRotScale(Vector(nd.get('translation',(0,0,0))),__import__('mathutils').Quaternion((q[3],q[0],q[1],q[2])),Vector(nd.get('scale',(1,1,1)))); H=np.vstack([np.array(pose[par['name']]).reshape(3,4),[0,0,0,1]])@np.array(L)
                    for p in g['meshes'][nd['mesh']]['primitives']: v=acc(p['attributes']['POSITION']); f=acc(p['indices']).reshape(-1,3); put((np.c_[v,np.ones(len(v))]@H.T)[:,:3],f,[tuple(g['materials'][p['material']]['pbrMetallicRoughness'].get('baseColorFactor',(.5,.5,.5,1)))]*len(f),nd['name'])
        col+=1
    sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_cavity=True; sc.world=bpy.data.worlds.new('w'); sc.world.color=(.05,.05,.05); c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=8.9; o=bpy.data.objects.new('c',c); sc.collection.objects.link(o); o.location=(3.75,-9,-.05); o.rotation_euler=(math.pi/2,0,0); sc.camera=o; sc.render.resolution_x,sc.render.resolution_y=2000,930; sc.render.filepath=f'{D}/{name}.png'; bpy.ops.render.render(write_still=True)
