# Head for fit_low_poly.py (run inside it): the build order of docs/methods/face.md, every ring landed on the CC0 body.
import numpy as np
HT=json.load(open('research/prototypes/head_topology.json')); HV={int(k):Vector(p) for k,p in HT['v'].items()}; HF=[list(f) for f in HT['f']]
STEPS=[('lips',[279,18,25,10,9,11,276,286,40,128],True),('mouth ring',[278,16,26,125,31,12,275],False),
('nose',[283,14,288,42,277,15,287,43,44,13],False),('cheek and chin',[27,8,53,121,32,7,280],False),
('jaw',[37,36,284,120,52,17,45,47,41,285,35,123,54,46],False),
('eye',[64,66,65,63,38,39,55,56,62,57,58,61,59,60,69,70,71,72,76,67,68,75,74,73],True),
('eye weld',[81,48,0,1,19,274],False),('brow',[4,6,28,281],False),
('skull',[289,3,5,29,2,20,51,49,21,22,30,24,23,282,290,84,83,82,34,79,99,103,102,90,85,291,292,86,91,92,87,293,294,88,93,97,95,101,94,296],False),
('ear',[131,132,133,80,100,98,96,77,104,108,111,110,109,106,134,137,136,138,135,33,50,78,107,130,112,129,105],False),
('throat',[298,119,118,124,117,116,115,114,113,297],False)]
STEP={i:k for k,(_,vs,_s) in enumerate(STEPS) for i in vs}; CUT={}
def loop_cut(a,b,t=.5):      # a cut runs through opposite edges until it meets itself or the seam, so every face stays a quad
    global HF
    new={}
    def split(p,q):
        k=frozenset((p,q))
        if k not in new: i=max(HV)+1; HV[i]=HV[p].lerp(HV[q],t); STEP[i]=max(STEP[p],STEP[q]); new[k]=i; CUT[(p,q)]=CUT[(q,p)]=i
        return new[k]
    split(a,b); todo=[(a,b)]; done=set()
    while todo:
        p,q=todo.pop()
        for n,f in enumerate(HF):
            if n in done or p not in f or q not in f: continue
            i,j=f.index(p),f.index(q)
            if (i-j)%4 not in(1,3): continue
            r,s_=(f[(i-1)%4],f[(j+1)%4]) if (j-i)%4==1 else (f[(i+1)%4],f[(j-1)%4])
            done.add(n); split(r,s_); todo.append((r,s_)); done_pairs.append((n,(p,q,s_,r),new[frozenset((p,q))],new[frozenset((r,s_))]))
    for n,(p,q,s_,r),m,o in done_pairs: HF[n]=[p,m,o,r]; HF.append([m,q,s_,o])
    print('T cut',a,b,len(done_pairs),'faces more'); done_pairs.clear()
done_pairs=[]; INNER={64,66,65,63}; HF=[f for f in HF if not set(f)&INNER]      # the eye is an opening with a ball behind it
for i in INNER: HV.pop(i); STEP.pop(i)
loop_cut(14,13); loop_cut(14,42,.55); loop_cut(38,73,.4); loop_cut(18,16); loop_cut(12,7)
exec(open('research/prototypes/low_poly_ear.py').read())
# lips: a ring inside the border gives each lip its own volume (docs/methods/face.md)
LIP=[279,18,25,10,9,11,276]; LF={}
for i in LIP: j=max(HV)+1; HV[j]=HV[i].copy(); STEP[j]=0; LF[i]=j
lipf={18,279,25,10,9,11,276,286,40,128}; HF=[[LF.get(i,i) for i in f] if set(f)<=lipf else f for f in HF]+[[a,b,LF[b],LF[a]] for a,b in zip(LIP,LIP[1:])]
nm,ns=CUT[(15,43)],CUT[(277,287)]; k=next(n for n,f in enumerate(HF) if {nm,ns,43,287}==set(f)); f=HF.pop(k); c_=sum((HV[i] for i in f),Vector())/4; NOSTRIL=[]
for i in f: j=max(HV)+1; HV[j]=HV[i].lerp(c_,.30); STEP[j]=STEP[i]; NOSTRIL.append((j,i))
NOSTRIL=NOSTRIL; ni=[j for j,_ in NOSTRIL]; HF.append(ni); HF+=[[f[q],f[(q+1)%4],ni[(q+1)%4],ni[q]] for q in range(4)]
STEPS=[(n,[i for i in STEP if STEP[i]==k and i in HV],s_) for k,(n,_,s_) in enumerate(STEPS)]; THROAT=[298,119,118,124,117,116,115,114,113,297]
known=set(); left=list(HF); built=set(); PLAN=[]
for name,vs,seed in STEPS:
    known|=set(vs); now=[f for f in left if set(f)<=known]; left=[f for f in left if not set(f)<=known]; todo=list(now); front=set() if seed else set(built)
    if seed: q=todo.pop(0); front|={frozenset(e) for e in zip(q,q[1:]+q[:1])}
    while todo:
        k=next((i for i,q in enumerate(todo) if any(frozenset(e) in front for e in zip(q,q[1:]+q[:1]))),None)
        if k is None: raise RuntimeError(f'step {name}: faces with no edge to grow from {todo}')
        q=todo.pop(k); front|={frozenset(e) for e in zip(q,q[1:]+q[:1])}
    built|=front; PLAN.append((name,now)); print('T step',name,len(now),'faces')
if left: raise RuntimeError(f'faces in no step: {left}')
fr=lambda x,z:cast(Vector((x+.0002,-1,z)),Y); sd=lambda y,z:cast(Vector((1,y,z)),-X); up_=lambda x,y:cast(Vector((x+.0002,y,1.40)),Z); bk=lambda x,z:cast(Vector((x+.0002,1,z)),-Y)
FRONT={60:(.0165,1.586),59:(.0180,1.5830),38:(.0210,1.5892),39:(.0290,1.5917),55:(.0365,1.5910),56:(.0415,1.5885),62:(.0430,1.5858),57:(.0400,1.5820),58:(.0330,1.5800),61:(.0250,1.5805),
69:(.0110,1.5875),70:(.0120,1.5780),71:(.0200,1.5740),72:(.0330,1.5715),76:(.0470,1.5745),67:(.0510,1.585),68:(.0485,1.5935),75:(.0410,1.5985),74:(.0300,1.6000),73:(.0175,1.5975),
274:(0,1.589),19:(.006,1.589),283:(0,1.571),14:(.0065,1.570),288:(0,1.5505),42:(.0070,1.5512),15:(.0060,1.5436),13:(.0205,1.5595),278:(0,1.5340),16:(.0212,1.5350),
279:(0,1.5262),18:(.0062,1.5277),25:(.0148,1.5240),10:(.0235,1.5165),276:(0,1.5055),11:(.0068,1.5060),9:(.0155,1.5090),275:(0,1.4945),12:(.0115,1.4945),31:(.0235,1.5000),125:(.036,1.516),26:(.025,1.533),280:(0,1.4805),7:(.013,1.4812),32:(.0275,1.4868),
27:(.029,1.556),81:(.048,1.562),8:(.041,1.535),281:(0,1.601),4:(.0115,1.602),6:(.027,1.606),28:(.045,1.604),289:(0,1.630),3:(.014,1.630),5:(.030,1.630),29:(.049,1.627),282:(0,1.660)}
SIDE={17:(-.108,1.551),1:(-.112,1.599),0:(-.107,1.585),48:(-.107,1.571),20:(-.088,1.585),21:(-.069,1.585),49:(-.069,1.568),51:(-.088,1.567),37:(-.115,1.484),120:(-.095,1.496),52:(-.070,1.509),47:(-.061,1.531),45:(-.088,1.545),53:(-.105,1.522),121:(-.122,1.504),
54:(-.062,1.507),46:(-.048,1.528),124:(-.076,1.484),117:(-.060,1.492),116:(-.042,1.503),115:(-.022,1.514),114:(-.003,1.522),95:(-.026,1.538),101:(.006,1.547),97:(-.018,1.572),99:(-.018,1.607),93:(.018,1.583),79:(-.045,1.610),34:(-.048,1.640),22:(-.072,1.622),2:(-.092,1.609),103:(-.020,1.650),92:(.025,1.625)}
BACK={293:(0,1.625),294:(0,1.585),296:(0,1.553),297:(0,1.528),88:(.020,1.585),94:(.020,1.554),113:(.018,1.526),87:(.020,1.627),292:(0,1.668)}
UNDER={284:(0,-.133),285:(0,-.115),298:(0,-.093),36:(.014,-.130),41:(.016,-.112),119:(.017,-.093),35:(.034,-.100),118:(.032,-.088),123:(.044,-.088)}
FIX={277:(0,-.1608,1.5428),287:(0,-.1537,1.5396),286:(0,-.1497,1.5178),40:(.0065,-.1493,1.5184),128:(.0168,-.1455,1.5178),
290:(0,-.085,cast(Vector((.0002,-.085,2)),-Z).z),291:(0,-.020,cast(Vector((.0002,-.020,2)),-Z).z)}
LM={i:fr(*p) for i,p in FRONT.items()}|{i:sd(*p) for i,p in SIDE.items()}|{i:bk(*p) for i,p in BACK.items()}|{i:up_(*p) for i,p in UNDER.items()}|{i:Vector(p) for i,p in FIX.items()}
FIX_CUT={(14,13):fr(.0130,1.565),(42,44):fr(.0125,1.5515),(15,43):fr(.0115,1.5453),(277,287):Vector((0,-.1573,1.5417)),(14,42):fr(.0070,1.5605),(283,288):fr(0,1.5605),(13,44):fr(.0163,1.5562),(43,16):fr(.0188,1.5412),(287,278):fr(0,1.5368),
(18,16):fr(.0078,1.5312)+Vector((0,-.0008,0)),(279,278):fr(0,1.5302)+Vector((0,.0008,0)),(25,26):fr(.0225,1.5262),(10,125):fr(.0280,1.5145),(9,31):fr(.0195,1.5045),(11,12):fr(.0088,1.5000),(276,275):fr(0,1.4996),(275,280):fr(0,1.4878),(12,7):fr(.0125,1.4880),(31,32):fr(.0258,1.4932)}
LM[44]=near(Vector((.0186,-.146,1.5490))); LM[43]=near(Vector((.0174,-.1465,1.5438)))
for i,p in {279:(0,1.5203),18:(.0062,1.5209),25:(.0140,1.5202),10:(.0221,1.5167),9:(.0140,1.5140),11:(.0065,1.5138),276:(0,1.5136)}.items(): LM[LF[i]]=fr(*p)
for e_,p in FIX_CUT.items():
    if e_ in CUT: LM[CUT[e_]]=p
# throat: one even curve round the neck, right under the jaw (docs/methods/face.md)
tc=Vector((0,-.036,1.4975)); tv=Vector((0,math.cos(math.radians(26)),math.sin(math.radians(26))))
for k_,i in enumerate(THROAT):
    if k_<3: LM[i]=near(Vector([(0,-.089,1.4725),(.018,-.086,1.4745),(.035,-.074,1.480)][k_])); LM[i].x*=k_>0; continue      # from inside, a ray would stop at the mouth
    a_=math.radians(180/9*k_); LM[i]=cast(tc+X*.0003,X*math.sin(a_)-tv*math.cos(a_)); LM[i].x*=k_<9
LM|=ear_landmarks()
# the rest follows the landmarks (thin-plate style RBF), then lands on the skin
ids=sorted(set(LM)-set(EARID)-set(LF.values())); A=np.array([HV[i] for i in ids]); T=np.array([LM[i] for i in ids]); n=len(ids)
K=np.linalg.norm(A[:,None]-A[None],axis=2); M=np.zeros((n+4,n+4)); M[:n,:n]=K; M[:n,n]=M[n,:n]=1; M[:n,n+1:]=A; M[n+1:,:n]=A.T
W=np.linalg.solve(M,np.vstack([T,np.zeros((4,3))])); EAR=set(STEPS[9][1]); HOLE=dict(NOSTRIL); HP={}
for i,p in HV.items():
    q=Vector(np.concatenate([np.linalg.norm(A-np.array(p),axis=1),[1],np.array(p)])@W)
    if i in LM: q=LM[i].copy()
    elif i not in HOLE: q=near(q)
    if abs(p.x)<1e-4: q.x=0
    HP[i]=q
# nostril: the hole keeps away from the seam, which leaves the septum
nb=[HP[i] for i in(303,43,287,304)] if {303,43,287,304}==set(HOLE.values()) else None
if nb is None: raise RuntimeError('the nostril face moved')
for j,i in HOLE.items(): u_,v_={303:(.15,.18),43:(.72,.18),287:(.66,.80),304:(.22,.80)}[i]; HP[j]=nb[0].lerp(nb[3],0).lerp(nb[1],u_).lerp(nb[3].lerp(nb[2],u_),v_*.80)+Vector((0,.0010,.0045))
# the wide faces of cheek and jaw slide over the skin until they are even; landmarks of nose, mouth, eye and jaw line stay
NB={}
for f in HF:
    for a,b in zip(f,f[1:]+f[:1]): NB.setdefault(a,set()).add(b); NB.setdefault(b,set()).add(a)
SLIDE=[i for i in(8,81,17,121,1,0,48,20,51,45,53,41,35,123,54,46,95)]+[i for i in set(CUT.values()) if STEP[i] in(3,4,6,8) and i in HP and HP[i].x>.04 and HP[i].z>1.505]
for _ in range(12):
    for i in SLIDE: HP[i]=near(HP[i].lerp(sum((HP[k] for k in NB[i]),Vector())/len(NB[i]),.5))
EYESOCKET=[69,73,74,75,68,67,76,72,71,70]; EYEFOLD=[CUT[(60,69)],CUT[(38,73)],CUT[(39,74)],CUT[(55,75)],CUT[(56,68)],CUT[(62,67)],CUT[(57,76)],CUT[(58,72)],CUT[(61,71)],CUT[(59,70)]]
order=list(HV); HX=dict(zip(order,add([HP[i] for i in order])))
for name,fs in PLAN:
    for f in fs: face([HX[i] for i in f],'head nostril' if set(f)==set(ni) else 'head '+name)
# lids and eyeball
def ball(v): q=[v[i] for i in EYEV]; c=sum(q,Vector())/len(q); return c,sum((p-c).length for p in q)/len(q)
EYEV=set(); g_=''
for l in open(B+'3dobjs/base.obj'):
    if l.startswith('g '): g_=l.split()[1]
    elif l.startswith('f ') and g_=='helper-l-eye': EYEV|={int(t.split('/')[0])-1 for t in l.split()[1:]}
EC,ER=ball(H); print('T eyeball',tuple(round(c,4) for c in EC),'radius %.4f'%ER)
cnt={}
for f in HF:
    for e_ in zip(f,f[1:]+f[:1]): cnt[frozenset(e_)]=cnt.get(frozenset(e_),0)+1
lidv=set(STEPS[5][1])|set(CUT.values()); rim=[e_ for e_,n_ in cnt.items() if n_==1 and set(e_)<=lidv and all(HV[i].x>.005 for i in e_)]
loop_=list(rim.pop())
while rim:
    k=next(k for k,e_ in enumerate(rim) if loop_[-1] in e_); e_=rim.pop(k); nx=next(iter(e_-{loop_[-1]}))
    if nx!=loop_[0]: loop_.append(nx)
print('T lid opening',len(loop_),'points'); mid_=sum((HP[i] for i in loop_),Vector())/len(loop_)
def onball(p,k,shrink):
    q=mix(p,Vector((mid_.x,p.y,mid_.z)),shrink); r2=(ER*k)**2-(q.x-EC.x)**2-(q.z-EC.z)**2; return Vector((q.x,EC.y-math.sqrt(max(r2,0)),q.z))
L0=[HX[i] for i in loop_]; L1=add([onball(HP[i],1.03,.06) for i in loop_]); L2=add([onball(HP[i],.80,-.10) for i in loop_]); bridge(L0,L1,'head lid'); bridge(L1,L2,'head lid')
EB0=len(V); er=[add([EC+ER*(Vector((math.sin(math.radians(a))*math.cos(t),-math.cos(math.radians(a)),math.sin(math.radians(a))*math.sin(t)))) for t in(math.radians(45*j+22.5) for j in range(8))]) for a in(10,24,52,88)]
for r_,k_ in((2,1.02),(3,1.07)):
    for i in er[r_]: V[i]=EC+(V[i]-EC)*k_      # eight sides cut the circle short; the white must reach the lids
EB1=len(V)
for q in([0,1,2,3],[0,3,4,7],[4,5,6,7]): face([er[0][i] for i in q],'eyeball pupil')
for a_,b_,m_ in((0,1,'eyeball iris'),(1,2,'eyeball white'),(2,3,'eyeball white')): bridge(er[a_],er[b_],m_)
RING=[HX[i] for i in THROAT]; bridge(N2,RING[:9],'neck',False); face([RING[8],RING[9],N2[8]],'neck')   # the mirror turns this triangle and its twin into one quad across the nape
# names for face_rules.py; the hand reuses short names, so they are fixed here
_h=lambda *q:[HX[i] for i in q]; _cut=lambda a,b:HX[CUT[(a,b)]]
FACE_=dict(sulcus=_cut(276,275),pogonion=HX[275],neck_point=HX[298],throat=_h(*THROAT),jaw_line=_h(284,36,37,120,52,47),chin_rows=[_h(276,11),[_cut(276,275),_cut(11,12)],_h(275,12),[_cut(275,280),_cut(12,7)],_h(280,7)],root=HX[274],bridge=HX[14],tip=HX[288],septum=HX[304],base=HX[287],nostril_front=HX[303],wing=HX[44],wing_crease=HX[309],chin=HX[284],eye_in=HX[60],eye_out=HX[62],lip_mid=HX[279],bow=HX[18],line=HX[286],lip_low=HX[276],mouth_corner=HX[10],ear_top=HX[EARTOP],ear_low=HX[EARLOW],ear_root=HX[80],
nostril=_h(*ni),lip_border=_h(*LIP),lip_volume=_h(*[LF[i] for i in LIP]),lip_line=_h(286,40,128),ear=[_h(*r) for r in ER_.values()],eye_opening=[HX[i] for i in loop_],eye_fold=_h(*EYEFOLD),eye_socket=_h(*EYESOCKET),ball=[i for r in er for i in r],cheekbone=_h(1,0,48,17),jaw_corner=_h(37,120,52,54),skin_front=[HX[i] for i in HX if STEP[i] in(0,1,3,4,5,7,8)])
