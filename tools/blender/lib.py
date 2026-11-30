"""Blender 建模共用工具：用 bmesh 一塊塊組出模型，面上的材質名稱就是「角色」（車身、車窗、腰帶……），
網站載入後依角色上色（同一個模型可以換不同塗裝、日夜亮窗）。

座標跟網站一致：x 往前（車頭／機頭）、y 往右、z 往上，單位公尺。
輸出：
  * models/<組>.bin  網站用的壓縮網格（位置 int16、法向量 int8、角色 uint8、索引 uint16/32，再整檔 gzip）
  * models/glb/<組>.glb  同樣的模型存成 glTF（Draco 壓縮），可以直接拖進 Blender 或任何 3D 檢視器看
"""
import bpy, bmesh, math, json, gzip, struct
import numpy as np
from mathutils import Vector, Matrix

# GLB 預覽用的顏色（網站實際顏色由程式依塗裝決定）
PREVIEW = {
    'body': '#F2F3F1', 'roof': '#C9CDD1', 'cab': '#2B2F36', 'stripe': '#E0442E', 'stripe2': '#2B2F36', 'band': '#20252B',
    'line': '#2D62B0', 'win': '#141C26', 'pane': '#3A5068', 'door': '#C8CCD0', 'frame': '#2A2E33', 'under': '#24282E',
    'bogie': '#1A1D21', 'wheel': '#3B4046', 'metal': '#7A8288', 'spring': '#55595F', 'lamp': '#FFF6DC', 'dest': '#E0902E',
    'skirt': '#B8BEC4', 'ac': '#9AA1A8', 'grille': '#3C4248', 'gang': '#2A2E33', 'ins': '#C46A3A', 'panto': '#4A5058',
    'rubber': '#202326', 'chrome': '#C2C7CC',
    'fus': '#EEF1F4', 'fin': '#8C9AA6', 'wing': '#D5DADF', 'nac': '#B7C0C8', 'lip': '#B7C0C8', 'wl': '#8C9AA6', 'fan': '#2A2F35',
    'gear': '#3A4148', 'tire': '#202326', 'navR': '#FF3B30', 'navG': '#38E07A', 'navW': '#FFFFFF', 'beacon': '#FF3B30', 'cockpit': '#1E2630',
    'shirt': '#3F6FB8', 'pants': '#2B2F36', 'skin': '#D9A988', 'hair': '#1E1C1A', 'shoe': '#1B1D20', 'acc': '#3B2A20', 'tie': '#3A4A7A',
    'leaf': '#4E7D4A', 'leaf2': '#3F6E47', 'trunk': '#5B4636', 'pole': '#7B838C', 'bulb': '#FFE3A0', 'steel': '#D9DEE3', 'legs': '#5A6068',
    'concrete': '#9AA0A4', 'glass': '#5E7E96', 'twr': '#E4E7EA', 'sign': '#2F6FB3',
}


def hexcol(h):
    if h.startswith('!'): h = h[1:]
    n = int(h[1:7], 16)
    return ((n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255)


def material(role):
    m = bpy.data.materials.get(role)
    if m: return m
    m = bpy.data.materials.new(role)
    c = hexcol(role if role.startswith('#') or role.startswith('!') else PREVIEW.get(role, '#888888'))
    m.diffuse_color = (*[x ** 2.2 for x in c], 1)
    try:
        m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF')
        if b:
            b.inputs['Base Color'].default_value = (*[x ** 2.2 for x in c], 1)
            b.inputs['Roughness'].default_value = 0.45
            if role in ('lamp', 'dest', 'navR', 'navG', 'navW', 'beacon', 'bulb') or role.startswith('!'):
                b.inputs['Emission Color'].default_value = (*[x ** 2.2 for x in c], 1)
                b.inputs['Emission Strength'].default_value = 2.0
    except Exception:
        pass
    return m


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class Model:
    """一個模型：一個 bmesh，面的 material_index 對應 self.roles"""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.roles = []
        self.sharp = 32  # 超過這個角度（度）的邊是硬邊，其餘平滑
        self.aux = self.bm.faces.layers.int.new('aux')  # 每個面一個 0~255 的附加值（飛機機身：這一圈在機身的高度比例），網站上色用

    def ri(self, role):
        if role not in self.roles: self.roles.append(role)
        return self.roles.index(role)

    def setrole(self, faces, role):
        k = self.ri(role)
        for f in faces: f.material_index = k

    # ---------- 基本形 ----------
    def grid(self, rows, role, wrap=False, cap0=False, cap1=False, aux=None):
        """格狀曲面：rows[i][j] 是點，role 是字串或 role(i, j) 函式。wrap：每列頭尾相接。
        一整列收成同一點時（圓頂尖端）只建一個頂點。回傳 [[face, ...] 每一格]"""
        bm = self.bm
        V = []
        for r in rows:
            p0 = r[0]
            if all((Vector(q) - Vector(p0)).length < 1e-7 for q in r):
                v = bm.verts.new(p0); V.append([v] * len(r))
            else:
                row = [bm.verts.new(q) for q in r]
                if wrap and (Vector(r[0]) - Vector(r[-1])).length < 1e-7: row[-1] = row[0]
                V.append(row)
        out = []
        for i in range(len(rows) - 1):
            line = []
            for j in range(len(rows[i]) - 1):
                a, b, c, d = V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]
                q = [a, b, c, d]
                u = []
                for x in q:
                    if x not in u: u.append(x)
                if len(u) < 3:
                    line.append(None); continue
                try:
                    f = bm.faces.new(u)
                except ValueError:
                    line.append(None); continue
                rr = role(i, j) if callable(role) else role
                f.material_index = self.ri(rr)
                if aux is not None: f[self.aux] = int(aux(i, j))
                line.append(f)
            out.append(line)
        if cap0: self._cap(V[0], role if not callable(role) else role(0, 0))
        if cap1: self._cap(V[-1], role if not callable(role) else role(len(rows) - 2, 0))
        return out

    def _cap(self, ring, role):
        vs = []
        for v in ring:
            if v not in vs: vs.append(v)
        if len(vs) < 3: return
        try:
            f = self.bm.faces.new(vs); f.material_index = self.ri(role)
        except ValueError:
            pass

    def poly(self, pts, role):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs); f.material_index = self.ri(role)
        return f

    def _faces_of(self, verts):
        fs = set()
        for v in verts:
            for f in v.link_faces: fs.add(f)
        return list(fs)

    def _xform(self, verts, M):
        bmesh.ops.transform(self.bm, matrix=M, verts=verts)

    def box(self, c, size, role, bevel=0.0, seg=1, rot=None):
        """長方體：中心 c、size (x, y, z) 全長，可倒角"""
        r = bmesh.ops.create_cube(self.bm, size=1.0)
        vs = r['verts']
        S = Matrix.Diagonal((size[0], size[1], size[2], 1))
        M = Matrix.Translation(c) @ (rot.to_4x4() if rot is not None else Matrix()) @ S
        self._xform(vs, M)
        fs = self._faces_of(vs)
        self.setrole(fs, role)
        if bevel > 0:
            es = list({e for f in fs for e in f.edges})
            res = bmesh.ops.bevel(self.bm, geom=es + vs, offset=min(bevel, min(size) * 0.45), segments=seg, affect='EDGES', profile=0.5)
            self.setrole([f for f in res['faces']], role)
        return fs

    def cyl(self, p0, p1, r0, r1=None, seg=12, role='metal', caps=True, rz0=None, rz1=None):
        """圓柱／圓錐，從 p0 到 p1；rz 給橢圓斷面"""
        r1 = r0 if r1 is None else r1
        rz0 = r0 if rz0 is None else rz0
        rz1 = r1 if rz1 is None else rz1
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length or 1e-6
        u = d / L
        t = Vector((0, 0, 1)) if abs(u.z) < 0.9 else Vector((1, 0, 0))
        a = u.cross(t).normalized()
        b = u.cross(a).normalized()
        if abs(u.z) < 0.9:  # 讓 rz 對應「上下」
            b = -b if b.z < 0 else b
        rows = []
        for p, r, rz in ((p0, r0, rz0), (p1, r1, rz1)):
            ring = []
            for j in range(seg + 1):
                g = j / seg * math.tau
                ring.append(tuple(p + a * (math.cos(g) * r) + b * (math.sin(g) * rz)))
            rows.append(ring)
        if caps:
            rows = [[tuple(p0)] * (seg + 1)] + rows + [[tuple(p1)] * (seg + 1)]
        return self.grid(rows, role, wrap=True)

    def ring_tube(self, path, r, seg=8, role='metal', closed=False):
        """沿折線的管子（扶手、彎管）"""
        pts = [Vector(p) for p in path]
        rows = []
        for i, p in enumerate(pts):
            a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]
            u = (b - a).normalized()
            t = Vector((0, 0, 1)) if abs(u.z) < 0.9 else Vector((1, 0, 0))
            x = u.cross(t).normalized(); y = u.cross(x).normalized()
            rows.append([tuple(p + x * math.cos(j / seg * math.tau) * r + y * math.sin(j / seg * math.tau) * r) for j in range(seg + 1)])
        return self.grid(rows, role, wrap=True)

    def sphere(self, c, rx, ry, rz, role, nu=12, nv=8, p=2.0, z0=-1.0, z1=1.0):
        """橢球（p 越大越接近圓角方塊）；z0、z1 只取一段（-1 底 ~ 1 頂）"""
        e = 2 / p
        sp = lambda x, k: math.copysign(abs(x) ** k, x)
        rows = []
        th0, th1 = math.asin(max(-1, min(1, z0))), math.asin(max(-1, min(1, z1)))
        for i in range(nv + 1):
            th = th0 + (th1 - th0) * i / nv
            cz, cr = sp(math.sin(th), e), sp(math.cos(th), e)
            row = []
            for j in range(nu + 1):
                g = j / nu * math.tau
                row.append((c[0] + rx * cr * sp(math.cos(g), e), c[1] + ry * cr * sp(math.sin(g), e), c[2] + rz * cz))
            rows.append(row)
        return self.grid(rows, role, wrap=True)

    def lathe(self, prof, axis_p, axis_u, seg, role, scale_y=1.0):
        """旋轉體：prof = [(沿軸距離, 半徑)]，axis_u 軸向（單位向量）"""
        p0 = Vector(axis_p); u = Vector(axis_u).normalized()
        t = Vector((0, 0, 1)) if abs(u.z) < 0.9 else Vector((1, 0, 0))
        a = u.cross(t).normalized(); b = u.cross(a).normalized()
        if b.z < 0: b = -b
        rows = []
        for (s, r) in prof:
            rows.append([tuple(p0 + u * s + a * (math.cos(j / seg * math.tau) * r * scale_y) + b * (math.sin(j / seg * math.tau) * r)) for j in range(seg + 1)])
        return self.grid(rows, role if not callable(role) else (lambda i, j: role(i)), wrap=True)

    def inset(self, faces, thick, depth, frame_role=None, inner_role=None):
        """把一塊面往內縮：外圈成為框（frame_role），內部往內（depth < 0 凹）或往外（depth > 0 凸）"""
        faces = [f for f in faces if f is not None and f.is_valid]
        if not faces: return [], []
        fs = set(faces)
        r = bmesh.ops.inset_region(self.bm, faces=faces, thickness=thick, depth=depth, use_even_offset=True, use_boundary=True)
        # 新的框面沿用相鄰內部面的附加值（機身的高度比例），上色才不會斷掉
        for nf in r['faces']:
            for e in nf.edges:
                lf = next((f for f in e.link_faces if f in fs), None)
                if lf is not None: nf[self.aux] = lf[self.aux]; break
        if frame_role: self.setrole(r['faces'], frame_role)
        if inner_role: self.setrole(faces, inner_role)
        return faces, r['faces']

    def overlay(self, tree, ray, nu, nv, off, role, aux=None):
        """貼在表面的一片：ray(u, v) 回傳 (起點, 方向)，往模型投射取點，沿法向量浮起 off 公尺。
        邊緣是平滑的曲線，不受底下網格格線的影響（駕駛艙窗、門框、標誌）"""
        rows = []
        for i in range(nv + 1):
            row = []
            for j in range(nu + 1):
                o, d = ray(j / nu, i / nv)
                o, d = Vector(o), Vector(d).normalized()
                loc, nor, _, _ = tree.ray_cast(o, d, 200)
                if loc is None:
                    print("  overlay miss", self.name, role, round(j / nu, 2), round(i / nv, 2)); return None
                n = Vector(nor)
                if n.dot(d) > 0: n = -n
                row.append(tuple(loc + n * off))
            rows.append(row)
        return self.grid(rows, role, aux=aux)

    def tree(self):
        from mathutils.bvhtree import BVHTree
        self.bm.verts.ensure_lookup_table(); self.bm.faces.ensure_lookup_table()
        return BVHTree.FromBMesh(self.bm)

    def mirror_y(self, verts=None):
        """把現有網格（或 verts 那一塊）複製一份鏡射到 y 的另一側"""
        geom = list(self.bm.verts) + list(self.bm.edges) + list(self.bm.faces) if verts is None else verts
        r = bmesh.ops.duplicate(self.bm, geom=geom)
        nv = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.scale(self.bm, vec=(1, -1, 1), verts=nv)
        nf = [g for g in r['geom'] if isinstance(g, bmesh.types.BMFace)]
        bmesh.ops.reverse_faces(self.bm, faces=nf)
        return nv

    def capture(self):
        """記下目前的頂點數，之後 since() 取得這之後新加的頂點（給複製、變換一組零件用）"""
        self.bm.verts.ensure_lookup_table()
        return len(self.bm.verts)

    def since(self, n):
        self.bm.verts.ensure_lookup_table()
        return [self.bm.verts[i] for i in range(n, len(self.bm.verts))]

    def dup(self, verts, M):
        """複製一組頂點（含它們的面）並套用矩陣 M"""
        vs = set(verts)
        fs = [f for f in self._faces_of(verts) if all(v in vs for v in f.verts)]
        es = list({e for f in fs for e in f.edges})
        r = bmesh.ops.duplicate(self.bm, geom=list(vs) + es + fs)
        nv = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        self._xform(nv, M)
        if M.to_3x3().determinant() < 0:
            bmesh.ops.reverse_faces(self.bm, faces=[g for g in r['geom'] if isinstance(g, bmesh.types.BMFace)])
        return nv

    # ---------- 輸出 ----------
    def obj(self):
        me = bpy.data.meshes.new(self.name)
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bm.normal_update()
        # 讓法向量大致朝外：以每個連通塊各自的中心判斷（車身、輪子各自封閉）
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        for r in self.roles: me.materials.append(material(r))
        for p in me.polygons: p.use_smooth = True
        self.has_aux = any(f[self.aux] for f in bm.faces)
        try:
            me.set_sharp_from_angle(angle=math.radians(self.sharp))
        except Exception:
            pass
        o = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(o)
        o['has_aux'] = self.has_aux
        return o


def mesh_arrays(obj, roles):
    """從物件取出三角形網格：每個角落（corner）各有位置、法向量、角色，重複的合併成索引"""
    me = obj.data
    me.calc_loop_triangles()
    nv, nl, nt = len(me.vertices), len(me.loops), len(me.loop_triangles)
    co = np.empty(nv * 3, 'f4'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    cn = np.empty(nl * 3, 'f4')
    try:
        me.corner_normals.foreach_get('vector', cn)
    except AttributeError:
        me.calc_normals_split(); me.loops.foreach_get('normal', cn)
    cn = cn.reshape(-1, 3)
    lv = np.empty(nl, 'i4'); me.loops.foreach_get('vertex_index', lv)
    tl = np.empty(nt * 3, 'i4'); me.loop_triangles.foreach_get('loops', tl)
    tm = np.empty(nt, 'i4'); me.loop_triangles.foreach_get('material_index', tm)
    mats = [m.name for m in me.materials]
    role_of_mat = np.array([roles.index(mats[i]) if i < len(mats) and mats[i] in roles else 0 for i in range(max(1, len(mats)))], 'i4')
    P = co[lv[tl]]
    N = cn[tl]
    R = np.repeat(role_of_mat[tm], 3)
    A = None
    if obj.get('has_aux') and 'aux' in me.attributes:
        av = np.empty(len(me.polygons), 'i4'); me.attributes['aux'].data.foreach_get('value', av)
        tp = np.empty(nt, 'i4'); me.loop_triangles.foreach_get('polygon_index', tp)
        A = np.repeat(np.clip(av[tp], 0, 255), 3)
    return P, N, R, A


class Pack:
    """一個輸出檔：好幾個模型，共用一張角色表"""

    def __init__(self, name):
        self.name = name
        self.models = []
        self.roles = []
        self.objs = []

    def add(self, model: Model, keep=True):
        o = model.obj()
        for r in model.roles:
            if r not in self.roles: self.roles.append(r)
        P, N, R, A = mesh_arrays(o, self.roles)
        self.models.append((model.name, P, N, R, A))
        if keep: self.objs.append(o)
        else: bpy.data.objects.remove(o)
        return o

    def write(self, outdir, glb=True):
        import os
        os.makedirs(outdir, exist_ok=True)
        head = {'roles': self.roles, 'models': []}
        blobs = []
        tris = 0
        for (name, P, N, R, A) in self.models:
            # 量化：位置依外框縮成 int16；法向量 int8；合併相同的頂點
            lo, hi = P.min(0), P.max(0)
            sc = np.maximum(hi - lo, 1e-6) / 65535.0
            q = np.round((P - lo) / sc).astype('i4') - 32768
            n8 = np.clip(np.round(N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9) * 127), -127, 127).astype('i4')
            aux = A if A is not None else np.zeros(len(R), 'i4')
            key = np.concatenate([q, n8, R[:, None], aux[:, None]], 1)
            uk, inv = np.unique(key, axis=0, return_inverse=True)
            inv = inv.reshape(-1)
            nvert = len(uk)
            idx = inv.astype('u2' if nvert < 65536 else 'u4')
            pos = uk[:, :3].astype('i2'); nor = uk[:, 3:6].astype('i1'); rol = uk[:, 6].astype('u1')
            parts = [pos.tobytes(), nor.tobytes(), rol.tobytes()]
            if A is not None: parts.append(uk[:, 7].astype('u1').tobytes())
            body = b''.join(parts)
            pad = (-len(body)) % 4
            body += b'\0' * pad
            body += idx.tobytes()
            body += b'\0' * ((-len(body)) % 4)
            head['models'].append({'name': name, 'nv': int(nvert), 'ni': int(len(idx)), 'lo': [float(x) for x in lo], 'sc': [float(x) for x in sc], 'bytes': len(body), 'aux': A is not None})
            blobs.append(body)
            tris += len(idx) // 3
        hj = json.dumps(head, separators=(',', ':')).encode()
        hj += b' ' * ((-len(hj)) % 4)
        raw = b'RPM1' + struct.pack('<I', len(hj)) + hj + b''.join(blobs)
        path = os.path.join(outdir, self.name + '.bin')
        with open(path, 'wb') as f:
            f.write(gzip.compress(raw, 9, mtime=0))
        if glb and self.objs:
            os.makedirs(os.path.join(outdir, 'glb'), exist_ok=True)
            bpy.ops.object.select_all(action='DESELECT')
            # 把模型橫向排開，在檢視器裡一次看得到
            x = 0.0
            for o in self.objs:
                o.select_set(True)
                w = o.dimensions.y + 4
                o.location.y = x + w / 2; x += w
            gp = os.path.join(outdir, 'glb', self.name + '.glb')
            # glTF 是 y 朝上：匯出時轉換，再用 Draco 壓縮
            bpy.ops.export_scene.gltf(filepath=gp, export_format='GLB', use_selection=True, export_draco_mesh_compression_enable=True,
                                      export_draco_mesh_compression_level=7, export_apply=True, export_yup=True)
            for o in self.objs: o.location.y = 0
        return path, tris, os.path.getsize(path)

    def clear(self):
        for o in self.objs:
            bpy.data.objects.remove(o)
        self.objs = []
