"""全台地標（第五批）：中部 16 處（台中、苗栗、彰化、南投、雲林）。

座標、角色同 landmarks.py：原點是外框中心（地面；橋是兩端點的中點），x 東、y 南、z 上，公尺。
位置與外框取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），造型依公開照片簡化。
"""
import math
from mathutils import Vector
from lib import Model
from landmarks import prism, frustum, banded, mullions
from landmarks2 import rect, ngon, hip_roof, colonnade
from landmarks3 import axes, at, vault, gable, mid_ll
from landmarks4 import ends

GEO = {
    'tcnew': dict(ll=(120.687128, 24.137200), L=210.0, W=56.0, ang=24.2),
    'cityhall': dict(ll=(120.646842, 24.161724), L=253.1, W=52.2, ang=-31.2),
    'luce': dict(ll=(120.600546, 24.178893), L=24.2, W=17.8, ang=144.5),
    'ntmofa': dict(ll=(120.663417, 24.141562), L=244.4, W=121.5, ang=-172.4),
    'baseball': dict(ll=(120.684681, 24.199625), ang=172.3),
    'lihpao': dict(ll=(120.700801, 24.325203), ang=30.0),
    'gaomei': dict(ll=(120.550081, 24.309494)),
    'daan': dict(a=(120.754840, 24.326050), b=(120.758740, 24.330530)),
    'shengxing': dict(ll=(120.781960, 24.387970), ang=103.0),
    'cape': dict(ll=(120.731200, 24.601700)),
    'buddha': dict(ll=(120.548735, 24.078214)),
    'lukang': dict(ll=(120.431180, 24.059389), ang=-25.4),
    'jiji': dict(ll=(120.784946, 23.826714), ang=0.0),
    'cien': dict(ll=(120.920600, 23.841200)),
    'xiluo': dict(a=(120.459345, 23.805039), b=(120.462875, 23.822389)),
    'beigang': dict(ll=(120.303940, 23.567593), ang=-10.0),
}


def G(k): return GEO[k]


# ---------------------------------------------------------------- 共用零件
def wheel(m, c, u, R, n_cab, rim_role='red'):
    """摩天輪：c 輪心、u 輪面的水平方向；兩圈輪框、輻條、車廂、兩對 A 字支架"""
    n = Vector((-u.y, u.x, 0))
    pt = lambda t, r: c + u * math.cos(t) * r + Vector((0, 0, math.sin(t) * r))
    rim = [tuple(pt(i / 48 * math.tau, R)) for i in range(49)]
    off = n * 2.5
    for s in (-1, 1):
        m.ring_tube([tuple(Vector(p) + off * s) for p in rim], 0.7, 6, rim_role)
    for i in range(16):
        m.cyl(tuple(c), tuple(pt(i / 16 * math.tau, R)), 0.25, 0.25, 4, 'frame', False)
    for i in range(n_cab):
        q = pt(i / n_cab * math.tau, R + 2.2) - Vector((0, 0, 1.5))
        m.box(tuple(q), (3.0, 3.0, 2.6), 'pane')
    for s in (-1, 1):
        for k in (-1, 1):
            m.cyl((*(c + n * 6 * s + u * R * 0.45 * k).xy, c.z - R - 4), tuple(c + off * s), 0.9, 0.7, 6, rim_role)
    m.cyl(tuple(c - off * 2.5), tuple(c + off * 2.5), 1.5, 1.5, 10, 'frame')


def turbine(m, x, y, H=70.0, B=38.0, face=0.0, spin=0.0):
    """風力發電機：白色塔柱、機艙、三片葉片（葉面朝 face 方向，度，從東邊逆時針）"""
    m.cyl((x, y, 0), (x, y, H), 2.2, 1.4, 10, 'white')
    f = math.radians(face); d = Vector((math.cos(f), -math.sin(f), 0)); side = Vector((-d.y, d.x, 0))
    hub = Vector((x, y, H + 1.5)) + d * 2.5
    m.cyl(tuple(hub - d * 6), tuple(hub), 1.6, 1.6, 8, 'white')
    m.sphere(tuple(hub + d * 0.5), 1.2, 1.2, 1.2, 'white', 8, 4)
    for k in range(3):
        t = spin + k * math.tau / 3
        tip = hub + side * math.cos(t) * B + Vector((0, 0, math.sin(t) * B))
        m.cyl(tuple(hub), tuple(tip), 1.1, 0.25, 4, 'white', False)
    m.sphere((x, y, H + 3.4), 0.5, 0.5, 0.5, 'beacon', 6, 4)


def truss_bridge(m, g, Z, H, HW, spans, role, pier_role='pier', deck_role='deck', camel=0.0):
    """下承式桁架橋：每一跨兩側各一片華倫桁架（上弦、下弦、斜桿鋸齒），橋墩落在跨與跨之間"""
    A, B, u, n, half = ends(g)
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    m.grid([[P(-half, -HW, Z), P(half, -HW, Z)], [P(-half, HW, Z), P(half, HW, Z)]], deck_role)
    m.grid([[P(-half, HW, Z - 1.2), P(half, HW, Z - 1.2)], [P(-half, -HW, Z - 1.2), P(half, -HW, Z - 1.2)]], pier_role)
    S = 2 * half / spans
    for k in range(spans + 1):
        s = -half + k * S
        m.box(P(s, 0, Z / 2 - 1.5), (3.2, HW * 2 + 2.5, Z + 3), pier_role,
              rot=None)
    for k in range(spans):
        s0 = -half + k * S + 0.8; s1 = s0 + S - 1.6
        top = lambda s: Z + H * (1 - camel * ((2 * (s - s0) / (s1 - s0) - 1) ** 2))
        for o in (-HW, HW):
            nz = 8
            zig = []
            for i in range(nz + 1):
                s = s0 + (s1 - s0) * i / nz
                zig.append(P(s, o, Z if i % 2 == 0 else top(s)))
            m.ring_tube(zig, 0.35, 4, role)
            m.ring_tube([P(s0 + (s1 - s0) * i / nz, o, top(s0 + (s1 - s0) * i / nz)) for i in range(1, nz, 2)]
                        if nz > 2 else [], 0.45, 4, role)
            m.ring_tube([P(s0, o, Z + 0.3), P(s1, o, Z + 0.3)], 0.45, 4, role)
        for i in range(1, 8, 2):
            s = s0 + (s1 - s0) * i / 8
            m.cyl(P(s, -HW, top(s)), P(s, HW, top(s)), 0.25, 0.25, 4, role, False)


def swallow_roof(m, a, L, W, z0, z1, cx=0.0, cy=0.0, over=1.2, rise=2.2):
    """廟宇的燕尾脊屋頂：兩坡頂，屋脊兩端往上翹開"""
    gable(m, a, L, W, z0, z1, cx=cx, cy=cy, over=over)
    e = L / 2 + over
    path = [(*at(a, s, 0, cx, cy), z) for s, z in ((-e - 1.2, z1 + rise), (-e + 1.5, z1 + 0.5), (0, z1 + 0.6),
                                                     (e - 1.5, z1 + 0.5), (e + 1.2, z1 + rise))]
    m.ring_tube(path, 0.35, 5, 'red')


def hall(m, a, s, L, W, h, roof, cx=0.0, cy=0.0, axis=None):
    """廟的一進殿：石台、紅柱廊、牆、燕尾屋頂；s 是沿中軸（垂直長邊）的位置"""
    c = at(a + 90, s, 0, cx, cy)
    prism(m, rect(L + 2, W + 2, a, *c), 0, 0.8, 'stone')
    prism(m, rect(L - 2, W - 3, a, *c), 0.8, h, 'brick')
    colonnade(m, rect(L, W, a, *c), 0.8, h, 0.3, 2.6)
    swallow_roof(m, a, L, W, h, h + roof, *c)


# ---------------------------------------------------------------- 台中
def tcnew():
    """台中車站（新站，2016 高架化）：高架月台上一整片白色波浪形大雨棚，北側玻璃大廳"""
    m = Model('lm-tcnew'); g = G('tcnew'); a = g['ang']
    L, W = g['L'], g['W']
    for i in range(8):
        s = -L / 2 + L * (i + 0.5) / 8
        for t in (-W * 0.35, 0, W * 0.35):
            m.cyl((*at(a, s, t), 0), (*at(a, s, t), 22), 0.7, 0.7, 8, 'white', False)
    prism(m, rect(L, W * 0.8, a), 10, 11, 'slab')
    # 三道相連的筒形雨棚
    for t in (-W / 3, 0, W / 3):
        vault(m, L, W / 3 + 0.5, 4.5, 21, a, 'shell', nl=12, nw=8, cx=at(a, 0, t)[0], cy=at(a, 0, t)[1], k=0.6)
    hallp = rect(L * 0.55, 22, a, *at(a, -L * 0.08, -W / 2 - 11))
    banded(m, hallp, hallp, 0, 22, 3, pane='glass', slab='white')
    mullions(m, hallp, hallp, 0, 22, 10)
    prism(m, rect(L * 0.58, 26, a, *at(a, -L * 0.08, -W / 2 - 11)), 22, 23.2, 'white')
    return m


def cityhall():
    """台中市政府（台灣大道市政大樓）：兩棟長條玻璃大樓，頂部用一座橫跨的天橋量體連起來，中間是大穿堂"""
    m = Model('lm-cityhall'); g = G('cityhall'); a = g['ang']
    L, W = g['L'] * 0.95, g['W'] * 0.85
    for s in (-1, 1):
        p = rect(L * 0.34, W, a, *at(a, s * L * 0.33, 0))
        banded(m, p, p, 0, 54, 13, pane='glass', slab='white')
        mullions(m, p, p, 0, 54, 8)
        prism(m, rect(L * 0.34, W, a, *at(a, s * L * 0.33, 0)), 54, 56, 'white')
    br = rect(L * 0.34, W * 0.9, a)
    banded(m, br, br, 38, 54, 4, pane='glass', slab='white')
    prism(m, rect(L * 0.34, W * 0.9, a), 54, 56, 'white')
    prism(m, rect(L * 0.3, W * 0.5, a), 0, 8, 'glass')
    return m


def luce():
    """東海大學路思義教堂：貝聿銘設計，四片雙曲面薄殼（黃色琉璃菱形瓦）兩兩相靠，頂上留一道天窗縫"""
    m = Model('lm-luce'); g = G('luce'); a = g['ang']
    L, W, H = 26.0, 21.0, 19.8
    for side in (-1, 1):
        rows = []
        for i in range(11):
            s = -L / 2 + L * i / 10; f = abs(2 * s / L)
            row = []
            for j in range(9):
                w = j / 8  # 0 外側地面 → 1 屋脊
                t = side * (W / 2 * (1 - 0.18 * (1 - f * f)) * (1 - w) + 0.5 * w)
                # 下半段兩片從四角落地往中段升起，上半段在中間往天窗收；整體像拉長的帳篷
                z = H * w ** 0.85 * (1 - 0.32 * f * (1 - w))
                row.append((*at(a, s, t), z))
            rows.append(row)
        m.grid(rows, 'tile')
        m.grid([list(reversed(r)) for r in rows], 'tile')  # 薄殼兩面都要看得到
    for s in (-L / 2, L / 2):
        p = [(*at(a, s, t), 0) for t in (-W / 2 + 0.6, W / 2 - 0.6)] + [(*at(a, s, 0.5), H * 0.68), (*at(a, s, -0.5), H * 0.68)]
        m.poly(p, 'pane')
    m.ring_tube([(*at(a, -L / 2, 0), H + 0.2), (*at(a, L / 2, 0), H + 0.2)], 0.25, 4, 'beacon')
    return m


def ntmofa():
    """國立台灣美術館：橫向舒展的米色三層量體，前方一座方形玻璃大廳，屋頂與草坡相連"""
    m = Model('lm-ntmofa'); g = G('ntmofa'); a = g['ang']
    L, W = g['L'] * 0.88, g['W'] * 0.62
    body = rect(L, W, a)
    banded(m, body, body, 0, 18, 3, pane='pane', slab='stone')
    prism(m, rect(L + 2, W + 2, a), 18, 19.5, 'stone')
    for s in (-1, 1):
        p = rect(L * 0.2, W * 0.34, a, *at(a, s * L * 0.3, W * 0.44))
        prism(m, p, 0, 12, 'stone')
    gl = rect(34, 34, a, *at(a, 0, W / 2 + 12))
    prism(m, gl, 0, 24, 'glass', top_role='frame')
    mullions(m, gl, gl, 0, 24, 6)
    return m


def baseball():
    """台中洲際棒球場：繞場一圈的看台，本壘後方內野看台最高，上面有鋼構遮陽棚，四周六支照明塔"""
    m = Model('lm-baseball'); a = math.radians(G('baseball')['ang'])
    N = 48
    def h(t):  # 本壘方向 a 最高，外野低
        c = math.cos(t - a)
        return 9 + 15 * max(0.0, c) ** 0.7
    inner, outer = [], []
    for i in range(N + 1):
        t = i / N * math.tau
        r0, r1 = 66, 92
        inner.append((r0 * math.cos(t), -r0 * math.sin(t), 2.0))
        outer.append((r1 * math.cos(t), -r1 * math.sin(t), h(t)))
    m.grid([inner, outer], 'stone')
    m.grid([outer, [(x, y, 0) for x, y, _ in outer]], 'white')
    roof = []
    for i in range(N + 1):
        t = i / N * math.tau
        if math.cos(t - a) < 0.35: continue
        roof.append(t)
    if roof:
        r_in = [(70 * math.cos(t), -70 * math.sin(t), h(t) + 7) for t in roof]
        r_out = [(93 * math.cos(t), -93 * math.sin(t), h(t) + 5) for t in roof]
        m.grid([r_in, r_out], 'frame')
        for t in roof[::3]:
            m.cyl((93 * math.cos(t), -93 * math.sin(t), h(t)), (93 * math.cos(t), -93 * math.sin(t), h(t) + 5), 0.5, 0.5, 4, 'frame', False)
    for k in range(6):
        t = a + math.radians(-150 + k * 60)
        x, y = 100 * math.cos(t), -100 * math.sin(t)
        m.cyl((x, y, 0), (x, y, 46), 1.0, 0.7, 6, 'frame')
        m.box((x, y, 47.5), (10, 1.2, 4), 'lamp')
    return m


def lihpao():
    """麗寶樂園天空之夢摩天輪：后里麗寶 Outlet 屋頂上，直徑約 80 公尺、最高點離地 126 公尺"""
    m = Model('lm-lihpao'); a = G('lihpao')['ang']
    prism(m, rect(90, 50, a), 0, 34, 'frame')
    banded(m, rect(90.5, 50.5, a), rect(90.5, 50.5, a), 2, 34, 4, pane='glass', slab='white')
    u = Vector((*axes(a)[0], 0))
    wheel(m, Vector((0, 0, 84)), u, 40.0, 32, 'white')
    return m


def gaomei():
    """高美濕地：紅白相間的八角形高美燈塔（34 公尺），旁邊海堤上一整排風力發電機"""
    m = Model('lm-gaomei')
    for k in range(8):
        z0, z1 = k * 4, k * 4 + 4
        r0, r1 = 4.2 - 0.25 * k, 4.2 - 0.25 * (k + 1)
        frustum(m, ngon(r0, 8), ngon(r1, 8), z0, z1, 'red' if k % 2 == 0 else 'white')
    prism(m, ngon(2.6, 8), 32, 32.8, 'frame')
    m.cyl((0, 0, 32.8), (0, 0, 34.6), 1.6, 1.6, 8, 'pane')
    m.sphere((0, 0, 34.6), 1.7, 1.7, 1.2, 'red', 8, 4, 2.0, 0, 1)
    prism(m, rect(12, 8, 0, 9, 0), 0, 4, 'white')
    for i in range(9):
        turbine(m, 60, -1000 + i * 240, face=180, spin=i * 0.7)
    return m


def daan():
    """大安溪鐵橋（舊山線花樑鋼橋）：紅磚橋墩上一跨跨的鋼桁架，2007 年起改成觀光鐵道"""
    m = Model('lm-daan')
    truss_bridge(m, G('daan'), 14.0, 7.5, 2.6, 9, 'frame', pier_role='brick', camel=0.0)
    return m


def shengxing():
    """勝興車站：舊山線最高點（402 公尺）的日式木造小站，黑瓦兩坡頂，站前一座木造門廊"""
    m = Model('lm-shengxing'); a = G('shengxing')['ang']
    prism(m, rect(18, 8, a), 0, 0.6, 'stone')
    prism(m, rect(17, 7, a), 0.6, 4.2, 'brick')
    gable(m, a, 17, 7, 4.2, 7.8, over=1.0)
    gable(m, a + 90, 5, 4, 3.6, 6.2, cx=at(a, 0, 5.5)[0], cy=at(a, 0, 5.5)[1], over=0.5)
    for s in (-1.8, 1.8):
        p = at(a, s, 7.2)
        m.cyl((*p, 0), (*p, 3.6), 0.18, 0.18, 6, 'brick', False)
    prism(m, rect(60, 4, a, *at(a, 0, -8)), 0, 0.9, 'stone')
    return m


def cape():
    """後龍好望角：海邊山丘上一整排白色大風車，加一座白色觀景台"""
    m = Model('lm-cape')
    for i in range(7):
        turbine(m, 30 * math.sin(i), -720 + i * 240, H=68, B=36, face=180, spin=i * 1.1)
    prism(m, ngon(7, 12), 0, 6, 'white')
    m.cyl((0, 0, 6), (0, 0, 7), 8, 8, 16, 'rail')
    return m


# ---------------------------------------------------------------- 彰化
def buddha():
    """八卦山大佛：1961 年落成的黑色釋迦牟尼坐像，蓮花座連佛身約 22 公尺，面向彰化市區（西）"""
    m = Model('lm-buddha')
    m.cyl((0, 0, 0), (0, 0, 2.5), 11, 11, 20, 'stone')
    m.cyl((0, 0, 2.5), (0, 0, 5.5), 10, 9, 20, 'tile')
    m.sphere((-1.5, 0, 5.5), 8.5, 9.5, 4.5, 'tile', 16, 6, 2.0, 0, 1)
    m.sphere((0.5, 0, 10.5), 5.0, 6.2, 8.0, 'tile', 16, 8)
    m.sphere((-3.2, 0, 10), 2.4, 2.6, 2.0, 'tile', 8, 6)
    m.cyl((0, 0, 17.5), (0, 0, 18.5), 2.0, 2.0, 10, 'tile')
    m.sphere((0, 0, 20.6), 2.6, 2.6, 3.0, 'tile', 12, 8)
    m.sphere((0, 0, 23.4), 1.3, 1.3, 1.2, 'tile', 8, 6)
    return m


def lukang():
    """鹿港天后宮：三進的閩南廟宇，紅柱、紅磚牆、屋脊兩端翹起的燕尾，屋頂滿是剪黏"""
    m = Model('lm-lukang'); a = G('lukang')['ang']
    hall(m, a, -18, 22, 10, 5.5, 4.0)
    hall(m, a, 0, 20, 14, 6.5, 5.0)
    hall(m, a, 18, 22, 12, 6.0, 4.5)
    for s in (-1, 1):
        prism(m, rect(2, 46, a + 0, *at(a, s * 12, 0)), 0, 3.2, 'brick')
    return m


# ---------------------------------------------------------------- 南投、雲林
def jiji():
    """集集車站：1933 年的檜木站房，黑瓦廡殿頂，正面一座山牆門廊"""
    m = Model('lm-jiji'); a = G('jiji')['ang']
    prism(m, rect(19, 9, a, 0, -2), 0, 0.5, 'stone')
    prism(m, rect(17, 8, a, 0, -2), 0.5, 4.6, 'brick')
    hip_roof(m, rect(17, 8, a, 0, -2), rect(9, 1, a, 0, -2), 4.6, 9.0, eave=1.15)
    c = at(a, 0, -8)
    prism(m, rect(6, 4, a, *c), 0, 4.2, 'brick')
    gable(m, a + 90, 4, 6, 4.2, 7.0, cx=c[0], cy=c[1], over=0.6)
    prism(m, rect(70, 4, a, 0, 6), 0, 0.9, 'stone')
    return m


def cien():
    """日月潭慈恩塔：沙巴蘭山頂的九層八角塔（46 公尺），白牆、金黃色簷，頂上一支金色寶頂"""
    m = Model('lm-cien')
    prism(m, ngon(10, 8, rot=math.pi / 8), 0, 2, 'stone')
    z = 2.0
    for k in range(9):
        r = 6.2 - k * 0.32; h = 4.2
        prism(m, ngon(r, 8, rot=math.pi / 8), z, z + h - 0.9, 'white')
        frustum(m, ngon(r + 1.6, 8, rot=math.pi / 8), ngon(r - 0.2, 8, rot=math.pi / 8), z + h - 0.9, z + h, 'tile')
        m.poly([(x, y, z + h) for x, y in ngon(r - 0.2, 8, rot=math.pi / 8)], 'tile')
        z += h
    m.cyl((0, 0, z), (0, 0, z + 6), 1.0, 0.15, 8, 'gold')
    return m


def xiluo():
    """西螺大橋：跨濁水溪將近 2 公里的紅色鋼桁架橋（1953），31 跨華倫式桁架，遠東第一長橋"""
    m = Model('lm-xiluo')
    truss_bridge(m, G('xiluo'), 9.0, 9.0, 4.2, 31, 'red', pier_role='pier')
    return m


def beigang():
    """北港朝天宮：雲林媽祖信仰中心，三川殿、正殿、後殿層層升高，燕尾脊與彩色剪黏"""
    m = Model('lm-beigang'); a = G('beigang')['ang']
    hall(m, a, -28, 34, 12, 6.5, 5.0)
    hall(m, a, -6, 30, 18, 8.0, 6.0)
    hall(m, a, 18, 40, 14, 7.0, 5.0)
    c = at(a + 90, 18, 0)
    prism(m, rect(16, 10, a, *c), 12, 18, 'brick')
    swallow_roof(m, a, 16, 10, 18, 22, *c)
    for s in (-1, 1):
        prism(m, rect(2, 62, a, *at(a, s * 19, 0)), 0, 4, 'brick')
    return m


MODELS = ((tcnew, 'tcnew'), (cityhall, 'cityhall'), (luce, 'luce'), (ntmofa, 'ntmofa'), (baseball, 'baseball'),
          (lihpao, 'lihpao'), (gaomei, 'gaomei'), (daan, 'daan'), (shengxing, 'shengxing'), (cape, 'cape'),
          (buddha, 'buddha'), (lukang, 'lukang'), (jiji, 'jiji'), (cien, 'cien'), (xiluo, 'xiluo'), (beigang, 'beigang'))


def ll_of(key):
    g = GEO[key]
    return g['ll'] if 'll' in g else mid_ll(g)
