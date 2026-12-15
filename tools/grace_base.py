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
# weld the vertices that the file duplicates along texture seams; otherwise decimation tears the surface open there and dark cracks show on the skin
import bmesh
bm = bmesh.new(); bm.from_mesh(me); n0 = len(bm.verts); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=a.get('weld', 2e-6)); print('welded', n0, '->', len(bm.verts)); bm.to_mesh(me); bm.free(); me.update()
n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
face = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < ymax)
vg = o.vertex_groups.new(name='body')
vg.add([int(i) for i in np.nonzero(~face)[0]], 1.0, 'REPLACE')
m = o.modifiers.new('dec', 'DECIMATE'); m.ratio = a['ratio']; m.vertex_group = 'body'; m.vertex_group_factor = a.get('factor', 4.0)
bpy.ops.object.modifier_apply(modifier='dec')
me = o.data; n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
face = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < ymax)
print('tris', len(me.polygons), 'verts', n, 'face verts', int(face.sum()))
for im in bpy.data.images:
    if im.size[0] > a.get('tex', 2048): im.scale(a.get('tex', 2048), a.get('tex', 2048))
    if im.size[0]: im.pack()
o.name = 'X_Meshy'; me.materials[0].name = 'W_meshy'
bpy.ops.wm.save_as_mainfile(filepath=a['out'])
print('OK')
