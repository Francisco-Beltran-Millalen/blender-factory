# The Rigify control rig of a dressed character, with the scripts of animation/. Run after dress_rig. From models/:
#   blender -b --factory-startup --python research/prototypes/rigify.py -- human
# Writes work/rigged/<name>/<name>_v01.blend; never over one that exists, because it is there to be animated by hand.
import bpy,sys,os
name=sys.argv[sys.argv.index('--')+1]; D=os.path.abspath(f'work/rigged/{name}'); out=f'{D}/{name}_v01.blend'; tmp=f'{D}/{name}_step.blend'
if os.path.exists(out): sys.exit(f'{out} exists and may hold animations made by hand; move it first')
def run(path,*a):
    sys.argv=['blender','--',*a]; exec(compile(open(path,encoding='utf-8').read(),path,'exec'),{'__name__':'__main__','__file__':path})
R='../animation/rig/'; bpy.ops.wm.open_mainfile(filepath=f'{D}/{name}_game.blend'); g=next(o for o in bpy.data.objects if o.type=='ARMATURE')
# their scripts want the skeleton without Root and add it themselves
[o.select_set(False) for o in bpy.context.view_layer.objects]; bpy.context.view_layer.objects.active=g; bpy.ops.object.mode_set(mode='EDIT'); g.data.edit_bones.remove(g.data.edit_bones['Root']); bpy.ops.object.mode_set(mode='OBJECT')
run(R+'construir_rig_control.py',tmp); bpy.ops.wm.open_mainfile(filepath=tmp); run(R+'agregar_root.py',out); os.remove(tmp)
