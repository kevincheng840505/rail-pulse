"""全台地標（第六批）：南部 17 處（嘉義、台南、高雄、屏東）。

座標、角色同 landmarks.py：原點是外框中心（地面；橋是兩端點的中點），x 東、y 南、z 上，公尺。
位置與外框取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），造型依公開照片簡化。
"""
import math
from mathutils import Vector
from lib import Model
from landmarks import prism, frustum, banded, mullions, local
from landmarks2 import rect, ngon, hip_roof, colonnade
from landmarks3 import axes, at, vault, gable, mid_ll
from landmarks4 import ends
from landmarks5 import wheel, truss_bridge

GEO = {
    'beimen': dict(ll=(120.454663, 23.487623), L=21.9, W=10.7, ang=-158.1),
    'npmsb': dict(ll=(120.292296, 23.473647), L=266.4, W=134.3, ang=125.2),
    'heels': dict(ll=(120.148773, 23.377807), ang=83.7),
    'tnam2': dict(ll=(120.201545, 22.990479), L=136.4, W=113.9, ang=161.2),
    'hayashi': dict(ll=(120.202529, 22.991730), L=24.4, W=23.0, ang=-101.6),
    'anping': dict(ll=(120.160918, 23.001541), L=97.3, W=89.8, ang=-69.4),
    'eternal': dict(ll=(120.158919, 22.987628), L=152.4, ang=125.0),
    'formosa': dict(ll=(120.302000, 22.631400)),
    'kec': dict(ll=(120.298403, 22.607822), L=224.5, W=139.5, ang=19.4),
    'pier2': dict(ll=(120.282800, 22.620300)),
    'dream': dict(ll=(120.307266, 22.594776), ang=19.8),
    'csc': dict(ll=(120.301964, 22.604924), ang=-70.2),
    'cijin': dict(ll=(120.265980, 22.613980)),
    'fgs': dict(ll=(120.442300, 22.756500)),
    'xiadan': dict(a=(120.426768, 22.662182), b=(120.441815, 22.660938)),
    'dapeng': dict(a=(120.458309, 22.446016), b=(120.452900, 22.450900)),
    'nmmba': dict(ll=(120.696867, 22.045864)),
}

# 駁二倉庫群（Overture 外框：中心、長、寬、角度）
PIER2 = [((120.282441, 22.620157), 72.2, 60.0, -26.4), ((120.284222, 22.620181), 69.6, 36.2, -26.8),
         ((120.281881, 22.621023), 71.9, 37.9, -25.8), ((120.284398, 22.620506), 67.4, 33.9, -26.3),
         ((120.283389, 22.620266), 71.7, 29.4, -27.5), ((120.283529, 22.620539), 69.9, 25.8, -27.2)]
# 佛陀紀念館各棟（Overture 外框）
FGS = dict(main=((120.440291, 22.757385), 122.9, 112.4, -22.3), buddha=((120.439222, 22.757789), 96.9, 76.2, 69.7),
           hall=((120.445432, 22.755627), 88.8, 75.6, -110.3),
           c1=((120.443193, 22.755888), 366.7, 45.9, -19.6), c2=((120.443631, 22.756707), 368.2, 43.3, -19.6))
# 海生館三棟館
NMMBA = [((120.696508, 22.047992), 144.9, 91.5, -169.1), ((120.696867, 22.045864), 110.4, 72.9, -166.9),
         ((120.696506, 22.046887), 89.4, 63.2, 26.2)]


def G(k): return GEO[k]


def ll_of(key):
    g = GEO[key]
    return g['ll'] if 'll' in g else mid_ll(g)


def L_(ll, key):
    """把另一個經緯度換成這個地標原點下的公尺座標"""
    lon0, lat0 = ll_of(key)
    return local(ll[0], ll[1], lon0, lat0)


# ---------------------------------------------------------------- 嘉義
def beimen():
    """阿里山林業鐵路北門車站：1912 年的檜木小站，黑瓦兩坡頂，木板外牆，站前月台停著小火車"""
    m = Model('lm-beimen'); g = G('beimen'); a = g['ang']
    prism(m, rect(g['L'], g['W'], a), 0, 0.6, 'stone')
    prism(m, rect(g['L'] - 1, g['W'] - 1, a), 0.6, 4.2, 'brick')
    gable(m, a, g['L'] - 1, g['W'] - 1, 4.2, 7.6, over=1.1)
    prism(m, rect(50, 4, a, *at(a, 0, g['W'] / 2 + 6)), 0, 0.9, 'stone')
    for k in range(3):
        m.box((*at(a, -12 + k * 8.5, g['W'] / 2 + 10.5), 1.7), (8, 2.4, 2.6), 'red', rot=None)
    return m


def npmsb():
    """故宮南院：建築取「水墨、織錦、書法」，三道彎曲的銀色量體像濃墨、飛白、渲染三筆，彼此交錯"""
    m = Model('lm-npmsb'); g = G('npmsb'); a = g['ang']
    L = g['L'] * 0.9
    for k, (off, w, h, amp) in enumerate(((-30, 26, 24, 18), (0, 18, 18, 24), (30, 22, 14, 14))):
        rows_out, rows_in = [], []
        N = 24
        top, bot = [], []
        for i in range(N + 1):
            s = -L / 2 + L * i / N
            t = off + amp * math.sin(s / L * math.pi * 1.6 + k)
            hz = h * (0.55 + 0.45 * math.sin(math.pi * i / N))
            top.append(((*at(a, s, t - w / 2), hz), (*at(a, s, t + w / 2), hz)))
        m.grid([[p[0] for p in top], [(x, y, 0) for (x, y, _), _q in top]], 'shell')
        m.grid([[(x, y, 0) for _p, (x, y, _) in top], [q for _p, q in top]], 'shell')
        m.grid([[q for _p, q in top], [p for p, _q in top]], 'shell')
        for i in range(2, N - 1, 2):
            p, q = top[i]
            m.grid([[(p[0], p[1], 1.5), (q[0], q[1], 1.5)], [(p[0], p[1], p[2] * 0.45), (q[0], q[1], q[2] * 0.45)]], 'glass')
    return m


def heels():
    """布袋高跟鞋教堂：藍色玻璃拼成的巨大高跟鞋（17 公尺高），鞋尖朝海、細跟立在後方"""
    m = Model('lm-heels'); a = G('heels')['ang']
    L = 25.0
    secs = []
    for i in range(13):
        f = i / 12  # 0 鞋尖 → 1 鞋跟
        s = -L / 2 + L * f
        sole = 11.5 * max(0.0, (f - 0.35) / 0.65) ** 1.6 + (0.0 if f > 0.05 else 0.4)
        upper = sole + (5.0 + 2.0 * f if f < 0.75 else 6.5 + 6.5 * (f - 0.75) / 0.25)
        half = 1.8 + 4.2 * math.sin(min(1.0, f * 1.6) * math.pi / 2) * (1 - 0.35 * max(0.0, f - 0.7) / 0.3)
        ring = []
        for j in range(12):
            t = j / 12 * math.tau
            ring.append((*at(a, s, half * math.cos(t)), sole + (upper - sole) * (0.5 + 0.5 * math.sin(t))))
        secs.append(ring + [ring[0]])  # 補上最後一段，環才會閉合
    m.grid(secs, 'glass', wrap=True)
    m.poly(list(reversed(secs[-1][:-1])), 'glass')
    hx = at(a, L / 2 - 1.2, 0)
    m.cyl((*hx, 0), (*hx, 11.5), 0.6, 1.6, 8, 'glass')
    return m


# ---------------------------------------------------------------- 台南
def tnam2():
    """台南市美術館二館：白色方塊錯落堆疊，最上面一整片五角形碎形格柵屋頂遮陽"""
    m = Model('lm-tnam2'); g = G('tnam2'); a = g['ang']
    for k, (s, t, w, d, z0, z1) in enumerate(((-20, -15, 60, 44, 0, 8), (18, 10, 56, 48, 0, 12), (-10, 18, 48, 36, 8, 16),
                                              (12, -18, 44, 34, 12, 20), (-22, 6, 36, 30, 16, 24))):
        p = rect(w, d, a + (k % 2) * 6, *at(a, s, t))
        banded(m, p, p, z0, z1, 2, pane='pane', slab='white')
        prism(m, p, z1 - 0.3, z1, 'white')
    for i in range(9):
        for j in range(7):
            s = -56 + i * 14 + (7 if j % 2 else 0); t = -42 + j * 14
            if abs(s) > 64: continue
            prism(m, ngon(6.4, 5, *at(a, s, t), rot=0.3 * (i + j)), 30, 30.6, 'white')
    for s in (-40, 0, 40):
        for t in (-30, 30):
            m.cyl((*at(a, s, t), 24), (*at(a, s, t), 30), 0.4, 0.4, 6, 'white', False)
    return m


def hayashi():
    """林百貨：1932 年的五層「台南銀座」百貨，轉角圓弧立面、裝飾藝術線條，屋頂上一座小神社"""
    m = Model('lm-hayashi'); g = G('hayashi'); a = g['ang']
    p = rect(g['L'], g['W'], a)
    banded(m, p, p, 0, 20, 5, pane='pane', slab='stone')
    prism(m, rect(g['L'] + 0.6, g['W'] + 0.6, a), 20, 21.2, 'stone')
    for k in range(5):
        m.cyl((*at(a, g['L'] / 2 - 0.2, -g['W'] / 2 + 0.2), k * 4 + 0.2), (*at(a, g['L'] / 2 - 0.2, -g['W'] / 2 + 0.2), k * 4 + 3.6), 2.4, 2.4, 10, 'pane')
    c = at(a, -5, 4)
    prism(m, rect(6, 4, a, *c), 21.2, 24, 'white')
    gable(m, a, 6, 4, 24, 26, cx=c[0], cy=c[1], over=0.6)
    t = at(a, 2, 4)
    for o in (-1.4, 1.4):
        m.cyl((*at(a, 2, 4 + o), 21.2), (*at(a, 2, 4 + o), 24), 0.18, 0.18, 6, 'red', False)
    m.box((*t, 24.1), (0.5, 4.2, 0.35), 'red', rot=None)
    return m


def anping():
    """安平古堡（熱蘭遮城）：荷蘭時代的紅磚城基分兩層平台，上面一座白色瞭望台與紅頂，旁邊殘存的古城牆"""
    m = Model('lm-anping'); g = G('anping'); a = g['ang']
    prism(m, rect(g['L'] * 0.8, g['W'] * 0.8, a), 0, 3.2, 'brick', top_role='stone')
    prism(m, rect(g['L'] * 0.48, g['W'] * 0.48, a), 3.2, 6.0, 'brick', top_role='stone')
    c = at(a, 4, 0)
    prism(m, rect(16, 10, a, *c), 6, 11, 'white')
    hip_roof(m, rect(16, 10, a, *c), rect(8, 1.5, a, *c), 11, 13.5, role='red', eave=1.1)
    t = at(a, -6, 0)
    m.cyl((*t, 6), (*t, 18), 2.8, 2.8, 12, 'white')
    m.cyl((*t, 18), (*t, 19), 3.4, 3.4, 12, 'frame')
    frustum(m, ngon(3.4, 12, *t), ngon(0.2, 12, *t), 19, 22.5, 'red')
    m.cyl((*t, 22.5), (*t, 24), 0.08, 0.08, 4, 'spire')
    w = at(a, 0, g['W'] * 0.45)
    prism(m, rect(40, 2.2, a, *w), 0, 6.5, 'brick')
    return m


def eternal():
    """億載金城（二鯤鯓砲台）：1876 年的西式稜堡，四角突出的菱形堡壘、紅磚城牆、外圍一圈護城河"""
    m = Model('lm-eternal'); g = G('eternal'); a = g['ang']
    S = g['L'] * 0.62 / 2
    star = []
    for k in range(4):
        t = math.radians(a) + k * math.pi / 2
        u = (math.cos(t), -math.sin(t)); v = (-u[1], u[0])
        c = (u[0] * S, u[1] * S)
        # 每一面：中段內凹，角上伸出稜堡
        for (ps, pt) in ((-1.0, 0.0), (-0.45, -0.35), (-0.35, 0.18), (0.35, 0.18), (0.45, -0.35)):
            star.append((c[0] * (1 + pt * 0.0) + v[0] * ps * S + u[0] * pt * S, c[1] + v[1] * ps * S + u[1] * pt * S))
    prism(m, star, 0, 5, 'brick', top_role='tile')
    inner = [(x * 0.78, y * 0.78) for x, y in star]
    prism(m, inner, 0, 5.3, 'tile')
    gate = at(a, S * 1.02, 0)
    prism(m, rect(4, 10, a, *gate), 0, 7, 'brick')
    for k in range(4):
        t = math.radians(a + 45 + k * 90)
        x, y = S * 1.25 * math.cos(t), -S * 1.25 * math.sin(t)
        m.cyl((x, y, 5.3), (x + 2.5 * math.cos(t), y - 2.5 * math.sin(t), 6.3), 0.35, 0.3, 6, 'frame')
    return m


# ---------------------------------------------------------------- 高雄
def formosa():
    """捷運美麗島站：圓環四角的玻璃出入口（高松伸設計，像合十的雙手），地底下就是光之穹頂"""
    m = Model('lm-formosa')
    for k in range(4):
        t = math.radians(45 + k * 90)
        cx, cy = 62 * math.cos(t), -62 * math.sin(t)
        a = math.degrees(t) + 90
        for s in (-1, 1):
            rows = []
            for i in range(7):
                z = 9.5 * i / 6
                w = 7 * (1 - (i / 6) ** 1.5) + 0.3
                lean = s * (4.2 * (1 - i / 6))
                rows.append([(*at(a, -w, lean, cx, cy), z), (*at(a, w, lean, cx, cy), z)])
            if s > 0: rows = [list(reversed(r)) for r in rows]
            m.grid(rows, 'glass')
        prism(m, rect(14, 9, a, cx, cy), 0, 0.5, 'stone')
    m.cyl((0, 0, 0), (0, 0, 0.6), 34, 34, 32, 'deck')
    return m


def kec():
    """高雄展覽館：面向港灣的玻璃大廳，上方一整片白色波浪大屋頂往外延伸，像海浪"""
    m = Model('lm-kec'); g = G('kec'); a = g['ang']
    L, W = g['L'] * 0.92, g['W'] * 0.8
    body = rect(L, W, a)
    banded(m, body, body, 0, 18, 3, pane='glass', slab='frame')
    rows = []
    for i in range(25):
        s = -L / 2 - 10 + (L + 20) * i / 24
        row = []
        for j in range(9):
            t = -W / 2 - 18 + (W + 24) * j / 8
            z = 22 + 5 * math.sin(s / L * math.tau * 1.5) + 3 * math.cos(t / W * math.pi)
            row.append((*at(a, s, t), z))
        rows.append(row)
    m.grid(rows, 'shell')
    m.grid([list(reversed(r)) for r in rows], 'white')
    for s in range(-int(L / 2), int(L / 2) + 1, 30):
        m.cyl((*at(a, s, -W / 2 - 14), 0), (*at(a, s, -W / 2 - 14), 20), 0.6, 0.6, 6, 'white', False)
    return m


def pier2():
    """駁二藝術特區：港邊一排排老倉庫，紅磚牆、灰色兩坡鐵皮屋頂，牆上大幅彩繪"""
    m = Model('lm-pier2')
    for ll, L, W, a in PIER2:
        cx, cy = L_(ll, 'pier2')
        n = max(1, int(W / 18))
        for k in range(n):
            t = -W / 2 + W * (k + 0.5) / n
            c = at(a, 0, t, cx, cy)
            prism(m, rect(L, W / n - 0.4, a, *c), 0, 7, 'brick')
            gable(m, a, L, W / n - 0.4, 7, 10, cx=c[0], cy=c[1], over=0.4)
    return m


def dream():
    """夢時代購物中心頂樓摩天輪：商場屋頂上的摩天輪，直徑 50 公尺，最高點離地 102 公尺"""
    m = Model('lm-dream'); a = G('dream')['ang']
    prism(m, rect(34, 20, a), 0, 42, 'frame')
    u = Vector((*axes(a)[0], 0))
    wheel(m, Vector((0, 0, 72)), u, 26.0, 28, 'red')
    return m


def csc():
    """中鋼集團總部大樓：四座方塔以 2×2 排列，每八層一圈白色鋼構環帶把塔綁在一起，像堆疊的鋼材"""
    m = Model('lm-csc'); a = G('csc')['ang']
    for i, (s, t, h) in enumerate(((-12, -12, 136), (12, -12, 128), (-12, 12, 120), (12, 12, 132))):
        p = rect(20, 20, a, *at(a, s, t))
        banded(m, p, p, 0, h, int(h / 4.2))
        prism(m, rect(21, 21, a, *at(a, s, t)), h, h + 1.5, 'frame')
    for k in range(1, 16):
        z = k * 8.4
        prism(m, rect(46, 46, a), z, z + 1.4, 'white')
    return m


def cijin():
    """旗津燈塔（高雄燈塔）：旗後山頂的白色八角燈塔（11 公尺），底下是白色巴洛克式的塔基建築"""
    m = Model('lm-cijin')
    prism(m, rect(16, 10, 0, 0, 4), 0, 5, 'white')
    hip_roof(m, rect(16, 10, 0, 0, 4), rect(8, 2, 0, 0, 4), 5, 7, role='red', eave=1.05)
    prism(m, ngon(3.0, 8, rot=math.pi / 8), 0, 11, 'white')
    prism(m, ngon(3.5, 8, rot=math.pi / 8), 11, 11.6, 'frame')
    m.cyl((0, 0, 11.6), (0, 0, 13.4), 1.7, 1.7, 10, 'pane')
    m.sphere((0, 0, 13.4), 1.8, 1.8, 1.2, 'frame', 10, 4, 2.0, 0, 1)
    return m


def fgs():
    """佛光山佛陀紀念館：最西端佛光樓上一尊 108 公尺（連基座）的銅色坐佛；前面本館上方是印度式塔頂；
    成佛大道兩側八座七層方塔，東端是禮敬大廳"""
    m = Model('lm-fgs')
    (bl, bL, bW, ba) = FGS['buddha']; bc = L_(bl, 'fgs')
    p = rect(bL * 0.8, bW * 0.8, ba, *bc)
    banded(m, p, p, 0, 45, 5, pane='pane', slab='stone')
    # 坐佛（朝東）
    bx, by = bc
    z0 = 45
    m.cyl((bx, by, z0), (bx, by, z0 + 6), 28, 26, 24, 'gold')
    m.sphere((bx - 3, by, z0 + 6), 24, 26, 11, 'tile', 18, 6, 2.0, 0, 1)
    m.sphere((bx + 1, by, z0 + 18), 13, 16, 22, 'tile', 18, 8)
    m.sphere((bx + 2, by, z0 + 44), 6.5, 6.5, 7.5, 'tile', 14, 8)
    m.sphere((bx + 2, by, z0 + 51.5), 3.0, 3.0, 2.8, 'tile', 10, 6)
    (ml, mL, mW, ma) = FGS['main']; mc = L_(ml, 'fgs')
    p = rect(mL * 0.8, mW * 0.8, ma, *mc)
    banded(m, p, p, 0, 24, 3, pane='pane', slab='stone')
    m.sphere((*mc, 24), 26, 26, 22, 'stone', 18, 8, 2.0, 0, 1)
    m.cyl((*mc, 45), (*mc, 58), 3, 0.3, 10, 'gold')
    (hl, hL, hW, ha) = FGS['hall']; hc = L_(hl, 'fgs')
    p = rect(hL * 0.8, hW * 0.8, ha, *hc)
    banded(m, p, p, 0, 16, 2, pane='pane', slab='stone')
    hip_roof(m, p, rect(hL * 0.4, 3, ha, *hc), 16, 24, eave=1.06)
    for key in ('c1', 'c2'):
        (cl, cL, cW, ca) = FGS[key]; cc = L_(cl, 'fgs')
        prism(m, rect(cL * 0.9, cW * 0.5, ca, *cc), 0, 6, 'stone')
        for s in (-120, -40, 40, 120):
            pc = at(ca, s, 0, *cc)
            z = 6.0
            for k in range(7):
                r = 7.5 - k * 0.55
                prism(m, rect(r * 2, r * 2, ca, *pc), z, z + 3.6, 'white')
                hip_roof(m, rect(r * 2, r * 2, ca, *pc), rect(r * 1.2, r * 1.2, ca, *pc), z + 3.6, z + 4.6, eave=1.18, ez=0.3)
                z += 4.6
            m.cyl((*pc, z), (*pc, z + 5), 0.8, 0.1, 8, 'gold')
    return m


# ---------------------------------------------------------------- 屏東
def xiadan():
    """下淡水溪鐵橋（高屏舊鐵橋，1914）：1526 公尺、24 跨的駝背式鋼桁架，曾是亞洲最長的鐵橋，中段幾跨已沖毀"""
    m = Model('lm-xiadan')
    truss_bridge(m, G('xiadan'), 10.0, 11.0, 3.2, 24, 'frame', pier_role='pier', camel=0.35)
    return m


def dapeng():
    """大鵬灣跨海大橋：橫跨潟湖口的斜張橋，一支斜斜的白色橋塔，扇形鋼纜拉住彎曲的橋面"""
    m = Model('lm-dapeng'); g = G('dapeng')
    A, B, u, n, half = ends(g)
    Z, HW = 9.0, 7.0
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    m.grid([[P(-half, -HW, Z), P(half, -HW, Z)], [P(-half, HW, Z), P(half, HW, Z)]], 'deck')
    m.grid([[P(-half, HW, Z - 1.6), P(half, HW, Z - 1.6)], [P(-half, -HW, Z - 1.6), P(half, -HW, Z - 1.6)]], 'shell')
    for s in range(int(-half) + 25, int(half), 50):
        if abs(s - (-half * 0.25)) < 60: continue
        m.box(P(s, 0, Z / 2 - 1), (3, 6, Z), 'pier')
    base = P(-half * 0.25, 0, 0); top = P(-half * 0.25 - 18, 0, 78)
    m.cyl(base, top, 2.6, 1.2, 10, 'white')
    for k in range(14):
        z = 78 - k * 3.2
        tp = Vector(base).lerp(Vector(top), z / 78)
        for side in (-1, 1):
            s = -half * 0.25 + side * (25 + k * 13)
            m.cyl(tuple(tp), P(s, 0, Z), 0.12, 0.12, 4, 'cable', False)
    return m


def nmmba():
    """國立海洋生物博物館：墾丁車城海邊的三座展館，藍色波浪屋頂像海浪與鯨背"""
    m = Model('lm-nmmba')
    for (ll, L, W, a) in NMMBA:
        c = L_(ll, 'nmmba')
        p = rect(L * 0.85, W * 0.75, a, *c)
        banded(m, p, p, 0, 10, 2, pane='glass', slab='white')
        vault(m, L * 0.9, W * 0.8, 9, 10, a, 'tile', nl=10, nw=8, cx=c[0], cy=c[1], k=0.7)
    return m


MODELS = ((beimen, 'beimen'), (npmsb, 'npmsb'), (heels, 'heels'), (tnam2, 'tnam2'), (hayashi, 'hayashi'),
          (anping, 'anping'), (eternal, 'eternal'), (formosa, 'formosa'), (kec, 'kec'), (pier2, 'pier2'),
          (dream, 'dream'), (csc, 'csc'), (cijin, 'cijin'), (fgs, 'fgs'), (xiadan, 'xiadan'), (dapeng, 'dapeng'),
          (nmmba, 'nmmba'))
