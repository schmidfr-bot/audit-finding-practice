# Step A: hi-res Meshy model -> page coordinates, decimated with the face kept denser; saved as .blend
import bpy, sys, json, numpy as np
a = json.loads(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a['inp'])
o = [o for o in bpy.data.objects if o.type == 'MESH'][0]; me = o.data
bpy.context.view_layer.objects.active = o; o.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
s, top, dy = a['scale'], a['top'], a.get('dy', 0); zmax = co[:, 2].max()
co = np.stack([co[:, 0] * s, co[:, 1] * s + dy, (co[:, 2] - zmax) * s + top], 1)
me.vertices.foreach_set('co', co.ravel()); me.update()
# fill the unused (black) texels between UV islands with the nearest island colour, so decimation and downscaling can't pull black specks onto the skin
from scipy import ndimage
nl = len(me.loops); uv = np.empty(nl * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)   # triangles
def pad(im):
    W, H = im.size; px = np.empty(W * H * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(H, W, 4)
    mask = np.zeros((H, W), bool)
    for wa, wb, wc in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (1/3, 1/3, 1/3), (.66, .17, .17), (.17, .66, .17), (.17, .17, .66)):
        p = uv[:, 0] * wa + uv[:, 1] * wb + uv[:, 2] * wc
        mask[np.clip((p[:, 1] * H).astype(int), 0, H - 1), np.clip((p[:, 0] * W).astype(int), 0, W - 1)] = True
    mask = ndimage.binary_closing(mask, iterations=1)
    idx = ndimage.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    px = px[idx[0], idx[1]]; im.pixels.foreach_set(px.ravel()); im.update(); print('padded', im.name, W, H, 'covered %.2f' % mask.mean())
assert all(len(p.vertices) == 3 for p in me.polygons)
for im in bpy.data.images:
    if im.size[0]: pad(im)
x0, x1, z0, z1, ymax = a['face']
face = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < ymax)
hi = None
if a.get('bake', 0):
    hi = o.copy(); hi.data = me.copy(); hi.name = 'HI'; bpy.context.collection.objects.link(hi)
# weld the vertices that the file duplicates along texture seams; otherwise decimation tears the surface open there and dark cracks show on the skin
import bmesh
bm = bmesh.new(); bm.from_mesh(me)
if a.get('cut_z'):   # drop everything below this height (legs that never show in the frame)
    cz = a['cut_z']; dead = [f for f in bm.faces if all(v.co.z < cz for v in f.verts)]; bmesh.ops.delete(bm, geom=dead, context='FACES'); print('cut', len(dead), 'faces below', cz)
n0 = len(bm.verts); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=a.get('weld', 2e-6)); print('welded', n0, '->', len(bm.verts)); bm.to_mesh(me); bm.free(); me.update()
n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
face = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < ymax)
vg = o.vertex_groups.new(name='body')
vg.add([int(i) for i in np.nonzero(~face)[0]], 1.0, 'REPLACE')
m = o.modifiers.new('dec', 'DECIMATE'); m.ratio = a['ratio']; m.vertex_group = 'body'; m.vertex_group_factor = a.get('factor', 4.0)
bpy.ops.object.modifier_apply(modifier='dec')
me = o.data; n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
face = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < ymax)
print('tris', len(me.polygons), 'verts', n, 'face verts', int(face.sum()))
if hi is not None:
    # Decimation shifts the texture coordinates (thin patterns such as pinstripes break up), so give the small model fresh
    # coordinates and bake colour, roughness and surface detail onto it from the untouched detailed model.
    import time; t0 = time.time()
    for ob in bpy.data.objects: ob.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    old_uv = me.uv_layers[0].name; nu = me.uv_layers.new(name='bakeUV'); me.uv_layers.active = nu; nu.active_render = True
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.002, area_weight=0.0); bpy.ops.object.mode_set(mode='OBJECT')
    if a.get('face_tex', 1) != 1:
        pass
    print('unwrapped %.0fs' % (time.time() - t0))
    mat_hi = me.materials[0]; mat = mat_hi.copy(); me.materials[0] = mat; nt = mat.node_tree
    S = a.get('bake_size', 4096); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.device = 'CPU'
    sc.render.bake.margin = 12; sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = a.get('cage', 0.002); sc.render.bake.max_ray_distance = a.get('ray', 0.006)
    hi.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active = o
    out = {}
    for nm, typ, kw, cs in (('bake_col', 'DIFFUSE', dict(pass_filter={'COLOR'}), 'sRGB'), ('bake_rough', 'ROUGHNESS', {}, 'Non-Color'), ('bake_nrm', 'NORMAL', {}, 'Non-Color')):
        im = bpy.data.images.new(nm, S, S, alpha=False); im.colorspace_settings.name = cs
        nd = nt.nodes.new('ShaderNodeTexImage'); nd.image = im; nt.nodes.active = nd; nd.select = True
        bpy.ops.object.bake(type=typ, **kw); out[nm] = nd; print('baked', nm, '%.0fs' % (time.time() - t0))
    b = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    for sock in ('Base Color', 'Roughness', 'Metallic', 'Normal'):
        for l in list(b.inputs[sock].links): nt.links.remove(l)
    b.inputs['Metallic'].default_value = 0
    nt.links.new(out['bake_col'].outputs['Color'], b.inputs['Base Color'])
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(out['bake_rough'].outputs['Color'], sep.inputs[0]); nt.links.new(sep.outputs[1], b.inputs['Roughness'])
    nm_ = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(out['bake_nrm'].outputs['Color'], nm_.inputs['Color']); nt.links.new(nm_.outputs['Normal'], b.inputs['Normal'])
    keep = {n.name for n in out.values()} | {b.name, sep.name, nm_.name} | {n.name for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'}
    for n in list(nt.nodes):
        if n.name not in keep: nt.nodes.remove(n)
    me.uv_layers.remove(me.uv_layers[old_uv])
    bpy.data.objects.remove(hi); bpy.data.materials.remove(mat_hi)
    for im in list(bpy.data.images):
        if im.users == 0: bpy.data.images.remove(im)
colim = None
for nd in o.data.materials[0].node_tree.nodes:
    if nd.type == 'BSDF_PRINCIPLED' and nd.inputs['Base Color'].links: colim = nd.inputs['Base Color'].links[0].from_node.image
for im in bpy.data.images:
    t = a.get('tex_col', a.get('tex', 2048)) if im == colim else a.get('tex', 2048)   # tex_col: keep the colour picture larger when the face is a small part of it
    if im.size[0] > t: im.scale(t, t)
    if im.size[0]: im.pack()
o.name = 'X_Meshy'; me.materials[0].name = 'W_meshy'
bpy.ops.wm.save_as_mainfile(filepath=a['out'])
print('OK')
