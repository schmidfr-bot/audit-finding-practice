# Dale soft-look neck clean-up: lower the jacket's stand-up collar/lapel tips beside the neck so they don't stick up as jagged fins
import bpy, sys, json, re
a = json.loads(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a['inp'])
for op in a['ops']:   # {"obj", "z0", "k" (squash height above z0), "xmax", "sx" (narrow toward the centre above z0)}
    name = op['obj']; z0, k, xm, sx = op['z0'], op.get('k', 1), op.get('xmax', 0.13), op.get('sx', 1)
    o = bpy.data.objects[name]; me = o.data; M = o.matrix_world; Mi = M.inverted(); n = 0
    for v in me.vertices:
        w = M @ v.co
        if w.z > z0 and abs(w.x) < xm:
            w.z = z0 + (w.z - z0) * k; w.x *= sx; v.co = Mi @ w; n += 1
    if a.get('renormal'):
        if me.has_custom_normals: bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.mesh.customdata_custom_splitnormals_clear()
        for p in me.polygons: p.use_smooth = True
    print(name, 'moved', n)
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    for i, m in enumerate(ob.data.materials):
        if m and re.search(r'\.\d{3}$', m.name):
            b = bpy.data.materials.get(m.name[:-4])
            if b: ob.data.materials[i] = b
            else: m.name = m.name[:-4]
bpy.ops.export_scene.gltf(filepath=a['out'], export_format='GLB', export_extras=True, export_morph=True, export_morph_normal=True, export_materials='EXPORT', export_yup=True)
print('OK')
