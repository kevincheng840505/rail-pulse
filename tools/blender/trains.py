"""列車：每種車型做「車頭車」「中間車」（台鐵、高鐵有集電弓的中間車另做一種），各有近看（hi）與遠看（lo）兩種精細度。
尺寸、車頭外形、車門數、塗裝分區都跟網站原本的程式一致（specs.json 由 specs.mjs 從網站原始碼取出），
所以換成新模型後車廂位置、月台、車門開關的位置都不變。

近看版的細節：車窗、擋風玻璃往內凹 3~4 公分有窗框，車門有門縫與門窗，車頭燈是有燈框的燈罩，
行先顯示器；轉向架有側架、車輪（輪緣、輪輻）、車軸、軸箱、一次彈簧、空氣彈簧、減震器；車底設備箱倒角；
車頂空調機組有散熱風扇格柵；單臂集電弓有礙子、上下臂、弓頭與羊角；車廂之間的伸縮風擋有一圈圈摺紋。"""
import math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import bmesh
from lib import Model

ZL = [0.15, 0.21, 0.24, 0.31, 0.33, 0.37, 0.40, 0.42, 0.50, 0.52, 0.56, 0.60, 0.77, 0.80, 0.82, 0.86, 0.88, 0.93]
ZL_LO = [0.33, 0.37, 0.40, 0.42, 0.50, 0.52, 0.56, 0.80, 0.86]

# 車型的額外設定：power = 動力車（側面是百葉窗、少窗）；low = 低底盤（輕軌）；loco = 莒光的機車頭；panto_cab = 車頭車有集電弓
EXTRA = {
    'E1000': {'power': True, 'panto_cab': True},
    'CHUKUANG': {'loco': True, 'panto_cab': True, 'ns': {'tipH': 0.92, 'hp': 1.0, 'tipW': 0.86, 'wp': 4.5}, 'nose': 1.1},
    'LRT': {'low': True, 'pods': True},
    'TRTC_BR': {'rubber': True},
}
AC_AT = {'EMU900': [0.28, 0.72], 'EMU3000': [0.5], 'E1000': [0.5], 'CHUKUANG': [0.5], 'TEMU1000': [0.5], 'TEMU2000': [0.5], 'TRTC': [0.27, 0.73],
         'TYMC': [0.3, 0.7], 'TYMC_X': [0.3, 0.7], 'TMRT': [0.3, 0.7], 'KRTC': [0.27, 0.73], 'TRTC_Y': [0.5], 'TRTC_BR': [0.5]}


def section(a, zb, zt, s, h, zlist, nb=4, nt=6, nroof=4):
    """車身斷面（右半由下往上，再接左半由上往下）：下緣圓角、側面微內傾、上緣圓角、車頂微拱。
    色帶的分界高度（zlist）一定落在斷面的點上：落在圓角範圍的就放在圓弧上，
    所以車頭變窄、變矮的地方色帶仍然是水平的直線，不會變成鋸齒"""
    H = zt - zb
    rt = min(a * 0.9, H * 0.45) * (0.32 + 0.55 * s)
    rb = min(a * 0.6, H * 0.3) * (0.18 + 0.4 * s)
    tum = lambda z: 1 - 0.055 * max(0, (z - 0.5 * h) / (0.55 * h)) ** 2
    lo, hi = zb + rb, zt - rt
    at = a * tum(hi)

    def y_at(z):
        if z <= lo:
            d = min(rb, lo - z)
            return (a - rb) + math.sqrt(max(0, rb * rb - d * d))
        if z >= hi:
            d = min(rt, z - hi)
            return (at - rt) + math.sqrt(max(0, rt * rt - d * d))
        return a * tum(z)

    zs = [zb + rb - rb * math.cos(math.pi / 2 * k / nb) for k in range(nb + 1)]  # 下圓角（依角度取樣）
    zs += [hi + rt * math.sin(math.pi / 2 * k / nt) for k in range(nt + 1)]       # 上圓角
    zs += [min(zt, max(zb, zr * h)) for zr in zlist]
    zs.sort()
    half = [(0, zb), (a * 0.5 - rb * 0.5, zb)] + [(y_at(z), z) for z in zs]
    for k in range(1, nroof + 1):
        t = k / nroof
        half.append(((at - rt) * (1 - t), zt + H * 0.006 * math.sin(math.pi / 2 * t)))
    ring = half[:]
    for k in range(len(half) - 2, -1, -1):
        ring.append((-half[k][0], half[k][1]))
    return ring


class Car:
    def __init__(self, key, L, NS, doors, kind, det, panto=False, tail=False):
        """kind: 'cab'（+x 是車頭）或 'mid'"""
        self.key, self.L, self.NS, self.det, self.kind, self.panto = key, L, NS, det, kind, panto
        self.X = EXTRA.get(key, {})
        if self.X.get('ns'): self.NS = self.X['ns']
        self.EX = 1.3
        self.w, self.h = L['w'] * self.EX, L['h'] * self.EX
        self.a0 = self.w / 2
        self.len = L['len']
        self.xb, self.xf = -self.len / 2, self.len / 2
        self.zb0 = (0.08 if self.X.get('low') else 0.2) * self.h
        self.zt0 = 1.04 * self.h
        self.nl = self.X.get('nose') or L.get('nose') or 1.4
        self.nDoor = doors.get(key, 2)
        self.doorW = 1.4 if self.len > 15 else 1.1
        self.front = 'nose' if kind == 'cab' else 'end'
        self.back = 'end'
        self.gauge = (0.72 if key == 'THSR' or key.startswith(('TRTC', 'TYMC', 'TMRT', 'KRTC', 'LRT')) else 0.54) * self.EX
        self.tail = tail  # 車尾的駕駛車：模型仍是車頭朝 +x，網站會翻轉；只有單門車型需要另做（門的位置跟車頭車不對稱）
        self.m = Model(key + ('-tail' if tail else '-cab' if kind == 'cab' else '-mid') + ('-p' if panto else '') + ('-hi' if det else '-lo'))
        self.m.sharp = 30

    # ---------- 車身 ----------
    def layout(self):
        L, det = self.L, self.det
        self.bodyF = self.xf - self.nl if self.front == 'nose' else self.xf
        self.bodyB = self.xb
        span = self.bodyF - self.bodyB
        n = self.nDoor
        self.doors = [self.bodyB + span * ((0.1 if self.tail else 0.9) if n == 1 else ((0.85 if j else 0.15) if n == 2 else (j + 0.5) / n)) for j in range(n)]
        self.panes = []
        if self.X.get('power') and self.kind == 'cab' or self.X.get('loco') and self.kind == 'cab':
            self.doors = []
            return
        nw = max(2, round(span / 3.4))
        for k in range(nw):
            pa, pb = self.bodyB + span * (k + 0.18) / nw, self.bodyB + span * (k + 0.82) / nw
            if any(pb > dc - self.doorW * 0.7 and pa < dc + self.doorW * 0.7 for dc in self.doors): continue
            self.panes.append((pa, pb))

    def body(self):
        L, S, det, h, a0 = self.L, self.NS, self.det, self.h, self.a0
        nl = self.nl
        zlist = ZL if det else ZL_LO
        xs = []
        noseS = [0, 0.05, 0.11, 0.18, 0.26, 0.35, 0.44, 0.53, 0.62, 0.7, 0.77, 0.83, 0.88, 0.92, 0.955, 0.98, 1] if det else [0, 0.25, 0.5, 0.72, 0.88, 1]
        domeK = [0.985, 0.94, 0.86, 0.74, 0.58, 0.38, 0.16, 0] if det else [0.85, 0.5, 0]
        tipA = a0 * S['tipW']
        bulge = max(0.15, min(1.2, tipA * (1.15 - S['tipW']) * 0.85))
        endCap = lambda x, d: [[x, 0, 0.0], [x, 0, 0.55], [x + d * 0.02, 0, 0.93], [x + d * 0.1, 0, 1]]
        xs += [p + ['end'] for p in endCap(self.xb, 1)]
        lowB, highF = self.xb + 0.1, (self.bodyF if self.front == 'nose' else self.xf - 0.1)
        mids = [lowB, highF]
        if det:
            for d in self.doors:
                dw = self.doorW
                mids += [d - dw / 2, d + dw / 2, d, d - dw * 0.42, d - dw * 0.08, d + dw * 0.08, d + dw * 0.42]
            for pa, pb in self.panes: mids += [pa, pb]
            # 動力車／機車頭的百葉窗
            if self.kind == 'cab' and (self.X.get('power') or self.X.get('loco')):
                span = self.bodyF - self.bodyB
                for k in range(4):
                    mids += [self.bodyB + span * (0.12 + k * 0.2), self.bodyB + span * (0.26 + k * 0.2)]
            x = lowB
            while x < highF: mids.append(x); x += 1.2
        else:
            span = self.bodyF - self.bodyB
            for k in range(1, 4): mids.append(self.bodyB + span * k / 4)
        for x in sorted(set(round(v, 4) for v in mids)):
            if lowB + 1e-3 <= x <= highF - 1e-3 or x in (round(lowB, 4), round(highF, 4)):
                xs.append([x, 0, 1, 'body'])
        if self.front == 'nose':
            for s in noseS[1:]: xs.append([self.xf - nl * (1 - s), s, 1, 'nose'])
            for k in domeK: xs.append([self.xf + bulge * math.sqrt(1 - k * k), 1, k, 'dome'])
        else:
            xs += [p + ['end'] for p in reversed(endCap(self.xf, -1))]
        rows, meta = [], []
        for x, s, k, zone in xs:
            a = a0 * (S['tipW'] + (1 - S['tipW']) * max(0, 1 - s ** S['wp']) ** (1 / S['wp']))
            zt = h * (1.04 - (1.04 - S['tipH']) * s ** S['hp'])
            zb = self.zb0 + 0.04 * h * s * s
            ring = section(a, zb, max(zb + 0.3, zt), s, h, zlist, 5 if det else 2, 7 if det else 3, 5 if det else 2)
            # 圓頂只往內收寬度、不壓高度：色帶（腰帶、擋風玻璃下緣）繞過車頭時保持水平，不會變成鋸齒
            rows.append([(x, y * k, z) for (y, z) in ring])
            meta.append({'s': s, 'zone': zone, 'a': a})
        self.rows, self.meta = rows, meta

        inPane = lambda x: any(pa < x < pb for pa, pb in self.panes)
        inDoor = lambda x: any(abs(x - d) < self.doorW / 2 for d in self.doors)
        sWin = 0.42 if nl >= 6 else 1.01
        power = self.kind == 'cab' and (self.X.get('power') or self.X.get('loco'))

        def role(i, j):
            A, B = rows[i][j], rows[i + 1][j + 1]
            x, y, z = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2, (A[2] + B[2]) / 2
            r = z / h
            m0, m1 = meta[i], meta[i + 1]
            s = max(m0['s'], m1['s'])
            zone = 'dome' if 'dome' in (m0['zone'], m1['zone']) else 'end' if 'end' in (m0['zone'], m1['zone']) else ('nose' if s > 0 else 'body')
            aa = max(m0['a'], m1['a'])
            side = abs(y) > aa * 0.72
            if zone == 'end': return 'under' if r < 0.25 else 'roof' if r > 0.95 else 'body'
            if r < self.zb0 / h + 0.015 and not side: return 'under'
            if zone in ('dome', 'nose'):
                if nl >= 6: pass  # 長鼻子的駕駛艙窗另外貼（見 nose_parts），邊緣才是平滑的曲線
                elif r > 0.5 and (zone == 'dome' or s > 0.3) and z < self.h * 1.02: return 'win'
            if L.get('stripe2') and 0.33 < r < 0.37: return 'stripe2'
            if L.get('stripe') and 0.40 < r < 0.50: return 'stripe'
            if not L.get('stripe') and 0.42 < r < 0.52: return 'line'
            if det and side and zone == 'body' and inDoor(x) and 0.21 < r < 0.82: return 'door'
            if power and side and zone == 'body' and 0.56 < r < 0.80: return 'body'
            if 0.56 < r < 0.80 and side and (zone == 'body' or s < 0.15):
                if det: return 'pane' if zone == 'body' and 0.60 < r < 0.77 and inPane(x) else ('band' if L.get('band') else 'body')
                return 'win'
            if L.get('band') and side and 0.52 < r < 0.86: return 'band'
            if r > 0.95 and not side: return 'roof'
            if s > 0 and r < 0.56 and L.get('cab'): return 'cab'
            return 'body'

        self.faces = self.m.grid(rows, role, wrap=True)
        self.face_role = role
        if not det: return
        # ---- 車窗、車門、擋風玻璃：往內凹 ----
        m = self.m
        groups = {}
        for i, line in enumerate(self.faces):
            for j, f in enumerate(line):
                if f is None: continue
                rr = m.roles[f.material_index]
                A, B = rows[i][j], rows[i + 1][j + 1]
                x, y, z = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2, (A[2] + B[2]) / 2
                sd = 1 if y > 0 else -1
                if rr == 'pane':
                    k = next((n for n, (pa, pb) in enumerate(self.panes) if pa < x < pb), -1)
                    groups.setdefault(('pane', sd, k), []).append(f)
                elif rr == 'door':
                    k = min(range(len(self.doors)), key=lambda n: abs(x - self.doors[n]))
                    leaf = 1 if x > self.doors[k] else 0
                    groups.setdefault(('door', sd, k, leaf), []).append((f, x, z))
                elif rr == 'win' and meta[i]['zone'] in ('nose', 'dome'):
                    groups.setdefault(('ws', sd if meta[i + 1]['zone'] == 'nose' and meta[i]['zone'] == 'nose' and False else 0), []).append(f)
                elif power and rr == 'body' and abs(y) > meta[i]['a'] * 0.72 and 0.6 * h < z < 0.77 * h and meta[i]['zone'] == 'body':
                    span = self.bodyF - self.bodyB
                    u = (x - self.bodyB) / span
                    k = int((u - 0.12) // 0.2)
                    if 0 <= k < 4 and 0.12 + k * 0.2 < u < 0.26 + k * 0.2:
                        groups.setdefault(('louver', sd, k), []).append(f)
        for g, fs in groups.items():
            if g[0] == 'pane':
                m.inset(fs, 0.045, -0.035, 'frame', 'pane')
            elif g[0] == 'ws':
                r = bmesh.ops.inset_region(m.bm, faces=[f for f in fs if f.is_valid], thickness=0.05, depth=-0.025, use_even_offset=False, use_boundary=True)
                m.setrole(r['faces'], 'frame')
            elif g[0] == 'louver':
                m.inset(fs, 0.03, -0.04, 'frame', 'grille')
            elif g[0] == 'door':
                leaf = [f for f, x, z in fs]
                m.inset(leaf, 0.018, -0.012, 'frame', 'door')
                d = self.doors[g[2]]
                win = [f for f, x, z in fs if f.is_valid and 0.56 * h < z < 0.78 * h and (d + self.doorW * 0.08 < x < d + self.doorW * 0.42 or d - self.doorW * 0.42 < x < d - self.doorW * 0.08)]
                m.inset(win, 0.03, -0.02, 'frame', 'pane')

    # ---------- 貼在車身表面的一片（窗、門框）：從外面往車身投射取點，邊緣是平滑曲線，不受網格格線影響 ----------
    def overlay(self, tree, pts_fn, nu, nv, off, role, axis):
        rows = []
        for i in range(nv + 1):
            row = []
            for j in range(nu + 1):
                a, b = pts_fn(j / nu, i / nv)
                if axis == 'z': o, d = Vector((a, b, 20)), Vector((0, 0, -1))
                else: o, d = Vector((self.xf + 10, a, b)), Vector((-1, 0, 0))
                loc, nor, _, _ = tree.ray_cast(o, d, 40)
                if loc is None: return
                n = Vector(nor)
                if n.dot(d) > 0: n = -n
                row.append(tuple(loc + n * off))
            rows.append(row)
        self.m.grid(rows, role)

    # ---------- 車頭配件：燈、行先顯示器、雨刷、排障器 ----------
    def nose_parts(self):
        m, h, a0, det = self.m, self.h, self.a0, self.det
        if self.kind != 'cab': return
        bm = m.bm
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        tree = BVHTree.FromBMesh(bm)
        nl = self.nl

        def hit(y, z):
            loc, nor, idx, dist = tree.ray_cast(Vector((self.xf + 5, y, z)), Vector((-1, 0, 0)), 30)
            return (loc, nor) if loc else (None, None)

        aa = a0 * self.NS['tipW']
        S = self.NS
        a_of = lambda s: a0 * (S['tipW'] + (1 - S['tipW']) * max(0, 1 - s ** S['wp']) ** (1 / S['wp']))
        if nl >= 6 and det:
            # 高鐵駕駛艙窗：鼻根上方一片往前收窄的曲面窗，外圈一道深色窗框
            def cockpit(grow):
                def f(u, v):
                    s0, s1 = 0.13 - grow * 0.01, 0.42 + grow * 0.012
                    sv = s0 + (s1 - s0) * v
                    half = a_of(sv) * (0.62 - 0.3 * v) + grow * 0.05
                    return (self.xf - nl * (1 - sv), (u * 2 - 1) * half)
                return f
            self.overlay(tree, cockpit(1), 10, 8, 0.008, 'frame', 'z')
            self.overlay(tree, cockpit(0), 10, 8, 0.016, 'win', 'z')
        if self.key in ('TRTC', 'KRTC', 'TYMC', 'TYMC_X', 'TMRT') and det:
            # 捷運車頭中間的逃生門：一圈門框
            for y0, y1, z0, z1 in ((-0.42, -0.36, 0.3, 0.93), (0.36, 0.42, 0.3, 0.93), (-0.42, 0.42, 0.3, 0.33)):
                self.overlay(tree, lambda u, v: (y0 + (y1 - y0) * u, (z0 + (z1 - z0) * v) * h), 2, 6, 0.012, 'frame', 'x')
        if self.X.get('loco') and det:
            # 機車頭：擋風玻璃中間一根窗柱
            self.overlay(tree, lambda u, v: (-0.07 + 0.14 * u, (0.52 + 0.42 * v) * h), 1, 4, 0.02, 'body', 'x')
        # 車頭燈：左右各一組（兩顆燈），燈框＋凸出的燈罩
        for sy in (-1, 1):
            ztip = self.zb0 + 0.04 * h
            for k, (ly, lz) in enumerate([(0.5, 0.0), (0.72, 0.0)] if det else [(0.6, 0.0)]):
                p, n = hit(sy * aa * ly * (1.25 if nl >= 6 else 1.05), ztip + (0.07 if nl >= 6 else 0.1) * h)
                if p is None: continue
                n = Vector(n)
                if n.x < 0: n = -n
                if abs(n.z) > 0.8: continue
                r = 0.13 if det else 0.17
                if det:
                    m.cyl(p - n * 0.02, p + n * 0.03, r + 0.035, r + 0.03, 14, 'chrome', True)
                    m.cyl(p + n * 0.02, p + n * 0.06, r, r * 0.8, 14, 'lamp', True)
                else:
                    m.cyl(p - n * 0.02, p + n * 0.05, r, r, 6, 'lamp', True)
        if not det: return
        # 行先顯示器（短車頭）：擋風玻璃上緣中間的一塊 LED
        if nl < 6:
            p, n = hit(0, 0.895 * h)
            if p is not None:
                n = Vector(n)
                if n.x < 0: n = -n
                t = Vector((0, 1, 0)); up = n.cross(t).normalized()
                if up.z < 0: up = -up
                R = Matrix((n, t, up)).transposed()
                m.box(p + n * 0.02, (0.04, aa * 0.6, 0.2), 'dest', rot=R)
            # 雨刷
            for sy in (-1, 1):
                p, n = hit(sy * aa * 0.3, 0.56 * h)
                if p is None: continue
                n = Vector(n)
                if n.x < 0: n = -n
                q = p + n * 0.04
                m.cyl(q, q + Vector((0, -sy * 0.25, 0.65)), 0.018, 0.014, 5, 'rubber', False)
        # 排障器與連結器罩
        tip = self.xf + (0 if nl >= 6 else 0.05)
        if nl < 6:
            zb = self.zb0
            # 排障器：鼻端下方往前下斜的一片，俯視是弧形
            ax = self.xf - 0.35
            prof = [(ax - 0.6, zb + 0.02), (ax - 0.05, zb + 0.02), (ax + 0.12, zb - 0.42), (ax - 0.45, zb - 0.48)]
            rows = []
            for yy in (-a0 * 0.8, -a0 * 0.45, 0, a0 * 0.45, a0 * 0.8):
                bow = 0.25 * (1 - (yy / (a0 * 0.8)) ** 2) - 0.1
                rows.append([(x + bow * (k in (1, 2)), yy, z) for k, (x, z) in enumerate(prof)] + [(prof[0][0], yy, prof[0][1])])
            m.grid(rows, 'under', cap0=True, cap1=True)
            m.cyl((tip - 0.3, 0, zb + 0.08), (tip + 0.12, 0, zb + 0.08), 0.2, 0.17, 12, 'bogie')
            m.cyl((tip + 0.1, 0, zb + 0.08), (tip + 0.16, 0, zb + 0.08), 0.14, 0.12, 12, 'metal')
        else:
            # 長鼻子（高鐵）：鼻端下方的整流罩
            m.sphere((tip - 0.9, 0, self.zb0 + 0.05), 1.1, a0 * 0.55, 0.22, 'under', 16, 4, 2.6, -1, 0.2)
        # 喇叭（車頂）
        if self.L.get('len', 20) > 10 and nl < 6:
            for sy in (-0.25, 0.25):
                x = self.bodyF - 0.6
                m.cyl((x, sy, self.zt0 + 0.02), (x + 0.35, sy, self.zt0 + 0.08), 0.04, 0.09, 8, 'metal', True)

    # ---------- 車底：轉向架與設備箱 ----------
    def bogie(self, bx):
        m, det, g = self.m, self.det, self.gauge
        bl = min(2.8, self.len * 0.16)
        wb = bl * 0.76
        wr = 0.43 if not self.X.get('low') else 0.34
        zb0 = self.zb0
        if not det:
            m.box((bx, 0, 0.6 * wr / 0.43), (bl, (g + 0.15) * 2, 0.42), 'bogie')
            for sy in (-1, 1):
                for wx in (-wb / 2, wb / 2):
                    m.cyl((bx + wx, sy * (g - 0.07), wr), (bx + wx, sy * (g + 0.07), wr), wr, wr, 8, 'wheel', True)
            return
        tyre = 'rubber' if self.X.get('rubber') else 'wheel'
        for sy in (-1, 1):
            # 車輪：踏面、輪緣（內側較大的一圈）、輪輻（凹）、輪轂
            for wx in (-wb / 2, wb / 2):
                c = Vector((bx + wx, sy * g, wr))
                prof = [(-0.075, 0), (-0.075, wr * 0.3), (-0.05, wr * 0.7), (-0.075, wr + 0.035), (-0.06, wr + 0.035),
                        (-0.05, wr), (0.07, wr * 0.97), (0.07, wr * 0.78), (0.03, wr * 0.32), (0.06, 0)]
                m.lathe([(s * sy, r) for s, r in prof], c, (0, 1, 0), 16, tyre)
            # 側架：中間下凹的 H 形樑
            y = sy * (g + 0.17)
            m.box((bx, y, wr + 0.12), (bl * 1.02, 0.15, 0.2), 'bogie', bevel=0.04, seg=2)
            m.box((bx, y, wr - 0.04), (bl * 0.42, 0.16, 0.24), 'bogie', bevel=0.05, seg=2)
            for wx in (-wb / 2, wb / 2):
                # 軸箱與一次彈簧（一圈圈的線圈）
                m.box((bx + wx, sy * (g + 0.2), wr), (0.32, 0.22, 0.26), 'bogie', bevel=0.04, seg=2)
                prof = []
                for k in range(9): prof.append((k * 0.026, 0.085 if k % 2 == 0 else 0.068))
                m.lathe(prof, (bx + wx * 0.72, sy * (g + 0.2), wr + 0.13), (0, 0, 1), 8, 'spring')
                # 煞車卡鉗
                m.box((bx + wx * 0.62, sy * (g - 0.1), wr + 0.05), (0.12, 0.1, 0.22), 'metal', bevel=0.02)
            # 空氣彈簧（橡膠氣囊）
            prof = [(0, 0.16), (0.04, 0.24), (0.11, 0.27), (0.18, 0.24), (0.21, 0.18)]
            m.lathe(prof, (bx, sy * (g + 0.08), wr + 0.22), (0, 0, 1), 16, 'rubber')
            # 減震器（斜的）
            m.cyl((bx + bl * 0.25, sy * (g + 0.26), wr + 0.05), (bx + bl * 0.08, sy * (g + 0.26), zb0 - 0.02), 0.04, 0.04, 6, 'spring', True)
        # 車軸、橫樑、牽引馬達
        for wx in (-wb / 2, wb / 2):
            m.cyl((bx + wx, -g + 0.05, wr), (bx + wx, g - 0.05, wr), 0.075, 0.075, 10, 'metal', False)
        m.box((bx, 0, wr + 0.16), (0.42, g * 2 + 0.2, 0.18), 'bogie', bevel=0.04, seg=2)
        m.box((bx, 0, zb0 - 0.06), (0.6, g * 1.6, 0.14), 'bogie', bevel=0.03)
        for wx in (-wb / 2, wb / 2):
            m.cyl((bx + wx * 0.45, -0.4, wr), (bx + wx * 0.45, 0.4, wr), 0.22, 0.22, 14, 'bogie', True)

    def underframe(self):
        m, det, L, a0, zb0, xb, ln = self.m, self.det, self.L, self.a0, self.zb0, self.xb, self.len
        n_bogie = [0.13, 0.87]
        if self.X.get('low'):
            n_bogie = [0.5] if self.kind == 'mid' else [0.3]
        for u in n_bogie: self.bogie(xb + ln * u)
        ua, ub = xb + ln * 0.13 + 1.8, xb + ln * 0.87 - 1.8
        if self.X.get('low'): ua, ub = 0, -1
        if ub > ua:
            if not det:
                m.box(((ua + ub) / 2, 0, zb0 - 0.2), (ub - ua, a0 * 1.4, 0.4), 'under')
            else:
                n = max(2, round((ub - ua) / 2.4))
                for k in range(n):
                    c = ua + (ub - ua) * (k + 0.5) / n
                    wl = (ub - ua) / n * 0.84
                    hh = 0.46 + 0.1 * (k % 2)
                    m.box((c, 0, zb0 - hh / 2 - 0.02), (wl, a0 * (1.2 + 0.2 * (k % 2)), hh), 'under' if k % 2 else 'bogie', bevel=0.05, seg=2)
                    # 散熱格柵
                    if k % 3 == 1:
                        for sy in (-1, 1):
                            m.box((c, sy * a0 * (0.6 + 0.1 * (k % 2)), zb0 - hh / 2 - 0.02), (wl * 0.6, 0.02, hh * 0.6), 'grille')
                # 側樑
                for sy in (-1, 1):
                    m.box(((ua + ub) / 2, sy * (a0 - 0.12), zb0 - 0.05), (ub - ua + 3.2, 0.1, 0.12), 'under')
        # 裙板：高鐵、普悠瑪、太魯閣、EMU3000
        if L.get('skirt'):
            sa, sb = xb + ln * 0.13 + 1.6, xb + ln * 0.87 - 1.6
            if self.kind == 'cab': sb = min(sb, self.bodyF - 0.2)
            if sb > sa:
                for sy in (-1, 1):
                    m.box(((sa + sb) / 2, sy * (a0 * 0.9), zb0 - 0.22), (sb - sa, 0.05, 0.5), 'skirt', bevel=0.02)

    # ---------- 車廂之間的伸縮風擋 ----------
    def gangway(self):
        m, L, h, a0 = self.m, self.L, self.h, self.a0
        if L.get('gap', 0) <= 0: return
        for x0, d, kind in ((self.xb, -1, self.back), (self.xf, 1, self.front)):
            if kind != 'end': continue
            x1 = x0 + d * (L['gap'] / 2 + 0.03)
            sec = section(a0 * 0.42, 0.28 * h, 0.94 * h, 0.4, h, [0.5], 2, 3, 2) if self.det else section(a0 * 0.4, 0.3 * h, 0.92 * h, 0.4, h, [0.5], 1, 1, 1)
            n = 6 if self.det else 1
            rows = []
            for k in range(n + 1):
                x = x0 - d * 0.05 + (x1 - x0 + d * 0.05) * k / n
                sc = 1.0 if (k % 2 == 0 or not self.det) else 0.94
                cz = 0.61 * h
                rows.append([(x, y * sc, cz + (z - cz) * sc) for y, z in sec])
            m.grid(rows, 'gang', wrap=True)

    # ---------- 車頂：空調、集電弓、配線 ----------
    def roof(self):
        m, det, L, a0, zt0, xb, ln = self.m, self.det, self.L, self.a0, self.zt0, self.xb, self.len
        key = self.key
        acs = AC_AT.get(key, [])
        px = xb + ln * (0.7 if self.kind == 'mid' else 0.38)
        has_p = self.panto or (self.kind == 'cab' and self.X.get('panto_cab'))
        if self.X.get('pods'):
            # 輕軌：車頂超級電容設備箱
            m.box((0, 0, zt0 + 0.2), (ln * 0.7, a0 * 1.2, 0.42), 'ac', bevel=0.12 if det else 0, seg=3 if det else 1)
        for u in acs:
            cx = xb + ln * u
            if self.kind == 'cab' and cx > self.bodyF - 1.2: continue
            if has_p and abs(cx - px) < 2.4: continue
            if self.kind == 'cab' and (self.X.get('loco') or self.X.get('power')): continue
            al = min(3.2, ln * 0.16)
            if not det:
                m.box((cx, 0, zt0 + 0.12), (al, a0 * 1.1, 0.36), 'ac')
                continue
            m.box((cx, 0, zt0 + 0.16), (al, a0 * 1.12, 0.38), 'ac', bevel=0.1, seg=3)
            for dx in (-al * 0.25, al * 0.25):
                # 散熱風扇：凹下去的圓、裡面的扇葉與護網
                m.cyl((cx + dx, 0, zt0 + 0.3), (cx + dx, 0, zt0 + 0.36), 0.42, 0.42, 20, 'grille', True)
                m.cyl((cx + dx, 0, zt0 + 0.355), (cx + dx, 0, zt0 + 0.37), 0.1, 0.1, 10, 'metal', True)
                for k in range(6):
                    g = k / 6 * math.tau
                    m.box((cx + dx + math.cos(g) * 0.2, math.sin(g) * 0.2, zt0 + 0.36), (0.32, 0.08, 0.01), 'metal',
                          rot=Matrix.Rotation(g, 3, 'Z'))
            # 側面進氣百葉
            for sy in (-1, 1):
                m.box((cx, sy * a0 * 0.56, zt0 + 0.15), (al * 0.7, 0.02, 0.18), 'grille')
        if det and self.kind == 'mid' or det and self.nl < 6:
            # 車頂兩側的雨水槽
            x0 = xb + 0.3; x1 = (self.bodyF - 0.3) if self.kind == 'cab' else self.xf - 0.3
            for sy in (-1, 1):
                z = 0.95 * self.h
                m.cyl((x0, sy * (a0 * 0.9), z), (x1, sy * (a0 * 0.9), z), 0.035, 0.035, 5, 'roof', False)
        if has_p and det:
            self.pantograph(px)
            # 高壓線：從集電弓沿車頂到車端
            z = zt0 + 0.1
            m.ring_tube([(px - 1.1, 0.35, z), (px - 2.5, 0.35, z), (xb + 1.0, 0.35, z)], 0.04, 6, 'ins')

    def pantograph(self, px):
        m, z0 = self.m, self.zt0 + 0.02
        g, ins, dark = 'panto', 'ins', 'rubber'
        m.box((px, 0, z0 + 0.12), (1.9, 1.4, 0.1), g, bevel=0.03)
        for dx, dy in ((-0.8, -0.55), (-0.8, 0.55), (0.8, -0.55), (0.8, 0.55)):
            prof = [(0, 0.06)] + [(0.02 + k * 0.025, 0.09 if k % 2 == 0 else 0.06) for k in range(6)] + [(0.18, 0.05)]
            m.lathe(prof, (px + dx, dy, z0 - 0.06), (0, 0, 1), 10, ins)
        knee = Vector((px + 1.0, 0, z0 + 0.95)); head = Vector((px - 0.15, 0, z0 + 1.72))
        for sy in (-0.3, 0.3):
            m.cyl((px - 0.7, sy, z0 + 0.2), (knee.x, sy * 0.35, knee.z), 0.05, 0.04, 8, g, True)
        m.cyl((px - 0.55, 0, z0 + 0.22), (knee.x - 0.15, 0, knee.z - 0.25), 0.025, 0.025, 6, g, True)  # 連桿
        m.cyl(tuple(knee), tuple(head), 0.04, 0.032, 8, g, True)
        m.cyl((px - 0.6, 0.15, z0 + 0.2), (px - 0.1, 0.15, z0 + 0.42), 0.06, 0.06, 8, 'spring', True)  # 升弓氣缸
        # 弓頭：兩支集電板＋羊角
        for dx in (-0.12, 0.12):
            m.box((head.x + dx, 0, head.z + 0.04), (0.08, 1.5, 0.06), dark, bevel=0.015)
            for sy in (-1, 1):
                m.ring_tube([(head.x + dx, sy * 0.75, head.z + 0.04), (head.x + dx, sy * 0.95, head.z - 0.03), (head.x + dx, sy * 1.05, head.z - 0.2)], 0.025, 6, g)
        m.box((head.x, 0, head.z - 0.04), (0.3, 0.12, 0.1), g)

    def build(self):
        self.layout()
        self.body()
        self.nose_parts()
        self.underframe()
        self.gangway()
        self.roof()
        return self.m


def build_train(key, specs, pack_hi, pack_lo, report):
    L = specs['LIVERY'][key]
    NS = specs['NOSE_SHAPE'].get(key) or specs['NOSE_SHAPE']['EMU900']
    D = specs['DOORS']
    has_p = key in specs['PANTO'] and key not in ('E1000',)
    variants = [('cab', False), ('mid', False)] + ([('mid', True)] if has_p else [])
    tail = D.get(key, 2) == 1  # 單門車型：車尾駕駛車的門在另一端，另外做一個翻轉用的模型
    for kind, p in variants:
        pack_hi.add(Car(key, L, NS, D, kind, True, p).build())
    for kind in ('cab', 'mid'):
        pack_lo.add(Car(key, L, NS, D, kind, False).build())
    if tail:
        pack_hi.add(Car(key, L, NS, D, 'cab', True, tail=True).build())
        pack_lo.add(Car(key, L, NS, D, 'cab', False, tail=True).build())
