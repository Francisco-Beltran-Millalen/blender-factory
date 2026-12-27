# Draft of the torso rebuilt from its figures (docs/methods/body.md). Not part of the pipeline.
# From models/: python3 research/prototypes/torso_figures.py work/proto/torso.json
import sys,json,math; sys.path.insert(0,".")
from factory import body_spec as b
from factory.body_spec import lerp,shoulder_fan
B=b.build(b.load('cases/generic-body.json')); R=B['rings']; H=B['stature_m']; hole=R['leg_hole']
V=[];F=[];M=[]
def add(ps): i=len(V); V.extend([list(p) for p in ps]); return list(range(i,i+len(ps)))
def face(q,m): F.append(q); M.append(m)
def row(hw,yf,yb,ys,zf,zs,zb,n=2.35,dy={},dx={},dz={}):
    out=[]
    for i in range(9):
        t=math.radians(22.5*i); s,c=math.sin(t),math.cos(t); p=2/n
        x=hw*abs(s)**p; e=abs(c)**p; end=yf if i<4 else yb; ze=zf if i<4 else zb
        y=ys+(end-ys)*e if i!=4 else ys; z=zs+(ze-zs)*e if i!=4 else zs
        out.append([0.0 if i in(0,8) else (x+dx.get(i,0))/1000,(y+dy.get(i,0))/1000,(z+dz.get(i,0))/1000])
    return out
def pts(*p): return [[x/1000,y/1000,z/1000] for x,y,z in p]
HIP=[.070,.002,.715]; HIP_R=.074          # ball of the hip: gluteus and pivot of the leg
def ball(p,c,r,w):
    d=math.dist(p,c); return [lerp(p[k],c[k]+(p[k]-c[k])*r/d,w) for k in range(3)]
# millimetres; y<0 = front; y=0 = plumb line through the acromion
rows=[
 ('hipline','pelvis', pts((0,-103,694),(34,-110,702),(80,-112,718),(123,-82,734),(144,-20,741),(126,44,724),(80,78,700),(36,78,690),(0,56,698))),
 ('gluteus','pelvis', pts((0,-106,730),(38,-112,738),(86,-108,754),(126,-76,768),(142,-20,774),(120,40,766),(78,70,746),(36,70,738),(0,57,740))),
 ('iliac',   'pelvis', row(136,-106,66,-21,768,800,782,2.3,dy={7:6,6:6})),
 ('waist',   'abdomen',row(123,-108,58,-24,816,826,832,2.3,dy={8:-3})),
 ('natural_waist','abdomen',row(111,-103,56,-22,862,872,880,2.3,dy={8:-4,7:2})),
 ('rib_edge','ribcage',row(117,-106,64,-20,935,905,922,2.3,dy={8:-4,7:2})),
 ('under_pec','ribcage',row(119,-106,75,-16,968,958,975,2.3,dy={8:-5,7:1})),
 ('chest',   'ribcage',row(121,-107,81,-12,996,1004,1015,2.35,dy={1:-8,2:-8,8:-6,6:3,5:4})),
]
def pts(*p): return [[x/1000,y/1000,z/1000] for x,y,z in p]
armpit=pts((0,-98,1038),(48,-108,1047),(92,-96,1053),(120,-54,1046),(114,2,1050),(120,56,1046),(90,82,1045),(45,86,1048),(0,78,1050))
mid=pts((0,-70,1082),(40,-75,1094),(88,-66,1104),(142,-46,1092),(0,0,0),(140,50,1092),(94,80,1092),(45,84,1093),(0,76,1093))
clav=pts((0,-59,1108),(23,-69,1118),(76,-71,1128),(128,-41,1140),(163,3,1134),(143,38,1131),(94,66,1134),(45,74,1138),(0,68,1138))
trap=pts((0,-51,1119),(27,-51,1123),(60,-35,1120),(86,-10,1137),(92,13,1156),(84,36,1158),(58,54,1164),(29,61,1168),(0,58,1169))
nb=B['targets']['neck_base_circumference']
def ell(hw,cy,cz,half,tilt,n=2.0):
    o=[]
    for i in range(9):
        t=math.radians(22.5*i); s,c=math.sin(t),math.cos(t); a=-half*c
        o.append([0.0 if i in(0,8) else hw*s,cy+a*math.cos(tilt),cz+a*math.sin(tilt)])
    return o
pit=(-.047,1.131); c7=(.045,1.195)
half=math.dist(pit,c7)/2; tl=math.atan2(c7[1]-pit[1],c7[0]-pit[0]); cy,cz=(pit[0]+c7[0])/2,(pit[1]+c7[1])/2
def per(r): return 2*sum(math.dist(a,c) for a,c in zip(r,r[1:]))
lo,hi=.03,.09
for _ in range(50):
    m=(lo+hi)/2
    if per(ell(m,cy,cz,half,tl))<nb: lo=m
    else: hi=m
base=ell(lo,cy,cz,half,tl)
r=H*.20439/2/math.pi*1.02; lean=math.radians(15)
def neck(d,rr,tt): return ell(rr*.97,cy-math.sin(lean)*d,cz+math.cos(lean)*d,rr*1.03,tt)
rows+=[('armpit','ribcage',armpit),('mid','girdle',mid),('clavicle','girdle',clav),('trapezius','girdle',trap),('neck_base','neck',base),('neck_mid','neck',neck(.035,r,math.radians(24))),('neck_top','neck',neck(.072,r,math.radians(14)))]
W={'hipline':{4:.6,5:1,6:1,7:.7},'gluteus':{4:.6,5:1,6:1,7:.7}}
ix={}
for n,m,ps in rows:
    for i,w in W.get(n,{}).items(): ps[i]=ball(ps[i],HIP,HIP_R,w)
    ix[n]=add(ps)
for (n,m,_),(k,mk,_) in zip(rows,rows[1:]):
    for i in range(8):
        if (n,k) in(('armpit','mid'),('mid','clavicle')) and i in(3,4): continue
        face([ix[n][i],ix[n][i+1],ix[k][i+1],ix[k][i]],mk if mk!='girdle' or m!='ribcage' else 'girdle')
# pelvis floor: 16 = 2*7 + 2
h=add(hole); s=add([[0,-.088,.662],[0,-.030,.640],[0,.036,.660]]); L=ix['hipline']
for i in range(1,7): face([L[i],L[i+1],h[i],h[i-1]],'pelvis')
for q in([L[0],L[1],h[0],s[0]],[s[0],h[0],h[7],s[1]],[s[1],h[7],h[6],s[2]],[s[2],h[6],L[7],L[8]]): face(q,'pelvis')
# arm, 8 sides
th=math.radians(16.3); down=[math.sin(th),0,-math.cos(th)]; lat=[math.cos(th),0,math.sin(th)]
g=b.polygon_girth_factor(8); C=lambda k:B['targets'][k]/2/math.pi*g
br,fr=C('biceps_circumference'),C('forearm_circumference'); er=.85*(br+fr)/2; flat=.65
wb=B['targets']['wrist_circumference']/b.ellipse_perimeter_factor(flat)*g
Z=1.134; ap=(1.134-1.049)/math.cos(th); es=B['arm']['elbow_s']; ws=B['arm']['wrist_s']
rl=min(br,(.196-.119)/2/math.cos(th)); top=[.196-rl*math.cos(th)-ap*math.sin(th),.002,Z]
sec=[('armring',ap,rl,br*.98),('biceps',lerp(ap,es,.45),br,br),('above',es-.3*(es-ap),lerp(br,er,.5),lerp(br,er,.5)),('elbow',es,er,er),('below',lerp(es,ws,.15),lerp(er,fr,.5),lerp(er,fr,.5)),('forearm',lerp(es,ws,.35),fr,fr),('wrist',ws,wb*flat,wb)]
A={}
for n,q,a,d in sec:
    c=[top[k]+q*down[k] for k in range(3)]; A[n]=[]
    for j in range(8):
        f=math.radians(45*j); p=[c[k]+a*math.cos(f)*lat[k] for k in range(3)]; p[1]+=d*math.sin(f); A[n].append(p)
op=[ix['clavicle'][4],ix['clavicle'][5],ix['mid'][5],ix['armpit'][5],ix['armpit'][4],ix['armpit'][3],ix['mid'][3],ix['clavicle'][3]]
fan=shoulder_fan([V[i] for i in op],A['armring'],down,1.1,[.36,.7])
for ring in fan:
    for j in(0,1,2,6,7): ring[j][1]=lerp(.002,ring[j][1],1.08)
q=(1.134-1.092)/math.cos(th); SHO=[top[k]+q*down[k] for k in range(3)]; SHO_R=.196-SHO[0]   # ball of the shoulder
for ring,w0 in zip(fan,(1,.9)):
    for j,w in {0:1,1:1,7:1,2:.6,6:.6}.items(): ring[j]=ball(ring[j],SHO,SHO_R,w*w0)
blend={}
prev=op
for ring,m in [(fan[0],'girdle'),(fan[1],'girdle')]+[(A[n],'girdle' if n=='armring' else 'arm') for n,*_ in sec]:
    cur=add(ring); step=len(blend); blend[step]=cur
    for j in range(8): face([prev[j],prev[(j+1)%8],cur[(j+1)%8],cur[j]],m)
    prev=cur
for n,st in(('generic-leg','S12'),('generic-foot','S07')):
    m=b.load(f'work/{n}/results/{st}.mesh.json'); k=len(V); V.extend(m['verts'])
    for f in m['faces']: face([i+k for i in f],'leg')
arm=[0.0]*len(V); leg=[0.0]*len(V)
for k,cur in blend.items():
    for i in cur: arm[i]=(.35,.75)[k] if k<2 else 1.0
for i in ix['armpit'][3:6]+ix['mid'][3:6]+ix['clavicle'][3:6]: arm[i]=.12
start=min(i for f,m in zip(F,M) if m=='leg' for i in f)
for i in range(start,len(V)): leg[i]=1.0
front=lambda i: V[i][1]<-.06
ring={tuple(round(c,4) for c in p) for p in hole}
for i in range(len(V)):
    if tuple(round(c,4) for c in V[i]) in ring: leg[i]=.45 if front(i) else .7
for n,w in(('hipline',.35),('gluteus',.12)):
    for i in ix[n][1:8]: leg[i]=0.0 if front(i) else w
for i in s: leg[i]=0.0
for i in (h[7],h[0],h[6]): leg[i]=.4
for i in range(start,len(V)):
    if math.dist(V[i],hole[7])<1e-4 or math.dist(V[i],hole[0])<1e-4 or math.dist(V[i],hole[6])<1e-4: leg[i]=.4
json.dump({'verts':V,'faces':F,'mass':M,'arm':arm,'leg':leg,'balls':{'shoulder':[SHO,SHO_R],'hip':[HIP,HIP_R]},'clavicle':[V[i] for i in ix['clavicle'][:5]]},open(sys.argv[1],'w'))
print('chest girth',round(per([V[i] for i in ix['chest']])*1000),'ANSUR',round(B['targets']['chest_circumference']*1000),'| waist',round(per([V[i] for i in ix['waist']])*1000),'ANSUR',round(B['targets']['waist_circumference']*1000),'| neck base hw',round(lo*1000))
print('torso+pelvis+neck half tris',2*sum(m in('pelvis','abdomen','ribcage','girdle','neck') for m in M),'arm',2*M.count('arm'),'whole body',4*len(F))
