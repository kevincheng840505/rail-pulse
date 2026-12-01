"""地標精模：台北 101、高雄 85 大樓、淡江大橋、高雄流行音樂中心（海音館、音浪塔、珊瑚礁群）、大港橋。

一般建築由網站用 OpenStreetMap 的建物外框拉高（src/city.js），這幾棟一眼就認得的建築另外做精細模型，
擺在真實位置上，並把同一個位置的 OSM 建物藏起來。

座標：原點在地標的參考點（地面），x 往東、y 往南、z 往上，單位公尺（網站用 GL3D.model(位置, 0, π/2) 擺放）。
位置、高度、外框取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），造型細節依公開照片簡化。
角色（面的材質名稱）由網站依日夜上色：
  glass 玻璃帷幕、frame 窗框與結構、slab 樓板線（夜裡亮白光）、pane 窗（夜裡亮暖光）、ruyi 如意裝飾、
  spire 塔尖、beacon 航空警示燈、deck 橋面、pylon 橋塔、cable 斜張鋼纜、lamp 橋燈、rail 欄杆、
  shell 白色外殼、hexf 六角格框、pier 橋墩
"""
import math
from mathutils import Vector, Matrix
from lib import Model

R_EARTH_E = 111320.0
R_EARTH_N = 110574.0


def local(lon, lat, lon0, lat0):
    """經緯度 → 以 (lon0, lat0) 為原點的公尺：x 東、y 南"""
    return ((lon - lon0) * R_EARTH_E * math.cos(math.radians(lat0)), -(lat - lat0) * R_EARTH_N)


def prism(m, pts, z0, z1, role, top_role=None, bottom=False):
    """直立的多邊形柱：pts 是外框（逆時針或順時針都可），z0 到 z1"""
    n = len(pts)
    rows = [[(p[0], p[1], z0) for p in pts + [pts[0]]], [(p[0], p[1], z1) for p in pts + [pts[0]]]]
    m.grid(rows, role, wrap=True)
    m.poly([(p[0], p[1], z1) for p in pts], top_role or role)
    if bottom: m.poly([(p[0], p[1], z0) for p in reversed(pts)], role)


def frustum(m, pts0, pts1, z0, z1, role):
    rows = [[(p[0], p[1], z0) for p in pts0 + [pts0[0]]], [(p[0], p[1], z1) for p in pts1 + [pts1[0]]]]
    return m.grid(rows, role, wrap=True)


def chamfer_sq(w, c, rot=0.0):
    """邊長 w 的正方形，四角各切掉 c（八邊形）"""
    h = w / 2
    pts = [(h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h), (h - c, -h)]
    cr, sr = math.cos(rot), math.sin(rot)
    return [(x * cr - y * sr, x * sr + y * cr) for x, y in pts]


def scale_pts(pts, k):
    return [(x * k, y * k) for x, y in pts]


def banded(m, pts0, pts1, z0, z1, floors, pane='glass', slab='slab'):
    """一段外牆分成一層層：每層下緣一條樓板線（slab），其餘是玻璃（pane）。pts0/pts1 是上下兩端外框"""
    n = floors
    for k in range(n):
        a, b = k / n, (k + 1) / n
        za, zb = z0 + (z1 - z0) * a, z0 + (z1 - z0) * b
        pa = [(p[0] + (q[0] - p[0]) * a, p[1] + (q[1] - p[1]) * a) for p, q in zip(pts0, pts1)]
        pb = [(p[0] + (q[0] - p[0]) * b, p[1] + (q[1] - p[1]) * b) for p, q in zip(pts0, pts1)]
        zs = za + (zb - za) * 0.16
        ps = [(p[0] + (q[0] - p[0]) * 0.16, p[1] + (q[1] - p[1]) * 0.16) for p, q in zip(pa, pb)]
        frustum(m, pa, ps, za, zs, slab)
        frustum(m, ps, pb, zs, zb, pane)


def mullions(m, pts0, pts1, z0, z1, per_side, role='frame', depth=0.35, width=0.5):
    """沿每一面立幾根直的窗框（凸出牆面一點），讓帷幕看得出分格"""
    n = len(pts0)
    for i in range(n):
        a0, b0 = Vector((*pts0[i], z0)), Vector((*pts0[(i + 1) % n], z0))
        a1, b1 = Vector((*pts1[i], z1)), Vector((*pts1[(i + 1) % n], z1))
        L = (b0 - a0).length
        if L < 6: continue
        k = max(1, int(per_side * L / 40))
        for j in range(1, k + 1):
            t = j / (k + 1)
            p0, p1 = a0.lerp(b0, t), a1.lerp(b1, t)
            e = (b0 - a0).normalized(); nrm = Vector((e.y, -e.x, 0))
            c = Vector((sum(p[0] for p in pts0) / n, sum(p[1] for p in pts0) / n, 0))
            if nrm.dot(p0 - Vector((c.x, c.y, p0.z))) < 0: nrm = -nrm
            q = [p0 - e * width / 2, p0 + e * width / 2, p1 + e * width / 2, p1 - e * width / 2]
            o = nrm * depth
            m.grid([[tuple(q[0]), tuple(q[1])], [tuple(q[3]), tuple(q[2])]], role)
            m.grid([[tuple(q[0] + o), tuple(q[1] + o)], [tuple(q[3] + o), tuple(q[2] + o)]], role)
            m.grid([[tuple(q[0]), tuple(q[0] + o)], [tuple(q[3]), tuple(q[3] + o)]], role)
            m.grid([[tuple(q[1]), tuple(q[1] + o)], [tuple(q[2]), tuple(q[2] + o)]], role)


# ---------------------------------------------------------------- 台北 101
def taipei101():
    """台北 101（508 公尺）：往內收的基座（1~26 樓）、八節「花開」的斗狀樓層（每節 8 層、往外張）、
    91~101 樓的頂部、塔尖。四角是內凹的鋸齒角，這裡用切角八邊形簡化；每節底下四面各有一個如意。"""
    m = Model('lm-101'); m.sharp = 20
    FL = 4.2
    # 基座：地面 52 公尺見方，往上收到 41 公尺（第 26 層，約 109 公尺）
    base0, base1 = chamfer_sq(52, 7), chamfer_sq(41, 5.5)
    banded(m, base0, base1, 0, 26 * FL, 13)
    mullions(m, base0, base1, 0, 26 * FL, 7)
    z = 26 * FL
    # 基座頂的平台
    frustum(m, base1, chamfer_sq(43, 5.8), z, z + 1.2, 'frame')
    m.poly([(p[0], p[1], z + 1.2) for p in chamfer_sq(43, 5.8)], 'frame')
    # 八節：下緣 35 公尺、上緣 43 公尺
    for s in range(8):
        lo, hi = chamfer_sq(35, 4.6), chamfer_sq(43.5, 5.9)
        z0, z1 = z + s * 8 * FL, z + (s + 1) * 8 * FL
        banded(m, lo, hi, z0, z1, 8)
        mullions(m, lo, hi, z0, z1, 6)
        # 每節頂上一圈收邊（白色樓板線，夜裡最亮）
        frustum(m, hi, chamfer_sq(44.4, 6.1), z1 - 0.8, z1, 'slab')
        m.poly([(p[0], p[1], z1) for p in chamfer_sq(44.4, 6.1)], 'frame')
        # 如意：每面中央，節的下緣
        for k in range(4):
            g = k * math.pi / 2
            d = 35 / 2 + 1.0
            c = (math.cos(g) * d, math.sin(g) * d, z0 + 4.5)
            m.cyl((c[0] - math.cos(g) * 0.5, c[1] - math.sin(g) * 0.5, c[2]), (c[0] + math.cos(g) * 0.9, c[1] + math.sin(g) * 0.9, c[2]), 3.2, 3.2, 16, 'ruyi')
    z = z + 64 * FL  # 約 378 公尺
    # 91~101 樓：較細的頂部，兩段往內收
    t0, t1, t2 = chamfer_sq(30, 4), chamfer_sq(26, 3.5), chamfer_sq(20, 2.6)
    banded(m, t0, t1, z, z + 6 * FL, 6)
    z2 = z + 6 * FL
    frustum(m, t1, t1, z2, z2 + 1.0, 'slab')
    banded(m, t1, t2, z2 + 1.0, z2 + 1.0 + 5 * FL, 5)
    z3 = z2 + 1.0 + 5 * FL
    frustum(m, t2, scale_pts(t2, 0.55), z3, z3 + 14, 'frame')
    z4 = z3 + 14
    # 塔尖：一節節收細到 508 公尺
    m.cyl((0, 0, z4), (0, 0, 470), 4.2, 3.0, 12, 'spire')
    m.cyl((0, 0, 470), (0, 0, 495), 2.2, 1.4, 12, 'spire')
    m.cyl((0, 0, 495), (0, 0, 508), 0.8, 0.15, 10, 'spire')
    for zz in (468, 494):
        m.cyl((0, 0, zz), (0, 0, zz + 1.2), 3.6, 3.6, 12, 'frame')
    m.sphere((0, 0, 507.6), 0.6, 0.6, 0.6, 'beacon', 8, 5)
    # 東側的 101 購物中心裙樓不在這裡（OSM 已有外框，由一般建築畫）
    return m


# ---------------------------------------------------------------- 高雄 85 大樓
def tuntex85():
    """高雄 85 大樓（東帝士 85 國際廣場，347.5 公尺、天線到 378 公尺）：
    寬大的裙樓（0~50 公尺）、兩支沿西北—東南排開的「腳」（到 190 公尺）、從 145 公尺起合成中央塔身直上 330 公尺，
    頂上收成尖頂與天線，整體像一個「高」字。軸線依 OSM 兩支腳的位置，約往南偏東 19 度。"""
    m = Model('lm-85'); m.sharp = 20
    ax = math.radians(19)  # 兩支腳的排列方向（從北往南偏東）
    u = (math.sin(ax), math.cos(ax))     # 沿軸（往南偏東）：x 東、y 南
    v = (math.cos(ax), -math.sin(ax))    # 垂直軸
    def rect(cu, cv, a, b):
        return [(cu * u[0] + cv * v[0] + du * u[0] + dv * v[0], cu * u[1] + cv * v[1] + du * u[1] + dv * v[1]) for du, dv in ((-a, -b), (a, -b), (a, b), (-a, b))]
    FL = 4.0
    pod = rect(0, 0, 52, 34)
    banded(m, pod, pod, 0, 50, 10)
    m.poly([(p[0], p[1], 50) for p in pod], 'frame')
    for s in (-1, 1):
        leg = rect(s * 34, 0, 17, 26)
        banded(m, leg, leg, 50, 190, 35)
        mullions(m, leg, leg, 50, 190, 8)
        m.poly([(p[0], p[1], 190) for p in leg], 'frame')
    # 兩腳之間的門洞上方：145 公尺起連成一體
    bridge = rect(0, 0, 20, 26)
    banded(m, bridge, bridge, 132, 145, 3)
    core = rect(0, 0, 27, 27)
    banded(m, core, core, 145, 300, 39)
    mullions(m, core, core, 145, 300, 10)
    top = rect(0, 0, 21, 21)
    frustum(m, core, top, 300, 304, 'frame')
    banded(m, top, top, 304, 330, 6)
    crown = rect(0, 0, 13, 13)
    frustum(m, top, crown, 330, 342, 'glass')
    frustum(m, crown, rect(0, 0, 4, 4), 342, 347.5, 'frame')
    m.cyl((0, 0, 347.5), (0, 0, 378), 1.2, 0.2, 8, 'spire')
    m.sphere((0, 0, 377.6), 0.5, 0.5, 0.5, 'beacon', 8, 5)
    return m


# ---------------------------------------------------------------- 淡江大橋
# 橋面中心線：OSM 兩個方向車道的平均（八里 → 淡水）
DJ_A = [(121.414177, 25.167611), (121.414477, 25.167844), (121.415043, 25.168312), (121.415479, 25.168743), (121.415641, 25.16895), (121.415832, 25.169192), (121.416084, 25.169557), (121.416278, 25.169925), (121.416426, 25.170241), (121.416571, 25.170582), (121.416652, 25.17084), (121.417006, 25.17211), (121.417423, 25.173553), (121.417748, 25.174591), (121.418005, 25.175398), (121.418112, 25.175852), (121.418362, 25.177011), (121.418506, 25.177618), (121.41853, 25.177708), (121.418546, 25.177762), (121.418573, 25.177851), (121.418714, 25.178284), (121.418913, 25.178752), (121.419039, 25.178992), (121.419208, 25.179265), (121.419413, 25.179542), (121.419571, 25.179746), (121.419617, 25.179807), (121.419799, 25.180009), (121.420106, 25.180304), (121.420293, 25.180478)]
DJ_B = [(121.414244, 25.167851), (121.414499, 25.168052), (121.414838, 25.168338), (121.415089, 25.168571), (121.41535, 25.168838), (121.415539, 25.169066), (121.415804, 25.169428), (121.415907, 25.169588), (121.41601, 25.169768), (121.416107, 25.169962), (121.416276, 25.170321), (121.416402, 25.170627), (121.416502, 25.170916), (121.41742, 25.174675), (121.417623, 25.175471), (121.417796, 25.176004), (121.418313, 25.177664), (121.418381, 25.17788), (121.418748, 25.178781), (121.418916, 25.179086), (121.419072, 25.179341), (121.419244, 25.179579), (121.419427, 25.179812), (121.41948, 25.179869), (121.419645, 25.180062), (121.419843, 25.180262), (121.420046, 25.18045)]
DJ_PYLON = (121.417844, 25.175536)


def _resample(pts, step):
    out = [pts[0]]
    acc = 0.0
    for i in range(1, len(pts)):
        a, b = Vector(pts[i - 1]), Vector(pts[i])
        L = (b - a).length
        t = step - acc
        while t <= L:
            out.append(tuple(a.lerp(b, t / L))); t += step
        acc = (acc + L) % step
    if (Vector(out[-1]) - Vector(pts[-1])).length > step * 0.3: out.append(pts[-1])
    return out


def _nearest(p, line):
    best, bd = None, 1e18
    P = Vector(p)
    for i in range(1, len(line)):
        a, b = Vector(line[i - 1]), Vector(line[i])
        d = b - a
        t = max(0.0, min(1.0, (P - a).dot(d) / (d.dot(d) or 1)))
        q = a + d * t
        if (q - P).length < bd: bd, best = (q - P).length, q
    return best


def danjiang():
    """淡江大橋：單塔不對稱斜張橋，橋塔 211 公尺，主跨 450 公尺，跨越淡水河口連接八里與淡水。
    橋面依 OSM 的線形（略呈 S 形），寬約 44 公尺（四線車道＋中央輕軌＋人行道）；
    鋼纜是中央單一索面，從橋塔往兩側扇形拉到橋面中線。"""
    m = Model('lm-danjiang'); m.sharp = 25
    lon0, lat0 = DJ_PYLON
    A = [local(*p, lon0, lat0) for p in DJ_A]
    B = [local(*p, lon0, lat0) for p in DJ_B]
    A = _resample(A, 12.0)
    C = []
    for p in A:
        q = _nearest(p, B)
        C.append(((p[0] + q.x) / 2, (p[1] + q.y) / 2))
    # 平滑一下
    for _ in range(3):
        C = [C[0]] + [((C[i - 1][0] + 2 * C[i][0] + C[i + 1][0]) / 4, (C[i - 1][1] + 2 * C[i][1] + C[i + 1][1]) / 4) for i in range(1, len(C) - 1)] + [C[-1]]
    # 每點的累積距離，以橋塔最近的點為 0
    cum = [0.0]
    for i in range(1, len(C)): cum.append(cum[-1] + math.dist(C[i - 1], C[i]))
    ip = min(range(len(C)), key=lambda i: math.hypot(*C[i]))
    s0 = cum[ip]
    total = cum[-1]
    H = 27.0  # 主跨橋面高度
    def zdeck(s):
        ramp = 230.0
        a = min(1.0, cum_s(s) / ramp, (total - cum_s(s)) / ramp)
        a = max(0.0, a)
        return 4 + (H - 4) * (a * a * (3 - 2 * a))
    cum_s = lambda s: s
    W = 22.0  # 半寬
    rows_top, rows_bot, rows_l, rows_r, frames = [], [], [], [], []
    for i, p in enumerate(C):
        a, b = C[max(0, i - 1)], C[min(len(C) - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, ty) or 1
        nx, ny = -ty / L, tx / L
        z = zdeck(cum[i])
        frames.append((p, (nx, ny), z, (tx / L, ty / L)))
    # 橋面版：上面、底面、兩側面（箱梁），中央輕軌道床與兩側人行道欄杆
    def strip(o0, o1, dz0, dz1, role):
        rows = []
        for (p, (nx, ny), z, _) in frames:
            rows.append([(p[0] + nx * o0, p[1] + ny * o0, z + dz0), (p[0] + nx * o1, p[1] + ny * o1, z + dz1)])
        m.grid(rows, role)
    strip(-W, W, 0, 0, 'deck')
    strip(W, -W, -3.2, -3.2, 'pier')
    strip(-W, -W, -3.2, 0.0, 'frame')
    strip(W, W, 0.0, -3.2, 'frame')
    # 車道標線用淺色細帶、中央輕軌用深色帶
    for o in (-11, 11):
        strip(o - 0.25, o + 0.25, 0.05, 0.05, 'rail')
    strip(-4.5, 4.5, 0.06, 0.06, 'frame')
    # 欄杆：兩側一圈 1.2 公尺高
    for o in (-W, W):
        strip(o, o, 0, 1.2, 'rail')
    # 橋燈：每 36 公尺一盞，兩側
    for i in range(0, len(frames), 3):
        (p, (nx, ny), z, (tx, ty)) = frames[i]
        for o in (-W + 0.8, W - 0.8):
            x, y = p[0] + nx * o, p[1] + ny * o
            m.cyl((x, y, z), (x, y, z + 9), 0.18, 0.12, 6, 'rail', False)
            m.box((x - nx * math.copysign(0.8, o), y - ny * math.copysign(0.8, o), z + 9), (1.6, 1.6, 0.35), 'lamp')
    # 橋墩：主跨以外每 60 公尺一對
    for i in range(0, len(frames), 5):
        (p, (nx, ny), z, _) = frames[i]
        if abs(cum[i] - s0) < 260 and cum[i] - s0 > -150: continue
        if z < 6: continue
        for o in (-9, 9):
            x, y = p[0] + nx * o, p[1] + ny * o
            m.cyl((x, y, -2), (x, y, z - 3.2), 2.2, 2.2, 10, 'pier', False)
    # 橋塔：白色、往上收細的刀形塔，下段分成兩腳跨在橋面中央
    zd = frames[ip][2]
    (tx, ty) = frames[ip][3]
    nx, ny = -ty, tx
    def blade(z0, z1, w0, w1, t0, t1, cx=0.0, cy=0.0):
        # 斷面：沿橋向 w、橫向 t 的菱形（刀形）
        def ring(w, t, z):
            return [(cx + tx * w, cy + ty * w, z), (cx + nx * t, cy + ny * t, z), (cx - tx * w, cy - ty * w, z), (cx - nx * t, cy - ny * t, z), (cx + tx * w, cy + ty * w, z)]
        m.grid([ring(w0, t0, z0), ring(w1, t1, z1)], 'pylon')
    for s in (-1, 1):
        blade(-4, zd + 30, 6.5, 4.2, 2.6, 2.0, nx * s * 3.0, ny * s * 3.0)
    blade(zd + 24, 150, 7.0, 4.6, 4.0, 2.6)
    blade(150, 200, 4.6, 2.6, 2.6, 1.5)
    blade(200, 211, 2.6, 0.1, 1.5, 0.1)
    m.sphere((0, 0, 210.5), 0.6, 0.6, 0.6, 'beacon', 8, 5)
    # 鋼纜：中央單索面，往八里（主跨，橋塔南側）26 根、往淡水 22 根
    def anchor_at(ds):
        target = s0 + ds
        for i in range(1, len(frames)):
            if cum[i] >= target:
                t = (target - cum[i - 1]) / ((cum[i] - cum[i - 1]) or 1)
                pa, pb = frames[i - 1], frames[i]
                return (pa[0][0] + (pb[0][0] - pa[0][0]) * t, pa[0][1] + (pb[0][1] - pa[0][1]) * t, pa[2] + (pb[2] - pa[2]) * t)
        return None
    for side, n, d0, d1 in ((-1, 26, 30, 236), (1, 22, 30, 190)):
        for k in range(n):
            f = k / (n - 1)
            q = anchor_at(side * (d0 + (d1 - d0) * f))
            if q is None: continue
            zt = 112 + 84 * f
            top = (tx * side * 1.6, ty * side * 1.6, zt)
            m.cyl(top, (q[0], q[1], q[2] + 0.6), 0.32, 0.32, 4, 'cable', False)
    return m


# ---------------------------------------------------------------- 高雄流行音樂中心
KP_TOWER = (120.288919, 22.618060)   # OSM「高雄流行音樂中心-高低塔」外框中心
KP_REEF = (120.292007, 22.618573)    # OSM「高雄流行音樂中心-礁群」外框中心
KP_REEF_RING = [(-16.9, 69.2), (-24.3, 73.0), (-30.1, 69.4), (-37.3, 72.3), (-37.3, 79.3), (-44.6, 82.4), (-51.0, 78.1), (-50.3, 69.9), (-43.3, 66.9), (-42.7, 60.3), (-35.6, 57.2), (-35.0, 49.5), (-28.5, 46.9), (-28.2, 40.9), (-33.6, 37.2), (-33.2, 30.6), (-38.9, 26.7), (-38.5, 20.0), (-44.0, 15.9), (-43.9, 7.6), (-36.6, 4.8), (-36.4, -1.0), (-42.0, -5.0), (-41.6, -12.4), (-47.8, -16.1), (-47.5, -23.6), (-53.4, -28.0), (-53.2, -36.2), (-46.0, -39.7), (-45.8, -47.2), (-38.8, -50.1), (-32.7, -45.8), (-25.7, -49.6), (-19.7, -45.4), (-12.8, -48.6), (-7.3, -44.5), (-0.3, -48.1), (5.4, -44.1), (11.9, -47.6), (17.8, -43.7), (24.3, -47.7), (30.3, -43.8), (30.1, -36.8), (35.0, -33.5), (41.3, -37.1), (46.8, -33.2), (52.5, -37.5), (59.0, -33.8), (65.4, -37.3), (71.4, -33.9), (77.8, -37.0), (84.8, -32.7), (84.8, -24.5), (77.5, -20.7), (71.4, -24.0), (65.0, -20.9), (64.8, -13.7), (57.8, -10.5), (57.7, -3.2), (50.9, 0.3), (50.7, 6.7), (43.4, 10.9), (37.8, 7.3), (30.8, 10.7), (25.2, 7.0), (19.1, 10.5), (18.6, 17.5), (12.0, 21.0), (11.8, 26.6), (17.1, 30.5), (15.9, 38.2), (12.4, 39.9), (10.2, 40.9), (10.0, 49.0), (3.0, 52.8), (2.7, 59.8), (-4.9, 63.2), (-10.6, 59.5), (-16.7, 62.6)]


def _inside(p, ring):
    x, y = p; c = False
    for i in range(len(ring)):
        (x1, y1), (x2, y2) = ring[i], ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-9) + x1: c = not c
    return c


def hexagon(r, cx, cy, rot=0.0):
    return [(cx + r * math.cos(rot + k * math.pi / 3), cy + r * math.sin(rot + k * math.pi / 3)) for k in range(6)]


def hex_cell(m, cx, cy, r, z0, z1, rot=0.0, cap='shell'):
    """一格六角形的小館：白色外殼、頂上一圈六角框、側面玻璃"""
    h = hexagon(r, cx, cy, rot)
    hi = hexagon(r * 0.86, cx, cy, rot)
    frustum(m, h, h, z0, z0 + 1.2, 'shell')
    frustum(m, h, h, z0 + 1.2, z1 - 1.4, 'glass')
    frustum(m, h, h, z1 - 1.4, z1, 'shell')
    m.grid([[(p[0], p[1], z1) for p in h + [h[0]]], [(p[0], p[1], z1) for p in hi + [hi[0]]]], 'hexf')
    m.poly([(p[0], p[1], z1 - 0.2) for p in hi], cap)


def popmusic():
    """高雄流行音樂中心（海音館、音浪塔、珊瑚礁群）：白色六角形外殼的建築群。
    海音館是主表演廳，做成白色多面的大殼；音浪塔是一疊錯落的六角形量體；珊瑚礁群是一片高低不同的六角形小館。
    原點在 OSM「高低塔」外框中心。"""
    m = Model('lm-kpmc'); m.sharp = 30
    # 海音館：一個多面的白殼（扁橢球、面切得大，看起來是一片片六角板）
    m.sphere((5, -5, 0), 58, 46, 34, 'shell', 12, 6, 2.6, 0.0, 1.0)
    # 殼上的六角格框（在殼外浮一點的細帶）
    for k in range(12):
        g = k / 12 * math.tau
        path = []
        for j in range(9):
            t = j / 8 * math.pi / 2
            path.append((5 + math.cos(g) * 58.6 * math.cos(t), -5 + math.sin(g) * 46.6 * math.cos(t), 34.6 * math.sin(t)))
        m.ring_tube(path, 0.5, 4, 'hexf')
    # 底下一圈玻璃大廳
    ring = [(5 + 56 * math.cos(k / 24 * math.tau), -5 + 44 * math.sin(k / 24 * math.tau)) for k in range(24)]
    frustum(m, ring, ring, 0, 5, 'glass')
    # 音浪塔：北側一疊六角量體，越上面越小，最高 65 公尺
    stack = [(20, 52, 18, 0, 22), (26, 48, 15, 22, 40), (16, 56, 13, 40, 54), (22, 50, 9, 54, 65)]
    for (cx, cy, r, z0, z1) in stack:
        hex_cell(m, cx, -cy, r, z0, z1, rot=0.3)
    # 西南側長條的低樓（展演空間）
    hex_cell(m, -45, 40, 14, 0, 18, 0.1)
    hex_cell(m, -62, 55, 11, 0, 14, 0.4)
    # 珊瑚礁群：在 OSM 外框裡排一片六角形小館，高度 7~18 公尺
    ex, ey = local(*KP_REEF, *KP_TOWER)
    r = 7.2
    import random
    rnd = random.Random(7)
    for i in range(-14, 15):
        for j in range(-10, 12):
            x = i * r * 1.5
            y = j * r * math.sqrt(3) + (i % 2) * r * math.sqrt(3) / 2
            if not _inside((x, -y), KP_REEF_RING): continue  # 外框是 y 往北
            if rnd.random() < 0.22: continue
            hgt = 7 + rnd.random() * 11
            hex_cell(m, ex + x, ey + y, r * 0.93, 0, hgt)
    return m


# ---------------------------------------------------------------- 大港橋
KP_BRIDGE = [(120.284147, 22.618364), (120.284099, 22.61828), (120.283846, 22.617815), (120.283659, 22.61747), (120.283593, 22.617352), (120.283531, 22.617236), (120.283305, 22.616837)]


def dagang():
    """大港橋：駁二蓬萊港區的白色旋轉人行橋（跨距約 110 公尺），中間一支斜斜的白色桅杆，
    鋼纜像帆一樣拉到橋面兩側。原點在橋的中點。"""
    m = Model('lm-dagang'); m.sharp = 30
    c = KP_BRIDGE[len(KP_BRIDGE) // 2]
    P = [local(*p, *c) for p in KP_BRIDGE]
    a, b = Vector(P[0]), Vector(P[-1])
    d = (b - a).normalized(); n = Vector((-d.y, d.x))
    L = (b - a).length
    W = 4.5
    rows_t, rows_b = [], []
    N = 24
    frames = []
    for k in range(N + 1):
        t = k / N
        p = a.lerp(b, t)
        z = 4.0 + 2.2 * math.sin(t * math.pi)
        frames.append((p, z))
    m.grid([[(p.x + n.x * -W, p.y + n.y * -W, z), (p.x + n.x * W, p.y + n.y * W, z)] for p, z in frames], 'deck')
    m.grid([[(p.x + n.x * W, p.y + n.y * W, z - 1.4), (p.x + n.x * -W, p.y + n.y * -W, z - 1.4)] for p, z in frames], 'shell')
    for s in (-1, 1):
        m.grid([[(p.x + n.x * W * s, p.y + n.y * W * s, z - 1.4), (p.x + n.x * W * s, p.y + n.y * W * s, z + 1.2)] for p, z in frames], 'rail')
    # 桅杆：從橋中央偏南側斜斜立起 45 公尺
    base = a.lerp(b, 0.42)
    top = base + d * 14 + n * 3
    m.cyl((base.x, base.y, 5), (top.x, top.y, 45), 0.9, 0.35, 10, 'pylon')
    m.sphere((top.x, top.y, 45), 0.5, 0.5, 0.5, 'beacon', 8, 5)
    for k in range(16):
        t = k / 15
        p, z = frames[int(t * N)]
        for s in (-1, 1):
            e = p + n * W * s * 0.9
            f = 0.35 + 0.6 * (1 - abs(t - 0.42))
            q = Vector((base.x, base.y)).lerp(Vector((top.x, top.y)), f)
            m.cyl((q.x, q.y, 5 + 40 * f), (e.x, e.y, z + 1.2), 0.12, 0.12, 4, 'cable', False)
    # 兩端橋墩
    for p, z in (frames[0], frames[-1]):
        m.box((p.x, p.y, (z - 1.4) / 2), (6, 10, max(0.5, z - 1.4)), 'pier')
    return m


def build(pack, specs):
    import landmarks2
    for fn in (taipei101, tuntex85, danjiang, popmusic, dagang) + landmarks2.MODELS:
        pack.add(fn())
