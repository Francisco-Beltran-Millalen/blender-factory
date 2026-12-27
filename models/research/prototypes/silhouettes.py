# The black-shape test (https://unity.com/blog/design-recognizable-video-game-characters), measured. From models/, after fit_low_poly.py:
# blender -b --factory-startup --python research/prototypes/silhouettes.py
# 1. our human against the CC0 head, 2. every head against every other, both seen from the front and the side at the same height.
import bpy,json,math,os,sys,tempfile,itertools
import numpy as np
from mathutils import Vector,Matrix
D=json.load(open('work/proto/fit.json')); N=300; LEAST=.955; MOST=.93      # LEAST: overlap with the ruler; MOST: overlap between two races. Our own limits
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sc.render.film_transparent=True; sc.render.resolution_x=sc.render.resolution_y=N; sc.display.render_aa='OFF'
cm=bpy.data.cameras.new('c'); cm.type='ORTHO'; cm.ortho_scale=1.5; co=bpy.data.objects.new('c',cm); sc.collection.objects.link(co); sc.camera=co; co.rotation_euler=(math.pi/2,0,0); co.location=(0,-9,0)
def shape(P,F,turn,chin,crown):
    me=bpy.data.meshes.new('m'); me.from_pydata(P,[],F); o=bpy.data.objects.new('m',me); sc.collection.objects.link(o); md=o.modifiers.new('x','MIRROR') if min(p[0] for p in P)>-.01 else None
    s=1/(crown-chin); ys=[p[1] for p in P if chin<p[2]<=crown]; m=(min(ys)+max(ys))/2; o.matrix_world=Matrix.Rotation(turn,4,'Z')@Matrix.Scale(s,4)@Matrix.Translation((0,-m,-(chin+crown)/2))
    path=os.path.join(tempfile.gettempdir(),f'sil_{os.getpid()}.png'); sc.render.filepath=path; bpy.ops.render.render(write_still=True); im=bpy.data.images.load(path); a=np.array(im.pixels[:]).reshape(N,N,4)[:,:,3]>.5; bpy.data.images.remove(im); os.remove(path); bpy.data.objects.remove(o)
    lo=int(N*(.5-.5/1.5)); a[:lo]=False; return a      # below the chin does not count
hf=[f for f,m in zip(D['faces'],D['part']) if m.startswith(('head','eyeball')) or m=='neck']; S={}
for r,P in D['races'].items():
    c,k=P[D['landmark']['chin']][2],P[D['landmark']['crown']][2]; S[r]=[shape(P,hf,t,c,k) for t in(0,-math.pi/2)]
P=D['races']['human']; RP=D['ruler']['races']['human']; c,k=P[D['landmark']['chin']][2],P[D['landmark']['crown']][2]; R=[shape(RP,D['ruler']['faces'],t,c,k) for t in(0,-math.pi/2)]
iou=lambda a,b:(a&b).sum()/(a|b).sum(); bad=False
for n,a,b in zip(('front','side'),S['human'],R):
    v=iou(a,b); print(f'T human against the ruler, {n}: {v:.3f}')
    if v<LEAST: print(f'OFF     the {n} outline left the ruler: {v:.3f} under {LEAST}'); bad=True
for a,b in itertools.combinations(S,2):
    v=[iou(x,y) for x,y in zip(S[a],S[b])]; print(f'T {a:7}{b:7} front {v[0]:.3f} side {v[1]:.3f}')
    if min(v)>MOST: print(f'ALIKE   {a} and {b} are hard to tell apart by the head in black: {v[0]:.2f} and {v[1]:.2f}')      # a warning: hair, beard and body also count
full=np.vstack([np.hstack([S[r][k] for r in S]) for k in(1,0)]); img=bpy.data.images.new('s',full.shape[1],full.shape[0]); px=np.ones((*full.shape,4),np.float32); px[full,:3]=0.02; px[~full,:3]=.8; img.pixels=px.ravel().tolist(); img.filepath_raw=os.path.abspath('work/proto/silhouettes.png'); img.file_format='PNG'; img.save()
sys.stdout.flush(); os._exit(int(bad))
