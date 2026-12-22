# Step B: cut the lips, add lip rims, mouth inside and teeth, split off the face part and give it the page's six shape keys
import bpy, bmesh, sys, json, math, numpy as np
from mathutils import Vector
a = json.loads(sys.argv[-1])
bpy.ops.wm.open_mainfile(filepath=a['inp'])
o = bpy.data.objects['X_Meshy']; me = o.data
ZC, XC, CURV = a['lip_z'], a['lip_x'], a['lip_curve']          # lip line: z = ZC + CURV * (x / XC)^2, corners at |x| = XC
YM = a['mouth_y']; SPLIT = XC * 0.93
g = lambda x: CURV * min(abs(x) / XC, 1.4) ** 2
ss = lambda e0, e1, x: (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, (x - e0) / (e1 - e0))))
# optional: soften a ridge that the model has along a line (e.g. the raised edge of a beard, which catches the light like a scar):
# relax the surface near the line, flatten the surface-detail map there and blur the colour a little
if a.get('soften'):
    from scipy import ndimage
    SO = a['soften']; R = SO.get('r', 0.007)
    n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
    wv = np.zeros(n, 'f'); P2 = np.stack([-np.abs(co[:, 0]) if SO.get('mirror', 1) else co[:, 0], co[:, 2]], 1)
    for line in SO['lines']:
        L = np.array(line, 'f')
        for A, B in zip(L[:-1], L[1:]):
            d = B - A; t = np.clip(((P2 - A) @ d) / (d @ d), 0, 1); dist = np.linalg.norm(P2 - (A + t[:, None] * d), axis=1)
            u = np.clip((R - dist) / (R * 0.5), 0, 1); wv = np.maximum(wv, u * u * (3 - 2 * u))
    wv[co[:, 1] > SO.get('ymax', 0.03)] = 0
    ne = len(me.edges); ed = np.empty(ne * 2, 'i'); me.edges.foreach_get('vertices', ed); ed = ed.reshape(ne, 2)
    ed = ed[wv[ed].max(1) > 0]
    deg = np.bincount(ed.ravel(), minlength=n).astype('f'); deg[deg == 0] = 1
    for _ in range(SO.get('iters', 30)):
        acc = np.zeros((n, 3), 'f'); np.add.at(acc, ed[:, 0], co[ed[:, 1]]); np.add.at(acc, ed[:, 1], co[ed[:, 0]])
        co += (acc / deg[:, None] - co) * (wv[:, None] * 0.5)
    me.vertices.foreach_set('co', co.ravel()); me.update()
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', tv); tl = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('loops', tl)
    uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    tw = wv[tv].reshape(nt, 3); sel = tw.max(1) > 0; T = uv[tl].reshape(nt, 3, 2)[sel]; TW = tw[sel]
    bs = [nd for nd in me.materials[0].node_tree.nodes if nd.type == 'BSDF_PRINCIPLED'][0]
    def texmask(W, H):
        m = np.zeros((H, W), 'f'); rng = np.random.default_rng(2)
        for _ in range(80):
            b = rng.dirichlet((1, 1, 1), len(T)).astype('f'); q = (T * b[:, :, None]).sum(1); v = (TW * b).sum(1)
            iy = np.clip((q[:, 1] * H).astype(int), 0, H - 1); ix = np.clip((q[:, 0] * W).astype(int), 0, W - 1); np.maximum.at(m, (iy, ix), v)
        return ndimage.grey_dilation(m, size=3)
    lk = bs.inputs['Normal'].links
    if lk and lk[0].from_node.type == 'NORMAL_MAP' and lk[0].from_node.inputs['Color'].links:
        im = lk[0].from_node.inputs['Color'].links[0].from_node.image; W, H = im.size
        px = np.empty(W * H * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(H, W, 4); m = texmask(W, H)[:, :, None] * SO.get('flat', 0.9)
        px[:, :, :3] += (np.array((0.5, 0.5, 1.0), 'f') - px[:, :, :3]) * m; im.pixels.foreach_set(px.ravel()); im.pack()
    im = bs.inputs['Base Color'].links[0].from_node.image; W, H = im.size
    px = np.empty(W * H * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(H, W, 4); m = texmask(W, H)[:, :, None] * SO.get('blur_k', 0.85)
    M = (m[:, :, 0] > 0).astype('f'); den = np.maximum(ndimage.gaussian_filter(M, SO.get('blur', 7)), 1e-4)   # blur only among the texels of the band itself, so nothing bleeds in from neighbouring texture islands
    bl = np.stack([ndimage.gaussian_filter(px[:, :, c] * M, SO.get('blur', 7)) / den for c in range(3)], 2)
    px[:, :, :3] += (bl - px[:, :, :3]) * m; im.pixels.foreach_set(px.ravel()); im.pack()
    print('soften verts', int((wv > 0).sum()), 'tris', int(sel.sum()))
# optional: make the lip colour less red (blend the reddest texels around the mouth toward the surrounding skin tone)
if a.get('lip_fade', 0):
    img = [nd for nd in me.materials[0].node_tree.nodes if nd.type == 'BSDF_PRINCIPLED'][0].inputs['Base Color'].links[0].from_node.image
    W, H = img.size; px = np.array(img.pixels[:], 'f').reshape(H, W, 4)
    n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', tv); tl = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('loops', tl)
    uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    inb = (abs(co[:, 0]) < XC * 1.25) & (abs(co[:, 2] - ZC) < a.get('lip_fade_h', 0.013)) & (co[:, 1] < YM + 0.02)
    sel = inb[tv].reshape(nt, 3).all(1); T = uv[tl].reshape(nt, 3, 2)[sel]
    mask = np.zeros((H, W), bool); rng = np.random.default_rng(1)
    for _ in range(60):
        b = rng.dirichlet((1, 1, 1), len(T)); q = (T * b[:, :, None]).sum(1)
        mask[np.clip((q[:, 1] * H).astype(int), 0, H - 1), np.clip((q[:, 0] * W).astype(int), 0, W - 1)] = True
    from scipy import ndimage
    mask = ndimage.binary_dilation(mask, iterations=2); c = px[mask][:, :3]; rg = c[:, 0] / np.maximum(c[:, 1], 1e-3)
    lo, hi = np.percentile(rg, 30), np.percentile(rg, 92); skin = np.median(c[rg <= lo], 0)
    w = np.clip((rg - lo) / max(hi - lo, 1e-3), 0, 1)[:, None] * a['lip_fade']
    lum = c.mean(1, keepdims=True); tgt = skin * (lum / skin.mean()) ** 0.6
    px[mask, :3] = c + (tgt - c) * w
    img.pixels.foreach_set(px.ravel()); img.pack()
    print('lip fade texels', int(mask.sum()), 'skin', skin, 'rg', lo, hi)
# optional: whiter eye whites (push the light, colourless texels inside the eye openings toward white)
if a.get('eye_white', 0):
    img = [nd for nd in me.materials[0].node_tree.nodes if nd.type == 'BSDF_PRINCIPLED'][0].inputs['Base Color'].links[0].from_node.image
    W, H = img.size; px = np.array(img.pixels[:], 'f').reshape(H, W, 4)
    n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', tv); tl = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('loops', tl)
    uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    inb = (abs(abs(co[:, 0]) - a['eye_x']) < a['eye_hw'] + 0.002) & (abs(co[:, 2] - a['eye_z']) < 0.008) & (co[:, 1] > a['glasses_y']) & (co[:, 1] < a['glasses_y'] + 0.02)
    sel = inb[tv].reshape(nt, 3).all(1); T = uv[tl].reshape(nt, 3, 2)[sel]
    mask = np.zeros((H, W), bool); rng = np.random.default_rng(2)
    for _ in range(60):
        b = rng.dirichlet((1, 1, 1), len(T)); q = (T * b[:, :, None]).sum(1)
        mask[np.clip((q[:, 1] * H).astype(int), 0, H - 1), np.clip((q[:, 0] * W).astype(int), 0, W - 1)] = True
    c = px[mask][:, :3]; mx = c.max(1); sat = (mx - c.min(1)) / np.maximum(mx, 1e-3)
    w = (np.clip((a.get('eye_sat', 0.30) - sat) / 0.12, 0, 1) * np.clip((mx - 0.45) / 0.15, 0, 1))[:, None] * a['eye_white']
    px[mask, :3] = c + (np.array([0.97, 0.97, 0.96], 'f') - c) * w
    img.pixels.foreach_set(px.ravel()); img.pack()
    print('eye white texels', int(mask.sum()), 'changed', int((w > 0.05).sum()))
# optional: smaller irises, so more eye white shows (radial remap of the painted eye texture around each iris centre)
if a.get('iris_scale', 0):
    from scipy.spatial import cKDTree
    img = [nd for nd in me.materials[0].node_tree.nodes if nd.type == 'BSDF_PRINCIPLED'][0].inputs['Base Color'].links[0].from_node.image
    W, H = img.size; px = np.array(img.pixels[:], 'f').reshape(H, W, 4); src = px.copy()
    n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', tv); tl = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('loops', tl)
    uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    K = a['iris_scale']; rng = np.random.default_rng(3)
    for sg in (-1, 1):
        inb = (abs(co[:, 0] - sg * a['eye_x']) < a['eye_hw'] + 0.003) & (abs(co[:, 2] - a['eye_z']) < 0.009) & (co[:, 1] > a['glasses_y']) & (co[:, 1] < a['glasses_y'] + 0.02)
        sel = inb[tv].reshape(nt, 3).all(1); T = uv[tl].reshape(nt, 3, 2)[sel]; P3 = co[tv].reshape(nt, 3, 3)[sel]
        U, X = [], []
        for _ in range(150):
            b = rng.dirichlet((1, 1, 1), len(T)); U.append((T * b[:, :, None]).sum(1)); X.append((P3 * b[:, :, None]).sum(1)[:, [0, 2]])
        U = np.concatenate(U); X = np.concatenate(X)
        ti = np.clip((U[:, 1] * H).astype(int), 0, H - 1); tj = np.clip((U[:, 0] * W).astype(int), 0, W - 1); col = src[ti, tj, :3]
        dark = col.max(1) < a.get('iris_dark', 0.42); cen = np.median(X[dark], 0); cen[1] = a.get('iris_z', cen[1]); rr = np.linalg.norm(X[dark] - cen, axis=1); Ri = a.get('iris_r', float(np.percentile(rr, 90)))
        print('iris', sg, cen, 'radius', Ri)
        tex = np.unique(np.stack([ti, tj], 1), axis=0)                               # texels of this eye
        kd_uv = cKDTree(np.stack([ti, tj], 1)); _, i0 = kd_uv.query(tex); p = X[i0]   # 3D position of each texel
        d = p - cen; r = np.linalg.norm(d, axis=1); R1, R2 = K * Ri, Ri * a.get('iris_out', 1.5)
        rs = np.where(r < R1, r / K, np.where(r < R2, Ri + (r - R1) * (R2 - Ri) / (R2 - R1), r))
        q = cen + d * (rs / np.maximum(r, 1e-6))[:, None]
        kd_x = cKDTree(X); _, i1 = kd_x.query(q); ch = r < R2
        px[tex[ch, 0], tex[ch, 1], :3] = col[i1[ch]]
    img.pixels.foreach_set(px.ravel()); img.pack()
# optional: paint out the dark line (and the groove in the normal map) that Meshy draws along the lip seam; the cut edges sample it, so it showed as a dark outline round the open mouth.
# Each texel within seam_h of the lip line takes the colour and normal of the lip just outside that band, on its own side (upper lip above, lower lip below).
if a.get('seam_h', 0) or a.get('under_h', 0):
    from scipy.spatial import cKDTree
    SH = a.get('seam_h', 0) or a['under_h']; nodes = me.materials[0].node_tree.nodes
    imgs = [nodes[[nd.name for nd in nodes if nd.type == 'BSDF_PRINCIPLED'][0]].inputs['Base Color'].links[0].from_node.image]
    imgs += [nd.image for nd in nodes if nd.type == 'TEX_IMAGE' and nd.image and nd.image not in imgs and 'norm' in (nd.image.name + nd.label + nd.name).lower()]
    n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(n, 3)
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', tv); tl = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('loops', tl)
    uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    gz = CURV * np.minimum(abs(co[:, 0]) / XC, 1.4) ** 2
    inb = (abs(co[:, 0]) < SPLIT * 1.15) & (abs(co[:, 2] - gz - ZC) < SH * 3 + 0.002) & (co[:, 1] < YM + 0.022)
    sel = inb[tv].reshape(nt, 3).all(1); T = uv[tl].reshape(nt, 3, 2)[sel]; P3 = co[tv].reshape(nt, 3, 3)[sel]
    rng = np.random.default_rng(5); U, X = [], []
    for _ in range(120):
        b = rng.dirichlet((1, 1, 1), len(T)); U.append((T * b[:, :, None]).sum(1)); X.append((P3 * b[:, :, None]).sum(1)[:, [0, 2]])
    U = np.concatenate(U); X = np.concatenate(X); X[:, 1] -= CURV * np.minimum(abs(X[:, 0]) / XC, 1.4) ** 2 + ZC   # height above the lip line
    for img in imgs:
        W, H = img.size; px = np.array(img.pixels[:], 'f').reshape(H, W, 4); src = px.copy()
        ti = np.clip((U[:, 1] * H).astype(int), 0, H - 1); tj = np.clip((U[:, 0] * W).astype(int), 0, W - 1)
        tex, i0 = np.unique(np.stack([ti, tj], 1), axis=0, return_index=True); p = X[i0]
        if a.get('seam_h', 0):
            ch = (abs(p[:, 1]) < SH) & (abs(p[:, 0]) < SPLIT * 1.05)
            q = p.copy(); q[:, 1] = np.where(p[:, 1] >= 0, SH * 1.3, -SH * 1.3)
            _, i1 = cKDTree(X).query(q[ch]); c = src[ti[i1], tj[i1], :3]
            px[tex[ch, 0], tex[ch, 1], :3] = c
        if a.get('under_h', 0) and img == imgs[0]:
            # darken the curl of the lip toward the cut, so the lip colour fades smoothly into the dark mouth inside when it opens (colour image only)
            UH = a['under_h']; sgn = a.get('under_side', 1); dk = np.array(a.get('under_col', (0.25, 0.08, 0.08)), 'f')
            dd = p[:, 1] * sgn; ch = (dd > -0.0002) & (dd < UH) & (abs(p[:, 0]) < SPLIT * 1.1)
            t = np.clip(dd[ch] / UH, 0, 1) ** a.get('under_pow', 1.0)
            t = t + (1 - t) * np.clip((abs(p[ch, 0]) - SPLIT * 0.8) / (SPLIT * 0.3), 0, 1)   # fade out toward the corners
            c = px[tex[ch, 0], tex[ch, 1], :3]; px[tex[ch, 0], tex[ch, 1], :3] = c * (t[:, None] + (1 - t[:, None]) * dk)
            ch = ch.sum()
        img.pixels.foreach_set(px.ravel()); img.pack()
        print('seam fill', img.name, int(np.sum(ch)), 'texels')
# optional: real eyeballs. Meshy paints the eyes on the skin; here the eye opening is found from the painted eye whites, cut out of the skin,
# and a glossy ball with a drawn iris (in the painted iris colour) is set just behind the lids. The eye then has a real surface that can shine and turn.
EYES = {}
if a.get('eyeballs', 0):
    from scipy import ndimage
    from scipy.spatial import ConvexHull
    _n = me.materials[0].node_tree.nodes
    _img = _n[[nd.name for nd in _n if nd.type == 'BSDF_PRINCIPLED'][0]].inputs['Base Color'].links[0].from_node.image
    _W, _H = _img.size; _px = np.array(_img.pixels[:], 'f').reshape(_H, _W, 4)
    _nv = len(me.vertices); _co = np.empty(_nv * 3, 'f'); me.vertices.foreach_get('co', _co); _co = _co.reshape(_nv, 3)
    me.calc_loop_triangles(); _nt = len(me.loop_triangles)
    _tv = np.empty(_nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', _tv); _tl = np.empty(_nt * 3, 'i'); me.loop_triangles.foreach_get('loops', _tl)
    _uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', _uv); _uv = _uv.reshape(-1, 2)
    _EX, _EZ, _GY = a['eye_x'], a['eye_z'], a['glasses_y']; HWN = 0.02; SS_ = 256; PPM_ = SS_ / (2 * HWN)
    for sg in (1, -1):
        cx0 = sg * _EX; inb = (abs(_co[:, 0] - cx0) < HWN) & (abs(_co[:, 2] - _EZ) < HWN) & (_co[:, 1] > _GY) & (_co[:, 1] < _GY + 0.025)
        sel = inb[_tv].reshape(_nt, 3).all(1); T = _uv[_tl].reshape(_nt, 3, 2)[sel]; P3 = _co[_tv].reshape(_nt, 3, 3)[sel]
        rng = np.random.default_rng(1); ras = np.zeros((SS_, SS_, 3), 'f'); got = np.zeros((SS_, SS_), bool)
        for _ in range(300):
            b = rng.dirichlet((1, 1, 1), len(T)); U = (T * b[:, :, None]).sum(1); X = (P3 * b[:, :, None]).sum(1)
            c = _px[np.clip((U[:, 1] * _H).astype(int), 0, _H - 1), np.clip((U[:, 0] * _W).astype(int), 0, _W - 1), :3]
            i = np.clip(((X[:, 2] - (_EZ - HWN)) * PPM_).astype(int), 0, SS_ - 1); j = np.clip(((X[:, 0] - (cx0 - HWN)) * PPM_).astype(int), 0, SS_ - 1); ras[i, j] = c; got[i, j] = True
        mx = ras.max(2); sat = (mx - ras.min(2)) / np.maximum(mx, 1e-4)
        scl = got & (sat < a.get('scl_sat', 0.16)) & (mx > a.get('scl_val', 0.72))
        zz, xx = np.mgrid[0:SS_, 0:SS_]; xw = cx0 - HWN + (xx + 0.5) / PPM_; zw = _EZ - HWN + (zz + 0.5) / PPM_
        scl &= (abs(xw - cx0) < a['eye_hw'] + 0.004) & (abs(zw - _EZ) < 0.009)
        lab, nl = ndimage.label(scl); keep = np.zeros_like(scl)
        for k in range(1, nl + 1):
            if (lab == k).sum() >= a.get('scl_min', 25): keep |= lab == k
        shape = keep
        if a.get('eye_dark'):   # large irises hide most of the eye whites, so the whites alone give an outline that cuts across the iris: add the dark iris itself, between the lid lines
            shape = keep | (got & (mx < a.get('iris_dark', 0.42)) & (abs(xw - cx0) < a['eye_dark']) & (zw < a['lid_top']) & (zw > a['lid_low']))
        pts = np.stack([xw[shape], zw[shape]], 1); hull = pts[ConvexHull(pts).vertices]
        cen = hull.mean(0); ang = np.linspace(0, 2 * math.pi, a.get('eye_sides', 20), endpoint=False)
        idx = []; 
        for t in ang:
            k = int(np.argmax((hull - cen) @ np.array([math.cos(t), math.sin(t)])))
            if k not in idx: idx.append(k)
        poly = hull[idx]; poly = cen + (poly - cen) * a.get('eye_grow', 1.0)                       # counter-clockwise in (x, z)
        # the upper lid hides the top of the iris, so the eye whites alone give a flat top edge there: lift it in a soft arc up to the lash line
        ARC = a.get('lid_arc', 0.0006); x0_, x1_ = poly[:, 0].min(), poly[:, 0].max(); xa = np.linspace(x0_, x1_, 17)[1:-1]; top = []
        for xq in xa:
            zq = max(A_[1] + (xq - A_[0]) / (B_[0] - A_[0]) * (B_[1] - A_[1]) for A_, B_ in zip(poly, np.roll(poly, -1, 0)) if abs(B_[0] - A_[0]) > 1e-9 and min(A_[0], B_[0]) <= xq <= max(A_[0], B_[0]))
            top.append((xq, zq + ARC * (1 - ((xq - (x0_ + x1_) / 2) / ((x1_ - x0_) / 2)) ** 2)))
        pts2 = np.vstack([poly, np.array(top)]); poly = pts2[ConvexHull(pts2).vertices]
        def inside(q, poly=poly):
            d = np.roll(poly, -1, 0) - poly; r = q[:, None, :] - poly[None]; return ((d[None, :, 0] * r[:, :, 1] - d[None, :, 1] * r[:, :, 0]) >= -1e-9).all(1)
        pin = inside(np.stack([xw.ravel(), zw.ravel()], 1)).reshape(SS_, SS_)
        iris = pin & got & ~scl; wid = iris.sum(1); rows = np.where(wid >= wid.max() * 0.96)[0]
        Ri = a.get('iris_r_fix', wid.max() / 2 / PPM_); icx = float(xw[iris].mean()) if not a.get('iris_cx') else sg * a['iris_cx']; icz = float(zw[rows, 0].mean())
        rr = np.hypot(xw - icx, zw - icz) / Ri; ring = iris & (rr > 0.55) & (rr < 0.9); icol = np.array(a['iris_col'], 'f') if a.get('iris_col') else np.median(ras[ring], 0); scol = np.median(ras[keep], 0)
        vin = inb & inside(_co[:, [0, 2]]); Pf = _co[vin]
        Af = np.c_[2 * Pf, np.ones(len(Pf))]; sol, *_ = np.linalg.lstsq(Af, (Pf ** 2).sum(1), rcond=None); sc = sol[:3]; sR = float(np.sqrt(sol[3] + sc @ sc))
        if a.get('eye_R'):                                                 # fixed radius: keep the fitted front point, move the centre
            fy = sc[1] - sR; sR = a['eye_R']; sc = np.array([sc[0], fy + sR, sc[2]])
        res = np.linalg.norm(Pf - sc, axis=1) - sR
        if a.get('iris_on_ball'): icx, icz = float(sc[0]), float(sc[2])   # iris centred on the ball, so at rest the eye looks straight ahead (Meshy's painted iris sat high and a little outward)
        xs = np.linspace(poly[:, 0].min(), poly[:, 0].max(), 200); zlo = np.full(200, 1e9); zhi = np.full(200, -1e9)
        for A_, B_ in zip(poly, np.roll(poly, -1, 0)):
            lo_, hi_ = min(A_[0], B_[0]), max(A_[0], B_[0]); m = (xs >= lo_) & (xs <= hi_)
            if hi_ - lo_ < 1e-9: continue
            z_ = A_[1] + (xs[m] - A_[0]) / (B_[0] - A_[0]) * (B_[1] - A_[1]); zlo[m] = np.minimum(zlo[m], z_); zhi[m] = np.maximum(zhi[m], z_)
        zlo_s = ndimage.gaussian_filter1d(zlo, a.get('lid_smooth', 8), mode='nearest'); zhi_s = ndimage.gaussian_filter1d(zhi, a.get('lid_smooth', 8), mode='nearest')   # rounded outline for the blink, so the closed lid has no kinks
        t_ = (xs - (xs[0] + xs[-1]) / 2) / ((xs[-1] - xs[0]) / 2); e0, e1 = (zlo[0] + zhi[0]) / 2, (zlo[-1] + zhi[-1]) / 2; lin = e0 + (e1 - e0) * (t_ + 1) / 2
        mid = len(xs) // 2; sag = lin[mid] - (zlo[mid] + a.get('lid_meet', 0.15) * (zhi[mid] - zlo[mid])); zc = lin - sag * (1 - t_ ** 2)   # closed line: a parabola through both corners
        EYES[sg] = dict(poly=poly, c=sc, R=sR, ic=(icx, icz), Ri=float(Ri), icol=icol, scol=scol, xs=xs, zlo=zlo, zhi=zhi, zlo_s=zlo_s, zhi_s=np.maximum(zhi_s, zlo_s + 1e-5), zc=zc, inside=inside)
        print('eye', sg, 'opening', len(poly), 'pts x', poly[:, 0].min(), poly[:, 0].max(), 'z', poly[:, 1].min(), poly[:, 1].max(), '| ball', sc, sR, 'fit err mm', float(abs(res).mean() * 1000), float(abs(res).max() * 1000), '| iris', icx, icz, Ri, icol, 'white', scol)
# eye_clean: tidy the painted skin round each cut eye opening. Leftover painted eye white on the lids (pale, grey) takes the skin colour just
# outside it, so the lid rims and the closed lid show no white edge; the painted lashes above the upper edge are blurred into a soft even line
# (scribbly lash strokes looked haphazard once the lid closes over them).
if EYES and a.get('eye_clean'):
    EC = a['eye_clean']; BAND = EC.get('band', 0.0025); LASH = EC.get('lash', 0.003); SIG = EC.get('blur', 3.0)
    newpx = _px.copy(); rng = np.random.default_rng(5)
    for sg, E in EYES.items():
        cx0 = sg * _EX; inb = (abs(_co[:, 0] - cx0) < 0.024) & (abs(_co[:, 2] - _EZ) < 0.014) & (_co[:, 1] > _GY - 0.004) & (_co[:, 1] < _GY + 0.03)
        sel = inb[_tv].reshape(_nt, 3).any(1); T = _uv[_tl].reshape(_nt, 3, 2)[sel]; P3 = _co[_tv].reshape(_nt, 3, 3)[sel]
        U_, X_ = [], []
        for _ in range(400):
            b = rng.dirichlet((1, 1, 1), len(T)); U_.append((T * b[:, :, None]).sum(1)); X_.append((P3 * b[:, :, None]).sum(1))
        U_ = np.concatenate(U_); X_ = np.concatenate(X_)
        iy = np.clip((U_[:, 1] * _H).astype(int), 0, _H - 1); ix = np.clip((U_[:, 0] * _W).astype(int), 0, _W - 1)
        xs = E['xs']; xe = np.clip(X_[:, 0], xs[0], xs[-1]); zl = np.interp(xe, xs, E['zlo']); zt = np.interp(xe, xs, E['zhi'])
        out = np.maximum(np.maximum(xs[0] - X_[:, 0], X_[:, 0] - xs[-1]), 0)
        dlo = zl - X_[:, 2]; dhi = X_[:, 2] - zt
        c = _px[iy, ix, :3]; mx = c.max(1); sat = (mx - c.min(1)) / np.maximum(mx, 1e-4)
        ring = ((dlo > BAND) & (dlo < BAND + 0.002)) | ((out > BAND) & (out < BAND + 0.002) & (abs(X_[:, 2] - _EZ) < 0.004))
        skin = np.median(c[ring & (sat > 0.25)], 0)
        near = ((dlo > -0.0005) & (dlo < BAND)) | ((out > 0) & (out < BAND) & (abs(X_[:, 2] - _EZ) < 0.006))
        pale = near & (sat < EC.get('sat', 0.3)) & (mx > EC.get('val', 0.45))
        k = np.clip((BAND - np.maximum(dlo, out)) / (BAND * 0.4), 0, 1)[pale][:, None]
        newpx[iy[pale], ix[pale], :3] = c[pale] * (1 - k) + skin * k
        lash = (dhi > -0.0004) & (dhi < LASH) & (out < 0.002)
        if lash.any() and SIG:
            y0, y1, x0, x1 = iy[lash].min() - 20, iy[lash].max() + 20, ix[lash].min() - 20, ix[lash].max() + 20
            y0, x0 = max(y0, 0), max(x0, 0); crop = ndimage.gaussian_filter(_px[y0:y1, x0:x1, :3], (SIG, SIG, 0))
            newpx[iy[lash], ix[lash], :3] = crop[iy[lash] - y0, ix[lash] - x0]
        print('eye_clean', sg, 'skin', skin.round(3).tolist(), 'pale px', int(pale.sum()), 'lash px', int(lash.sum()))
    _img.pixels.foreach_set(newpx.ravel()); _img.update(); _img.pack()
# lip_paint {mul [r,g,b], cx, cz, hw, hh}: recolour the lips in the colour picture itself (a deeper lip colour that keeps the painted detail),
# weighted by a soft ellipse round the lip line, instead of darkening them in the page shader (Frank: that read as a dark layer on top).
if EYES and a.get('lip_paint'):
  for LPa in (a['lip_paint'] if isinstance(a['lip_paint'], list) else [a['lip_paint']]):   # a list paints several passes (e.g. one above and one below the lip line)
        MUL = np.array(LPa.get('mul', (0.66, 0.58, 0.6)), 'f'); LHW = LPa.get('hw', XC * 1.06); LHH = LPa.get('hh', 0.013); LZ0 = LPa.get('dz', -0.0025)
        lp = np.array(_img.pixels[:], 'f').reshape(_H, _W, 4); rng = np.random.default_rng(7)
        inb = (abs(_co[:, 0]) < LHW * 1.2) & (abs(_co[:, 2] - ZC) < LHH * 1.3) & (_co[:, 1] < YM + 0.025)
        sel = inb[_tv].reshape(_nt, 3).any(1); T = _uv[_tl].reshape(_nt, 3, 2)[sel]; P3 = _co[_tv].reshape(_nt, 3, 3)[sel]
        U_, X_ = [], []
        for _ in range(500):
            b = rng.dirichlet((1, 1, 1), len(T)); U_.append((T * b[:, :, None]).sum(1)); X_.append((P3 * b[:, :, None]).sum(1))
        U_ = np.concatenate(U_); X_ = np.concatenate(X_)
        iy = np.clip((U_[:, 1] * _H).astype(int), 0, _H - 1); ix = np.clip((U_[:, 0] * _W).astype(int), 0, _W - 1)
        sm = lambda e0, e1, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - e0) / (e1 - e0), 0, 1))
        lx = abs(X_[:, 0]) / LHW; zl = ZC + CURV * (X_[:, 0] / XC) ** 2 + LZ0; ly = abs(X_[:, 2] - zl) / LHH
        TP = LPa.get('taper', 0.55); E0, E1 = LPa.get('edge', (0.85, 1.1))
        w = (1 - sm(E0, E1, lx)) * (1 - sm(0.55, 1.0, ly / np.maximum(1 - TP * lx * lx, 0.15))) * (X_[:, 1] < YM + 0.02)
        if LPa.get('inner'):   # extra darkening that grows toward the lip opening (the seam), a gradient into the mouth
            zs = ZC + CURV * (X_[:, 0] / XC) ** 2; IW = LPa.get('inner_w', 0.004)
            gi = np.clip(1 - abs(X_[:, 2] - zs) / IW, 0, 1) ** LPa.get('inner_pow', 1.5) * (1 - sm(*LPa.get('inner_x', (0.8, 1.0)), abs(X_[:, 0]) / XC))
            if LPa.get('inner_side'): gi = gi * ((X_[:, 2] - zs) * LPa['inner_side'] > 0)   # -1: only below the lip line (a pale strip on top of the lower lip made the upper lip look uneven), 1: only above
            w = w * (1 - LPa['inner'] * gi) + 0  # keep paint weight
            INNk = LPa['inner'] * gi
        else: INNk = np.zeros(len(w), 'f')
        # one weight per pixel (the largest), then recolour once
        wpx = np.zeros((_H, _W), 'f'); np.maximum.at(wpx, (iy, ix), w); ipx = np.zeros((_H, _W), 'f'); np.maximum.at(ipx, (iy, ix), INNk)
        from scipy import ndimage as _nd   # fill the sampling gaps (unhit pixels kept their light colour and showed as specks), then soften
        wpx = _nd.gaussian_filter(_nd.grey_dilation(wpx, size=5), 1.5); ipx = _nd.gaussian_filter(_nd.grey_dilation(ipx, size=5), 1.5)
        ys, xs_ = np.nonzero((wpx > 0) | (ipx > 0)); k = wpx[ys, xs_][:, None]; ki = ipx[ys, xs_][:, None]
        IC = np.array(LPa.get('inner_col', (0.16, 0.07, 0.06)), 'f')
        if LPa.get('inner_auto'):   # take the colour from the upper lip itself, a little above the lip line
            zs_ = ZC + CURV * (X_[:, 0] / XC) ** 2; A0, A1 = LPa['inner_auto']; mA = (X_[:, 2] - zs_ > A0) & (X_[:, 2] - zs_ < A1) & (abs(X_[:, 0]) < XC * 0.7)
            IC = np.median(lp[iy[mA], ix[mA], :3], 0); print('lip inner_auto colour', IC, int(mA.sum()))
        c0 = lp[ys, xs_, :3] * (1 - k * (1 - MUL)); lp[ys, xs_, :3] = c0 * (1 - ki) + IC * ki
        _img.pixels.foreach_set(lp.ravel()); _img.update(); _img.pack()
        print('lip_paint px', len(ys))
if a.get('eye_dump'): json.dump({str(k_): {'poly': E_['poly'].tolist(), 'ic': list(map(float, E_['ic'])), 'Ri': E_['Ri'], 'xs': E_['xs'].tolist(), 'zc': E_['zc'].tolist()} for k_, E_ in EYES.items()}, open(a['eye_dump'], 'w'))
if a.get('stop_after_eyes'): sys.exit(0)
bm = bmesh.new(); bm.from_mesh(me); uvl = bm.loops.layers.uv.active
inn = bm.verts.layers.float.new('inner'); fth = bm.verts.layers.float.new('feather')                       # how much the lip edge darkens toward the mouth inside (soft edge when the mouth opens)
side = bm.verts.layers.int.new('side')                              # 1 upper rim, 2 lower rim
for v in bm.verts: v.co.z -= g(v.co.x)
faces = [f for f in bm.faces if abs((c := f.calc_center_median()).x) < XC * 1.25 and abs(c.z - ZC) < 0.008 and c.y < YM + 0.022]
geom = list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts}) + faces
r = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, ZC), plane_no=(0, 0, 1))
cut = [e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge) and all(abs(v.co.x) < SPLIT for v in e.verts)]
print('cut edges', len(cut))
bmesh.ops.split_edges(bm, edges=cut)
bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
rim = [e for e in bm.edges if e.is_boundary and all(abs(v.co.z - ZC) < 1e-5 and abs(v.co.x) < SPLIT + 1e-6 and v.co.y < YM + 0.022 for v in e.verts)]
up = [e for e in rim if e.link_faces[0].calc_center_median().z > ZC]; lo = [e for e in rim if e not in up]
print('rim upper', len(up), 'lower', len(lo))
RR = a.get('rim_round', 0)                                            # round the lip edge into the mouth: lip front within RR of the cut bends back on a quarter circle, so the opening has no cut corner
if RR:
    nr = 0
    for v in bm.verts:
        if abs(v.co.x) > SPLIT * 1.05 or v.co.y > YM + 0.022: continue
        dd = abs(v.co.z - ZC)
        if dd >= RR: continue
        k = max(0.0, 1 - (abs(v.co.x) / (SPLIT * 1.05)) ** 2) ** 0.5; r = RR * max(k, 0.15)
        if dd >= r: continue
        v.co.y += r - math.sqrt(max(r * r - (r - dd) ** 2, 0)); nr += 1
    print('rim_round verts', nr)
RDZ = a.get('rim_dz', 0.0012)
for edges, tag, dz in ((up, 1, RDZ), (lo, 2, -RDZ)):
    for e in edges:
        for v in e.verts: v[side] = tag; v[fth] = a.get('feather', 0) * max(0.0, 1 - (abs(v.co.x) / SPLIT) ** 2) ** 0.5
    ex = bmesh.ops.extrude_edge_only(bm, edges=edges)
    for v in [x for x in ex['geom'] if isinstance(x, bmesh.types.BMVert)]:
        k = 1 - (abs(v.co.x) / SPLIT) ** 2; v.co.y += a.get('lip_depth', 0.006) * max(k, 0.05); v.co.z += dz * k; v[side] = tag; v[fth] = a.get('feather_in', 0) * max(k, 0.0) ** 0.5; v[inn] = max(k, 0.0)
if a.get('rim_split', 0): bmesh.ops.split_edges(bm, edges=[e for e in up + lo if e.is_valid])   # own vertices for the inner edge, so the lip front keeps its shading right up to the opening (shared normals drew a dark dotted line there)
bnd = bm.verts.layers.int.new('band')                                # 1 = vertex of the inner band (both its edges)
for f in bm.faces:
    if any(v[inn] > 0 for v in f.verts):
        for v in f.verts: v[bnd] = 1
FL = a.get('feather_lip')                                             # {w, amt}: grey darkening on the lip fronts that grows toward the opening, so the edge into the mouth is a gradient, not a step
fgl = bm.verts.layers.float.new('fgrey')
if FL:
    for v in bm.verts:
        if v[side] or v[bnd] or v.co.y > YM + 0.022 or abs(v.co.x) > SPLIT: continue
        dz = abs(v.co.z - ZC)
        if dz < FL['w']: v[fgl] = FL['amt'] * (1 - dz / FL['w']) ** 2 * max(0.0, 1 - (abs(v.co.x) / SPLIT) ** 2) ** 0.5
if a.get('feather_band', 0):                                          # also darken the band's outer edge (its own vertices with rim_split), so the whole inner band fades into the mouth colour
    for v in bm.verts:
        if v[bnd] and v[inn] <= 0: v[fth] = a['feather_band'] * max(0.0, 1 - (abs(v.co.x) / SPLIT) ** 2) ** 0.5
# lip edge colour: the texture has a dark painted line exactly at the lip seam, and the rim and inner band sample it, so it shows as a dark outline when the mouth opens.
# uv_pull moves their UVs onto the lip body a little above (upper) or below (lower) the seam, so the edge takes the lip colour.
UP = a.get('uv_pull', 0)
if UP:
    from scipy.spatial import cKDTree
    src = [(v.co.x, v.co.z, l[uvl].uv.copy()) for f in bm.faces if not any(x[side] for x in f.verts) for l in f.loops for v in (l.vert,)
           if abs(v.co.x) < SPLIT * 1.2 and abs(v.co.z - ZC) < 0.01 and v.co.y < YM + 0.022]
    kd = cKDTree(np.array([(s[0], s[1]) for s in src])); n = 0
    for f in bm.faces:
        for l in f.loops:
            s = l.vert[side]
            if not s: continue
            _, i = kd.query((l.vert.co.x, ZC + (UP if s == 1 else -UP))); l[uvl].uv = src[i][2]; n += 1
    print('uv pulled loops', n)
for v in bm.verts: v.co.z += g(v.co.x)
if a.get('band_orient', 0):
    # recalc on the open strip could flip lip-front faces next to the cut (they then render as a dark line); orient only the band faces: upper band faces down, lower band faces up
    for f in bm.faces:
        if not any(v[inn] > 0 for v in f.verts): continue
        f.normal_update(); s_ = max(v[side] for v in f.verts)
        if (s_ == 1 and f.normal.z > 0) or (s_ == 2 and f.normal.z < 0): f.normal_flip()
else:
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if any(v[side] for v in f.verts)])
# cut the eye openings out of the skin along their outlines and give the lid edge a little thickness
for sg, E in EYES.items():
    poly = E['poly']; bx0, bx1, bz0, bz1 = poly[:, 0].min() - 0.003, poly[:, 0].max() + 0.003, poly[:, 1].min() - 0.003, poly[:, 1].max() + 0.003
    near = lambda f: (lambda c: bx0 < c.x < bx1 and bz0 < c.z < bz1 and a['glasses_y'] < c.y < a['glasses_y'] + 0.025)(f.calc_center_median())
    for A_, B_ in zip(poly, np.roll(poly, -1, 0)):
        fs = [f for f in bm.faces if near(f)]; d = B_ - A_
        geom = list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts}) + fs
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-7, plane_co=(float(A_[0]), 0, float(A_[1])), plane_no=(float(-d[1]), 0, float(d[0])))
    fs = [f for f in bm.faces if near(f)]; cc = np.array([[(c := f.calc_center_median()).x, c.z] for f in fs]); ins = [f for f, k in zip(fs, E['inside'](cc)) if k]
    eds = list({e for f in ins for e in f.edges}); bmesh.ops.delete(bm, geom=ins, context='FACES')
    bnd = [e for e in eds if e.is_valid and e.is_boundary]
    ex = bmesh.ops.extrude_edge_only(bm, edges=bnd)
    for v in [x for x in ex['geom'] if isinstance(x, bmesh.types.BMVert)]: v.co.y += a.get('lid_thick', 0.0025)
    print('eye', sg, 'cut faces', len(ins), 'lid edge', len(bnd))
# face part: mouth and chin, and the two eye openings (not the glasses in front of them)
EX, EZ, EHW = a['eye_x'], a['eye_z'], a['eye_hw']; GY = a['glasses_y']
def in_face(c):
    if abs(c.x) < XC * 1.9 and a['chin_z'] - 0.004 < c.z < ZC + 0.03 and c.y < YM + 0.035: return True
    return abs(abs(c.x) - EX) < EHW + 0.006 and abs(c.z - EZ) < 0.019 and GY < c.y < GY + 0.02
fsel = [f for f in bm.faces if all(in_face(v.co) for v in f.verts)]
for f in bm.faces: f.select = False
for f in fsel: f.select = True
bm.to_mesh(me); bm.free()
# relax a baked-in smile: lower the mouth corners (and the skin around them) so the lip line curves up less
R = a.get('unsmile', 0)
if R:
    for v in me.vertices:
        c = v.co; d = c.z - g(c.x) - ZC
        f = math.exp(-(d / a.get('unsmile_h', 0.012)) ** 2) * (1 - ss(YM + 0.02, YM + 0.04, c.y)) * (1 - ss(XC * 1.3, XC * 2.2, abs(c.x)))
        c.z -= R * min(abs(c.x) / XC, 1.4) ** 2 * f
    CURV -= R
# keep shading continuous across the split: bake current smooth normals as custom normals first
for p in me.polygons: p.use_smooth = True
me.update()
nrm = [v.normal.copy() for v in me.vertices]
# lip inner band: face it forward like the lip front, so it is lit like the lip instead of reading as a dark outline around the opening
if a.get('band_nrm', 0):
    inn_d = me.attributes['inner'].data; sd_d = me.attributes['side'].data; t = a.get('band_tilt', 0.35)
    for i, v in enumerate(me.vertices):
        if (me.attributes['band'].data[i].value if a.get('band_all', 0) else inn_d[i].value > 0): nrm[i] = Vector((0, -1, t if sd_d[i].value == 2 else -t)).normalized()
# lip edge shading: Meshy's lips curl into a groove at the seam, so the surface next to the cut faces away from the light and reads as a dark outline when the mouth opens.
# rim_nrm (a radius in metres) blends the normals within that distance of the cut toward the lip body's normal a little further out.
RN = a.get('rim_nrm', 0)
if RN:
    from scipy.spatial import cKDTree
    sd_d = me.attributes['side'].data; inn_d = me.attributes['inner'].data
    dd = [v.co.z - g(v.co.x) - ZC for v in me.vertices]
    near = [i for i, v in enumerate(me.vertices) if abs(v.co.x) < SPLIT * 1.1 and abs(dd[i]) < RN * 2.5 and v.co.y < YM + 0.022]
    ref = {s: [i for i in near if not sd_d[i].value and RN * 1.2 < s * dd[i] < RN * 2.2] for s in (1, -1)}
    kd = {s: cKDTree(np.array([(me.vertices[i].co.x, dd[i]) for i in ref[s]])) for s in (1, -1)}; n = 0
    for i in near:
        if inn_d[i].value > 0 or me.attributes['band'].data[i].value: continue
        s = sd_d[i].value; sg = 1 if s == 1 else -1 if s == 2 else (1 if dd[i] >= 0 else -1)
        if a.get('rim_nrm_side', 0) and sg != a['rim_nrm_side']: continue
        w = 1 - abs(dd[i]) / RN
        if w <= 0: continue
        _, j = kd[sg].query((me.vertices[i].co.x, sg * RN * 1.6)); tn = nrm[ref[sg][j]]
        nrm[i] = (nrm[i] * (1 - w) + tn * w).normalized(); n += 1
    print('rim normals blended', n)
me.normals_split_custom_set_from_vertices(nrm)
bpy.context.view_layer.objects.active = o; o.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.mesh.separate(type='SELECTED'); bpy.ops.object.mode_set(mode='OBJECT')
fo = [x for x in bpy.context.selected_objects if x != o][0]; fo.name = 'X_MeshyFace'; fm = fo.data
if a.get('feather', 0) or a.get('feather_in', 0) or a.get('feather_band', 0):
    fa = fm.attributes['feather']; fv = np.empty(len(fm.vertices), 'f'); fa.data.foreach_get('value', fv)
    dk = np.array(a.get('feather_col', (0.30, 0.14, 0.14)), 'f')
    col = np.ones((len(fm.vertices), 4), 'f'); col[:, :3] = 1 - fv[:, None] * (1 - dk)
    gv = np.empty(len(fm.vertices), 'f'); fm.attributes['fgrey'].data.foreach_get('value', gv); col[:, :3] *= (1 - gv)[:, None]
    ca = fm.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', col.ravel()); fm.color_attributes.active_color = ca; fm.color_attributes.render_color_index = 0
    print('feather verts', int((fv > 0).sum()))
print('face verts', len(fm.vertices), 'body verts', len(me.vertices))
sd = fm.attributes['side'].data
P = [v.co.copy() for v in fm.vertices]; S = [sd[i].value for i in range(len(P))]
fo.shape_key_add(name='Basis')
INN = [x.value for x in fm.attributes['inner'].data]; ROLL = a.get('rim_roll', 0)
def key(name, fn):
    kb = fo.shape_key_add(name=name); kb.value = 0
    for i, p in enumerate(P):
        d = fn(p, S[i])
        # as the jaw opens, the hidden inner edge of each lip turns toward the opening, so a soft band (lip colour fading to dark) shows instead of a hard edge
        if name == 'jawOpen' and ROLL and INN[i] > 0: d = d or (0, 0, 0); d = (d[0], d[1], d[2] + (-1 if S[i] == 1 else 1) * ROLL * JAW * INN[i])
        if d: kb.data[i].co = p + Vector(d)
def mouth_terms(p, s):
    d = (p.z - g(p.x)) - ZC                                           # height above the lip line
    lower = s == 2 or (s == 0 and d < 0)
    sx = 1 - ss(XC * 0.45, XC * 1.45, abs(p.x))
    if lower: w = sx * (1 - ss(0.0, ZC - a['chin_z'], -d))
    else: w = sx * ss(SPLIT * 0.85, SPLIT, abs(p.x)) * math.exp(-max(d, 0) / 0.004)
    front = 1 - ss(YM + 0.02, YM + 0.035, p.y)
    return d, lower, w * front, front
JAW = a.get('jaw', 0.008)
def jawOpen(p, s):
    # lips part as a soft oval: the lower lip drops most in the middle and not at the corners, the chin follows only a little
    # over a wide soft area (a block sliding between the smile lines reads as a puppet jaw), the upper lip lifts slightly
    d, lower, w, fr = mouth_terms(p, s); ax = abs(p.x); sg = 1 if p.x > 0 else -1
    if lower:
        lip = max(0.0, 1 - (ax / (XC * 1.02)) ** 2) ** 1.6 * math.exp(-max(-d, 0) / a.get('lip_fall', 0.009))
        chin = a.get('chin_k', 0.3) * math.exp(-(p.x / XC) ** 2 - ((-d - 0.014) / 0.008) ** 2)
        dz = -JAW * (lip + chin * (1 - lip)) * fr; dy = 0.3 * JAW * lip * fr
    else:
        dz = a.get('up_lift', 0.0012) * max(0.0, 1 - (ax / SPLIT) ** 2) ** 1.6 * math.exp(-max(d, 0) / 0.005) * fr; dy = 0
    c = math.exp(-(((p.x - sg * XC) / 0.008) ** 2 + ((p.z - (ZC + CURV)) / 0.008) ** 2)) * fr
    dx = -sg * a.get('corner_in', 0.0007) * c
    return (dx, dy, dz) if (abs(dz) > 1e-6 or c > 1e-3) else None
def mouthWide(p, s):
    d, lower, w, fr = mouth_terms(p, s); sg = 1 if p.x > 0 else -1
    c = math.exp(-(((p.x - sg * XC) / 0.013) ** 2 + ((p.z - (ZC + CURV)) / 0.011) ** 2)) * fr * (1 - ss(XC * 1.3, XC * 1.8, abs(p.x)))   # zero at the edge of the face part, or a hairline gap opens on the cheek
    return (sg * 0.0032 * c, 0.0016 * c, 0.0008 * c) if c > 1e-3 else None
def mouthRound(p, s):
    d, lower, w, fr = mouth_terms(p, s)
    c = math.exp(-((p.x / (XC * 1.15)) ** 2 + (d / 0.013) ** 2)) * fr * (1 - ss(XC * 1.3, XC * 1.8, abs(p.x)))
    return (-p.x * 0.24 * c, -0.0030 * c * max(0, 1 - (p.x / XC) ** 2), -a.get("round_drop", 0.0025) * w) if c > 1e-3 else None
def mouthPress(p, s):
    d, lower, w, fr = mouth_terms(p, s)
    c = math.exp(-((p.x / (XC * 0.9)) ** 2 + (d / 0.006) ** 2)) * fr
    return (0, 0.0012 * c, (0.0004 if lower else -0.0004) * c) if c > 1e-3 else None
def mouthFV(p, s):
    d, lower, w, fr = mouth_terms(p, s)
    c = math.exp(-((p.x / (XC * 0.8)) ** 2 + (d / 0.007) ** 2)) * fr if lower else 0
    return (0, 0.0024 * c + 0.0005 * w, 0.0008 * c - 0.0018 * w) if (c > 1e-3 or w > 1e-3) else None
LZ0, LC, TZ0, TC = a['lid_low'], a['lid_low_curve'], a['lid_top'], a['lid_top_curve']
def blink(p, s):
    sg = 1 if p.x > 0 else -1; dx = p.x - sg * EX
    if abs(dx) > EHW + 0.002 or abs(p.z - EZ) > 0.02 or p.y < GY: return None
    q = (dx / EHW) ** 2; zl = LZ0 + LC * q; zt = max(TZ0 - TC * q, zl + 0.0004); closed = zl + (zt - zl) * 0.10; band = a.get('lid_band', 0.010)
    if zl < p.z <= zt: zn = zl + (p.z - zl) * 0.10
    elif zt < p.z < zt + band: u = (p.z - zt) / band; zn = closed + u * (zt + band - closed)
    else: return None
    f = 1 - ss(EHW - 0.003, EHW + 0.002, abs(dx))
    return (0, -0.0006 * f, (zn - p.z) * f)
def blink_ball(p, s):            # with real eyeballs: both lids go to one clean closed line (a soft arc from corner to corner, near the lower lid); the upper lid does most of the travel
    E = EYES[1 if p.x > 0 else -1]; xs = E['xs']; T = a.get('lid_taper', 0.004)
    if p.x <= xs[0] - T or p.x >= xs[-1] + T or abs(p.z - EZ) > 0.02 or p.y < GY: return None
    xe = min(max(p.x, xs[0]), xs[-1]); zl = float(np.interp(xe, xs, E['zlo'])); zt = float(np.interp(xe, xs, E['zhi'])); zc = float(np.interp(xe, xs, E['zc']))
    out = max(xs[0] - p.x, p.x - xs[-1], 0.0)
    if out > 0:                                                       # just past a corner the skin still follows a little, so the closed lid runs out smoothly instead of ending in a point
        k = 1 - ss(0, T, out); zl = zc - (zc - zl) * k; zt = zc + (zt - zc) * k
    band = a.get('lid_band', 0.010); RG = min(a.get('lash_rigid', 0.002), band * 0.5); LB = a.get('lid_low_band', 0.004); eps = 2e-5
    if zl - eps <= p.z <= zt + eps: zn = zc                            # the lid edges (and their inner rims) meet on the closed line
    elif zt < p.z <= zt + RG: zn = zc + (p.z - zt)                     # the lash line just above the edge comes down as it is
    elif zt + RG < p.z < zt + band: u = (p.z - zt - RG) / (band - RG); u = u * u * (3 - 2 * u) * 0.5 + u * 0.5; zn = zc + RG + u * (zt + band - zc - RG)
    elif zl - LB < p.z < zl: u = (zl - p.z) / LB; zn = p.z + (zc - zl) * (1 - u * u * (3 - 2 * u))   # skin under the lower lid follows it
    else: return None
    c = E['c']; h2 = (E['R'] + 0.0002) ** 2 - (p.x - c[0]) ** 2 - (zn - c[2]) ** 2
    ty = c[1] - math.sqrt(h2) if h2 > 0 else p.y                      # front of the ball at the lid's new place
    m = min(1.0, abs(zn - p.z) / 0.0015)
    return (0, min(0.0, ty - p.y) * m - 0.0003 * m, zn - p.z)
for nm, fn in (('jawOpen', jawOpen), ('mouthWide', mouthWide), ('mouthRound', mouthRound), ('mouthPress', mouthPress), ('mouthFV', mouthFV), ('blink', blink_ball if EYES else blink)): key(nm, fn)
# blink_mid: a shape key blinks move along a straight line, so half way down the upper lid cuts through the round eyeball (white shows through, the lid
# edge looks dented and uneven). blinkMid holds the push that keeps the half-closed lid on the ball's surface; the page adds it at 4 b (1 - b) of the blink.
if EYES and a.get('blink_mid'):
    BM = a['blink_mid']
    for E in EYES.values():   # mcor: how far the half-closed edge moves to a smoothed curve (kept at 0 right at the corners, where the lids meet)
        xs = E['xs']; zm = (E['zhi'] + E['zc']) / 2; zs = ndimage.gaussian_filter1d(zm, BM.get('smooth', 0) or 1, mode='nearest')
        pin = np.array([ss(0, BM.get('pin', 0.0012), min(x - xs[0], xs[-1] - x)) for x in xs]); E['mcor'] = (zs - zm) * pin * (1 if BM.get('smooth') else 0)
    CL = BM.get('clear', 0.0004); kbB = fo.data.shape_keys.key_blocks['blink']; kbM = fo.shape_key_add(name='blinkMid'); kbM.value = 0; nmv = 0
    for i, p in enumerate(P):
        d = kbB.data[i].co - p
        if d.length < 1e-7: continue
        E = EYES[1 if p.x > 0 else -1]; c = E['c']; R = E['R'] + CL; mid = p + d * 0.5
        cy = c[1] + 0.5 * a.get('ball_back', 0)
        h2 = R * R - (mid.x - c[0]) ** 2 - (mid.z - c[2]) ** 2
        if h2 <= 0: continue
        ty = cy - math.sqrt(h2)
        dy = (ty - mid.y) * BM.get('k', 1.0) if mid.y > ty else 0.0
        dz = 0.0
        if BM.get('smooth'):   # the half-closed upper lid edge follows the opening's outline, whose corners are sharp: round it out along the lid
            xs = E['xs']; xe = min(max(p.x, xs[0]), xs[-1]); zl = float(np.interp(xe, xs, E['zlo'])); zt = float(np.interp(xe, xs, E['zhi']))
            band = a.get('lid_band', 0.010)
            if p.z > (zl + zt) / 2 and p.z < zt + band:
                w = 1.0 if p.z <= zt + a.get('lash_rigid', 0.002) else 1 - ss(zt, zt + band, p.z)
                dz = float(np.interp(xe, xs, E['mcor'])) * w
        if dy or dz: kbM.data[i].co = p + Vector((0, dy, dz)); nmv += 1
    print('blinkMid verts', nmv)
# arms (models that have them): a real joint chain per arm, shoulder -> elbow -> wrist -> hand (bones armL_upper / armL_fore / armL_hand, same for R;
# L is the character's own left, x > 0). Every arm vertex follows its bone fully and the weights blend only across each joint, so the sleeve keeps its
# thickness all the way up. The arms are first lowered toward the body by a rotation at the shoulder (in_deg). The page turns the bones a little.
ARM = a.get('arms'); ARMW = {}; ARMJ = {}; ARMF = {}
if ARM:
    def rot(v, ax, ang):
        ax = np.array(ax, 'd'); c, s_ = math.cos(ang), math.sin(ang); return v * c + np.cross(ax, v) * s_ + ax * (ax @ v) * (1 - c)
    nrm = lambda v: v / np.linalg.norm(v)
    PZ, XA, XT = ARM.get('pit_z', 1.31), ARM.get('arm_x', 0.15), ARM.get('chest_x', 0.115)   # below the armpit the arm is free of the body: everything further out than arm_x is arm
    for sg in (1, -1):
        m_ = np.array([sg, 1, 1], 'd'); S, E, Wr, T = (np.array(ARM[k], 'd') * m_ for k in ('S', 'E', 'Wr', 'T'))
        d1, d2, d3 = nrm(E - S), nrm(Wr - E), nrm(T - Wr); de, dw = nrm(d1 + d2), nrm(d2 + d3); th = math.radians(ARM.get('in_deg', 0)) * sg
        BS, BE, BW = ARM.get('blend_s', (-0.02, 0.07)), ARM.get('blend_e', 0.035), ARM.get('blend_w', 0.015); rows = []
        for v in me.vertices:
            p = np.array(v.co, 'd'); x = p[0] * sg
            if x < XT or p[2] > S[2] + 0.05: continue
            xa = float(np.interp(min(p[2], PZ), *zip(*ARM['arm_x_tab']))) if ARM.get('arm_x_tab') else XA   # arm_x_tab [[z, x], ...]: torso/arm gap that moves with height (jackets flare at the hips)
            x0 = xa + (XT - xa) * min(1.0, max(0.0, p[2] - PZ) / 0.09); mem = ss(x0 - 0.008, x0 + 0.008, x)   # soft edge, so a turned joint never tears the sleeve from the body
            wa = mem * ss(BS[0], BS[1], float((p - S) @ d1))
            if wa < 1e-4: continue
            se = float((p - E) @ de); wh = ss(-BW, BW, float((p - Wr) @ dw))
            if ARM.get('elbow_mid'):
                # helper joint at the elbow (bone arm?_elbow, which the page turns half as far as the forearm): the skin there goes from upper arm to helper to
                # forearm, each step only half the turn, so the sleeve does not pinch thin when the elbow bends and turns a lot
                wu_ = 1 - ss(-BE, 0, se); wf = ss(0, BE, se); wm = 1 - wu_ - wf; wh *= wf
                rows.append((v.index, wa * wu_, wa * wf * (1 - wh), wa * wf * wh, wa * wm))
            else:
                wf = ss(-BE, BE, se); wh *= wf
                rows.append((v.index, wa * (1 - wf), wa * wf * (1 - wh), wa * wf * wh, 0.0))
            if th: v.co = Vector(S + rot(p - S, (0, 1, 0), th * wa))
        if ARM.get('thick'):
            # fuller sleeve: push the arm out along its surface direction, most on the inner side (facing the body), from the armpit down to the cuff,
            # then relax that band a little so small dents and points in the scan smooth out
            TK, TI = ARM['thick'], ARM.get('thick_in', 2.0); Wt = np.array(ARM.get('thick_W', ARM['Wr']), 'd') * m_; Lw = float(np.linalg.norm(Wt - S)); dw_ = nrm(Wt - S)   # thick_W: the sleeve profile keeps its old length when the wrist joint moves
            me.update(); idx_ = []; off = {}
            for i, wa, *_ in rows:
                v = me.vertices[i]; p = np.array(v.co, 'd'); t = float((p - S) @ dw_) / Lw
                prof = ss(0.12, 0.30, t) * (1 - ss(0.93, 1.0, t))          # nothing at the shoulder top or past the cuff
                if prof * wa < 1e-3: continue
                n_ = np.array(v.normal, 'd'); inner = max(0.0, -n_[0] * sg)
                pu = ss(0.12, 0.26, t) * (1 - ss(0.50, 0.64, t))            # thick_up: extra on the upper arm only (shoulder to just past the elbow)
                off[i] = n_ * (TK * prof + ARM.get('thick_up', 0) * pu) * wa * (1 + (TI - 1) * inner); idx_.append(i)
            for i, d_ in off.items(): me.vertices[i].co = Vector(np.array(me.vertices[i].co, 'd') + d_)
            if ARM.get('thick_smooth', 0):
                band = set(idx_); nb = {i: [] for i in band}
                for e in me.edges:
                    a_, b_ = e.vertices
                    if a_ in band: nb[a_].append(b_)
                    if b_ in band: nb[b_].append(a_)
                for _ in range(ARM['thick_smooth']):
                    cur = {i: np.array(me.vertices[i].co, 'd') for i in band}
                    for i in band:
                        if nb[i]: me.vertices[i].co = Vector(cur[i] * 0.5 + 0.5 * np.mean([np.array(me.vertices[j].co, 'd') if j not in cur else cur[j] for j in nb[i]], 0))
            print('arm', sg, 'thickened', len(idx_))
        nm = 'L' if sg > 0 else 'R'
        if ARM.get('fingers'):
            # finger joints: the four fingers bend together at the knuckles (bone arm?_fing1) and again half way along (arm?_fing2). Meshy's fingers are partly
            # joined, so one pair of joints per hand is enough for a relaxed curl. The hand's own directions come from its shape: long axis = wrist to
            # fingertips, thin axis = through the palm; the curl turns about the third. The page reads the axis from the printed line.
            FG = ARM['fingers']; hp = np.array([np.array(me.vertices[r[0]].co, 'd') for r in rows if r[3] > 0.5]); c0 = hp.mean(0)
            m_ax = nrm(T - Wr); pn = np.array(FG.get('palm', (-1, 0.35, 0)), 'd') * np.array([sg, 1, 1]); n_ax = nrm(pn - m_ax * (pn @ m_ax))   # palm faces her thigh and a little back
            print('hand box', hp.min(0).round(3).tolist(), hp.max(0).round(3).tolist(), len(hp))
            if FG.get('dump'): np.save('/tmp/hand_%s.npy' % nm, np.array([list(me.vertices[r[0]].co) + [r[3], r[0]] for r in rows if me.vertices[r[0]].co[2] < Wr[2] + 0.08]))
            if FG.get('flip'): n_ax = -n_ax
            c_ax = nrm(np.cross(m_ax, n_ax)); tmax = float(((hp - Wr) @ m_ax).max()); K1, K2 = Wr + m_ax * tmax * FG.get('k1', 0.52), Wr + m_ax * tmax * FG.get('k2', 0.75); bf = FG.get('blend', 0.007)
            fr = []
            # the thumb must not curl with the fingers: past the knuckle line the fused fingers are one connected piece and the thumb tip another
            near = {r[0] for r in rows if r[3] > 0.5 and float((np.array(me.vertices[r[0]].co, 'd') - K1) @ m_ax) > -bf - 0.004}
            nbr = {i: [] for i in near}
            for e in me.edges:
                a_, b_ = e.vertices
                if a_ in near and b_ in near: nbr[a_].append(b_); nbr[b_].append(a_)
            comps, seen = [], set()
            for i in near:
                if i in seen: continue
                st, cp = [i], []; seen.add(i)
                while st:
                    j = st.pop(); cp.append(j)
                    for q in nbr[j]:
                        if q not in seen: seen.add(q); st.append(q)
                comps.append(cp)
            comps.sort(key=len, reverse=True); thumb = set(j for cp in comps[1:] for j in cp)
            print('arm', nm, 'finger pieces', [len(c) for c in comps[:6]], 'thumb verts', len(thumb))
            for r in rows:
                p = np.array(me.vertices[r[0]].co, 'd'); g1 = ss(-bf, bf, float((p - K1) @ m_ax)); g2 = ss(-bf, bf, float((p - K2) @ m_ax))
                if r[0] in thumb: g1 = g2 = 0.0
                fr.append((r[0], r[1], r[2], r[3] * (1 - g1), r[4], r[3] * g1 * (1 - g2), r[3] * g1 * g2))
            rows = fr; ARMF[nm] = (K1, K2)
            print('arm', nm, 'fingers: hand length %.3f' % tmax, 'curl axis', c_ax.round(3).tolist(), 'long', m_ax.round(3).tolist(), 'palm', n_ax.round(3).tolist())
        else: rows = [r + (0.0, 0.0) for r in rows]
        ARMW[nm] = rows; ARMJ[nm] = [S] + [S + rot(q - S, (0, 1, 0), th) for q in (E, Wr, T)]
        print('arm', nm, 'verts', len(rows), 'joints', [j.round(3).tolist() for j in ARMJ[nm]])
    me.update()
# breathing on the body part: chest swells forward and sideways, shoulders rise a little; neck and head stay still
if a.get('breath', 1):
    BP = [v.co.copy() for v in me.vertices]; o.shape_key_add(name='Basis'); kb = o.shape_key_add(name='breath'); kb.value = 0
    ty = float(np.mean([p.y for p in BP if 1.30 < p.z < 1.45])); B = a.get('breath_amp', 1.0)
    for i, p in enumerate(BP):
        if p.z > 1.53: continue
        neck = 1 - ss(1.47, 1.53, p.z); wz = math.exp(-((p.z - 1.38) / 0.10) ** 2) * neck
        front = ss(0.0, 0.05, ty - p.y)
        kb.data[i].co = p + Vector((p.x * 0.012 * wz * B, -0.0040 * wz * front * B, 0.0028 * ss(1.15, 1.42, p.z) * neck * B))
# shrug on the body part: shoulders and arms rise and pull in a touch, chest follows less, neck and head stay still
if a.get('shrug', 1):
    if not o.data.shape_keys: o.shape_key_add(name='Basis')
    kb = o.shape_key_add(name='shrug'); kb.value = 0; SH = a.get('shrug_amp', 0.012)
    for i, v in enumerate(me.vertices):
        p = v.co; ax = abs(p.x)
        if p.z > 1.53: continue
        w = ss(0.04, 0.14, ax) * (1 - ss(1.47, 1.525, p.z)) * max(ss(1.22, 1.42, p.z), ss(0.135, 0.165, ax))
        if w > 1e-4: kb.data[i].co = Vector((p.x - math.copysign(0.25 * SH * w, p.x), p.y, p.z + SH * w))
# gentle smile (mouth corners up and out, cheeks lift a little) and eyebrow lift; both are plain position functions,
# so the face part and the body part get the same shift and stay joined
def smile_d(p):
    if p.y > YM + 0.04 or abs(p.z - ZC) > 0.05: return None
    sg = 1 if p.x > 0 else -1
    c = math.exp(-(((p.x - sg * XC) / 0.011) ** 2 + ((p.z - (ZC + CURV)) / 0.010) ** 2))
    ch = math.exp(-(((p.x - sg * XC * 1.5) / 0.016) ** 2 + ((p.z - (ZC + 0.016)) / 0.013) ** 2))
    S = a.get('smile_amp', 1.0)
    return (sg * (0.0020 * c) * S, 0.0010 * c * S, (0.0030 * c + 0.0009 * ch) * S) if (c > 2e-3 or ch > 2e-3) else None
BZ = a.get('brow_z', 1.660)
def brow_d(p):
    if not (GY - 0.004 < p.y < GY + 0.045): return None
    # soft edges in depth too: a hard window left a step where the inner brow curves back (Grace with hands)
    wy = ss(GY - 0.004, GY + 0.004, p.y) * (1 - ss(GY + 0.03, GY + 0.045, p.y)) if a.get('brow_soft') else (1.0 if p.y < GY + 0.03 and p.y > GY else 0.0)
    w = wy * math.exp(-(((abs(p.x) - EX) / 0.018) ** 2 + ((p.z - BZ) / 0.009) ** 2))
    return (0, 0, a.get('brow_amp', 0.0024) * w) if w > 2e-3 else None
def pos_keys(ob, pts):
    if not ob.data.shape_keys: ob.shape_key_add(name='Basis')
    for nm, fn in (('smile', smile_d), ('browUp', brow_d)):
        kb = ob.shape_key_add(name=nm); kb.value = 0
        for i, p in enumerate(pts):
            d = fn(p)
            if d: kb.data[i].co = p + Vector(d)
if a.get('warm', 1): pos_keys(fo, P); pos_keys(o, [v.co.copy() for v in me.vertices])
# small head moves as shape keys (no skeleton): nod 5 deg (chin down), turn 6 deg, tilt 4 deg at influence 1, blended in over the neck
NPY = float(np.mean([v.co.y for v in me.vertices if 1.49 < v.co.z < 1.51 and abs(v.co.x) < 0.03]))
def head_keys(ob, pts):
    if not ob.data.shape_keys: ob.shape_key_add(name='Basis')
    for nm, ax, deg in (('headNod', 0, 5), ('headTurn', 2, 6), ('headTilt', 1, 4)):
        kb = ob.shape_key_add(name=nm); kb.value = 0; c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        for i, p in enumerate(pts):
            w = ss(1.47, 1.545, p.z)
            if w <= 0: continue
            x, y, z = p.x, p.y - NPY, p.z - 1.50
            if ax == 0: q = (x, y * c - z * s_, y * s_ + z * c)
            elif ax == 2: q = (x * c - y * s_, x * s_ + y * c, z)
            else: q = (x * c + z * s_, y, -x * s_ + z * c)
            kb.data[i].co = Vector((p.x + w * (q[0] - x), p.y + w * (q[1] - y), p.z + w * (q[2] - z)))
if a.get('head', 1):
    head_keys(fo, P); head_keys(o, [v.co.copy() for v in me.vertices])
# inside of the mouth and upper teeth (hidden behind the lips until the jaw opens)
def mat(name, col, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; return m
def add(name, verts, faces, material):
    m = bpy.data.meshes.new(name); m.from_pydata(verts, [], faces); m.update()
    for p in m.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(ob); m.materials.append(material); return ob
FCURV = a.get('face_curve', 0.0155)
V, F = [], []; NU, NV = 16, 8
for j in range(NV + 1):
    for i in range(NU + 1):
        th = math.pi * i / NU; ph = math.pi * (j / NV - 0.5)          # half ellipsoid opening toward the lips
        x = XC * 0.80 * math.cos(th) * math.cos(ph)                     # the opening follows the curve of the face, so it never pokes through the skin
        V.append((x, YM + a.get('cav_y', 0.0065) + FCURV * (x / XC) ** 2 + 0.014 * math.sin(th) * math.cos(ph), ZC + g(x) - 0.0015 + a.get('cav_h', 0.0065) * math.sin(ph)))
for j in range(NV):
    for i in range(NU): q = j * (NU + 1) + i; F.append((q, q + 1, q + NU + 2, q + NU + 1))
mi = add('X_MouthInside', V, F, mat('W_mouth', a.get('mouth_col', (0.10, 0.022, 0.025)), 0.9))
if a.get('head', 1): head_keys(mi, [Vector(v) for v in V])
V, F = [], []; NT = 14; TW = a.get('teeth_w', XC * 0.62); T0, T1 = ZC - a.get('teeth_show', 0.0032), ZC + 0.006
for i in range(NT + 1):
    x = -TW + 2 * TW * i / NT; y = YM + a.get('teeth_back', 0.0055) + FCURV * (x / XC) ** 2
    V += [(x, y, T0 + g(x) + a.get('teeth_arc', 0.0008) * (x / TW) ** 2), (x, y, T1 + g(x))]
for i in range(NT): F.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
if a.get('teeth', 1): add('X_TeethUpper', V, F, mat('W_teeth', a.get('teeth_col', (0.82, 0.80, 0.74)), 0.35))
# the eyeballs: a cap of the fitted ball per eye, a drawn iris in the painted colour, and soft shading under the lids (vertex colour, stays put when the eye turns)
for sg, E in EYES.items():
    c = E['c']; R = E['R'] - a.get('eye_recess', 0.0008); HW = 0.02; S_ = 1024
    zz, xx = np.mgrid[0:S_, 0:S_]; xw = c[0] - HW + (xx + 0.5) / S_ * 2 * HW; zw = c[2] - HW + (zz + 0.5) / S_ * 2 * HW
    dx, dz = xw - E['ic'][0], zw - E['ic'][1]; r = np.hypot(dx, dz) / E['Ri']; th = np.arctan2(dz, dx); rng = np.random.default_rng(7 if sg > 0 else 8)
    sm = lambda e0, e1, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - e0) / (e1 - e0), 0, 1))
    fib = sum(rng.uniform(0.4, 1) * np.sin(th * k + rng.uniform(0, 6.28) + 2.5 * np.sin(r * rng.uniform(3, 7) + rng.uniform(0, 6.28))) for k in rng.integers(18, 90, 14)) / 6
    base = np.array(E['icol'], 'f'); PR = a.get('pupil', 0.36)
    lum = (0.78 + 0.5 * np.exp(-((r - 0.55) / 0.22) ** 2) + 0.16 * fib * sm(PR, PR + 0.25, r)) * (1 - 0.62 * sm(0.74, 1.0, r))            # lighter mid ring, fine fibres, dark outer ring
    lum = lum * (1 + 0.28 * np.exp(-((r - PR - 0.07) / 0.06) ** 2))                                                                     # light ring round the pupil
    iris = np.clip(base[None, None] * a.get('iris_gain', 0.98) * lum[..., None], 0, 1)
    iris = iris * sm(PR - 0.03, PR + 0.03, r)[..., None] + np.array([0.012, 0.010, 0.010]) * (1 - sm(PR - 0.03, PR + 0.03, r))[..., None]
    white = np.array(a.get('white_col', (0.93, 0.915, 0.90)), 'f'); pink = np.array(a.get('white_edge', (0.90, 0.82, 0.79)), 'f')
    de = np.hypot(xw - c[0], zw - c[2]) / R; scl = white[None, None] * (1 - sm(0.45, 1.0, de)[..., None]) + pink[None, None] * sm(0.45, 1.0, de)[..., None]
    k = sm(0.96, 1.05, r)[..., None]; tex = iris * (1 - k) + scl * k
    tex = ndimage.gaussian_filter(tex, (1.2, 1.2, 0))
    im = bpy.data.images.new('eye_' + ('L' if sg > 0 else 'R'), S_, S_, alpha=False); im.pixels.foreach_set(np.dstack([tex, np.ones((S_, S_, 1))]).astype('f').ravel()); im.pack()
    m = bpy.data.materials.new('W_eye' + ('L' if sg > 0 else 'R')); m.use_nodes = True; bs = m.node_tree.nodes['Principled BSDF']; bs.inputs['Roughness'].default_value = 0.1
    tn = m.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = im; tn.extension = 'EXTEND'; m.node_tree.links.new(tn.outputs['Color'], bs.inputs['Base Color'])
    V, F, UV, COL = [], [], [], []; NR, NS = 22, 48; RC = min(0.92 * R, HW * 0.97)
    def shade(x, z):
        xs = E['xs']
        if x <= xs[0] or x >= xs[-1]: return 0.45
        zl = float(np.interp(x, xs, E['zlo'])); zt = float(np.interp(x, xs, E['zhi']))
        if z >= zt or z <= zl: return 0.45
        top = 0.6 + 0.4 * ss(0, a.get('lid_shadow', 0.0028), zt - z); edge = 0.88 + 0.12 * ss(0, 0.0015, min(z - zl, x - xs[0], xs[-1] - x))
        return top * edge
    for j in range(NR + 1):
        rho = RC * j / NR
        for i in range(NS if j else 1):
            t = 2 * math.pi * i / NS; x = c[0] + rho * math.cos(t); z = c[2] + rho * math.sin(t)
            V.append((x, c[1] - math.sqrt(R * R - rho * rho), z)); UV.append(((x - c[0]) / (2 * HW) + 0.5, (z - c[2]) / (2 * HW) + 0.5)); sh = shade(x, z); COL.append((sh, sh, sh, 1))
    for i in range(NS): F.append((0, 1 + i, 1 + (i + 1) % NS))
    for j in range(1, NR):
        b0, b1 = 1 + (j - 1) * NS, 1 + j * NS
        for i in range(NS): F.append((b0 + i, b1 + i, b1 + (i + 1) % NS, b0 + (i + 1) % NS))
    eb = add('X_Eye' + ('L' if sg > 0 else 'R'), V, F, m); em = eb.data
    if a.get('ball_back'):   # blink key on the ball too: it slips back behind the closing lids, so no white shows at the corners or along the closed line
        eb.shape_key_add(name='Basis'); kb_ = eb.shape_key_add(name='blink'); kb_.value = 0
        for v_ in kb_.data: v_.co.y += a['ball_back']
    ul = em.uv_layers.new(name='UVMap'); 
    for l in em.loops: ul.data[l.index].uv = UV[l.vertex_index]
    ca = em.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', np.array(COL, 'f').ravel()); em.color_attributes.active_color = ca
    if a.get('head', 1): head_keys(eb, [Vector(v) for v in V])
if ARMW:
    # the skeleton: short bones that all point the same way, so every joint's own axes equal the model's axes and the page can turn them about plain x / y / z
    arm_d = bpy.data.armatures.new('ArmRig'); arm_o = bpy.data.objects.new('ArmRig', arm_d); bpy.context.collection.objects.link(arm_o)
    for ob in bpy.data.objects: ob.select_set(False)
    bpy.context.view_layer.objects.active = arm_o; arm_o.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    def bone(name, head, parent=None):
        b = arm_d.edit_bones.new(name); b.head = Vector(head); b.tail = Vector(head) + Vector((0, 0.03, 0)); b.roll = 0; b.parent = parent; b.use_connect = False; return b
    root = bone('body_root', (0, 0, 1.2))
    for nm, (S, E, Wr, T) in ARMJ.items():
        u = bone('arm%s_upper' % nm, S, root); f = bone('arm%s_fore' % nm, E, u); h_ = bone('arm%s_hand' % nm, Wr, f)
        if nm in ARMF: bone('arm%s_fing2' % nm, ARMF[nm][1], bone('arm%s_fing1' % nm, ARMF[nm][0], h_))
        if ARM.get('elbow_mid'): bone('arm%s_elbow' % nm, E, u)
    bpy.ops.object.mode_set(mode='OBJECT')
    wroot = np.ones(len(me.vertices)); G = {}
    for nm, rows in ARMW.items():
        for suf in ('upper', 'fore', 'hand') + (('elbow',) if ARM.get('elbow_mid') else ()) + (('fing1', 'fing2') if nm in ARMF else ()): G[nm + suf] = o.vertex_groups.new(name='arm%s_%s' % (nm, suf))
        for i, wu, wf, wh, wm, w1, w2 in rows:
            wroot[i] -= wu + wf + wh + wm + w1 + w2
            for suf, w in (('upper', wu), ('fore', wf), ('hand', wh), ('elbow', wm), ('fing1', w1), ('fing2', w2)):
                if w > 1e-5: G[nm + suf].add([i], float(w), 'REPLACE')
    gr = o.vertex_groups.new(name='body_root')
    for i in np.nonzero(wroot > 1e-5)[0]: gr.add([int(i)], float(wroot[i]), 'REPLACE')
    o.parent = arm_o; md = o.modifiers.new('Armature', 'ARMATURE'); md.object = arm_o
bpy.ops.export_scene.gltf(filepath=a['out'], export_format='GLB', export_yup=True, export_image_format='JPEG', export_jpeg_quality=88, export_morph=True, export_morph_normal=False, export_skins=True, export_vertex_color='ACTIVE' if (EYES or a.get('feather', 0) or a.get('feather_in', 0) or a.get('feather_band', 0)) else 'NONE', export_extras=True)
print('OK')
