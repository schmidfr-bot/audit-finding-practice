# Meshy bust -> web test model: decimate, scale/place to match the page's characters, rename material so the page keeps its PBR look
import bpy, sys, json
from mathutils import Vector
a = json.loads(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a['inp'])
obs = [o for o in bpy.data.objects if o.type == 'MESH']; o = obs[0]
bpy.context.view_layer.objects.active = o; o.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
m = o.modifiers.new('dec', 'DECIMATE'); m.ratio = a.get('ratio', 0.05)
bpy.ops.object.modifier_apply(modifier='dec')
vs = [v.co for v in o.data.vertices]
zmax = max(v.z for v in vs); zmin = min(v.z for v in vs)
# head profile: width per height slice (to find the head top, neck and head width)
import collections
prof = collections.OrderedDict()
for i in range(20):
    z0 = zmin + (zmax - zmin) * i / 20; z1 = zmin + (zmax - zmin) * (i + 1) / 20
    xs = [v.x for v in vs if z0 <= v.z < z1]; ys = [v.y for v in vs if z0 <= v.z < z1]
    if xs: prof['%.2f' % z0] = [round(min(xs), 3), round(max(xs), 3), round(min(ys), 3), round(max(ys), 3)]
print('PROFILE', json.dumps(prof)); print('tris', sum(len(p.vertices) - 2 for p in o.data.polygons))
s = a['scale']; 
for v in o.data.vertices: v.co = Vector((v.co.x * s, v.co.y * s + a.get('dy', 0), (v.co.z - zmax) * s + a['top']))
o.name = 'X_Meshy'; o.data.materials[0].name = 'W_meshy'
for im in bpy.data.images:
    if im.size[0] > a.get('tex', 2048): im.scale(a.get('tex', 2048), a.get('tex', 2048))
bpy.ops.export_scene.gltf(filepath=a['out'], export_format='GLB', export_yup=True, export_image_format='JPEG', export_jpeg_quality=88)
print('OK')
