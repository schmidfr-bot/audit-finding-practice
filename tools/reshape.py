# Dale reshape toward Frank's reference: shorter neck (head parts slide down, clothes stay), fuller lower face
import bpy, sys, json, re, math
from mathutils import Vector
a = json.loads(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a['inp'])
CLOTH = re.compile(a.get('cloth', r'^X_(Coat|Lapel|Collar|Shirt|Tie|Btn|Badge|Lanyard|Txt|InkLines_(Coat|Collar|Buttonholes))'))
zb, zt, d = a['neck']            # neck squash: below zb nothing moves, above zt everything drops by d
fw = a.get('face', None)          # [zc, zr, k, yfront]: widen x around height zc (gaussian radius zr) by up to k, front part only
def warp(w):
    z = w.z
    if z > zb: w.z -= d * min(1.0, (z - zb) / (zt - zb))
    if fw:
        zc, zr, k = fw[0], fw[1], fw[2]
        g = math.exp(-((z - zc) / zr) ** 2)
        w.x *= 1.0 + k * g
    return w
for o in bpy.data.objects:
    if o.type != 'MESH' or CLOTH.match(o.name): continue
    me = o.data; M = o.matrix_world; Mi = M.inverted()
    blocks = me.shape_keys.key_blocks if me.shape_keys else []
    for v in me.vertices: v.co = Mi @ warp(M @ v.co)
    for kb in blocks:
        for p in kb.data: p.co = Mi @ warp(M @ p.co)
    if me.has_custom_normals and len(me.vertices) > 200:
        bpy.context.view_layer.objects.active = o
        for s in bpy.context.selected_objects: s.select_set(False)
        o.select_set(True); bpy.ops.mesh.customdata_custom_splitnormals_clear()
    print('warped', o.name)
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    for i, m in enumerate(ob.data.materials):
        if m and re.search(r'\.\d{3}$', m.name):
            b = bpy.data.materials.get(m.name[:-4])
            if b: ob.data.materials[i] = b
            else: m.name = m.name[:-4]
bpy.ops.export_scene.gltf(filepath=a['out'], export_format='GLB', export_extras=True, export_morph=True, export_morph_normal=True, export_materials='EXPORT', export_yup=True)
print('OK')
