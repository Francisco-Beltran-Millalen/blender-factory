# Writes base/body.blend from work/proto/fit.blend: one mesh, one shape key per race, one object per race showing its key.
# From models/: blender -b --factory-startup --python research/prototypes/save_base.py
# The base is edited by hand, so this script never overwrites it.
import bpy,os,sys,json
OUT=os.path.abspath('base/body.blend')
if os.path.exists(OUT): print('REFUSED base/body.blend exists and may hold hand work; move it away first'); sys.stdout.flush(); os._exit(1)
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('work/proto/fit.blend'))
RACES=['human','dwarf','elf','orc','goblin']; co={r:[v.co.copy() for v in bpy.data.objects[r].data.vertices] for r in RACES}
faces=[sorted(p.vertices) for p in bpy.data.objects['human'].data.polygons]
for r in RACES: assert [sorted(p.vertices) for p in bpy.data.objects[r].data.polygons]==faces,r
h=bpy.data.objects['human']; me=h.data; me.name='body'
part=json.load(open('work/proto/fit.json'))['part']; assert len(part)==len(me.polygons); names=sorted(set(part)); me['parts']=names      # each face knows its part, also after editing by hand
at=me.attributes.new('part','INT','FACE')
for d,p in zip(at.data,part): d.value=names.index(p)
for r in RACES:
    k=h.shape_key_add(name=r,from_mix=False)
    for d,c in zip(k.data,co[r]): d.co=c
for i,r in enumerate(RACES):
    o=bpy.data.objects[r]; o.data=me; o.active_shape_key_index=i; o.show_only_shape_key=True
bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=OUT); print('SAVED',OUT)
