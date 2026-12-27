# Draft (docs/methods/body.md): our low-poly rings, landed on a CC0 body, then bound to it so every race moves them.
# From models/: blender -b --factory-startup --python research/prototypes/fit_low_poly.py
import bpy,bmesh,gzip,math,json,os
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
B='work/vendor/mpfb/repo/src/mpfb/data/'; OUT='work/proto/'; X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
RAW=[];SKIN=[];JOINT={};g=''
for l in open(B+'3dobjs/base.obj'):
    if l.startswith('v '): RAW.append(Vector(map(float,l.split()[1:4])))
    elif l.startswith('g '): g=l.split()[1]
    elif l.startswith('f '):
        f=[int(t.split('/')[0])-1 for t in l.split()[1:]]
        if g=='body': SKIN.append(f)
        elif g.startswith('joint-'): JOINT.setdefault(g[6:],set()).update(f)
TRI=[t for f in SKIN for t in ([f[0],f[1],f[2]],[f[0],f[2],f[3]])]; USED={i for f in SKIN for i in f}
def morph(v,n,w):
    for l in gzip.open(B+'targets/'+n+'.target.gz','rt'):
        p=l.split()
        if len(p)==4 and p[0].isdigit(): v[int(p[0])]+=w*Vector(map(float,p[1:]))
def lr(n,w): return [(n.replace('*','l-'),w),(n.replace('*','r-'),w)]
def body(male,muscle,weight,extra=(),height=1.0):
    v=[p.copy() for p in RAW]
    for s,w in(('male',male),('female',1-male)):
        if w:
            morph(v,f'macrodetails/universal-{s}-young-{muscle}muscle-{weight}weight',w)
            for e in('african','asian','caucasian'): morph(v,f'macrodetails/{e}-{s}-young',w/3)
    for n,w in extra: morph(v,n,w)
    lo=min(v[i].y for i in USED); return [Vector((p.x,-p.z,p.y-lo))*.1*height for p in v]
RACES={'human':(.75,'average','average'),
'dwarf':(1,'max','average',[('torso/torso-scale-horiz-incr',.5),('head/head-scale-horiz-incr',.5)]+lr('legs/*upperleg-scale-vert-decr',2)+lr('legs/*lowerleg-scale-vert-decr',2)+lr('arms/*upperarm-scale-vert-decr',1)+lr('feet/*foot-scale-incr',1),.86),
'elf':(.6,'average','min',[('neck/neck-scale-vert-incr',.5)]+lr('legs/*lowerleg-scale-vert-incr',1)+lr('legs/*upperleg-scale-vert-incr',.6),1.04),
'orc':(1,'max','average',[('torso/torso-vshape-incr',.5),('torso/measure-shoulder-dist-incr',1),('neck/neck-scale-horiz-incr',1)]+lr('feet/*foot-scale-incr',.8),1.1),
'goblin':(.6,'min','average',[('torso/torso-scale-vert-decr',.6)]+lr('legs/*upperleg-scale-vert-decr',1)+lr('feet/*foot-scale-incr',1.3),.72)}
FACES={'dwarf':[('head/head-square',.6),('head/head-scale-vert-incr',1.2),('head/head-scale-horiz-incr',.8),('head/head-scale-depth-incr',1.2),('nose/nose-scale-horiz-incr',1),('nose/nose-volume-incr',1),('eyebrows/eyebrows-trans-forward',1),('eyebrows/eyebrows-trans-down',.6),('chin/chin-width-incr',1),('chin/chin-bones-incr',.8)]+lr('cheek/*cheek-volume-incr',.8)+lr('hands/*hand-scale-incr',.6)+lr('hands/*hand-fingers-diameter-incr',1),
'elf':[('head/head-scale-horiz-decr',.3),('chin/chin-triangle',.7),('nose/nose-width2-decr',.6),('eyebrows/eyebrows-angle-up',1)]+lr('ears/*ear-shape-pointed',2.2)+lr('ears/*ear-scale-vert-incr',1)+lr('cheek/*cheek-bones-incr',1)+lr('feet/*foot-scale-incr',.7)+lr('eyes/*eye-corner1-up',1)+lr('eyes/*eye-scale-incr',.6)+lr('hands/*hand-fingers-length-incr',.7),
'orc':[('chin/chin-prognathism-incr',1),('chin/chin-width-incr',1),('chin/chin-bones-incr',1),('chin/chin-height-incr',.6),('eyebrows/eyebrows-trans-forward',.7),('eyebrows/eyebrows-trans-down',1),('forehead/forehead-trans-backward',1),('nose/nose-flaring-incr',1),('nose/nose-scale-horiz-incr',1),('nose/nose-point-up',.8),('mouth/mouth-scale-horiz-incr',.8),('mouth/mouth-lowerlip-volume-incr',.8)]+lr('ears/*ear-shape-pointed',1)+lr('eyes/*eye-scale-decr',.4)+lr('hands/*hand-scale-incr',.8)+lr('hands/*hand-fingers-diameter-incr',.8),
'goblin':[('head/head-scale-vert-incr',1.4),('head/head-scale-horiz-incr',1.6),('head/head-scale-depth-incr',1.4),('nose/nose-scale-depth-incr',1.3),('nose/nose-scale-vert-incr',.3),('nose/nose-hump-incr',1),('chin/chin-triangle',1),('chin/chin-prominent-incr',1),('forehead/forehead-trans-backward',.8),('mouth/mouth-scale-horiz-incr',1)]+lr('ears/*ear-shape-pointed',2)+lr('ears/*ear-scale-incr',1.5)+lr('ears/*ear-trans-up',1)+lr('ears/*ear-trans-backward',.6)+lr('legs/*lowerleg-scale-vert-decr',1.6)+lr('ears/*ear-wing-incr',1.5)+lr('eyes/*eye-scale-incr',1.2)+lr('cheek/*cheek-inner-decr',1)+lr('hands/*hand-scale-incr',1)}
for n_,x_ in FACES.items(): a_=RACES[n_]; RACES[n_]=(a_[0],a_[1],a_[2],a_[3]+x_,a_[4])
H=body(*RACES['human']); tree=BVHTree.FromPolygons(H,TRI); J={n:sum((H[i] for i in s),Vector())/len(s) for n,s in JOINT.items()}
hullbm=bmesh.new(); af=J['l-ankle']
for i in USED:
    if H[i].x>0 and H[i].z<.05: hullbm.verts.new(H[i])
r=bmesh.ops.convex_hull(hullbm,input=hullbm.verts); bmesh.ops.triangulate(hullbm,faces=hullbm.faces); HULL=BVHTree.FromBMesh(hullbm)
def cast(o,d,t=tree):
    h=t.ray_cast(o,d.normalized())[0]
    if h is None: raise RuntimeError(f'no surface from {o} towards {d}')
    return h
def near(p): return tree.find_nearest(p)[0]
def mix(a,b,t): return a.lerp(b,t)
V=[];F=[];PART=[]
def add(ps): i=len(V); V.extend(p.copy() for p in ps); return list(range(i,i+len(ps)))
def face(q,m): F.append(q); PART.append(m)
def bridge(a,b,m,closed=True):
    n=len(a)
    for i in range(n if closed else n-1): face([a[i],a[(i+1)%n],b[(i+1)%n],b[i]],m)
def ring8(c,u,v,start=0,keep=None):
    for _ in range(3):
        ps=[cast(c,u*math.cos(math.radians(start+45*j))+v*math.sin(math.radians(start+45*j))) for j in range(8)]
        c=c+((ps[0]+ps[4])/2-c)*.8+((ps[2]+ps[6])/2-c)*.8 if keep is None else c
    return ps
def frame(d,ref):
    d=d.normalized(); v=(ref-d*ref.dot(d)).normalized(); return d,v
# ── leg, bottom up; slot 0 medial, 2 front, 4 lateral, 6 back
hip,knee,ank=J['l-upper-leg'],J['l-knee'],J['l-ankle']; crotch=cast(Vector((.0005,hip.y,.3)),Z).z
def legring(a,b,t,tilt=0):
    d,u=frame(b-a,X); v=Y-d*Y.dot(d)-u*Y.dot(u); v.normalize(); v=(v+d*math.tan(math.radians(tilt))).normalized() if tilt else v
    return ring8(mix(a,b,t),u,v,180)
legs=[legring(ank,knee,t,s) for t,s in((.05,0),(.24,0),(.66,-6),(.90,0),(1.0,0))]+[legring(knee,hip,t) for t in(.11,.42,.70)]
sl=math.radians(24); u=Vector((math.cos(sl),0,math.sin(sl))); hc=Vector((hip.x*.98,hip.y,crotch+.012+(hip.x-.015)*math.tan(sl)))
groin=[]
for j in range(8):
    a=math.radians(180+45*j); d=u*math.cos(a)+Y*math.sin(a); h=tree.ray_cast(hc,d)[0]
    if h is None or h.x<.014: h=hc+d*((.014-hc.x)/d.x)
    groin.append(h)
legs+=[[near(mix(a,b,t)) for a,b in zip(legs[-1],groin)] for t in(.33,.66)]      # the hip ball bends most: two more rings
LEG=[add(p) for p in legs+[groin]]
for a,b in zip(LEG,LEG[1:]): bridge(a,b,'leg')
# ── foot: the ankle ring splits, the front half turns
fd=(J['l-foot-2']-J['l-foot-1']); fd.z=0; fd.normalize(); fl=Vector((-fd.y,fd.x,0)); fl=fl if fl.x>0 else -fl
c=Vector((ank.x,ank.y,.012)); heel={}
for s,a in((4,0),(5,50),(6,90),(7,130),(0,180)):
    p=cast(c,fl*math.cos(math.radians(a))-fd*math.sin(math.radians(a)),HULL); p.z=0; heel[s]=add([p])[0]
hm=add([Vector((c.x,c.y,0))])[0]; A=LEG[0]
for a,b in((4,5),(5,6),(6,7),(7,0)): face([A[a],A[b],heel[b],heel[a]],'foot')
def footring(q,tree_):
    top=cast(Vector((q.x,q.y,.2)),-Z,tree_).z; o=Vector((q.x,q.y,top*.42)); f=lambda a:cast(o,fl*math.cos(math.radians(a))+Z*math.sin(math.radians(a)),tree_)
    p=[f(180),f(138),f(90),f(45),f(0)]; m,l=p[0],p[4]; g=lambda t:Vector((mix(m,l,t).x,mix(m,l,t).y,0)); return p+[g(.95),g(.45),g(.05)]
ball=J['l-foot-1']+fl*.004; MID=add(footring(mix(ank+fd*.035,ball,.45),tree)); BALL=add(footring(ball,HULL))
op=[A[0],A[1],A[2],A[3],A[4],heel[4],hm,heel[0]]; bridge(op,MID,'foot'); bridge(MID,BALL,'foot')
o=Vector((ball.x,ball.y,.010))+fd*.022; toe=[];tip=[]
for a in(58,25,2,-25,-52):
    q=cast(o,fd*math.cos(math.radians(a))-fl*math.sin(math.radians(a)),HULL); i=mix(o,q,.88); z=cast(Vector((i.x,i.y,.2)),-Z,HULL).z; toe.append(Vector((q.x,q.y,z*.92))); tip.append(Vector((q.x,q.y,0)))
TOE=add(toe+[tip[4],mix(tip[0],tip[4],.45),tip[0]]); T=add(tip[1:4]); TIPTOE=T[1]; bridge(BALL,TOE,'foot'); low=[TOE[7],T[0],T[1],T[2],TOE[5]]
for i in range(4): face([TOE[i],TOE[i+1],low[i+1],low[i]],'foot')
for q in([TOE[6],low[0],low[1],low[2]],[TOE[6],low[2],low[3],low[4]],[hm,heel[0],heel[7],heel[6]],[hm,heel[6],heel[5],heel[4]]): face(q,'foot')
# ── shoulder: armpit found where a sideways ray jumps from the ribs into the arm
sh,el,wr=J['l-shoulder'],J['l-elbow'],J['l-hand']
def armpit(y):
    z=el.z; last=None
    while z<sh.z:
        h=cast(Vector((.03,y,z)),X)
        if last and h.x-last.x>.035: return last
        last=h; z+=.002
    raise RuntimeError('no armpit')
apex=armpit(sh.y+.005); ff=armpit(sh.y-.045); bf=armpit(sh.y+.055)
arm=(el-sh).normalized(); n=(X*1.3+arm).normalized(); up=Vector((-n.z,0,n.x)).normalized(); oc=mix(apex,sh,.62)
ray=lambda a:cast(oc,up*math.cos(math.radians(a))+Y*math.sin(math.radians(a)))
OPEN=[ray(0),ray(48),ray(95),bf,apex,ff,ray(-95),ray(-48)]
# ── torso: 9 columns per half
def front(z): return cast(Vector((.0003,-1,z)),Y)
def back(z): return cast(Vector((.0003,1,z)),-Y)
def seam(p): p=p.copy(); p.x=0; return p
side0=groin[4].z; pitz=J['l-clavicle'].z+.012; pit=front(pitz+.018); c7=back(J['neck'].z-.012)
def row(zf,zs,zb):
    f,b=front(zf),back(zb); c=Vector((0,(f.y+b.y)/2,zs)); w=cast(c,X).x; out=[seam(f)]
    for i in range(1,8):
        a=math.radians(22.5*i); e=math.cos(a); y=c.y+((f.y-c.y)*e if e>0 else (c.y-b.y)*e); z=zs+((zf-zs)*e if e>0 else (zb-zs)*-e)
        out.append(cast(c,Vector((w*math.sin(a),y,z))-c))
    return out+[seam(b)]
s=lambda t:side0+(apex.z-side0)*t
iliac=row(s(.20),s(.27),s(.24))
def above(t):      # rows that follow the leg's own ring, so they never cross it
    zs=[crotch+.035]+[groin[(k+1)%8].z+(.040 if k in(5,6) else .028) for k in range(7)]+[crotch+.045]; zs=[z+(p.z-z)*t for z,p in zip(zs,iliac)]
    f,b=front(zs[0]),back(zs[8]); out=[seam(f)]
    for i in range(1,8):
        c=Vector((0,(f.y+b.y)/2,zs[i])); g=groin[i%8]; a=mix(Vector((g.x,g.y,zs[i])),Vector((iliac[i].x,iliac[i].y,zs[i])),t*.7+.3); out.append(cast(c,a-c))
    return out+[seam(b)]
rows=[('pelvis',above(0)),('pelvis',above(.33)),('pelvis',above(.67)),('pelvis',iliac),('abdomen',row(s(.36),s(.37),s(.38))),('abdomen',row(s(.49),s(.49),s(.50))),('ribcage',row(s(.66),s(.62),s(.63))),('ribcage',row(s(.77),s(.75),s(.77))),('ribcage',row(s(.88),s(.88),s(.89)))]
IX=[add(p) for _,p in rows]
for (m,_),a,b in zip(rows[1:],IX,IX[1:]): bridge(a,b,m,False)
O=[None]*8
def girdle(zf,zb,fv,bv,sides):
    f,b=front(zf),back(zb); c=Vector((0,(f.y+b.y)/2,(zf+zb)/2)); hit=lambda p:cast(c,p-c)
    return add([seam(f),hit(mix(f,fv,.33)),hit(mix(f,fv,.67))]+sides+[hit(mix(b,bv,.67)),hit(mix(b,bv,.33)),seam(b)])
ap=apex.z; R1=girdle(ap+.0,ap+.005,ff,bf,[ff,apex,bf]); R2=girdle(mix(Vector((ap,0,0)),Vector((pitz,0,0)),.52).x,ap+(c7.z-ap)*.36,OPEN[6],OPEN[2],[OPEN[6],Vector((0,0,-9)),OPEN[2]]); R3=girdle(pitz-.016,ap+(c7.z-ap)*.68,OPEN[7],OPEN[1],[OPEN[7],OPEN[0],OPEN[1]])
bridge(IX[-1],R1,'girdle',False)
for a,b in((R1,R2),(R2,R3)):
    for i in(0,1,2,5,6,7): face([a[i],a[i+1],b[i+1],b[i]],'girdle')
nc=(pit+c7)/2; nv=(c7-pit).normalized(); nb=[seam(pit)]+[cast(nc,X*math.sin(math.radians(22.5*i))-nv*math.cos(math.radians(22.5*i))) for i in range(1,8)]+[seam(c7)]
tr=[]
for i in range(9):
    p=near(mix(V[R3[i]],nb[i],.5)); tr.append(seam(p) if i in(0,8) else p)
def neckring(t,tilt):
    c=mix(J['neck'],J['head'],t); v=Vector((0,math.cos(tilt),math.sin(tilt))); ps=[cast(c+X*.0003,X*math.sin(math.radians(22.5*i))-v*math.cos(math.radians(22.5*i))) for i in range(9)]; ps[0]=seam(ps[0]); ps[8]=seam(ps[8]); return ps
TR,NB,N1,N2=add(tr),add(nb),add(neckring(.10,math.radians(22))),add(neckring(.30,math.radians(18)))
bridge(R3,TR,'girdle',False); bridge(TR,NB,'neck',False); bridge(NB,N1,'neck',False); bridge(N1,N2,'neck',False)
# pelvis floor
h=[LEG[-1][(k+1)%8] for k in range(8)]; L=IX[0]; zf=(crotch+.045+crotch)/2
S=add([seam(near(Vector((0,groin[1].y*.75,crotch+.02)))),Vector((0,hip.y,crotch)),seam(near(Vector((0,groin[7].y,crotch+.03))))])
for i in range(1,7): face([L[i],L[i+1],h[i],h[i-1]],'pelvis')
for q in([L[0],L[1],h[0],S[0]],[S[0],h[0],h[7],S[1]],[S[1],h[7],h[6],S[2]],[S[2],h[6],L[7],L[8]]): face(q,'pelvis')
# ── arm
def armring(a,b,t,d=None):
    d,v=frame(d or b-a,Y); u=v.cross(d); u=u if u.x>0 else -u; return ring8(mix(a,b,t),u,v)
da,db=(el-sh).normalized(),(wr-el).normalized()      # at the elbow the rings turn little by little from one bone to the other
arms=[armring(sh,el,t) for t in(.36,.58,.78)]+[armring(sh,el,.89,da*.75+db*.25),armring(sh,el,1.0,da+db),armring(el,wr,.13,da*.25+db*.75)]+[armring(el,wr,t) for t in(.32,.62,.97)]
prev=[R3[4],R3[5],R2[5],R1[5],R1[4],R1[3],R2[3],R3[3]]; ac=sum(arms[0],Vector())/8
BALLC=[list(sum(OPEN,Vector())/8)]
for t in(.25,.50,.75):      # the shoulder ball
    c=mix(oc,ac,t); pts=[]
    for j in range(8):
        p=mix(OPEN[j],arms[0][j],t); pts.append(near(p) if j in(3,4,5) else cast(c,p-c))
    cur=add(pts); BALLC.append(list(sum(pts,Vector())/8)); bridge(prev,cur,'girdle'); prev=cur
ARMC=BALLC+[list(sum(p,Vector())/8) for p in arms]
for k,p in enumerate(arms): cur=add(p); bridge(prev,cur,'girdle' if k==0 else 'arm'); prev=cur
V[R2[4]]=V[R1[4]].copy(); loose=R2[4]
exec(open('research/prototypes/low_poly_head.py').read())
exec(open('research/prototypes/low_poly_hand.py').read())
KEEP={HX[i] for i in HX if STEP[i] in(0,1,2,5,6,9) or i in THROAT}|{HX[i] for i in HX if STEP[i] in(3,4) and HP[i].x<.046 and HP[i].z<1.545}|{i for f,m in zip(F,PART) if m.startswith(('eyeball','head lid','hand','foot')) for i in f}|{loose}
exec(open('research/prototypes/surface_fit.py').read())
if not os.environ.get('NO_FIT'): surface_fit()
V[R2[4]]=V[R1[4]].copy()
# ── bind: triangle of the human body, plus the offset in that triangle's own frame
def tri(v,i): return [v[k] for k in TRI[i]]
BIND=[]
OWN=[k for k,t in enumerate(TRI) if sum(H[i].x for i in t)>=0]; own=BVHTree.FromPolygons(H,[TRI[k] for k in OWN])      # skin of its own side only: between the thighs the other leg may be nearer
for p in V: q,_,i,_=own.find_nearest(p); i=OWN[i]; BIND.append((i,q,p-q))
def basis(t): a=(t[1]-t[0]).normalized(); n=(t[1]-t[0]).cross(t[2]-t[0]).normalized(); return Matrix((a,n.cross(a),n)).transposed()
DEEP={i for f,m in zip(F,PART) if m in('leg','pelvis') for i in f if BIND[i][2].length>.008}      # inside the crotch: follows where the skin goes, not how one small triangle turns
TALL=max(p.z for p in H)
def follow(v,scale):
    out=[]; s_=max(p.z for p in v)/TALL
    for k,(i,q,off) in enumerate(BIND):
        a,b=tri(H,i),tri(v,i); p=barycentric_transform(q,*a,*b)+(off*s_ if k in DEEP else basis(b)@basis(a).inverted()@off*scale); out.append(p)
    for k in seamed: out[k].x=0
    k_=out[HX[10]].x/V[HX[10]].x      # the inner corner of the mouth follows the border: bound to the skin it could land on the other lip
    for j_,rf in((HX[LF[10]],(10,25,9)),(HX[128],(LF[25],LF[9]))): out[j_]=sum((out[HX[q]] for q in rf),Vector())/len(rf)+(V[j_]-sum((V[HX[q]] for q in rf),Vector())/len(rf))*k_
    c,r=ball(v)      # the eyeball is rigid
    for k in range(EB0,EB1): out[k]=c+(V[k]-EC)*(r/ER)
    return out
seamed=[i for i,p in enumerate(V) if abs(p.x)<1e-5]
def folds(P):
    bad=[]
    for n,f in enumerate(F):
        if len(f)==3: continue
        a,b,c,d=[P[i] for i in f]; k=min((b-a).cross(c-a).normalized().dot((c-a).cross(d-a).normalized()),(c-b).cross(d-b).normalized().dot((d-b).cross(a-b).normalized())); bad+=[(PART[n],tuple(round(1000*c) for c in (a+b+c+d)/4))] if k<0 else []
    return len(bad),bad[:8]
print('T deep',sorted(DEEP)); print('T triangles in the half',sum(len(f)==3 for f in F),'| whole body triangles',2*sum(len(f)-2 for f in F),'| head',2*sum(len(f)-2 for f,m in zip(F,PART) if m.startswith('head')))
res={}
# what the CC0 head misses against face.toml, corrected in every race: nose too flat, eyes with no tilt, ears upright
BASE=[('nose/nose-scale-depth-incr',.45)]+lr('eyes/*eye-corner2-down',1.0)+lr('ears/*ear-rot-backward',.6)+lr('ears/*ear-scale-incr',.35)
for name,args in RACES.items():
    args=(*args[:3],[*(args[3] if len(args)>3 else []),*BASE],*args[4:]); v=body(*args); P=follow(v,args[4] if len(args)>4 else 1); t=BVHTree.FromPolygons(v,TRI); d=[(p-t.find_nearest(p)[0]).length for k,p in enumerate(P) if k!=loose]
    lm=bpy.data.meshes.new('lp'); lm.from_pydata(P,[],F); lt=BVHTree.FromPolygons(P,F); top=P[N2[0]].z; wz=P[W8[0]]
    gap=[(v[i]-lt.find_nearest(v[i])[0]).length for i in USED if v[i].x>.002 and v[i].z<top-.02 and not (v[i].x>wz.x-.03*(wz.x/.4) and v[i].z<P[R1[4]].z)]
    res[name]=(v,P); print('T',name,'folded',folds(P),'| height to neck %.2f'%top,'| skin to low poly mean %.1f mm, 95%% under %.0f mm'%(1000*sum(gap)/len(gap),1000*sorted(gap)[int(.95*len(gap))]))
RI=sorted(i for i in USED if H[i].z>1.36 and abs(H[i].x)<.16); RN={i:n for n,i in enumerate(RI)}; RF=[[RN[i] for i in f] for f in SKIN if all(i in RN for i in f)]      # the CC0 head, for face_sheet.py
json.dump({'faces':F,'lid_back':L2,'throat':RING,'landmark':{k:HX[i] for k,i in dict(crown=291,brow=281,eye_inner=60,eye_outer=62,nose_root=274,nose_tip=288,nose_base=287,mouth=286,mouth_corner=10,chin=284,ear_top=EARTOP,ear_bottom=EARLOW,ear_front=132,nape=297,forehead=289,occiput=293,head_side=99).items()}|{'crotch':S[1],'heel':heel[6],'toe':TIPTOE,'shoulder_top':R3[4],'fingertip':HAND_TIP},
'rings':{'knee':[list(sum((V[i] for i in r),Vector())/8) for r in LEG],'elbow':ARMC},'joints':{n:{j:list(sum((v[i] for i in JOINT[j]),Vector())/len(JOINT[j])) for j in JOINT} for n,(v,P) in res.items()},'part':PART,'face':FACE_,'eyeball':{k:(lambda b:[list(b[0]),b[1]])(ball(v)) for k,(v,P) in res.items()},'head_id':{str(i):HX[i] for i in HX},'ruler':{'faces':RF,'races':{k:[list(v[i]) for i in RI] for k,(v,P) in res.items()}},'races':{k:[list(p) for p in P] for k,(v,P) in res.items()}},open(OUT+'fit.json','w'))
# ── pictures
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc=bpy.context.scene; sc.world=bpy.data.worlds.new('w'); sc.render.engine='BLENDER_WORKBENCH'; sh_=sc.display.shading; sh_.light='STUDIO'; sh_.color_type='OBJECT'
def obj(P,FF,x,col,wire=False,mirror=True,smooth=False):
    bm=bmesh.new(); vs=[bm.verts.new(p) for p in P]
    for f in FF: bm.faces.new([vs[i] for i in f])
    bmesh.ops.delete(bm,geom=[q for q in bm.verts if not q.link_faces],context='VERTS'); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); me=bpy.data.meshes.new('m'); bm.to_mesh(me); q=bpy.data.objects.new('m',me); sc.collection.objects.link(q); q.location.x=x; q.color=col
    if mirror: q.modifiers.new('x','MIRROR')
    if wire: w=q.modifiers.new('w','WIREFRAME'); w.thickness=.0035; w.use_replace=True
    if smooth: me.shade_smooth()
    return q
ONLY=os.environ.get('FIT_ONLY')      # e.g. FIT_ONLY=head,hand renders only those pictures
def shot(name,d,c,scale,rx,ry):
    if ONLY and not any(name.startswith(k) for k in ONLY.split(',')): return
    cm=bpy.data.cameras.new('c'); cm.type='ORTHO'; cm.ortho_scale=scale; co=bpy.data.objects.new('c',cm); sc.collection.objects.link(co); d=Vector(d).normalized(); co.location=Vector(c)+d*9; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); sc.camera=co; sc.render.resolution_x,sc.render.resolution_y=rx,ry; sc.render.filepath=os.path.abspath(OUT+name); bpy.ops.render.render(write_still=True)
grey,black=(.78,.78,.78,1),(0,0,0,1); order_races=list(RACES); g=1.12; objs=[]
for k,n in enumerate(order_races): objs+=[obj(res[n][1],F,k*g,grey),obj(res[n][1],F,k*g,black,True)]
shot('fit_front.png',(0,-1,.0),(2*g,0,.86),5.8,1800,640)
for o in objs: o.rotation_euler.z=math.radians(-38)
shot('fit_quarter.png',(0,-1,.18),(2*g,0,.86),5.8,1800,640)
for o in objs: o.rotation_euler.z=math.radians(145)
shot('fit_back.png',(0,-1,.18),(2*g,0,.86),5.8,1800,640)
for o in objs: bpy.data.objects.remove(o)
v,P=res['human']; objs=[obj(v,SKIN,-.95,(.75,.6,.5,1),False,False,True),obj(P,F,0,grey),obj(P,F,0,black,True),obj(P,F,.95,grey)]
shot('fit_method.png',(0,-1,.05),(0,0,.82),3.0,1500,900)
for o in objs: o.rotation_euler.z=math.radians(-90)
shot('fit_side.png',(0,-1,.05),(0,0,.82),3.0,1500,900)

for o in objs: bpy.data.objects.remove(o)
objs=[]
for k,n in enumerate(order_races):
    v,P=res[n]; e=v[max(USED,key=lambda i:v[i].z)].z-.125; ff_=[f for f,m in zip(F,PART) if m.startswith('head') or m=='neck']
    for w in(0,1): q=obj([p-Vector((0,-.05,e)) for p in P],ff_,k*.3,black if w else grey,bool(w)); objs.append(q); q.scale=(1,1,1)
for q in objs:
    if q.modifiers.get('w'): q.modifiers['w'].thickness=.0008
for nm,a in(('front',0),('quarter',-40),('side',-90)):
    for o in objs: o.rotation_euler.z=math.radians(a)
    shot('head_'+nm+'.png',(0,-1,0),(.6,0,0),1.5,2000,470)

for o in objs: bpy.data.objects.remove(o)
objs=[]; v,P=res['human']; ff_=[f for f,m in zip(F,PART) if m.startswith('hand')]; c=mix(wr,M[1],.9)
for k,rot in enumerate((dor,-dor,rad_)):
    R=Matrix((along.cross(rot),-rot,along)).to_3x3() if k<2 else Matrix((along.cross(rad_),-rad_,along)).to_3x3()
    for w in(0,1): q=obj([R@(p-c) for p in P],ff_,k*.24,black if w else grey,bool(w),False); objs.append(q)
    q=obj([R@(p-c) for p in v],[f for f in SKIN if all((H[i]-c).length<.13 and (H[i]-wr).dot(along)>-.02 for i in f)],k*.24,(.75,.6,.5,1),False,False,True); q.location.z=-.25; objs.append(q)
for q in objs:
    if q.modifiers.get('w'): q.modifiers['w'].thickness=.0008
shot('hand.png',(0,-1,0),(.24,0,-.12),.75,1500,1040)
