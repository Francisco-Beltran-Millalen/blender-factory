# Checks humanoid.toml on work/proto/fit.json. From models/: python3 research/prototypes/humanoid_rules.py
import json,tomllib,math,sys
D=json.load(open('work/proto/fit.json')); T=tomllib.load(open('humanoid.toml','rb')); L=D['landmark']; F=D['faces']; PT=D['part']; failed=0; table={}
dist=lambda a,b:math.dist(a,b)
edges={}
for f in F:
    for a,b in zip(f,f[1:]+f[:1]): edges.setdefault(frozenset((a,b)),0); edges[frozenset((a,b))]+=1
def near_rings(cs,j,a,b,r=.22): return sum(dist(c,j)<r*max(dist(a,j),dist(b,j)) for c in cs)
R0=D['races']['human']; J0=D['joints']['human']; back=set(D['lid_back']); eyes={i for f,m in zip(F,PT) if m.startswith('eyeball') for i in f}
knee=near_rings(D['rings']['knee'],J0['l-knee'],J0['l-ankle'],J0['l-upper-leg']); shoulder=near_rings(D['rings']['elbow'],J0['l-shoulder'],J0['l-shoulder'],J0['l-elbow'],.45); hipr=near_rings(D['rings']['knee'],J0['l-upper-leg'],J0['l-upper-leg'],J0['l-knee'],.45); elbow=near_rings(D['rings']['elbow'],J0['l-elbow'],J0['l-shoulder'],J0['l-hand'])
for race,P in D['races'].items():
    p={k:P[i] for k,i in L.items()}; j=D['joints'][race]; z=lambda k:p[k][2]; sole=min(q[2] for q in P); H=z('crown')-sole; head=z('crown')-z('chin'); eye=j['l-eye']
    wid=2*max(P[i][0] for f,m in zip(F,PT) if m=='head skull' for i in f); dep=p['occiput'][1]-p['forehead'][1]; face=dist(p['chin'],p['nose_root'])
    up,fo=dist(j['l-shoulder'],j['l-elbow']),dist(j['l-elbow'],j['l-hand']); sh=j['l-shoulder'][2]; wrist=sh-up-fo; hip,kn=j['l-upper-leg'][2],j['l-knee'][2]; foot=dist(p['heel'],p['toe']); hand=dist(j['l-hand'],p['fingertip'])
    neck=2*max(P[i][0] for i in D['throat'][:5]); ew=p['eye_outer'][0]-p['eye_inner'][0]; em=(eye[2]-z('chin'))/head; mid=(p['forehead'][1]+p['occiput'][1])/2
    desc=lambda *q:all(a>b for a,b in zip(q,q[1:]))
    I={'symmetry':all(abs(p[k][0])<1e-6 for k in('crown','nose_tip','chin','mouth','crotch','nape')) and min(q[0] for q in P)>-1e-6,
    'order_of_the_body':desc(z('crown'),z('chin'),sh,z('crotch'),kn,j['l-ankle'][2],sole),
    'order_of_the_face':desc(z('crown'),z('forehead'),z('brow'),eye[2],z('nose_tip'),z('nose_base'),z('mouth'),z('chin')),
    'eye_in_the_middle':.42<em<.62,'ear_and_face':z('ear_top')>eye[2] and abs(z('ear_bottom')-z('nose_base'))<.12*head and p['ear_front'][1]>mid-.10*dep,
    'eye_spacing':.7<2*p['eye_inner'][0]/ew<1.6,'neck_is_a_neck':neck<wid and p['chin'][1]<P[D['throat'][0]][1],
    'stands_up':all(p['toe'][1]<y<p['heel'][1] for y in(p['crown'][1],j['l-upper-leg'][1])),
    'arm_reaches':(hip+kn)/2-.02*H<wrist<z('crotch')+.09*H,'elbow_at_waist':z('crotch')<sh-up<sh-.08*H,'two_equal_halves':.8<(hip-kn)/(kn-j['l-ankle'][2])<1.35,
    'hinge_three_rings':knee>=3 and elbow>=3,'ball_more_rings':shoulder>elbow and hipr>knee,
    'quads':all(len(f)==4 for f,m in zip(F,PT) if m!='neck') and sum(len(f)==3 for f in F)==1,
    'one_shell':all(n<=2 for n in edges.values()) and all(max(abs(P[i][0]) for i in e)<1e-6 or e<=back or e<=eyes for e,n in edges.items() if n==1),
    'five_digits':sum(m=='hand finger' and len(f)==4 for f,m in zip(F,PT))==4*13 and any(m=='hand thumb' for m in PT)}
    M={'heads_tall':H/head,'crotch_to_H':(z('crotch')-sole)/H,'knee_to_H':(kn-sole)/H,'foot_to_H':foot/H,'hand_to_H':hand/H,'face_to_H':face/H,'hand_to_face':hand/face,'ear_to_face':dist(p['ear_top'],p['ear_bottom'])/face,'eyes_to_head_width':2*eye[0]/wid,'head_width_to_depth':wid/dep,'foot_to_forearm':foot/fo}
    assert set(I)==set(T['inviolable']) and set(M)==set(T['proportion']),'humanoid.toml and this script do not list the same rules'
    bad=[k for k,v in I.items() if not v]; out=[f'{k} {v:.3f}' for k,v in M.items() if not T['proportion'][k]['allowed'][0]<=v<=T['proportion'][k]['allowed'][1]]; failed+=len(bad)+len(out); table[race]=M
    print(f'{race:7} inviolable {len(I)-len(bad)}/{len(I)}',bad or '','| proportions outside the limit:',out or 'none','| eye at %.2f of the head'%em)
print(f'{"":20}'+''.join(f'{r:>9}' for r in table)+'     human range')
for k,v in T['proportion'].items(): print(f'{k:20}'+''.join(f'{table[r][k]:8.3f}'+(' ' if v['human'][0]<=table[r][k]<=v['human'][1] else '*') for r in table),'   ',v['human'])
print('rings: knee',knee,'elbow',elbow,'shoulder',shoulder,'hip',hipr)
print('* = outside the human range (expected in a race, not in the human)'); sys.exit(failed>0)
