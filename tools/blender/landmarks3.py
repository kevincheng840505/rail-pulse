"""全台地標（第三批）：沿鐵道最常入鏡的車站、橋與北回歸線標誌。

跟 landmarks.py 一樣：原點是 OSM 建物外框的中心（地面；橋是橋面中點），x 往東、y 往南、z 往上，單位公尺。
外框、位置取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），高度與造型依公開資料與照片簡化。
"""
import math
from mathutils import Vector, Matrix
from lib import Model
from landmarks import prism, frustum, banded, mullions, local
from landmarks2 import rect, ngon, hip_roof, colonnade

GEO = {
    'tpe': dict(ll=(121.517114, 25.047717), L=157.5, W=127.3, ang=169.3),
    'tcg': dict(ll=(120.615812, 24.111489), L=358.0, W=96.1, ang=79.1),
    'tnn': dict(ll=(120.212597, 22.997151), L=50.6, W=38.0, ang=80.2),
    'khh': dict(ll=(120.302604, 22.639514), L=620.3, W=318.8, ang=-162.9),
    'nanshan': dict(ll=(121.56739, 25.034402), L=129.1, W=60.9, ang=-1.1),
    'klgport': dict(ll=(121.739318, 25.132753), L=198.6, W=56.2, ang=58.8),
    'klgtower': dict(ll=(121.74702, 25.13283)),
    'hln': dict(ll=(121.601248, 23.992445), L=87.6, W=18.5, ang=-114.3),
    'ttt': dict(ll=(121.123013, 22.793782), L=87.0, W=24.1, ang=83.2),
    'tocjy': dict(ll=(120.41646, 23.453391), L=28.3, W=28.2, ang=-176.3),
    'tochl': dict(ll=(121.357878, 23.465443), L=24.4, W=24.3, ang=-141.3),
    # 橋：兩端點（經緯度），原點取中點
    'kuandu': dict(a=(121.454999, 25.12426), b=(121.45948, 25.126837)),
    'longteng': dict(a=(120.772762, 24.358083), b=(120.774724, 24.360546)),
}


def G(k): return GEO[k]


def mid_ll(g):
    return ((g['a'][0] + g['b'][0]) / 2, (g['a'][1] + g['b'][1]) / 2)


def axes(ang):
    """長邊方向 u 與短邊方向 v（跟 rect 一樣：ang 是從東邊逆時針的角度，y 往南）"""
    a = math.radians(ang)
    u = (math.cos(a), -math.sin(a))
    return u, (-u[1], u[0])


def at(ang, s, t, cx=0.0, cy=0.0):
    u, v = axes(ang)
    return (cx + u[0] * s + v[0] * t, cy + u[1] * s + v[1] * t)


def vault(m, L, W, H, z0, ang, role, nl=10, nw=12, cx=0.0, cy=0.0, k=0.5):
    """沿長邊的筒形拱頂（車站月台大雨棚）：寬 W、拱高 H、從 z0 起，k 越小越扁平"""
    rows = []
    for i in range(nl + 1):
        s = -L / 2 + L * i / nl
        row = []
        for j in range(nw + 1):
            t = -W / 2 + W * j / nw
            z = z0 + H * max(0.0, 1 - (2 * t / W) ** 2) ** k
            row.append((*at(ang, s, t, cx, cy), z))
        rows.append(row)
    m.grid(rows, role)
    # 兩端山牆用玻璃
    for s in (-L / 2, L / 2):
        pts = [(*at(ang, s, -W / 2 + W * j / nw, cx, cy), z0 + H * max(0.0, 1 - (2 * (-W / 2 + W * j / nw) / W) ** 2) ** k) for j in range(nw + 1)]
        m.grid([[(p[0], p[1], z0) for p in pts], pts], 'glass')


def gable(m, ang, L, W, z0, z1, role='tile', cx=0.0, cy=0.0, over=1.0):
    """兩坡頂：屋脊沿長邊"""
    a = [at(ang, s * (L / 2 + over), t * (W / 2 + over), cx, cy) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    r0, r1 = at(ang, -L / 2 - over, 0, cx, cy), at(ang, L / 2 + over, 0, cx, cy)
    m.grid([[(*a[0], z0), (*a[1], z0)], [(*r0, z1), (*r1, z1)]], role)
    m.grid([[(*r0, z1), (*r1, z1)], [(*a[3], z0), (*a[2], z0)]], role)
    m.poly([(*a[0], z0), (*r0, z1), (*a[3], z0)], role)
    m.poly([(*a[2], z0), (*r1, z1), (*a[1], z0)], role)


def arch_blocks(m, p, q, z_spring, rise, thick, width, role, n=10):
    """兩點之間的半圓（扁）拱，用一塊塊方磚排出來"""
    P, Q = Vector((*p, 0)), Vector((*q, 0))
    d = Q - P; L = d.length; u = d / L
    ang = math.atan2(u.y, u.x)
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        a0, a1 = math.pi * t0, math.pi * t1
        x0, x1 = (1 - math.cos(a0)) / 2 * L, (1 - math.cos(a1)) / 2 * L
        z0, z1 = z_spring + math.sin(a0) * rise, z_spring + math.sin(a1) * rise
        c = P + u * ((x0 + x1) / 2)
        seg = math.hypot(x1 - x0, z1 - z0)
        tilt = math.atan2(z1 - z0, x1 - x0)
        R = Matrix.Rotation(ang, 3, 'Z') @ Matrix.Rotation(-tilt, 3, 'Y')
        m.box((c.x, c.y, (z0 + z1) / 2 + thick / 2), (seg + 0.3, width, thick), role, rot=R)


# ---------------------------------------------------------------- 車站
def taipei_station():
    """台北車站：四層高的方正站體，米白石材外牆與高窗，屋頂是兩層褐色琉璃瓦的宮殿式大屋頂（約 45 公尺）"""
    m = Model('lm-tpe'); g = G('tpe'); a = g['ang']
    L, W = g['L'] * 0.98, g['W'] * 0.98
    prism(m, rect(L, W, a), 0, 4, 'stone')
    body = rect(L - 4, W - 4, a)
    banded(m, body, body, 4, 26, 4, pane='pane', slab='white')
    prism(m, rect(L - 2, W - 2, a), 26, 28, 'white')
    hip_roof(m, rect(L - 2, W - 2, a), rect(L * 0.62, W * 0.42, a), 28, 36, eave=1.04)
    top = rect(L * 0.5, W * 0.32, a)
    prism(m, top, 36, 40, 'white')
    hip_roof(m, top, rect(L * 0.36, 2.0, a), 40, 46, eave=1.1)
    return m


def taichung_hsr():
    """高鐵台中站：高架月台上一座長約 340 公尺的白色筒形大雨棚，底下是玻璃帷幕的車站大廳"""
    m = Model('lm-tcg'); g = G('tcg'); a = g['ang']
    L, W = g['L'] * 0.95, g['W'] * 0.95
    prism(m, rect(L * 0.42, W * 1.05, a), 0, 11, 'glass')
    mullions(m, rect(L * 0.42, W * 1.05, a), rect(L * 0.42, W * 1.05, a), 0, 11, 8)
    prism(m, rect(L, W * 0.7, a), 11, 13, 'pier')
    for s in range(-5, 6):
        for t in (-1, 1):
            x, y = at(a, s * L / 11.5, t * W * 0.3)
            m.cyl((x, y, 0), (x, y, 11), 1.4, 1.4, 8, 'pier')
    vault(m, L, W, 13, 13, a, 'shell', nl=14, nw=14, k=0.55)
    # 雨棚上的天窗條
    for t in (-0.18, 0.18):
        rows = []
        for i in range(15):
            s = -L / 2 + L * i / 14
            z = 13 + 13 * max(0.0, 1 - (2 * t) ** 2) ** 0.55 + 0.15
            rows.append([(*at(a, s, t * W - 2.5), z), (*at(a, s, t * W + 2.5), z)])
        m.grid(rows, 'glass')
    return m


def tainan_station():
    """台南車站：兩層白色西式站房（1936），一樓連拱窗，中央量體較高，平屋頂女兒牆"""
    m = Model('lm-tnn'); g = G('tnn'); a = g['ang']
    L, W = g['L'], g['W']
    wing = rect(L, W * 0.62, a)
    prism(m, wing, 0, 1.2, 'stone')
    banded(m, wing, wing, 1.2, 12, 2, pane='pane', slab='white')
    prism(m, wing, 12, 13.2, 'white')
    core = rect(L * 0.38, W, a)
    banded(m, core, core, 0, 15, 2, pane='pane', slab='white')
    prism(m, core, 15, 16.6, 'white')
    prism(m, rect(L * 0.3, W * 0.85, a), 16.6, 17.4, 'frame')
    # 正面一排拱窗的壁柱
    for s in range(-7, 8):
        for t in (-1, 1):
            x, y = at(a, s * L / 15.5, t * W * 0.31)
            m.box((x, y, 6.5), (0.9, 0.9, 11), 'white', rot=Matrix.Rotation(math.radians(-a), 3, 'Z'))
    return m


def kaohsiung_station():
    """高雄車站（地下化新站）：一大片綠色波浪屋頂，細柱撐起，底下是玻璃大廳"""
    m = Model('lm-khh'); g = G('khh'); a = g['ang']
    L, W = 300.0, 120.0
    prism(m, rect(L * 0.45, W * 0.55, a), 0, 9, 'glass')
    mullions(m, rect(L * 0.45, W * 0.55, a), rect(L * 0.45, W * 0.55, a), 0, 9, 10)
    nl, nw = 30, 12
    zf = lambda s, t: 16 + 4 * math.sin(s / L * math.tau * 1.5) * math.cos(t / W * math.pi) + 3 * (1 - (2 * t / W) ** 2)
    top = [[(*at(a, -L / 2 + L * i / nl, -W / 2 + W * j / nw), zf(-L / 2 + L * i / nl, -W / 2 + W * j / nw)) for j in range(nw + 1)] for i in range(nl + 1)]
    m.grid(top, 'tile')
    bot = [[(p[0], p[1], p[2] - 0.8) for p in reversed(r)] for r in top]
    m.grid(bot, 'shell')
    for i in range(2, nl - 1, 3):
        for j in (2, 6, 10):
            s, t = -L / 2 + L * i / nl, -W / 2 + W * j / nw
            x, y = at(a, s, t)
            m.cyl((x, y, 0), (x, y, zf(s, t) - 0.8), 0.6, 0.6, 8, 'frame')
    return m


def hualien_station():
    """花蓮車站：白色站房，屋頂像中央山脈一樣一座座尖峰"""
    m = Model('lm-hln'); g = G('hln'); a = g['ang']
    L, W = g['L'], g['W'] * 1.2
    body = rect(L, W, a)
    prism(m, body, 0, 1, 'stone')
    banded(m, body, body, 1, 10, 2, pane='glass', slab='white')
    n = 6
    for i in range(n):
        s0, s1 = -L / 2 + L * i / n, -L / 2 + L * (i + 1) / n
        h = 18 + 5 * math.sin(i * 1.7)
        c = [at(a, s0, -W / 2 - 1), at(a, s1, -W / 2 - 1), at(a, s1, W / 2 + 1), at(a, s0, W / 2 + 1)]
        pk = at(a, (s0 + s1) / 2, 0)
        for k in range(4):
            m.poly([(*c[k], 10), (*c[(k + 1) % 4], 10), (*pk, h)], 'shell')
    return m


def taitung_station():
    """台東車站：白牆站房，深灰色大斜屋頂，中央入口量體較高"""
    m = Model('lm-ttt'); g = G('ttt'); a = g['ang']
    L, W = g['L'], g['W']
    prism(m, rect(L, W, a), 0, 7, 'white')
    banded(m, rect(L * 0.98, W * 0.98, a), rect(L * 0.98, W * 0.98, a), 1, 7, 1, pane='pane', slab='white')
    gable(m, a + 90, W, L, 7, 13, over=1.5)
    core = rect(L * 0.3, W * 1.3, a)
    prism(m, core, 0, 10, 'white')
    gable(m, a + 90, W * 1.3, L * 0.3, 10, 19, over=1.5)
    return m


# ---------------------------------------------------------------- 橋
def kuandu():
    """關渡大橋：紅色鋼拱橋，主跨 165 公尺、兩側各接 44 公尺的半拱，拱頂離橋面約 44 公尺"""
    m = Model('lm-kuandu'); g = G('kuandu')
    lon0, lat0 = mid_ll(g)
    A, B = Vector((*local(*g['a'], lon0, lat0), 0)), Vector((*local(*g['b'], lon0, lat0), 0))
    u = (B - A).normalized(); n = Vector((-u.y, u.x, 0))
    half = (B - A).length / 2
    Z, HW = 12.0, 11.0  # 橋面高度、半寬
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    # 橋面箱梁與欄杆
    m.grid([[P(-half, -HW, Z), P(half, -HW, Z)], [P(-half, HW, Z), P(half, HW, Z)]], 'deck')
    m.grid([[P(-half, HW, Z - 2.5), P(half, HW, Z - 2.5)], [P(-half, -HW, Z - 2.5), P(half, -HW, Z - 2.5)]], 'pier')
    for o in (-HW, HW):
        m.grid([[P(-half, o, Z - 2.5), P(half, o, Z - 2.5)], [P(-half, o, Z + 1.1), P(half, o, Z + 1.1)]], 'rail')
    # 拱肋：主拱 + 兩側半拱（連續拱），兩片肋之間有橫撐
    S, R = 82.5, 44.0
    def zarch(s):
        if abs(s) <= S: return Z + R * (1 - (s / S) ** 2)
        if abs(s) <= S + 44: return Z - 14 * ((abs(s) - S) / 44) ** 1.3
        return None
    for o in (-HW + 1, HW - 1):
        path = [P(s, o, zarch(s)) for s in [x * 4.0 for x in range(int(-(S + 44) / 4), int((S + 44) / 4) + 1)]]
        m.ring_tube(path, 1.4, 8, 'red')
        for s in range(-80, 81, 10):
            m.cyl(P(s, o, Z), P(s, o, zarch(s)), 0.15, 0.15, 4, 'cable', False)
    for s in range(-60, 61, 20):
        m.cyl(P(s, -HW + 1, zarch(s)), P(s, HW - 1, zarch(s)), 0.8, 0.8, 6, 'red', False)
    # 引橋的橋墩
    for s in list(range(int(-half) + 20, int(-S - 44), 40)) + list(range(int(S + 44) + 20, int(half) - 10, 40)) + [-(S + 44), S + 44]:
        m.box(P(s, 0, (Z - 2.5 - 6) / 2 + 3), (4, HW * 1.6, Z - 2.5 + 6), 'pier', rot=Matrix.Rotation(math.atan2(u.y, u.x), 3, 'Z'))
    return m


def longteng():
    """龍騰斷橋：舊山線魚藤坪橋的紅磚橋墩遺跡（1935 年地震震毀），一排高低不一的磚墩，兩端還留著殘拱"""
    m = Model('lm-longteng'); g = G('longteng')
    lon0, lat0 = mid_ll(g)
    A, B = Vector((*local(*g['a'], lon0, lat0), 0)), Vector((*local(*g['b'], lon0, lat0), 0))
    u = (B - A).normalized(); n = Vector((-u.y, u.x, 0))
    off = n * -28  # 現在的鐵道在旁邊，遺跡往西北側移開
    L = (B - A).length
    rot = Matrix.Rotation(math.atan2(u.y, u.x), 3, 'Z')
    hs = [16, 24, 30, 31, 27, 20, 12]
    xs = [-L / 2 + L * (i + 0.5) / len(hs) for i in range(len(hs))]
    for x, h in zip(xs, hs):
        c = u * x + off
        # 往下多埋 15 m，地形起伏時不會懸空
        m.box((c.x, c.y, (h - 15) / 2), (5.5, 8.0, h + 15), 'brick', rot=rot)
        m.box((c.x, c.y, h + 0.5), (6.2, 8.6, 1.0), 'brick', rot=rot)
    # 殘存的拱：頭兩跨、最後一跨
    for i in (0, 1, len(hs) - 2):
        p = u * (xs[i] + 2.75) + off; q = u * (xs[i + 1] - 2.75) + off
        z = min(hs[i], hs[i + 1]) - (xs[i + 1] - xs[i] - 5.5) / 2 - 1
        arch_blocks(m, (p.x, p.y), (q.x, q.y), z, (xs[i + 1] - xs[i] - 5.5) / 2, 1.6, 6.0, 'brick', 12)
    return m


# ---------------------------------------------------------------- 高樓、港口
def nanshan():
    """南山廣場：272 公尺，塔身中段微收、頂部像兩手往外張開；底下是商場裙樓"""
    m = Model('lm-nanshan'); g = G('nanshan'); a = g['ang']
    pod = rect(g['L'], g['W'], a)
    banded(m, pod, pod, 0, 24, 4, pane='glass', slab='frame')
    p0, p1, p2 = rect(56, 44, a), rect(46, 38, a), rect(58, 46, a)
    banded(m, p0, p1, 24, 190, 40)
    banded(m, p1, p2, 190, 258, 16)
    mullions(m, p0, p1, 24, 190, 6)
    prism(m, p2, 258, 262, 'frame')
    frustum(m, p2, rect(62, 50, a), 262, 272, 'glass')
    m.cyl((0, 0, 272), (0, 0, 280), 0.5, 0.2, 6, 'spire')
    m.sphere((0, 0, 280), 0.7, 0.7, 0.7, 'beacon', 8, 4)
    return m


def keelung_port():
    """基隆港西岸旅運大樓（含城際轉運站）：沿港邊的長條建築，玻璃帷幕加白色水平板，屋頂一道弧形白殼"""
    m = Model('lm-klgport'); g = G('klgport'); a = g['ang']
    body = rect(g['L'], g['W'] * 0.9, a)
    banded(m, body, body, 0, 22, 5, pane='glass', slab='white')
    mullions(m, body, body, 0, 22, 10)
    vault(m, g['L'] * 0.85, g['W'] * 0.8, 7, 22, a, 'shell', nl=12, nw=10, k=0.35)
    return m


def keelung_tower():
    """基隆塔：中正公園山坡上的鋼構觀景塔（約 30 公尺），頂上玻璃觀景台，外圍一圈螺旋樓梯"""
    m = Model('lm-klgtower')
    for x, y in ((-5, -5), (5, -5), (5, 5), (-5, 5)):
        m.cyl((x, y, -10), (x * 0.7, y * 0.7, 26), 0.5, 0.4, 6, 'frame')
    for z in range(0, 26, 6):
        m.box((0, 0, z), (10.5 - z * 0.12, 10.5 - z * 0.12, 0.4), 'frame')
    path = [(math.cos(t) * 8, math.sin(t) * 8, t / math.tau * 7) for t in [i * 0.3 for i in range(0, 80)]]
    m.ring_tube(path, 0.6, 6, 'rail')
    prism(m, ngon(6.5, 8), 26, 30, 'glass')
    prism(m, ngon(7.2, 8), 30, 30.8, 'frame')
    m.cyl((0, 0, 30.8), (0, 0, 34), 0.3, 0.1, 6, 'spire')
    return m


# ---------------------------------------------------------------- 北回歸線
def tropic_chiayi():
    """北回歸線太陽館（嘉義水上）：白色高塔中間一道垂直細縫，夏至正午陽光從縫中直射；底座方形台基"""
    m = Model('lm-tocjy'); g = G('tocjy'); a = g['ang']
    prism(m, rect(g['L'], g['W'], a), 0, 2.5, 'stone')
    u, v = axes(a)
    for sgn in (-1, 1):
        c = at(a, sgn * 3.6, 0)
        prism(m, rect(5.4, 12, a, *c), 2.5, 40, 'white')
    prism(m, rect(13, 13, a), 40, 41.5, 'white')
    m.sphere((0, 0, 44), 2.4, 2.4, 2.4, 'gold', 12, 8)
    return m


def tropic_hualien():
    """北回歸線標誌（花蓮瑞穗舞鶴）：白色細長的方尖碑，中段一道縫，頂上一顆圓球"""
    m = Model('lm-tochl'); g = G('tochl'); a = g['ang']
    prism(m, rect(14, 14, a), 0, 1.5, 'stone')
    for sgn in (-1, 1):
        c = at(a, sgn * 1.4, 0)
        frustum(m, rect(2.2, 5, a, *c), rect(1.4, 3.6, a, *c), 1.5, 21, 'white')
    m.sphere((0, 0, 22.6), 1.6, 1.6, 1.6, 'white', 12, 8)
    return m


MODELS = ((taipei_station, 'tpe'), (taichung_hsr, 'tcg'), (tainan_station, 'tnn'), (kaohsiung_station, 'khh'),
          (hualien_station, 'hln'), (taitung_station, 'ttt'), (kuandu, 'kuandu'), (longteng, 'longteng'),
          (nanshan, 'nanshan'), (keelung_port, 'klgport'), (keelung_tower, 'klgtower'),
          (tropic_chiayi, 'tocjy'), (tropic_hualien, 'tochl'))


def ll_of(key):
    g = GEO[key]
    return g['ll'] if 'll' in g else mid_ll(g)


def region(ll):
    """第三批以後的地標依地區分包（models/lm-n、lm-c、lm-s、lm-e），網站只下載鏡頭附近那一包；外島另成 lm-i"""
    lon, lat = ll
    if lon < 120.0: return 'i'  # 外島：澎湖、金門、馬祖
    if lon > 121.0 and lat < 24.0 or lon > 121.45 and lat < 24.65: return 'e'
    if lat >= 24.62: return 'n'
    if lat >= 23.55: return 'c'
    return 's'


def build_region(pack, r, modules):
    for mod in modules:
        for fn, key in mod.MODELS:
            if region(mod.ll_of(key)) == r: pack.add(fn())
