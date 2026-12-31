# Hand for fit_low_poly.py (run inside it): wrist 8 -> palm 10 -> four fingers of 4 sides, and a thumb of 4 sides that opens beside the wrist.
M=[J[f'l-finger-{k}-1'] for k in(2,3,4,5)]; PIP=[J[f'l-finger-{k}-2'] for k in(2,3,4,5)]; DIP=[J[f'l-finger-{k}-3'] for k in(2,3,4,5)]; TIP=[J[f'l-finger-{k}-4'] for k in(2,3,4,5)]
along=((M[1]+M[2])/2-wr).normalized(); rad_=(M[0]-M[3]); rad_=(rad_-along*rad_.dot(along)).normalized(); dor=rad_.cross(along).normalized()
curl=(TIP[1]-M[1])-(PIP[1]-M[1]).normalized()*(TIP[1]-M[1]).dot((PIP[1]-M[1]).normalized())
if dor.dot(curl)>0: dor=-dor
def corner(c,a,b,ta,tb,out=1.0): p=cast(c,a*ta+b*tb); return c+(p-c)*out
# order of every ring: radial-top ... ulnar-top, ulnar-bottom ... radial-bottom
WR=[cast(mix(wr,J['l-finger-3-1'],.10),rad_*math.cos(math.radians(a))+dor*math.sin(math.radians(a))) for a in(28,68,112,152,-152,-112,-68,-28)]
best=min(((sum((V[prev[(s+o*k)%8]]-WR[k]).length for k in range(8)),s,o) for s in range(8) for o in(1,-1)))
arm_end=[prev[(best[1]+best[2]*k)%8] for k in range(8)]; W8=add(WR); bridge(arm_end,W8,'hand wrist')
def row(ax):       # five boundary points, top and bottom; between two fingers the ray would leave through the gap, so the height comes from both neighbours
    def side(s):
        h=[(cast(p,dor*s)-p).dot(dor) for p in ax]; m=[(ax[k]+ax[k+1])/2+dor*(h[k]+h[k+1])*.5*.9 for k in range(3)]
        return [corner(ax[0],rad_,dor,1,.75*s)]+m+[corner(ax[3],rad_,dor,-1,.75*s)]
    return add(side(1)),add(side(-1))
KT,KB=row(M); QT,QB=row([mix(M[k],PIP[k],.42) for k in range(4)])
c=mix(wr,M[0],.60); ST,SB=add([corner(c,rad_,dor,1,.55),corner(c,rad_,dor,1,-.55)])
a0,a1,a2,a3,b3,b2,b1,b0=W8
for q in([a0,a1,KT[2],KT[1]],[KT[1],KT[0],ST,a0],[a1,a2,KT[3],KT[2]],[a2,a3,KT[4],KT[3]],[b0,b1,KB[2],KB[1]],[KB[1],KB[0],SB,b0],[b1,b2,KB[3],KB[2]],[b2,b3,KB[4],KB[3]],[a3,b3,KB[4],KT[4]],[ST,KT[0],KB[0],SB]): face(q,'hand palm')
bridge(KT,QT,'hand palm',False); bridge(KB,QB,'hand palm',False)
for i in(0,4): face([KT[i],KB[i],QB[i],QT[i]],'hand palm')
def digit(opening,joints,axes,name,cap=1.0):      # cap: a ray at the root of the thumb would run on into the palm
    prev_=opening
    for c,d,out in joints:
        a,b=axes(d); e=[min((cast(c,q)-c).dot(q),cap) for q in(a,-a,b,-b)]; c=c+a*(e[0]-e[1])/2+b*(e[2]-e[3])/2; ha,hb=(e[0]+e[1])*.5*.82*out,(e[2]+e[3])*.5*.82*out   # a square section centred on the flesh, not on the bone
        cur=[c+a*ha*sa+b*hb*sb for sa,sb in((1,1),(1,-1),(-1,-1),(-1,1))]
        cur=add(cur); bridge(prev_,cur,name); prev_=cur
    face(prev_,name); return prev_
HAND_TIP=None
for k in range(4):
    def ax(d): a=(dor-d*dor.dot(d)).normalized(); s=a.cross(d); return a,(s if s.dot(rad_)>0 else -s)
    p,d,t=PIP[k],DIP[k],TIP[k]; mk=M[k]
    tip_=digit([QT[k],QT[k+1],QB[k+1],QB[k]],[(p,(d-mk).normalized(),1.1),(d,(t-p).normalized(),1.1),(mix(d,t,.80),(t-d).normalized(),.95)],ax,'hand finger')
    if k==1: HAND_TIP=tip_[0]
t1,t2,t3,t4=[J[f'l-finger-1-{k}'] for k in(1,2,3,4)]
# The thumb: one turn at the root and none after it. The root (where the web sits, how far out the first ring is, the turn) is the least folded of a few.
def bend(q):
    a,b,c_,d=q; k=lambda x,y,z,w:(y-x).cross(z-x).normalized().dot((z-x).cross(w-x).normalized()); return min(k(a,b,c_,d),k(b,c_,d,a))
d0=(t3-t1).normalized(); s0=-(along-d0*along.dot(d0)).normalized(); r0=s0.cross(d0).normalized(); r0=r0 if r0.dot(dor)>0 else -r0
def section(c,d,ref,cap,out):
    a=(ref-d*ref.dot(d)).normalized(); b=a.cross(d)*handed
    e=[min((cast(c,q)-c).dot(q),cap) for q in(a,-a,b,-b)]; c=c+a*(e[0]-e[1])/2+b*(e[2]-e[3])/2; h=.41*out
    return [c+a*(e[0]+e[1])*h*sa+b*(e[2]+e[3])*h*sb for sa,sb in((1,1),(1,-1),(-1,-1),(-1,1))],a
handed=1 if r0.cross(d0).dot(s0)>0 else -1; best=None
for web in(.35,.45,.55,.65):
    cw=mix(wr,M[0],web); w=[corner(cw,rad_,dor,1,.55),corner(cw,rad_,dor,1,-.55)]
    for push in(0,.15,.3,.45):
        for turn in range(-60,61,10):
            ref=Matrix.Rotation(math.radians(turn),3,d0)@r0; r1,ref=section(mix(t2,t3,push),d0,ref,.0125,1.1); o=[V[a0],w[0],w[1],V[b0]]
            fs=[[o[k],o[(k+1)%4],r1[(k+1)%4],r1[k]] for k in range(4)]+[[V[KT[1]],V[KT[0]],w[0],V[a0]],[V[KB[1]],V[KB[0]],w[1],V[b0]],[w[0],V[KT[0]],V[KB[0]],w[1]]]
            sc_=min(bend(f) for f in fs)
            if best is None or sc_>best[0]: best=(sc_,web,push,turn,w,r1,ref)
print('T thumb root: flattest fold cosine %.2f, web %.2f, push %.2f, turn %d'%best[:4]); V[ST],V[SB]=best[4]; ref=best[6]; prev_=[a0,ST,SB,b0]; cur=add(best[5]); bridge(prev_,cur,'hand thumb'); prev_=cur
for c,d,out in((t3,(t4-t2).normalized(),1.1),(mix(t3,t4,.80),(t4-t3).normalized(),.95)):
    r,ref=section(c,d,ref,.0125,out); cur=add(r); bridge(prev_,cur,'hand thumb'); prev_=cur
face(prev_,'hand thumb')
