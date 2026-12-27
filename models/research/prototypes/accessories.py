# Dresses a model of bodies.toml with the recipes of accessories.toml, checks everything and draws it. From models/:
#   blender -b --factory-startup --python research/prototypes/accessories.py -- races
#   blender -b --factory-startup --python research/prototypes/accessories.py -- goblin-v14 smith      (another outfit, or pieces: hood,beard,axe)
# Writes work/proto/dressed_<model>.blend and .png. Never writes the model's own file.
import bpy,math,os,sys,tomllib,fnmatch
from collections import defaultdict,Counter
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
arg=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['races']; FLAG={'check','rig'}&set(arg); arg=[a for a in arg if a not in FLAG]; BODY=arg[0]; W=os.path.abspath('work/proto')+'/'
T=tomllib.load(open('accessories.toml','rb')); B=tomllib.load(open('bodies.toml','rb')); COL=T.pop('colors'); OUTFIT=T.pop('outfits'); T_CLOTH=T.pop('cloth'); T_GRIP=.45
if BODY not in B: sys.exit('no such model; choose '+', '.join(B))
B=B[BODY]
clamp=lambda x,a=0,b=1:max(a,min(b,x))
def table(t,x):
    "value at x of [[x,y],...], straight between the points"
    if x<=t[0][0]: return t[0][1]
    for (a,p),(b,q) in zip(t,t[1:]):
        if x<=b: return p+(q-p)*(x-a)/max(b-a,1e-9)
    return t[-1][1]
# ── 1. the model: positions of every shape, left half, limb of every face, joints
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(B['file'])); ob=bpy.data.objects[B['object']]; me=ob.data; MW=ob.matrix_world.copy()
R=B.get('shapes',[BODY]); keys=me.shape_keys.key_blocks if me.shape_keys else None
P={r:[MW@d.co for d in (keys[r] if r in (keys or {}) else keys[0]).data] if keys else [MW@v.co for v in me.vertices] for r in R}; REF=R[0]
F=[list(p.vertices) for p in me.polygons]; FM=[p.material_index for p in me.polygons]; MATS=[(m.name,tuple(m.diffuse_color)) if m and BODY=='races' else ('skin',(*COL['skin'],1)) for m in me.materials] or [('skin',(*COL['skin'],1))]
J={}
for n,j in B['joints'].items():
    if isinstance(j,str): rig=ob.find_armature(); J[n]=rig.matrix_world@rig.data.bones[j].head_local
    else: J[n]=Vector(j)
def dist(p,a,b): t=clamp((p-a).dot(b-a)/(b-a).length_squared); return (p-a-(b-a)*t).length
def nearest(c):
    if c.z>J['head'].z: return 'head'
    lo=Vector((0,J['hip'].y,J['hip'].z)); bones={'torso':[(lo,J['neck'])],'neck':[(J['neck'],J['head'])],'arm':[(J['shoulder'],J['elbow']),(J['elbow'],J['wrist'])],'leg':[(J['hip'],J['knee']),(J['knee'],J['ankle'])],'hand':[(J['wrist'],J['wrist']+(J['wrist']-J['elbow'])*.5)],'foot':[(J['ankle'],Vector((J['ankle'].x,J['ankle'].y-.1,0)))]}
    wide={'torso':abs(J['shoulder'].x)*.75}
    return min(bones,key=lambda n:min(dist(c,*s) for s in bones[n])-wide.get(n,0))
def named(n): return next((l for l,ps in B['map'].items() if any(fnmatch.fnmatch(n,p) for p in ps)),'skip')
if B['limbs']=='attribute': names=list(me['parts']); LIMB=[named(names[d.value]) for d in me.attributes['part'].data]
elif B['limbs']=='groups':
    dom=[max(((ob.vertex_groups[g.group].name,g.weight) for g in v.groups),key=lambda x:x[1],default=('',0))[0] for v in me.vertices]; LIMB=[Counter(named(dom[i]) for i in f).most_common(1)[0][0] for f in F]
else: LIMB=[nearest(sum((P[REF][i] for i in f),Vector())/len(f)) for f in F]
par=list(range(len(P[REF])))      # loose islands (eyes, teeth, ears) are never dressed
def root(a):
    while par[a]!=a: par[a]=par[par[a]]; a=par[a]
    return a
for f in F:
    for a,b in zip(f,f[1:]): par[root(a)]=root(b)
main=Counter(root(i) for f in F for i in f).most_common(1)[0][0]; LIMB=['skip' if root(f[0])!=main else l for f,l in zip(F,LIMB)]
if min(p.x for p in P[REF])<-1e-4:      # a whole model: work on its left half
    keep=[k for k,f in enumerate(F) if min(P[REF][i].x for i in f)>-1e-4]
    if any(min(P[REF][i].x for i in F[k])<-1e-4<1e-4<max(P[REF][i].x for i in F[k]) for k in range(len(F))): print('A warning: the model has no edge down the middle')
    F=[F[k] for k in keep]; FM=[FM[k] for k in keep]; LIMB=[LIMB[k] for k in keep]
for k,f in enumerate(F):      # the ball of the shoulder belongs to the arm, whatever the model calls it
    c=sum((P[REF][i] for i in f),Vector())/len(f)
    if LIMB[k]=='torso' and c.x>J['shoulder'].x*.9 and (c-J['shoulder']).dot((J['elbow']-J['shoulder']).normalized())>-.04: LIMB[k]='arm'
hp=[P[REF][i] for k,l in enumerate(LIMB) if l=='head' for i in F[k]]; mid_=[p.y for p in hp if abs(p.x)<1e-5 and p.z>(max(q.z for q in hp)+J['head'].z)/2]; EAR=.45*(max(mid_)-min(mid_))
for k,f in enumerate(F):      # what stands out from the side of the head is an ear, marked or not
    if LIMB[k]=='head' and max(P[REF][i].x for i in f)>EAR: LIMB[k]='skip'
HW=max(P[REF][i].x for k,l in enumerate(LIMB) if l=='head' for i in F[k])
TOP={r:max(P[r][i].z for f,l in zip(F,LIMB) if l=='head' for i in f) for r in R}; LOW={r:min(P[r][i].z for f in F for i in f) for r in R}; S_={r:(TOP[r]-LOW[r])/1.694 for r in R}
def mm(r,x): return x/1000*S_[r]
SKF=[k for k,l in enumerate(LIMB) if l!='skip']; SEAM=lambda p:abs(p.x)<1e-5
def normals(Q):
    N=defaultdict(Vector)
    for k in SKF:
        f=F[k]; n=(Q[f[2]]-Q[f[0]]).cross(Q[f[-1]]-Q[f[1]]) if len(f)>3 else (Q[f[1]]-Q[f[0]]).cross(Q[f[2]]-Q[f[0]])
        for i in f: N[i]+=n.normalized()
    for i in N:
        if SEAM(P[REF][i]): N[i].x=0
        N[i].normalize()
    return N
NR={r:normals(P[r]) for r in R}; SKIN={r:BVHTree.FromPolygons(P[r],[F[k] for k in SKF]) for r in R}
print('A model',BODY,'| faces in half',len(F),dict(Counter(LIMB)),'| shapes',R)
# ── 2. body coordinates of a point of the reference shape
hv=[P[REF][i] for k,l in enumerate(LIMB) if l=='head' for i in F[k]]; CROWN=TOP[REF]; hs=[p for p in hv if p.z>J['head'].z+.6*(CROWN-J['head'].z)]; HY=(min(p.y for p in hs)+max(p.y for p in hs))/2
CHIN=min(p.z for p in hv if p.y<HY-.45*(HY-min(q.y for q in hv))); TY=(J['hip'].y+J['neck'].y)/2
tip=lambda l,j:max(((P[REF][i]-J[j]).dot((J[j]-J['elbow']).normalized()) if l=='hand' else J[j].y-P[REF][i].y) for k,m in enumerate(LIMB) if m==l for i in F[k])
HANDL,FOOTL=tip('hand','wrist'),tip('foot','ankle')
def chain(p,a,b,c):
    u=(p-J[a]).dot(J[b]-J[a])/(J[b]-J[a]).length_squared; v=(p-J[b]).dot(J[c]-J[b])/(J[c]-J[b]).length_squared; return 1+v if v>0 and u>.8 else min(u,1)
def along(limb,p):
    if limb=='arm': return chain(p,'shoulder','elbow','wrist')
    if limb=='leg': return chain(p,'hip','knee','ankle')
    if limb=='neck': return (p-J['neck']).dot(J['head']-J['neck'])/(J['head']-J['neck']).length_squared
    if limb=='hand': return (p-J['wrist']).dot((J['wrist']-J['elbow']).normalized())/HANDL
    if limb=='foot': return (J['ankle'].y-p.y)/FOOTL
    return height(p)
def height(p): return (p.z-J['hip'].z)/(J['neck'].z-J['hip'].z)
def turn(limb,p): return math.degrees(math.atan2(max(p.x,0),(HY if limb=='head' else TY)-p.y))
def hh(p): return (p.z-CHIN)/(CROWN-CHIN)
# ── 3. pieces
class Piece:
    def __init__(s,name): s.name=name; s.v=[]; s.f=[]; s.m=[]; s.limb=[]; s.src=[]; s.outer=set(); s.par={}; s.hung={}      # par: the vertex it grew from; hung: on which chain of bones it hangs
    def add(s,pos,outer=True): s.v.append(pos); s.outer|={len(s.v)-1} if outer else set(); return len(s.v)-1
    def face(s,f,m=0,limb=None,src=None): s.f.append(f); s.m.append(m); s.limb.append(limb); s.src.append(src)
def edges(s):
    n=defaultdict(list)
    for k,f in enumerate(s.f):
        for a,b in zip(f,f[1:]+f[:1]): n[frozenset((a,b))].append((a,b,k))
    return [e[0] for e in n.values() if len(e)==1 and not all(SEAM(s.v[i][REF]) for i in e[0][:2])]
def grow(s,es,where,outer=True):
    es=[e[:2] for e in es]; new={i:s.add({r:where(i,r) for r in R},outer) for i in dict.fromkeys(i for e in es for i in e)}
    s.par.update({j:i for i,j in new.items()})
    for i,j in new.items():
        if SEAM(s.v[i][REF]):
            for r in R: s.v[j][r].x=0
    for a,b in es: s.face([b,a,new[a],new[b]])
    return new,[(new[a],new[b]) for a,b in es]
def patch(rec):
    "copy the skin and cut it exactly where the recipe says; a cut near a vertex uses the vertex"
    V=[]; NV=[]; ids={}; polys=[]; cut=set()
    def vert(i):
        if i not in ids: ids[i]=len(V); V.append({r:P[r][i].copy() for r in R}); NV.append({r:NR[r][i].copy() for r in R})
        return ids[i]
    for reg in rec['on']:
        pl=[([vert(i) for i in F[k]],k,True) for k in range(len(F)) if LIMB[k]==reg['limb']]; l=reg['limb']; fs=[]
        if 'from' in reg: fs.append(lambda p:along(l,p)-reg['from'])
        if 'to' in reg: fs.append(lambda p:reg['to']-along(l,p))
        if 'above' in reg: fs.append(lambda p:height(p)-reg['above'])
        if 'below' in reg: fs.append(lambda p:reg['below']-height(p))
        if 'round' in reg: fs+= [lambda p:(turn(l,p)-reg['round'][0]+(1 if reg['round'][0]==0 else 0))/90,lambda p:(reg['round'][1]-turn(l,p))/90]
        if 'line' in reg: sg=1 if reg['side']=='over' else -1; fs.append(lambda p:sg*(hh(p)-table(reg['line'],turn('head',p))))
        if rec.get('mouth') and 'mouth' in B: my,mz,mw=B['mouth']; fs.append(lambda p:1 if p.y>HY else math.hypot(p.x/mw,(p.z-mz)/(mw*.36))-1)
        for fn in fs:
            val={i:fn(V[i][REF]) for f,_,_ in pl for i in f}; new={}
            for f,_,_ in pl:
                for a,b in zip(f,f[1:]+f[:1]):
                    if val[a]*val[b]<0:
                        w=val[a]/(val[a]-val[b])
                        if w<.18: val[a]=0
                        elif w>.82: val[b]=0
            out=[]
            for f,k,whole in pl:
                if all(val[i]>=0 for i in f) and any(val[i]>0 for i in f): out.append((f,k,whole)); continue
                if not any(val[i]>0 for i in f): continue
                g=[]
                for a,b in zip(f,f[1:]+f[:1]):
                    if val[a]>=0: g.append(a)
                    if val[a]*val[b]<0:
                        e=(min(a,b),max(a,b))
                        if e not in new:
                            x,y=e; w=val[x]/(val[x]-val[y]); new[e]=len(V); V.append({r:V[x][r].lerp(V[y][r],w) for r in R}); NV.append({r:NV[x][r].lerp(NV[y][r],w).normalized() for r in R})
                        g.append(new[e])
                if len(g)>4:      # a corner cut off leaves five sides: one quad and one triangle
                    out.append((g[:4],k,False)); g=[g[0]]+g[3:]
                if len(g)>2: out.append((g,k,False))
            pl=out
        polys+=pl
    # crumbs: pieces of one or two faces beside an ear or a mouth
    own=defaultdict(list)
    for n,(f,_,_) in enumerate(polys):
        for a,b in zip(f,f[1:]+f[:1]): own[frozenset((a,b))].append(n)
    comp=list(range(len(polys)))
    def rt(a):
        while comp[a]!=a: comp[a]=comp[comp[a]]; a=comp[a]
        return a
    for ns in own.values():
        for n in ns[1:]: comp[rt(n)]=rt(ns[0])
    size=Counter(rt(n) for n in range(len(polys))); polys=[p for n,p in enumerate(polys) if size[rt(n)]>2]
    # a point where two edges only touch becomes two points
    own=defaultdict(list); around=defaultdict(list)
    for n,(f,_,_) in enumerate(polys):
        for a,b in zip(f,f[1:]+f[:1]): own[frozenset((a,b))].append(n)
        for i in f: around[i].append(n)
    for i,ns in list(around.items()):
        left=set(ns); fans=[]
        while left:
            st=[left.pop()]; fan=set(st)
            while st:
                n=st.pop(); f=polys[n][0]; k=f.index(i)
                for j in(f[k-1],f[(k+1)%len(f)]):
                    for m in own[frozenset((i,j))]:
                        if m in left: left.discard(m); fan.add(m); st.append(m)
            fans.append(fan)
        for fan in fans[1:]:
            V.append({r:V[i][r].copy() for r in R}); NV.append({r:NV[i][r].copy() for r in R})
            for n in fan: f,k,wh=polys[n]; polys[n]=([len(V)-1 if j==i else j for j in f],k,wh)
    return V,NV,polys
def bend(q):
    if len(q)!=4: return 1
    a,b,c,d=q; k=lambda x,y,z,w:(y-x).cross(z-x).normalized().dot((z-x).cross(w-x).normalized()); return max(k(a,b,c,d),k(b,c,d,a))
def worn(name,rec,outfit):
    V,NV,polys=patch(rec); s=Piece(name); used=sorted({i for f,_,_ in polys for i in f}); ix={i:k for k,i in enumerate(used)}; N=[NV[i] for i in used]; base=[V[i] for i in used]; off=[]
    if not polys: raise SystemExit(f'{name}: no skin of {BODY} is inside the recipe')
    for k in range(len(used)):      # no more than the room there is: armpit, crotch, under the chin
        o=rec['off']
        for r in R:
            p,n=base[k][r],N[k][r]; hit=SKIN[r].ray_cast(p+n*mm(r,3),n,.3); room=[hit[3]] if hit[0] else []
            if n.x<-.05 and not SEAM(p): room.append(p.x/-n.x)
            if room: o=min(o,max(1+rec['off']/20,min(room)*1000/S_[r]*.45*rec['off']/34))      # in proportion, so the layers keep their order
        off.append(o)
    fs=[[ix[i] for i in f] for f,_,_ in polys]
    best=None; far=rec['off']*1.6+3; nbr=defaultdict(set); move=[{r:Vector() for r in R} for _ in used]
    for f in fs:
        for a,b in zip(f,f[1:]+f[:1]): nbr[a].add(b); nbr[b].add(a)
    for turn_ in range(40):      # folds: closer to the skin, and after a while smoothed over; skin coming through: further away, up to a limit
        pos=[{r:base[k][r]+N[k][r]*mm(r,off[k])+move[k][r] for r in R} for k in range(len(used))]; hot=defaultdict(set); low=set()
        for f in fs:
            for r in R:
                q=[pos[i][r] for i in f]
                if bend(q)<.02:
                    for i in f: hot[i].add(r)
                c=sum(q,Vector())/len(q); a,n,_,d=SKIN[r].find_nearest(c)
                if (c-a).dot(n)<0 and d<.05: low|=set(f)
        for i,p in enumerate(pos):
            if any((p[r]-a).dot(n)<0 for r in R for a,n,_,_ in [SKIN[r].find_nearest(p[r])]): low.add(i)
        if best is None or len(hot)+len(low)<best[0]: best=(len(hot)+len(low),pos)
        if not hot and not low: break
        for i in set(hot)-low:
            if turn_<10: off[i]=max(1,off[i]*.8)
        if turn_>=10:
            for i in hot:
                for r in hot[i]:
                    m=sum((pos[j][r] for j in nbr[i]),Vector())/len(nbr[i]); move[i][r]+=(m-pos[i][r])*.3
                    if SEAM(base[i][REF]): move[i][r].x=0
        for i in low: off[i]=min(far,off[i]*1.2+.4)
    pos=best[1]
    for p in pos: s.add(p)
    for f,(g,k,whole) in zip(fs,polys): s.face(f,0,LIMB[k],k if whole else None)
    rim={i for e in edges(s) for i in e[:2]}; s.inner={src for f,src in zip(s.f,s.src) if src is not None and not set(f)&rim}; s.free=set(); npatch=s.npatch=len(s.v); s.base=[p[REF].copy() for p in base]
    if 'sole' in rec:
        for r in R:
            for p in s.v: p[r].z=max(p[r].z,LOW[r]-mm(r,rec['sole']))
    if 'hang' in rec:
        h=rec['hang']; fy=HY-min(p.y for p in hs)
        for r in R:
            d=h.get(outfit[r],0) if isinstance(h,dict) else h
            for k in range(npatch):
                q=base[k][REF]; w=clamp((.10-hh(q))/.083)*clamp((HY-q.y)/fy/.75)*max(.2,1-q.x/(.8*HW)); s.v[k][r]+=Vector((0,-.18,-1))*mm(r,d)*w
                if hh(q)<.09: s.free.add(k)
    es=edges(s)
    if 'skirt' in rec:
        mid=sum(p[REF].z for p in s.v)/len(s.v); low=[e for e in es if s.limb[e[2]] in('torso','leg') and s.v[e[0]][REF].z<mid and s.v[e[1]][REF].z<mid]
        if 'round' in rec['on'][0]:      # an open front: only the edge that looks down
            low=[e for e in low if abs(s.v[e[0]][REF].z-s.v[e[1]][REF].z)<abs((s.v[e[0]][REF]-s.v[e[1]][REF]).length)*.8]
        es=[e for e in es if e not in low]; ring=list(dict.fromkeys(i for e in low for i in e[:2])); legs=[k for k,l in enumerate(LIMB) if l in('leg','torso')]; lv={i for k in legs for i in F[k]}; kn=sorted((i for k,l in enumerate(LIMB) if l=='leg' for i in F[k]),key=lambda i:abs(along('leg',P[REF][i])-1))[:6]
        hip={r:sum(s.v[i][r].z for i in ring)/len(ring) for r in R}; knee={r:sum(P[r][i].z for i in kn)/6 for r in R}; cy={r:(min(s.v[i][r].y for i in ring)+max(s.v[i][r].y for i in ring))/2 if 'round' not in rec['on'][0] else sum(P[r][i].y for i in kn)/6 for r in R}
        order=sorted(ring,key=lambda i:math.atan2(s.v[i][REF].x,cy[REF]-s.v[i][REF].y)); last=math.radians(rec['on'][0]['round'][1]) if 'round' in rec['on'][0] else math.pi; ang={i:last*k/(len(order)-1) for k,i in enumerate(order)}; s.skirt=(cy,hip,last)
        cur=low; below=[OUT[n] for n in OUT if 'on' in T[n] and T[n]['off']<rec['off'] and T[n]['on'][0]['limb'] in('torso','leg') and any(n in WEAR[r] and name in WEAR[r] for r in R)]
        for sh in rec['skirt']:
            sec={}
            for r in R:
                z=hip[r]+(knee[r]-hip[r])*sh; zone=[P[r][j] for j in lv if z-mm(r,60)<P[r][j].z<max(z+mm(r,120),hip[r])]
                for k in legs:
                    f=F[k]
                    for x,y in zip(f,f[1:]+f[:1]):
                        p,q=P[r][x],P[r][y]
                        if (p.z-z)*(q.z-z)<0: zone.append(p.lerp(q,(z-p.z)/(q.z-p.z)))
                over=[]
                for u in below:      # the cloth underneath, two thirds of the free width further in
                    if 'skirt' in T[u.name] and r in R and u.bottom[r]>z+mm(r,60): continue
                    for f in u.f:
                        for x,y in zip(f,f[1:]+f[:1]):
                            p,q=u.v[x][r],u.v[y][r]
                            if z-mm(r,10)<p.z<hip[r]+mm(r,20): over.append(p)
                            if (p.z-z)*(q.z-z)<0: over.append(p.lerp(q,(z-p.z)/(q.z-p.z)))
                sec[r]=(z,zone,over)
            def w(i,r):
                z,zone,over=sec[r]; d=Vector((math.sin(ang[i]),-math.cos(ang[i]),0)); h=max(p.x*d.x+(p.y-cy[r])*d.y for p in zone)+mm(r,rec['margin']); h=max([h]+[p.x*d.x+(p.y-cy[r])*d.y+mm(r,9) for p in over]); return Vector((d.x*h,cy[r]+d.y*h,z))
            old=ang; n,nxt=grow(s,cur,w); ang={n[i]:old[i] for i in n}; cur=nxt; s.hung.update({j:('skirt',math.degrees(ang[j]),sh) for j in ang})
        s.bottom={r:min(s.v[i][r].z for e in cur for i in e) for r in R}
        grow(s,cur,lambda i,r:Vector((s.v[i][r].x*.93,cy[r]+(s.v[i][r].y-cy[r])*.93,s.v[i][r].z+mm(r,6))),False)
        if 'round' in rec['on'][0]: es=[e for e in edges(s) if e[0] in s.outer and e[1] in s.outer]; es=[e for e in es]
    if 'cuff' in rec:
        nb=defaultdict(set); rimv={i for e in es for i in e[:2]}
        for f in s.f:
            for a,b in zip(f,f[1:]+f[:1]): nb[a].add(b); nb[b].add(a)
        def ax(i,r): q=[j for j in nb[i] if j not in rimv] or list(nb[i]); d=s.v[i][r]-sum((s.v[j][r] for j in q),Vector())/len(q); return d.normalized()
        o,h=rec['cuff']; dirs={i:{r:ax(i,r) for r in R} for i in rimv}
        n,es2=grow(s,es,lambda i,r:s.v[i][r]+N[i][r]*mm(r,o)); back={j:i for i,j in n.items()}; mean={r:{} for r in R}
        n2,es=grow(s,es2,lambda i,r:s.v[i][r]+dirs[back[i]][r]*mm(r,h))
    if 'points' in rec:
        nb=defaultdict(set)
        for a,b,_ in es: nb[a].add(b); nb[b].add(a)
        num={}; todo=sorted(nb,key=lambda i:turn('head',s.v[i][REF]))
        for i in todo:
            if i in num: continue
            num[i]=0; st=[i]
            while st:
                a=st.pop()
                for b in nb[a]:
                    if b not in num: num[b]=num[a]+1; st.append(b)
        rows=rec.get('rows',1); cur=[e[:2] for e in es]; org={i:i for i in nb}; ln={i:table(rec['points'],turn('head',s.v[i][REF])) for i in nb}; over=max([T[n]['off'] for n in OUTFIT[outfit[REF]] if n in T and 'on' in T[n] and any(q['limb']=='torso' for q in T[n]['on'])]+[0])+8 if rows>1 else 0
        for k in range(rows):
            def w(i,r):
                L=ln[org[i]]/rows*((1 if num[org[i]]%2 else .45) if k==rows-1 else 1); q=s.v[i][r]+Vector((0,0,-1))*mm(r,L)+N[org[i]][r]*mm(r,L*(.12 if rows==1 else .03))
                if rows>1 and L*rows>40:      # long hair lies on shoulders and back, over the clothes
                    p,n,kf,d=SKIN[r].find_nearest(q); room=over+6 if LIMB[SKF[kf]] in('torso','arm','neck') else rec['off']
                    if (q-p).dot(n)<mm(r,room): q=q+(n if LIMB[SKF[kf]]=='head' else Vector((n.x,n.y,max(n.z,0))))*(mm(r,room)-(q-p).dot(n))
                elif rows==1:
                    p,n,_,d=SKIN[r].find_nearest(q); q=q+n*max(0,mm(r,rec['off']*.6)-(q-p).dot(n)) if d<.05 else q
                if not SEAM(s.v[i][REF]): q.x=max(q.x,mm(r,2))
                return q
            n,nx=grow(s,cur,w); s.fall=getattr(s,'fall',set())|(set(n.values()) if rows>1 else set()); org={n[i]:org[i] for i in n}; cur=nx
            if rows>1: s.hung.update({j:('hair',turn('head',s.v[i][REF]),(k+1)/rows) for j,i in org.items()})
        near=defaultdict(set)
        for f in s.f:
            for a,b in zip(f,f[1:]+f[:1]): near[a].add(b); near[b].add(a)
        fallen=[f for f in s.f if max(f)>=npatch]
        mid={i for i in range(len(s.v)) if SEAM(s.v[i][REF])}      # fixed before anything moves
        for r in R:      # a lock that folds over its neighbour is smoothed, one that sinks into the skin is lifted; the best of both stays
            best=None
            for _ in range(40):
                fold={i for f in fallen if bend([s.v[i][r] for i in f])<0 for i in f if i>=npatch}; sunk=[]
                for q in [[i] for i in range(npatch,len(s.v))]+fallen:
                    c=sum((s.v[i][r] for i in q),Vector())/len(q); p,n,kf,d=SKIN[r].find_nearest(c); deep=mm(r,over+1 if rows>1 and LIMB[SKF[kf]] in('torso','arm','neck') else 1.5)-(c-p).dot(n)
                    if d<.05 and deep>0: sunk.append((q,n*deep))
                n_=len(fold)+len(sunk)
                if best is None or n_<best[0]: best=(n_,[v[r].copy() for v in s.v])
                if not n_: break
                for i in fold: s.v[i][r]=s.v[i][r].lerp(sum((s.v[j][r] for j in near[i]),Vector())/len(near[i]),.25)
                for q,up in sunk:
                    for i in q:
                        if i>=npatch: s.v[i][r]+=up
                for i in range(npatch,len(s.v)): s.v[i][r].x=0 if i in mid else max(s.v[i][r].x,mm(r,1))
            for v,p in zip(s.v,best[1]): v[r]=p
        s.free|={i for i in org if ln[org[i]]>60}; es=cur
    depth=rec.get('hem',8)
    def hem(i,r):
        q,n,_,d=SKIN[r].find_nearest(s.v[i][r])
        if i in s.free or d>mm(r,rec['off']+45): c=Vector((0,HY if 'head' in s.limb else TY,s.v[i][r].z+mm(r,depth))); return s.v[i][r].lerp(c,min(.5,mm(r,depth*.6)/max((c-s.v[i][r]).length,1e-6)))+Vector((0,0,mm(r,depth*.6)))
        return s.v[i][r].lerp(q,min(.9,mm(r,depth)/max(d,1e-6)))
    grow(s,es,hem,False)
    if 'stud' in rec:
        h,hw_,hz=rec['stud']; ks=[]
        for r in R:
            tr=BVHTree.FromPolygons([p[r] for p in s.v],s.f); zc=[s.v[i][r].z for i in s.outer if SEAM(s.v[i][REF]) and s.v[i][REF].y<TY]; z=(min(zc)+max(zc))/2; hit=tr.ray_cast(Vector((1e-4,-5,z)),Vector((0,1,0))); y=hit[0].y; ks.append((r,y,z))
        def at(x,dz,dy): return s.add({r:Vector((mm(r,x),y-mm(r,dy),z+mm(r,dz))) for r,y,z in ks},False)
        lo=[at(0,-hz,-6),at(hw_,-hz,-6),at(hw_,hz,-6),at(0,hz,-6)]; hi=[at(0,-hz,6),at(hw_,-hz,6),at(hw_,hz,6),at(0,hz,6)]; s.face(hi,1); [s.face([lo[i],lo[(i+1)%4],hi[(i+1)%4],hi[i]],1) for i in(0,1,2)]
    return s
def held(name,rec):
    s=Piece(name); s.cols=[]
    for part in rec['parts']:
        c=part['color']; m=s.cols.index(c) if c in s.cols else (s.cols.append(c) or len(s.cols)-1); idx=[]
        for q in part['rings']:
            q=[x/1000 for x in q]
            if part['along']=='x': x,y,a,b=q; pts=[(x,y-a,-b),(x,y+a,-b),(x,y+a,b),(x,y-a,b)]
            else:
                y,a,b=q; n=6; pts=[(a*math.cos(2*math.pi*i/n),y,b*math.sin(2*math.pi*i/n)) for i in range(n)] if part['shape']=='round' else [(a,y,0),(0,y,b),(-a,y,0),(0,y,-b)] if part['shape']=='diamond' else [(a,y,b),(-a,y,b),(-a,y,-b),(a,y,-b)]
            idx.append([s.add({r:Vector(p) for r in R}) for p in pts])
        n=len(idx[0])
        for A,B_ in zip(idx,idx[1:]):
            for i in range(n): s.face([A[i],B_[i],B_[(i+1)%n],A[(i+1)%n]],m)
        s.face(idx[0],m); s.face(idx[-1][::-1],m)
    return s
want=arg[1] if len(arg)>1 else None
if want and want not in OUTFIT: OUTFIT['asked']=want.split(','); want='asked'
WHO={r:want or B['wear'][r] for r in R}
if 'asked'!=want:
    for o in WHO.values():
        for n in OUTFIT[o]: assert n in T,f'outfit {o}: no accessory called {n}'
WEAR={r:OUTFIT[WHO[r]] for r in R}; OUT={}
for n in sorted(dict.fromkeys(n for r in R for n in WEAR[r]),key=lambda n:T[n].get('off',0)): OUT[n]=worn(n,T[n],WHO) if 'on' in T[n] else held(n,T[n])
# ── 4. checks, in every shape that wears the piece
hidden=lambda r:set().union(*[OUT[n].inner for n in WEAR[r] if 'on' in T[n] and not T[n].get('keep')] or [set()])
bad=[]; mmr=lambda ps:[tuple(round(1000*c) for c in p) for p in ps[:3]]
tri={n:sum(len(f)-2 for f in s.f)*(2 if 'on' in T[n] else 1) for n,s in OUT.items()}
for n,s in OUT.items():
    e=Counter(frozenset((a,b)) for f in s.f for a,b in zip(f,f[1:]+f[:1]))
    if max(e.values())>2: bad.append(f'{n}: an edge with more than two faces')
    s.loops=len(edges(s)) if 'on' in T[n] else 0
    if 'on' not in T[n]: continue
    for r in R:
        if n not in WEAR[r]: continue
        gone=hidden(r)
        fo=[s.v[f[0]][r] for f in s.f if set(f)<=s.outer and bend([s.v[i][r] for i in f])<-.05]
        if fo: bad.append(f'{n} on {r}: {len(fo)} folded faces near {mmr(fo)}')
        gap=[s.v[a][r] for a,b,_ in edges(s) if s.v[a][r].x<mm(r,4) and s.v[b][r].x<mm(r,4) and (s.v[a][r]-s.v[b][r]).length>mm(r,8)]
        if gap: bad.append(f'{n} on {r}: open down the middle near {mmr(gap)}')
        if any(p[r].x<-1e-5 for p in s.v): bad.append(f'{n} on {r}: crosses the middle')
        pts=[s.v[i][r] for i in s.outer]+[sum((s.v[i][r] for i in f),Vector())/len(f) for f in s.f if set(f)<=s.outer]; ins=[]
        for p in pts:
            q,nn,kf,d=SKIN[r].find_nearest(p)
            if SKF[kf] in gone: continue      # that skin is not there any more
            if (p-q).dot(nn)<-mm(r,.7) and d<.05: ins.append(p)
        if ins: bad.append(f'{n} on {r}: {len(ins)} points under the skin near {mmr(ins)}')
for n,s in OUT.items():      # nothing leaves the body further than its recipe says
    if 'on' not in T[n]: continue
    lim=T[n]['off']*1.6+8+sum(T[n].get('cuff',[0]))+T[n].get('sole',0)
    for r in R:
        if n in WEAR[r]:
            o=[s.v[i][r] for i in range(s.npatch) if i not in s.free and SKIN[r].find_nearest(s.v[i][r])[3]>mm(r,lim)]
            if o: bad.append(f'{n} on {r}: {len(o)} points too far from the skin near {mmr(o)}')
            for u in [OUT[x] for x in WEAR[r] if 'on' in T[x] and T[x]['on'][0]['limb'] in('torso','leg')] if getattr(s,'fall',None) else []:
                bt=BVHTree.FromPolygons([p[r] for p in u.v],u.f); o=[]
                for p in [s.v[i][r] for i in s.fall]+[sum((s.v[i][r] for i in f),Vector())/len(f) for f in s.f if set(f)<=s.fall]:
                    a,nn,_,_=SKIN[r].find_nearest(p); h=bt.ray_cast(p,nn,.1)
                    if h[0] is not None and h[1].dot(nn)>0: o.append(p)
                if o: bad.append(f'{n} goes under {u.name} on {r}: {len(o)} places near {mmr(o)}')
shells=lambda r:sorted((n for n in WEAR[r] if 'on' in T[n]),key=lambda n:T[n]['off'])
for r in R:
    L=shells(r)
    for lo in L:
        for hi in L:
            if lo==hi or (L.index(lo)>L.index(hi) and ('skirt' not in T[hi] or 'skirt' in T[lo] or not any(q['limb']=='leg' for q in T[lo]['on']))): continue      # legs stay inside a skirt, however thick their cloth
            A,U=OUT[lo],OUT[hi]; bt=BVHTree.FromPolygons([p[r] for p in U.v],U.f); out=[]; both=A.inner&U.inner
            for f,src in zip(A.f,A.src):
                q=[A.v[i][r] for i in f]
                if src in both and T[lo]['off']<T[hi]['off']:
                    c=sum(q,Vector())/len(q); nn=(q[2]-q[0]).cross(q[-1]-q[1]).normalized() if len(q)>3 else (q[1]-q[0]).cross(q[2]-q[0]).normalized(); o=c-nn*1e-4
                    if bt.ray_cast(o,nn,.15)[0] is None: out.append(c)
                elif hasattr(U,'skirt') and set(f)<=A.outer:      # under a skirt: straight out from the middle
                    cy,hip,last=U.skirt; arms=T[lo]['on'][0]['limb'] in('arm','hand')
                    for c in [sum(q,Vector())/len(q)]+[q[i].lerp(q[i-1],.5) for i in range(len(q))]:
                        v=Vector((c.x,c.y-cy[r],0))
                        if not arms and U.bottom[r]+mm(r,12)<c.z<hip[r]+mm(r,60) and v.length>.02 and math.atan2(c.x,-v.y)<last-(.25 if last<3.1 else -1) and bt.ray_cast(c+v.normalized()*1e-4,v.normalized(),.4)[0] is None: out.append(c)
            if out: bad.append(f'{lo} comes out of {hi} on {r}: {len(out)} places near {mmr(out)}')
print('A triangles',tri); print('A whole outfit',{r:sum(tri[n] for n in WEAR[r]) for r in R}); print('A pieces',len(OUT),'|',len(bad),'failures')
for b in bad: print('BROKEN',b)
# ── 5. objects and pictures
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; mats={}
def mat(n,c):
    if n not in mats: mats[n]=bpy.data.materials.new(n); mats[n].diffuse_color=(*c[:3],1)
    return mats[n]
skin=[mat(n,c) for n,c in MATS]; shown=defaultdict(list)
def obj(n,m,mirror=True):
    o=bpy.data.objects.new(n,m); sc.collection.objects.link(o)
    if mirror: o.modifiers.new('Mirror','MIRROR').use_clip=True
    return o
MESH={}
for n,s in OUT.items():
    m=MESH[n]=bpy.data.meshes.new(n); m.from_pydata([p[REF] for p in s.v],[],s.f); cols=[mat(n,T[n]['color'])]+[mat('brass',COL['brass'])] if 'on' in T[n] else [mat(c,COL[c]) for c in s.cols]
    for c in cols: m.materials.append(c)
    for p,k in zip(m.polygons,s.m): p.material_index=k
first=set()
for i,r in enumerate(R):
    gone=hidden(r); keep=[k for k in range(len(F)) if k not in gone]; m=bpy.data.meshes.new('skin '+r); m.from_pydata(P[r],[],[F[k] for k in keep])
    for x in skin: m.materials.append(x)
    for p,k in zip(m.polygons,keep): p.material_index=FM[k]
    shown[r].append(obj('skin '+r,m))
    for n in WEAR[r]:
        o=obj(f'{n} {r}',MESH[n],'on' in T[n])
        if 'on' in T[n]:
            if n not in first and len(R)>1:
                first.add(n)
                for q in R:
                    k=o.shape_key_add(name=q,from_mix=False)
                    for d,p in zip(k.data,OUT[n].v): d.co=p[q]
            if len(R)>1: o.active_shape_key_index=i; o.show_only_shape_key=True
        else:
            o['held']=True; o.scale=[S_[r]]*3
            if 'edge' in T[n]: o['filo_desde_y'],o['filo_hasta_y']=[x/1000 for x in T[n]['edge']]
        shown[r].append(o)
W_=1.35
def place(a,head):
    for i,r in enumerate(R):
        for o in shown[r]:
            z=-TOP[r] if head else 0
            if o.get('held'): o.hide_render=head; o.rotation_euler=(math.pi/2,0,0); o.location=(i*W_+.62*S_[r]+.02,0,.95*S_[r])
            else: o.rotation_euler=(0,0,math.radians(a)); o.location=(i*(.44 if head else W_),0,z)
if 'rig' in FLAG: exec(compile(open('research/prototypes/dress_rig.py').read(),'dress_rig.py','exec'))
if FLAG: sys.stdout.flush(); os._exit(int(bool(bad)))      # no file, no pictures
place(0,False); bpy.ops.wm.save_as_mainfile(filepath=W+f'dressed_{BODY}.blend',copy=True)
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_cavity=True; sc.render.film_transparent=False; sc.world=bpy.data.worlds.new('w'); sc.world.color=(.05,.05,.05)
def cam(x,z,w,h,px,name):
    c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=max(w,h); co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); co.location=(x,-8,z); co.rotation_euler=(math.pi/2,0,0); sc.camera=co; sc.render.resolution_x=int(px*w); sc.render.resolution_y=int(px*h); sc.render.filepath=W+name; bpy.ops.render.render(write_still=True)
n=len(R); H_=max(TOP.values())+.22
for k,a in enumerate((0,-40,145)): place(a,False); cam((n-1)*W_/2+.1,H_/2-.05,n*W_+.1,H_,290 if n>1 else 420,f'dr_{BODY}_{k}.png')
for k,a in enumerate((-15,-70,150)): place(a,True); cam((n-1)*.22,-.17,n*.44+.1,.52,850 if n>1 else 1100,f'dr_{BODY}_h{k}.png')
sys.stdout.flush(); os._exit(int(bool(bad)))
