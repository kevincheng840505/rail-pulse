"""飛機：每個機型一個機身模型＋一組起落架（放下時才加上），各有近看（hi）與遠看（lo）。
尺寸、翼型、發動機位置跟網站原本的程式（models.js 的 planeMesh）一樣，換模型後飛機在跑道、空中的位置不變。

近看版的細節：客艙窗、駕駛艙擋風玻璃往內凹，艙門有門縫和門窗；主翼後緣的襟翼、副翼分開上色，襟翼滑軌整流罩；
發動機有圓唇進氣口、凹進去的風扇（一片片扇葉）、鼻錐、核心排氣錐、吊架；ATR 有六葉螺旋槳；
起落架有油壓支柱（亮面內筒）、扭力臂、台車、輪框。
機身的「高度比例」記在每個面的附加值（aux），網站依航空公司的腰線、機腹、機頂塗裝上色；尾翼記「翼高比例」，畫各家的尾翼標誌。"""
import math
from mathutils import Vector, Matrix
from lib import Model

DEG = 180 / math.pi


class Plane:
    def __init__(self, typ, T, det):
        self.typ, self.T, self.det = typ, T, det
        L, D = T['L'], T['D']
        self.L, self.D, self.R = L, D, D / 2
        self.nose, self.tailEnd = L / 2, -L / 2
        self.noseLen, self.tailLen = D * 1.9, L * 0.24
        self.prop = bool(T.get('prop'))

    def prof(self, fw):
        R, D, nose, noseLen, tailEnd, tailLen = self.R, self.D, self.nose, self.noseLen, self.tailEnd, self.tailLen
        if fw > nose - noseLen:
            # 機鼻：上緣往前慢慢下降、下緣微微上收，尖端在機身中線稍下方（比原本的橢圓頭更像真的客機）
            k = min(1, (fw - (nose - noseLen)) / noseLen); e = max(0, 1 - k ** 1.9) ** 0.62
            zc = R - 0.3 * R * (1 - e); rz = R * e ** 0.9
            return {'r': R * e, 'lo': zc - rz, 'hi': zc + rz}
        if fw < tailEnd + tailLen:
            k = min(1, 1 - (fw - tailEnd) / tailLen)
            return {'r': R * (1 - 0.84 * k ** 1.2), 'lo': D * 0.66 * k * k, 'hi': D - D * 0.06 * k}
        return {'r': R, 'lo': 0, 'hi': D}

    # ---------- 機身 ----------
    def fuselage(self, m):
        T, det = self.T, self.det
        nose, noseLen, tailEnd, tailLen = self.nose, self.noseLen, self.tailEnd, self.tailLen
        cabinF, cabinA = nose - noseLen * 0.95, tailEnd + tailLen * 0.9
        pitchW = 2.4 if not det else (0.48 if self.prop else 0.53)
        self.cabinF, self.cabinA = cabinF, cabinA
        cabLen = cabinF - cabinA
        doorU = [0.02, 0.3, 0.62, 0.97] if T['L'] > 55 else ([0.03, 0.97] if self.prop else [0.03, 0.5, 0.97])
        self.doorX = [cabinF - cabLen * u for u in doorU]
        winZ = 0.62
        xs = set()
        nt, nn = (16, 22) if det else (8, 10)
        for i in range(nt + 1): xs.add(tailEnd + tailLen * (i / nt) ** 1.3)
        for i in range(nn + 1): xs.add(nose - noseLen + noseLen * math.sin(math.pi / 2 * i / nn))
        x0 = tailEnd + tailLen
        if det:
            k = 0
            while x0 + pitchW * k < nose - noseLen:
                b = x0 + pitchW * k
                xs.update([b + pitchW * 0.15, b + pitchW * 0.65]); k += 1
            for dx in self.doorX: xs.update([dx - 0.55, dx - 0.18, dx + 0.18, dx + 0.55])
            xs.update([nose - noseLen * 0.8, nose - noseLen * 0.4])
        else:
            x = x0
            while x < nose - noseLen: xs.add(x); x += pitchW
            xs.update([cabinA, cabinF, nose - noseLen * 0.8, nose - noseLen * 0.4])
        xs = sorted(v for v in xs if tailEnd - 1e-6 <= v <= nose + 1e-6)
        # 斷面角度：均勻取樣，再加上塗裝、窗戶分界的高度（左右兩側）
        SEG = 40 if det else 16
        gs = set(-math.pi / 2 + math.tau * j / SEG for j in range(SEG + 1))
        hz_levels = [0.3, 0.5, winZ - 0.055, winZ + 0.055, 0.58, 0.62, 0.84, 0.88]
        if det: hz_levels += [0.24 + 0.01 * k for k in range(18)] + [winZ - 0.05, winZ + 0.05, 0.8]
        else: hz_levels += [0.3, 0.33, 0.36, 0.39]
        for hz in hz_levels:
            a = math.asin(max(-1, min(1, 2 * hz - 1)))
            gs.update([a, math.pi - a])
        if det:
            for ay in (0.07, 0.42, 0.5, 0.88):
                a = math.acos(ay); gs.update([a, math.pi - a])
            for ay in (0.55, 0.5):
                a = math.acos(ay); gs.update([-a, math.pi + a])
        gs = sorted(g for g in gs if -math.pi / 2 - 1e-9 <= g <= 3 * math.pi / 2 + 1e-9)
        rows, info = [], []
        for x in xs:
            P = self.prof(x); h = P['hi'] - P['lo']; rz = h / 2; zc = P['lo'] + rz
            rows.append([(x, math.cos(g) * P['r'], zc + math.sin(g) * rz) for g in gs])
            info.append({'x': x, 'zc': zc, 'rz': rz, 'r': P['r']})
        self.info = info
        typ = self.typ

        def face(i, j):
            A, B = rows[i][j], rows[i + 1][j + 1]
            x, y, z = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2, (A[2] + B[2]) / 2
            I = info[i] if info[i]['r'] > info[i + 1]['r'] else info[i + 1]
            gm = (gs[j] + gs[j + 1]) / 2
            hz = (math.sin(gm) + 1) / 2
            ay = abs(math.cos(gm))
            return x, y, z, hz, ay

        def role(i, j):
            x, y, z, hz, ay = face(i, j)
            if not det and cabinA < x < cabinF and abs(hz - winZ) < 0.055 and ay > 0.5: return 'win'
            return 'fus'

        aux = lambda i, j: round(face(i, j)[3] * 250)
        faces = m.grid(rows, role, wrap=True, aux=aux)
        self.cockpit(m)
        if not det: return
        groups = {}
        for i, line in enumerate(faces):
            for j, f in enumerate(line):
                if f is None: continue
                x, y, z, hz, ay = face(i, j)
                sd = 1 if y > 0 else -1
                if ay > 0.5 and 0.3 < hz < 0.8:
                    d = next((k for k, dx in enumerate(self.doorX) if abs(x - dx) < 0.55), None)
                    if d is not None:
                        groups.setdefault(('door', sd, d), []).append((f, x, hz)); continue
                if cabinA < x < cabinF and abs(hz - winZ) < 0.05 and ay > 0.5:
                    ph = ((x - x0) / pitchW) % 1
                    if 0.15 < ph < 0.65:
                        groups.setdefault(('win', sd, int((x - x0) // pitchW)), []).append(f)
        for g, fs in groups.items():
            if g[0] == 'ck': m.inset(fs, 0.04, -0.03, 'mask' if typ == 'A359' else 'seam', 'cockpit')
            elif g[0] == 'win': m.inset(fs, 0.03, -0.025, 'fus', 'win')
            elif g[0] == 'door':
                m.inset([f for f, x, hz in fs], 0.02, -0.008, 'seam', None)
                dx = self.doorX[g[2]]
                w = [f for f, x, hz in fs if f.is_valid and abs(x - dx) < 0.18 and abs(hz - winZ) < 0.05]
                m.inset(w, 0.02, -0.02, 'seam', 'win')

    def surf_pt(self, x, g, off=0.0):
        """機身表面上 (x, 斷面角度 g) 的點，沿法向量浮起 off"""
        def P(x, g):
            p = self.prof(x); rz = (p['hi'] - p['lo']) / 2; zc = p['lo'] + rz
            return Vector((x, math.cos(g) * p['r'], zc + math.sin(g) * rz))
        e = 0.01
        a = P(x, g)
        n = (P(x + e, g) - P(x - e, g)).cross(P(x, g + e) - P(x, g - e)).normalized()
        if n.dot(Vector((0, a.y, a.z - self.D / 2))) < 0: n = -n
        return tuple(a + n * off)

    def cockpit(self, m):
        """駕駛艙窗：直接在機鼻曲面上依（前後位置, 斷面角度）切出左右各兩片擋風玻璃與兩片側窗，邊緣平滑；
        A350 外圈一圈黑色「面罩」"""
        nose, nl, det = self.nose, self.noseLen, self.det
        nu, nv = (4, 3) if det else (1, 1)
        D = math.radians

        def patch(x0, x1, g0, g1, off, role, slant=0.0):
            rows = []
            for i in range(nv + 1):
                v = i / nv
                row = []
                for j in range(nu + 1):
                    u = j / nu
                    g = g0 + (g1 - g0) * u
                    x = x0 + (x1 - x0) * v + slant * u
                    row.append(self.surf_pt(x, g, off))
                rows.append(row)
            m.grid(rows, role, aux=lambda i, j: 160)

        xa, xb = nose - nl * 0.47, nose - nl * 0.33
        for s in (1, -1):
            sg = (lambda a: D(90 - a)) if s > 0 else (lambda a: D(90 + a))
            if self.typ == 'A359' and det:
                patch(xa - 0.3, xb + 0.4, sg(14), sg(80), 0.008, 'mask')
                patch(nose - nl * 0.66, xa - 0.2, sg(54), sg(82), 0.008, 'mask')
            patch(xa + 0.15, xb + 0.2, sg(20), sg(50), 0.02, 'cockpit', 0.0)          # 正面
            patch(xa, xb - 0.05, sg(54), sg(72), 0.02, 'cockpit', -0.25)  # 斜面
            patch(nose - nl * 0.62, xa - 0.25, sg(60), sg(78), 0.02, 'cockpit', -0.2)  # 側窗

    # ---------- 翼面 ----------
    def foil(self, m, secs, thick, role, NC, aux=None, cap=True):
        cs = [(1 - math.cos(math.pi * i / NC)) / 2 for i in range(NC + 1)]
        tk = lambda c, t: 5 * t * (0.2969 * math.sqrt(c) - 0.126 * c - 0.3516 * c * c + 0.2843 * c ** 3 - 0.1036 * c ** 4)
        loop = [(cs[i], 1) for i in range(NC, -1, -1)] + [(cs[i], -1) for i in range(1, NC + 1)]
        rows = []
        for S in secs:
            row = []
            for c, sd in loop:
                d = tk(c, S['t']) * S['c'] * sd
                row.append((S['x'] - c * S['c'], S['y'], S['z'] + d) if thick == 'z' else (S['x'] - c * S['c'], S['y'] + d, S['z']))
            rows.append(row)
        last = secs[-1]
        if cap: rows.append([(last['x'] - c * last['c'], last['y'], last['z']) for c, sd in loop])
        n = len(secs)
        rf = (lambda i, j: role(i, j, n, (loop[j][0] + loop[min(j + 1, len(loop) - 1)][0]) / 2, loop[j][1])) if callable(role) else role
        af = (lambda i, j: aux(i, j, n)) if aux else None
        return m.grid(rows, rf, aux=af)

    def wings(self, m, z0=0.0):
        T, det, R = self.T, self.det, self.R
        L, D = self.L, self.D
        NCf = 14 if det else 7
        semi = T['b'] / 2
        rootLE = self.nose - L * T['wx']
        tanSw = math.tan(T['sw'] / DEG)
        wingZ = z0 + (D * 0.95 if self.prop else D * 0.16)
        dih = 0.02 if self.prop else 0.09
        le = lambda y: rootLE - (y - R) * tanSw
        ch = lambda y: T['cr'] + (T['ct'] - T['cr']) * max(0, y - R) / (semi - R)
        wz = lambda y: wingZ + max(0, y - R) * dih
        self.rootLE, self.le, self.ch, self.wz, self.semi, self.wingZ = rootLE, le, ch, wz, semi, wingZ

        def wrole(i, j, n, cf, sd):
            if not det: return 'wing'
            # 後緣：襟翼（內側）與副翼（外側）
            if cf > 0.76 and sd > 0 and 0 < i < n - 1: return 'flap'
            if cf < 0.04: return 'lead'
            return 'wing'
        for s in (-1, 1):
            fr = [0, 0.08, 0.15, 0.25, 0.35, 0.47, 0.6, 0.72, 0.85, 0.94, 1] if det else [0, 0.15, 0.35, 0.6, 0.85, 1]
            ys = [R * 0.55, R] + [R + (semi - R) * u for u in fr[1:]]
            self.foil(m, [{'x': le(y) + (0.4 if y < R else 0), 'y': s * y, 'z': wz(y), 'c': ch(y) * (1.08 if y < R else 1), 't': 0.13 - 0.04 * (y - R) / semi} for y in ys], 'z', wrole, NCf)
            if T.get('wl'):
                c = ch(semi) * 0.85; x0 = le(semi) - ch(semi) * 0.05
                us = [0, 0.25, 0.5, 0.75, 1] if det else [0, 0.5, 1]
                self.foil(m, [{'x': x0 - u * T['wl'] * 0.6, 'y': s * (semi + 0.05 + u * 0.35 * (1 - (1 - u) ** 2 * 0.0)), 'z': wz(semi) + 0.05 + u * T['wl'], 'c': c * (1 - 0.55 * u), 't': 0.08} for u in us], 'y', 'wl', NCf)
            if det and not self.prop:
                # 襟翼滑軌整流罩
                for u in (0.18, 0.38, 0.58, 0.78):
                    y = R + (semi - R) * u; xc = le(y) - ch(y) * 0.85
                    m.sphere((xc, s * y, wz(y) - 0.22), ch(y) * 0.34, 0.2, 0.3, 'wing', 12, 6, 2.2)
            self.engine(m, s)
        # 翼身整流罩
        if not self.prop:
            m.sphere((rootLE - T['cr'] * 0.45, 0, z0 + D * 0.16), T['cr'] * 0.75, R * 0.98, D * 0.2, 'belly', 24 if det else 10, 8 if det else 4, 2.4)

    def engine(self, m, s):
        T, det = self.T, self.det
        semi, R, le, wz, wingZ = self.semi, self.R, self.le, self.wz, self.wingZ
        ey = R + (semi - R) * T['ey']; er = T['de'] / 2
        NC = 14 if det else 7
        if self.prop:
            ef = le(ey) + T['le'] * 0.25; ezc = wingZ + er * 0.35; ea = ef - T['le']
            prof = []
            for i in range(13 if det else 6):
                u = i / (12 if det else 5)
                r = er * (0.5 + u / 0.15 * 0.5 if u < 0.15 else (math.sqrt(max(0, 1 - ((u - 0.8) / 0.2) ** 2)) * 0.9 + 0.1 if u > 0.8 else 1))
                prof.append((ea + (ef - ea) * u, r))
            rows = [[(x, s * ey + math.cos(g) * r * 0.8, ezc + math.sin(g) * r) for g in [j / 16 * math.tau for j in range(17)]] for x, r in prof]
            m.grid(rows, 'nacP', wrap=True)
            # 螺旋槳：鼻錐＋六片槳葉（遠看是一個深色圓盤）
            m.lathe([(0, er * 0.38), (0.25, er * 0.33), (0.55, er * 0.15), (0.7, 0.0)], (ef, s * ey, ezc), (1, 0, 0), 14 if det else 8, 'spinner')
            if det:
                for k in range(6):
                    g = k / 6 * math.tau + 0.3
                    d = Vector((0, math.cos(g), math.sin(g))); t = Vector((0, -math.sin(g), math.cos(g)))
                    base = Vector((ef + 0.15, s * ey, ezc))
                    rows = []
                    for u in (0.12, 0.45, 0.8, 1.0):
                        r = 1.95 * u; w = 0.16 * (1.2 - u * 0.6); tw = 0.5 - u * 0.35
                        c = base + d * r
                        rows.append([tuple(c + t * (w * math.cos(tw)) * sgn + Vector((1, 0, 0)) * (w * math.sin(tw)) * sgn * 0.6 + Vector((0.03 * th, 0, 0))) for sgn, th in ((-1, 1), (1, 1), (1, -1), (-1, -1), (-1, 1))])
                    m.grid(rows, 'blade', cap1=True)
            else:
                m.cyl((ef + 0.1, s * ey, ezc), (ef + 0.14, s * ey, ezc), 1.95, 1.95, 16, 'blade')
            return
        ef = le(ey) + T['le'] * 0.55; ea = ef - T['le']; ezc = wz(ey) - er - 0.3
        prf = lambda u: 0.88 + 0.12 * math.sin(u / 0.1 * math.pi / 2) if u < 0.1 else (1 if u < 0.45 else 1 - 0.32 * ((u - 0.45) / 0.55) ** 1.4)
        n = 18 if det else 8
        prof = [(ef - T['le'] * (i / n), er * prf(i / n)) for i in range(n + 1)]
        c = (0, s * ey, ezc)
        if det:
            # 進氣口圓唇：從外殼繞進進氣道
            lip = [(ef - 0.35, er * 0.86), (ef - 0.12, er * 0.84), (ef - 0.02, er * 0.88), (ef, er * 0.93)]
            m.lathe([(x - ef, r) for x, r in lip + prof[1:]], (ef, s * ey, ezc), (1, 0, 0), 28,
                    lambda i: 'fan' if i < 1 else ('lip' if i < 4 else 'nac'))
            # 風扇：凹在進氣道裡，22 片扇葉＋鼻錐
            fx = ef - 0.35
            m.cyl((fx - 0.05, s * ey, ezc), (fx, s * ey, ezc), er * 0.85, er * 0.85, 28, 'fan')
            for k in range(22):
                g = k / 22 * math.tau
                M = Matrix.Translation((fx + 0.03, s * ey, ezc)) @ Matrix.Rotation(g, 4, 'X') @ Matrix.Rotation(0.6, 4, 'Z')
                v0 = m.capture()
                m.box((0, 0, er * 0.52), (0.28, 0.02, er * 0.62), 'blade')
                for v in m.since(v0): v.co = M @ v.co
            m.lathe([(0, er * 0.24), (0.15, er * 0.2), (0.32, er * 0.1), (0.42, 0)], (fx, s * ey, ezc), (1, 0, 0), 16, 'spinner')
            # 尾端：核心排氣管與排氣錐
            m.lathe([(0, er * 0.62), (-T['le'] * 0.12, er * 0.5), (-T['le'] * 0.14, er * 0.48)], (ea, s * ey, ezc), (1, 0, 0), 20, 'core')
            m.lathe([(-T['le'] * 0.12, er * 0.38), (-T['le'] * 0.22, er * 0.2), (-T['le'] * 0.28, 0.03)], (ea, s * ey, ezc), (1, 0, 0), 16, 'metal')
        else:
            m.lathe([(x - ef, r) for x, r in prof], (ef, s * ey, ezc), (1, 0, 0), 12, lambda i: 'fan' if i == 0 else 'nac')
            m.cyl((ef - 0.25, s * ey, ezc), (ef - 0.2, s * ey, ezc), er * 0.86, er * 0.86, 12, 'fan', True)
            m.cyl((ea + 0.2, s * ey, ezc), (ea - T['le'] * 0.18, s * ey, ezc), er * 0.5, 0.05, 8, 'metal', False)
        # 吊架
        self.foil(m, [{'x': ef - T['le'] * 0.25 + u * 0.4, 'y': s * ey, 'z': ezc + er * 0.8 + (wz(ey) - ezc - er * 0.8 + 0.2) * u, 'c': T['le'] * 0.75, 't': 0.12} for u in (0, 1)], 'y', 'pylon', NC)

    def tail(self, m, z0=0.0):
        T, det = self.T, self.det
        finRoot = T['cr'] * 1.05; finLE = self.tailEnd + self.tailLen * 0.62
        finTanSw = math.tan((30 if self.prop else 40) / DEG)
        finBase = z0 + self.prof(finLE - finRoot / 2)['hi'] - 0.25
        us = [i / 24 for i in range(25)] if det else [0, 0.25, 0.5, 0.75, 1]
        secs = [{'x': finLE + 0.6 * (1 - u) - u * T['fin'] * finTanSw, 'y': 0, 'z': finBase + u * T['fin'], 'c': finRoot * (1 - 0.6 * u) + (0.8 if u == 0 else 0), 't': 0.12 - 0.03 * u} for u in us]
        # 尾翼：每一段記下翼高比例（0 翼根 ~ 250 翼尖），網站依航空公司畫標誌；方向舵後緣稍微分色
        self.foil(m, secs, 'y', 'fin', 28 if det else 8, aux=lambda i, j, n: round(min(1, (i + 0.5) / (n - 1)) * 250))
        hsZ = finBase + T['fin'] * 0.97 if self.prop else z0 + self.D * 0.42
        hsLE = finLE - T['fin'] * finTanSw + 0.2 if self.prop else self.tailEnd + self.tailLen * 0.42
        hsC = T['cr'] * 0.5; hsTan = math.tan((8 if self.prop else 32) / DEG)
        for s in (-1, 1):
            us = [0, 0.2, 0.35, 0.5, 0.7, 0.85, 1] if det else [0, 0.5, 1]
            self.foil(m, [{'x': hsLE - u * T['hs'] * hsTan, 'y': s * (0.3 + u * (T['hs'] - 0.3)), 'z': hsZ + u * T['hs'] * (0 if self.prop else 0.08), 'c': hsC * (1 - 0.55 * u), 't': 0.1} for u in us], 'z',
                      (lambda i, j, n, cf, sd: 'flap' if det and cf > 0.72 and sd > 0 else 'wing'), 14 if det else 7)

    def lights(self, m, z0=0.0):
        D, L = self.D, self.L
        mid = (self.cabinF + self.cabinA) / 2
        n = 8 if self.det else 5
        m.sphere((mid, 0, z0 + D + 0.05), 0.18, 0.18, 0.1, 'beacon', n, 4)
        m.sphere((mid - L * 0.05, 0, z0 - 0.04), 0.18, 0.18, 0.1, 'beacon', n, 4)
        semi, le, wz = self.semi, self.le, self.wz
        wlx = 0
        for s in (-1, 1):
            m.sphere((le(semi) - 0.3, s * (semi + 0.05), wz(semi)), 0.16, 0.12, 0.1, 'navG' if s > 0 else 'navR', n, 4)
        m.sphere((self.tailEnd - 0.05, 0, z0 + D * 0.62), 0.12, 0.12, 0.12, 'navW', n, 4)
        if not self.prop:
            m.cyl((self.tailEnd + 0.4, 0, z0 + D * 0.62), (self.tailEnd - 0.08, 0, z0 + D * 0.62), 0.22, 0.2, 12, 'core')
        if self.det:
            # 天線：機頂、機腹的小刀片
            for x, zz, sg in ((mid + 4, D, 1), (mid - 6, D, 1), (mid + 2, 0, -1)):
                self.foil(m, [{'x': x, 'y': 0, 'z': z0 + zz - sg * 0.05, 'c': 0.5, 't': 0.12}, {'x': x - 0.2, 'y': 0, 'z': z0 + zz + sg * 0.35, 'c': 0.25, 't': 0.12}], 'y', 'pylon', 6)

    def gear(self):
        """起落架（放下時）：座標以「機身抬高 T.gear 後」為準，輪子踩在 z = 0"""
        T, det = self.T, self.det
        m = Model(self.typ + '-gear' + ('-hi' if det else '-lo'))
        g = T['gear']; z0 = g
        R, D = self.R, self.D
        nx = self.nose - self.noseLen * 1.05; wr = min(0.62, g * 0.32)
        seg = 16 if det else 8
        tire = lambda c, w, r: (m.lathe([(-w, r * 0.55), (-w, r * 0.85), (-w * 0.8, r), (w * 0.8, r), (w, r * 0.85), (w, r * 0.55), (w * 0.5, r * 0.5), (-w * 0.5, r * 0.5)], c, (0, 1, 0), seg, 'tire'),
                                (m.cyl((c[0], c[1] - w * 0.55, c[2]), (c[0], c[1] + w * 0.55, c[2]), r * 0.52, r * 0.52, seg, 'hub', True) if det else None))
        # 鼻輪
        m.cyl((nx, 0, z0 + 0.3), (nx, 0, wr + 0.5), 0.12, 0.11, 10 if det else 6, 'gear', False)
        if det:
            m.cyl((nx, 0, wr + 0.55), (nx, 0, wr), 0.08, 0.08, 10, 'chrome', False)  # 油壓內筒
            m.cyl((nx + 0.25, 0, z0 + 0.1), (nx, 0, wr + 0.4), 0.05, 0.05, 6, 'gear', False)
            m.box((nx + 0.12, 0, wr + 0.35), (0.25, 0.05, 0.05), 'gear')  # 扭力臂
        for sy in (-1, 1): tire((nx, sy * 0.25, wr), 0.13, wr * 0.85)
        m.cyl((nx, -0.38, wr), (nx, 0.38, wr), 0.05, 0.05, 6, 'gear', False)
        axles = 3 if self.typ == 'B77W' else (2 if T['L'] > 55 else 1)
        y0 = R * (0.95 if self.prop else 1.1); gf = self.nose - self.L * T['wx'] - T['cr'] * 0.72; ax = 1.45
        for s in (-1, 1):
            m.cyl((gf, s * y0, z0 + D * 0.2), (gf, s * y0, wr * 1.2 + 0.6), 0.2, 0.17, 12 if det else 6, 'gear', False)
            if det: m.cyl((gf, s * y0, wr * 1.2 + 0.7), (gf, s * y0, wr * 1.05), 0.13, 0.13, 12, 'chrome', False)
            m.cyl((gf, s * y0, z0 + D * 0.15), (gf + 1.2, s * (y0 - 0.9), z0 + D * 0.45), 0.08, 0.08, 6, 'gear', False)
            if axles > 1:
                m.box((gf, s * y0, wr * 1.05), (ax * (axles - 1) + 0.4, 0.2, 0.2), 'gear', bevel=0.05 if det else 0)
            for k in range(axles):
                dx = (k - (axles - 1) / 2) * ax
                m.cyl((gf + dx, s * y0 - 0.5, wr * 1.05), (gf + dx, s * y0 + 0.5, wr * 1.05), 0.07, 0.07, 6, 'gear', False)
                for dy in (-0.34, 0.34): tire((gf + dx, s * y0 + dy, wr * 1.05), 0.17, wr * 1.05)
            if det:
                # 起落架艙門：直立在支柱外側的一片
                m.box((gf, s * (y0 + 0.35), z0 + D * 0.1 - 0.4), (1.4, 0.04, 1.1), 'fus2', bevel=0.02)
        return m

    def body(self):
        m = Model(self.typ + ('-hi' if self.det else '-lo'))
        m.sharp = 60
        self.fuselage(m)
        self.wings(m)
        self.tail(m)
        self.lights(m)
        return m


def build_plane(typ, specs, hi, lo, rep):
    T = specs['AC_TYPES'][typ]
    for det, pack in ((True, hi), (False, lo)):
        P = Plane(typ, T, det)
        pack.add(P.body())
        pack.add(P.gear())
