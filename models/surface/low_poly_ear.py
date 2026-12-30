# Ear for low_poly_head.py (run inside it): docs/methods/face.md. Built apart as rings of ten, then sewn to the eight vertices the skull leaves.
# Stations, seen from the side and clockwise from the front: 0 root of the helix, 1 2 3 top, 4 back, 5 6 back low, 7 lobe, 8 lobe at the cheek, 9 tragus.
COLLAR=[131,80,100,98,96,77,133,132]; _c=set(COLLAR)
HF=[f for f in HF if len(set(f)&{104,106,108,109,110,111,134,135,136,137,138,33,50,78,107,130,112,129,105})==0]; _u={i for f in HF for i in f}
for i in list(HV):
    if i not in _u: HV.pop(i); STEP.pop(i,None)
ys=lambda px,pz:(-.085+px/16250,1.606-pz/16250)      # from the measured picture of the ruler's ear, 16,250 px per metre
EARXY={'rim':[(478,420),(545,280),(645,216),(760,245),(905,500),(866,715),(748,890),(580,1070),(432,1030),(450,720)],          # crest of the helix, down to the lobe
'lip':[(522,470),(574,372),(648,312),(748,340),(842,520),(795,735),(690,880),(570,985),(470,930),(482,725)],                      # where the helix folds in; at 9, the back of the cheek climbs to the tragus
'groove':[(562,480),(600,400),(655,345),(728,378),(800,530),(758,715),(672,835),(568,900),(492,868),(512,735)],                 # scapha; at 9, the tragus
'ridge':[(560,592),(595,540),(655,548),(712,585),(757,670),(728,742),(655,800),(572,836),(512,838),(527,735)],                    # antihelix and antitragus: the edge of the concha
'floor':[(565,625),(603,590),(650,592),(690,620),(712,670),(690,720),(640,755),(578,775),(545,780),(545,725)]}                     # concha
ER_={}; EARID=[]; _n=max(HV)+1000
for k in EARXY: ER_[k]=list(range(_n,_n+10)); _n+=10; EARID+=ER_[k]
EB=[_n,_n+1]; EARID+=EB
for i in EARID: HV[i]=Vector((.075,-.045,1.565)); STEP[i]=9
r1=ER_['rim']; EARTOP,EARLOW=r1[2],r1[7]; ears=[[131,80,r1[1],r1[0]],[80,100,r1[2],r1[1]],[100,98,EB[1],EB[0]],[100,EB[0],r1[3],r1[2]],EB+[r1[4],r1[3]],[EB[1],98,r1[5],r1[4]],[98,96,r1[6],r1[5]],[96,77,r1[7],r1[6]],[77,133,r1[8],r1[7]],[133,132,r1[9],r1[8]],[132,131,r1[0],r1[9]]]
for a_,b_ in zip(list(ER_.values()),list(ER_.values())[1:]): ears+=[[a_[j],a_[(j+1)%10],b_[(j+1)%10],b_[j]] for j in range(10)]
o_=ER_['floor']; ears+=[[o_[0],o_[1],o_[2],o_[9]],[o_[9],o_[2],o_[3],o_[8]],[o_[8],o_[3],o_[4],o_[7]],[o_[7],o_[4],o_[5],o_[6]]]; HF+=ears
def ear_landmarks():
    out={i:sd(*ys(*p)) for k in EARXY for i,p in zip(ER_[k],EARXY[k])}
    fx=min(out[i].x for i in ER_['floor'])-.001
    for i in ER_['floor']: out[i].x=fx+.25*(out[i].x-fx)          # a deeper bowl reads from afar
    out[ER_['groove'][9]]+=Vector((.0025,0,0)); out[ER_['lip'][9]]+=Vector((.001,0,0))      # the tragus is a tab, not a slope
    for i,(px,pz),x in((80,(600,300),.067),(100,(722,360),.066),(98,(765,590),.065),(96,(690,790),.064),(77,(560,985),.063)): out[i]=Vector((x,*ys(px,pz)))
    for i,p in((131,(432,410)),(133,(398,1010)),(132,(395,715))): out[i]=sd(*ys(*p))
    a,b=out[r1[3]],out[r1[4]]; c,d=out[100],out[98]; out[EB[0]]=(c*2+d)/3*.4+a*.6; out[EB[1]]=(c+d*2)/3*.4+b*.6
    for i in EB: out[i].x-=.002
    out[r1[TIP]]=H[EARTIP].copy()
    return out
EARTIP=12015; _t=(ys(0,0)); TIP=min(range(1,5),key=lambda j:((ys(*EARXY['rim'][j])[0]-H[EARTIP].y)**2+(ys(*EARXY['rim'][j])[1]-H[EARTIP].z)**2)); print('T ear tip on the human',[round(c,4) for c in H[EARTIP]],'station',TIP)
