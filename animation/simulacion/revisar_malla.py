"""Qué partes de la malla se atraviesan en un `.blend` de `mostrar.py`, y lo más bajo que llega. Lo usa `examen.py`."""
import bpy,sys
from mathutils.bvhtree import BVHTree
sc=bpy.context.scene; r=bpy.data.objects['GoblinRig']; g=bpy.data.objects['Goblin']; sw=bpy.data.objects.get('Espada2H-myo')
if sw and sw.hide_render: sw=None
gn={v.index:v.name for v in g.vertex_groups}; main={v.index:gn[max(v.groups,key=lambda x:x.weight).group] for v in g.data.vertices if v.groups}
def fs(pr): return [tuple(p.vertices) for p in g.data.polygons if all(pr(main.get(v,'')) for v in p.vertices)]
P={'mano D':fs(lambda n:n=='RightHand'),'mano I':fs(lambda n:n=='LeftHand'),'ante D':fs(lambda n:n=='RightLowerArm'),'ante I':fs(lambda n:n=='LeftLowerArm')}
Q={'cabeza':fs(lambda n:n=='Head'),'torso':fs(lambda n:n in('Chest','Spine','Hips')),'pierna D':fs(lambda n:n in('RightUpperLeg','RightLowerLeg')),'pierna I':fs(lambda n:n in('LeftUpperLeg','LeftLowerLeg'))}
res={}; lo=(9,0)
for f in range(sc.frame_start,sc.frame_end+1,2):
    sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get(); e=g.evaluated_get(dg); m=e.to_mesh(); co=[e.matrix_world@v.co for v in m.vertices]; lo=min(lo,(min(c.z for c in co),f))
    A={k:BVHTree.FromPolygons(co,v) for k,v in P.items()}; B={k:BVHTree.FromPolygons(co,v) for k,v in Q.items()}
    if sw: s=sw.evaluated_get(dg); sm=s.to_mesh(); A['espada']=BVHTree.FromPolygons([s.matrix_world@v.co for v in sm.vertices],[tuple(p.vertices) for p in sm.polygons])
    for a,x in A.items():
        for b,y in B.items():
            if x.overlap(y): res.setdefault(a+'/'+b,[]).append(f)
print('REV cruces',{k:'%d-%d (%d)'%(v[0],v[-1],2*len(v)) for k,v in res.items()},'| lo más bajo %.0f mm c%d'%(lo[0]*1000,lo[1]))
