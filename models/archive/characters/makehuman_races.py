import bpy,gzip,math
from mathutils import Vector
B='work/vendor/mpfb/repo/src/mpfb/data/'; V=[];F=[];g=''
for l in open(B+'3dobjs/base.obj'):
    if l.startswith('v '): V.append(Vector(map(float,l.split()[1:4])))
    elif l.startswith('g '): g=l.split()[1]
    elif l.startswith('f ') and g=='body': F.append([int(t.split('/')[0])-1 for t in l.split()[1:]])
def T(v,n,w):
    for l in gzip.open(B+'targets/'+n+'.target.gz','rt'):
        p=l.split()
        if len(p)==4 and p[0].isdigit(): v[int(p[0])]+=w*Vector(map(float,p[1:]))
U='macrodetails/universal-%s-young-%smuscle-%sweight'
def both(n,w): return [('l-'.join(n.split('*')),w),('r-'.join(n.split('*')),w)]
R={'human':(.5,'average','average',[]),
'dwarf':(1,'max','max',[('torso/torso-scale-horiz-incr',.6)]+both('legs/*upperleg-scale-vert-decr',1)+both('legs/*lowerleg-scale-vert-decr',1)+both('arms/*upperarm-scale-vert-decr',.6)+both('feet/*foot-scale-incr',.6)+both('hands/*hand-scale-incr',.6)),
'elf':(.4,'average','min',[('neck/neck-scale-vert-incr',.6),('head/head-scale-horiz-decr',.4)]+both('legs/*lowerleg-scale-vert-incr',.7)+both('ears/*ear-shape-pointed',1)+both('ears/*ear-scale-vert-incr',1)),
'orc':(1,'max','average',[('torso/torso-vshape-incr',1),('torso/torso-muscle-dorsi-incr',1),('torso/measure-shoulder-dist-incr',1),('chin/chin-width-incr',1),('chin/chin-prognathism-incr',1)]+both('hands/*hand-scale-incr',.7)),
'goblin':(.5,'min','min',[('head/head-scale-horiz-incr',.7),('head/head-scale-vert-incr',.5),('nose/nose-scale-depth-incr',1)]+both('legs/*upperleg-scale-vert-decr',.8)+both('ears/*ear-scale-incr',1)+both('ears/*ear-shape-pointed',1)+both('ears/*ear-wing-incr',1)+both('feet/*foot-scale-incr',.8)+both('hands/*hand-scale-incr',.8))}
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc=bpy.context.scene; used=sorted({i for f in F for i in f}); ix={i:n for n,i in enumerate(used)}
for k,(m,mu,we,ts) in enumerate(R.values()):
    v=[p.copy() for p in V]
    for s,w in(('male',m),('female',1-m)):
        if w:
            T(v,U%(s,mu,we),w)
            for e in('african','asian','caucasian'): T(v,f'macrodetails/{e}-{s}-young',w/3)
    for n,w in ts: T(v,n,w)
    lo=min(v[i].y for i in used); me=bpy.data.meshes.new('m'); me.from_pydata([(v[i].x/10+k*1.15,-v[i].z/10,(v[i].y-lo)/10) for i in used],[],[[ix[i] for i in f] for f in F])
    me.shade_smooth(); q=bpy.data.objects.new('m',me); sc.collection.objects.link(q); print('T',list(R)[k],len(used),'height',round(q.dimensions.z,2))
sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.light='STUDIO'; sc.display.shading.show_cavity=True; sc.render.resolution_x=1700; sc.render.resolution_y=640
for n,d in(('a',(0,-1,0)),('b',(-.6,.8,.1))):
    c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=5.8; co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); d=Vector(d).normalized()
    co.location=Vector((2.3,0,.9))+d*9; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); sc.camera=co; sc.render.filepath=__import__('os').path.abspath('work/proto/surfaces_'+n+'.png'); bpy.ops.render.render(write_still=True)
