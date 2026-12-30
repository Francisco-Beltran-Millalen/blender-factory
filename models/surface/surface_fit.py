# Run inside fit_low_poly.py, before binding: the vertices move a little so that the FACES, not the vertices, lie on the skin.
# It is the inner step of Hoppe et al., "Mesh Optimization", SIGGRAPH 1993 (https://hhoppe.com/proj/meshopt/): fixed connectivity, least squares, spring to the start.
import numpy as np
def surface_fit(rounds=3,reach=.012,most=.007):
    FT=[(f[0],f[i],f[i+1]) for f in F for i in range(1,len(f)-1)]; n=len(V); start=np.array([tuple(p) for p in V]); X_=start.copy()
    pts=[]
    for f in SKIN:                          # only skin that can be seen: the inside of mouth, nose and eye would pull the lips in
        if not all(H[i].x>=-1e-5 for i in f): continue
        c=sum((H[i] for i in f),Vector())/4; nv=(H[f[2]]-H[f[0]]).cross(H[f[3]]-H[f[1]]).normalized()
        if tree.ray_cast(c+nv*2e-4,nv,.04)[0] is None: pts+=[c]+[H[i] for i in f]
    hold=np.full(n,.6)                      # spring: how much a vertex wants to stay
    for f,m in zip(F,PART):
        if m=='pelvis': hold[f]=4      # the groin folds easily
    for i in KEEP: hold[i]=1e5               # what a method placed by hand stays there
    thigh=np.zeros(n,bool); thigh[[i for f,m in zip(F,PART) if m=='leg' for i in f]]=True; thigh&=start[:,0]<.02      # never nearer the middle, or the mirror welds both legs
    def error(X__):
        t=BVHTree.FromPolygons([Vector(p) for p in X__],FT); d=[t.find_nearest(p)[3] for p in pts]; d=[q for q in d if q<reach]; return 1000*sum(d)/len(d)
    before=error(X_)
    for _ in range(rounds):
        t=BVHTree.FromPolygons([Vector(p) for p in X_],FT); A=np.diag(hold); b=hold[:,None]*start
        for p in pts:
            q,nrm,k,d=t.find_nearest(p)
            if d>reach: continue
            tr_=FT[k]; a0,a1,a2=[X_[i] for i in tr_]; m=np.array([a1-a0,a2-a0]).T; uv=np.linalg.lstsq(m,np.array(q)-a0,rcond=None)[0]; w=np.array([1-uv.sum(),uv[0],uv[1]])
            for r_,i in enumerate(tr_):
                b[i]+=w[r_]*np.array(p)
                for s_,j in enumerate(tr_): A[i,j]+=w[r_]*w[s_]
        N_=np.linalg.solve(A,b); mv=N_-start; L_=np.linalg.norm(mv,axis=1); N_=start+mv*np.minimum(1,most/np.maximum(L_,1e-9))[:,None]
        N_[np.abs(start[:,0])<1e-5,0]=0; N_[:,0]=np.maximum(N_[:,0],np.where(thigh,start[:,0],0)); X_=N_
    print('T surface fit: skin to faces %.2f mm before, %.2f after; vertices moved %.1f mm on average'%(before,error(X_),1000*np.linalg.norm(X_-start,axis=1).mean()))
    for i in range(n): V[i]=Vector(X_[i])
