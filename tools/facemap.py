# Front-view texture map of the face in page coordinates (to find the lip line and eyes by eye)
import bpy, sys, json, numpy as np
from PIL import Image
a = json.loads(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a['inp'])
o = [o for o in bpy.data.objects if o.type == 'MESH'][0]; me = o.data
n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
M = np.array(o.matrix_world); co = co @ M[:3, :3].T + M[:3, 3]
nl = len(me.loops); li = np.empty(nl, 'i'); me.loops.foreach_get('vertex_index', li)
uv = np.empty(nl * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(nl, 2)
vuv = np.zeros((n, 2), 'f'); vuv[li] = uv
no = np.empty(n * 3, 'f'); me.vertices.foreach_get('normal', no); no = no.reshape(n, 3)
s, top, dy = a['scale'], a['top'], a.get('dy', 0); zmax = co[:, 2].max()
P = np.stack([co[:, 0] * s, co[:, 1] * s + dy, (co[:, 2] - zmax) * s + top], 1)
img = None
for im in bpy.data.images:
    if im.size[0] and (img is None or 'base' in im.name.lower() or im.name.endswith('_0')): 
        if img is None: img = im
mat = me.materials[0]; 
for nd in mat.node_tree.nodes:
    if nd.type == 'BSDF_PRINCIPLED':
        img = nd.inputs['Base Color'].links[0].from_node.image
W, H = img.size; px = np.array(img.pixels[:], 'f').reshape(H, W, 4)
x0, x1, z0, z1 = a['box']; k = a.get('ppm', 6000)
m = (P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 2] > z0) & (P[:, 2] < z1) & (no[:, 1] < 0.2) & (P[:, 1] < a.get('ymax', -0.03))
Q = P[m]; U = vuv[m]; order = np.argsort(-Q[:, 1]); Q = Q[order]; U = U[order]   # nearest (most negative y) drawn last
c = px[np.clip((U[:, 1] * H).astype(int), 0, H - 1), np.clip((U[:, 0] * W).astype(int), 0, W - 1), :3]
c = (np.clip(c, 0, 1) ** (1 / 2.2) * 255).astype('u1')
w, h = int((x1 - x0) * k), int((z1 - z0) * k); out = np.full((h, w, 3), 255, 'u1'); dep = np.full((h, w), 9.0, 'f')
ix = ((Q[:, 0] - x0) * k).astype(int); iz = h - 1 - ((Q[:, 2] - z0) * k).astype(int)
for dxx in (0, 1):
    for dzz in (0, 1):
        xx = np.clip(ix + dxx, 0, w - 1); zz = np.clip(iz + dzz, 0, h - 1); out[zz, xx] = c
im = Image.fromarray(out)
from PIL import ImageDraw
d = ImageDraw.Draw(im)
g = a.get('grid', 0.01)
import math
xx = math.ceil(x0 / g) * g
while xx < x1: X = int((xx - x0) * k); d.line([(X, 0), (X, 8)], fill=(255, 0, 0)); d.text((X + 2, 8), '%.2f' % xx, fill=(255, 0, 0)); xx += g
zz = math.ceil(z0 / g) * g
while zz < z1: Z = h - 1 - int((zz - z0) * k); d.line([(0, Z), (8, Z)], fill=(255, 0, 0)); d.text((10, Z - 5), '%.2f' % zz, fill=(255, 0, 0)); zz += g
im.save(a['out']); print('OK', w, h, int(m.sum()), 'ymin', float(Q[:, 1].min()))
