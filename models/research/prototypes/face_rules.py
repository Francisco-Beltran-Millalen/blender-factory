# Checks face.toml on work/proto/fit.json, part by part. From models/: python3 research/prototypes/face_rules.py
import json,tomllib,math,sys
D=json.load(open('work/proto/fit.json')); T=tomllib.load(open('face.toml','rb')); K=D['face']; failed=0; table={}
sub=lambda a,b:[x-y for x,y in zip(a,b)]; norm=lambda a:math.sqrt(sum(x*x for x in a)); dist=lambda a,b:norm(sub(a,b))
def angle(a,b,c): u,v=sub(a,b),sub(c,b); return math.degrees(math.acos(sum(x*y for x,y in zip(u,v))/norm(u)/norm(v)))
def inside(q,ring):      # even-odd test
    c=False
    for (x1,y1),(x2,y2) in zip(ring,ring[1:]+ring[:1]):
        if (y1>q[1])!=(y2>q[1]) and q[0]<(x2-x1)*(q[1]-y1)/(y2-y1)+x1: c=not c
    return c
def nested(P,rings,ax,skip=()):      # every inner vertex lies inside the outer ring, seen along the third axis
    f=lambda i:(P[i][ax[0]],P[i][ax[1]]); return all(inside(f(i),[f(k) for k in a]) for a,b in zip(rings,rings[1:]) for n,i in enumerate(b) if n not in skip)
def mirrored(r,P): return r,P
for race,P in D['races'].items():
    p={k:P[i] for k,i in K.items() if isinstance(i,int)}; R={k:v for k,v in K.items() if isinstance(v,list)}; x,y,z=[lambda k,a=a:p[k][a] for a in(0,1,2)]
    H={part:({},{}) for part in T}
    nose=dist(p['root'],p['base']); nw=2*x('wing'); ear=dist(p['ear_top'],p['ear_low']); eyew=dist(p['eye_in'],p['eye_out']); E=[P[i] for i in R['eye_opening']]
    r,m=H['head']; jaw=max(P[i][0] for i in R['jaw_corner']); m['jaw_to_cheekbone']=jaw/max(P[i][0] for i in R['cheekbone']); r['one_plane_change']=y('eye_out')>y('eye_in')+.002; m['middle_to_lower_third']=(z('root')-z('base'))/(z('base')-z('chin'))
    r,m=H['eye']; c=[sum(P[i][a] for i in R['ball'])/len(R['ball']) for a in(0,1,2)]; ec,er=D['eyeball'][race]
    r['three_rings']=nested(P,[R['eye_socket'],R['eye_fold'],R['eye_opening']],(0,2)); r['ball_behind_lids']=min(dist(q,ec) for q in E)>er; r['outer_corner_up']=z('eye_out')>=z('eye_in')-.0005
    m['spacing_to_width']=2*x('eye_in')/eyew; m['height_to_width']=(max(q[2] for q in E)-min(q[2] for q in E))/eyew; m['tilt_deg']=math.degrees(math.atan2(z('eye_out')-z('eye_in'),x('eye_out')-x('eye_in')))
    r,m=H['nose']; r['tip_leads']=y('tip')<=min(P[i][1] for i in R['skin_front']); r['base_below_wings']=z('septum')<z('nostril_front'); r['two_nostrils']=min(P[i][0] for i in R['nostril'])>.05*nw; r['wings_wider']=2*x('bridge')<.75*nw
    m['width_to_eye_spacing']=nw/(2*x('eye_in')); m['width_to_length']=nw/nose; m['projection']=abs(y('tip')-y('wing_crease'))/dist(p['root'],p['tip']); m['nasolabial_deg']=angle(p['septum'],p['base'],p['lip_mid'])
    r,m=H['lips']; up,lo=z('lip_mid')-z('line'),z('line')-z('lip_low'); L=[R['lip_border'],R['lip_volume']]; half=lambda ring:[(P[i][0],P[i][2]) for i in ring]+[(-P[i][0],P[i][2]) for i in ring[::-1]]
    r['three_rings']=all(inside((max(P[i][0],1e-5),P[i][2]),half(a)) for a,b in((L[0],L[1]),(L[1],R['lip_line'])) for i in b); r['cupids_bow']=z('bow')>z('lip_mid'); r['line_is_deepest']=y('line')>max(P[R['lip_volume'][0]][1],P[R['lip_volume'][-1]][1]); r['lower_is_fuller']=lo>=up; r['corner_under_eye']=x('wing')<x('mouth_corner')<(x('eye_in')+x('eye_out'))/2+.5*eyew
    m['upper_to_lower']=up/lo; m['bow_to_mouth']=x('bow')/x('mouth_corner'); m['philtrum_to_upper']=(z('base')-z('lip_mid'))/up; m['mouth_to_nose']=2*x('mouth_corner')/nw
    r,m=H['ear']; G=R['ear']; rim=G[0]; zs=[P[i][2] for i in rim[:8]]; t=zs.index(max(zs)); fl=sum(P[i][0] for i in G[4])/10
    # the ear is judged in its own plane: length axis, and forward axis
    r['five_rings']=len(G)==5 and all(len(g)==10 for g in G); r['rim_is_outermost']=nested(P,G,(1,2)); r['concha_is_deepest']=fl<min(sum(P[i][0] for i in g)/10 for g in G[:4]); r['tragus_guards']=P[G[2][9]][0]>max(P[i][0] for i in(G[4][9],G[4][0]))+.002; r['one_top']=all(a<b for a,b in zip(zs[:t],zs[1:t+1])) and all(a>b for a,b in zip(zs[t:],zs[t+1:]))
    d=[(a-b)/ear for a,b in zip(p['ear_top'],p['ear_low'])]; s=[P[i][1]*d[2]-P[i][2]*d[1] for i in rim]; m['width_to_length']=(max(s)-min(s))/ear; m['lobe_to_length']=dist(P[G[3][8]],p['ear_low'])/ear; m['lean_back_deg']=math.degrees(math.atan2(d[1],d[2])); m['top_off_the_skull']=(p['ear_top'][0]-x('ear_root'))/ear
    r,m=H['jaw']; tz=[P[i][2] for i in R['throat']]; jl=[P[i] for i in R['jaw_line']]; tr=[P[i] for i in R['throat'][:6]]
    r['even_throat']=all(b>a-.0005 for a,b in zip(tz,tz[1:])); r['jaw_climbs']=all(b[2]>a[2]-.0005 for a,b in zip(jl,jl[1:]))
    level=lambda yy: next((a[2]+(b[2]-a[2])*(yy-a[1])/(b[1]-a[1]) for a,b in zip(tr,tr[1:]) if a[1]<=yy<=b[1]),tr[0][2]); r['throat_under_jaw']=all(q[2]>level(q[1]) for q in jl[1:]) and jl[0][1]<tr[0][1]
    chord=lambda a,b,c:(a[1]+(c[1]-a[1])*(b[2]-a[2])/(c[2]-a[2])); r['hollow_under_lip']=y('sulcus')>chord(p['lip_low'],p['sulcus'],p['pogonion'])+.0005
    m['mentolabial_deg']=angle(p['lip_low'],p['sulcus'],p['pogonion']); u=sub(p['pogonion'],P[D['landmark']['brow']]); w=sub(p['neck_point'],p['chin']); m['cervicomental_deg']=math.degrees(math.acos(-sum(a*b for a,b in zip(u,w))/norm(u)/norm(w)))
    for part,(r,m) in H.items():
        assert set(r)==set(T[part]['rules']) and set(m)==set(T[part]['proportions']),f'face.toml and this script do not list the same for {part}'
        for k,v in r.items():
            if not v: print(f'BROKEN  {race:7} {part}.{k}',[(n,j) for n,(a,b) in enumerate(zip(G,G[1:])) for j,i in enumerate(b) if not inside((P[i][1],P[i][2]),[(P[q][1],P[q][2]) for q in a])] if k=='rim_is_outermost' else ''); failed+=1
        for k,v in m.items():
            lo_,hi=T[part]['proportions'][k]['allowed']; table.setdefault((part,k),{})[race]=v
            if not lo_<=v<=hi: print(f'OUTSIDE {race:7} {part}.{k} {v:.2f} not in [{lo_}, {hi}]'); failed+=1
print(f'{"":28}'+''.join(f'{r:>9}' for r in D['races'])+'     human')
for (part,k),v in table.items(): h=T[part]['proportions'][k]['human']; print(f'{part+"."+k:28}'+''.join(f'{x:8.2f}'+(' ' if h[0]<=x<=h[1] else '*') for x in v.values()),'   ',h)
print('rules',sum(len(t['rules']) for t in T.values()),'proportions',sum(len(t['proportions']) for t in T.values()),'| failures',failed,'| * outside the human range, expected in a race and not in the human'); sys.exit(failed>0)
