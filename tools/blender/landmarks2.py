"""全台地標（第二批）：台北、台中、彰化、台南、高雄、屏東各地一眼認得的建築。

跟 landmarks.py 一樣：原點是 OSM 建物外框的中心（地面），x 往東、y 往南、z 往上，單位公尺。
外框、方位取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），高度與造型依公開資料與照片簡化。
新角色：red 紅柱紅牆、tile 屋瓦（各地標顏色不同，網站上色）、white 白色石材、brick 紅磚、gold 金黃牆面、stone 灰色石基
"""
import math
from mathutils import Vector
from lib import Model
from landmarks import prism, frustum, banded, mullions, local

GEO = {
    'shinkong': dict(ll=(121.515312, 25.045964), L=84.7, W=40.2, ang=-89.5, ring=[(-16.5, -37.3), (-16.8, -34.2), (-20.4, -34.1), (-19.7, 40.0), (20.4, 39.6), (19.8, -34.5), (16.1, -34.5), (14.7, -38.8), (6.8, -39.4), (4.8, -43.4), (-0.3, -44.9), (-5.2, -43.3), (-7.2, -39.2)]),
    'grand-main': dict(ll=(121.526278, 25.078592), L=109.6, W=73.9, ang=-21.7, ring=[(-27.8, -44.6), (-38.6, -51.2), (-40.6, -40.3), (-60.3, 3.8), (-27.6, 14.5), (-33.8, 30.1), (4.1, 45.4), (9.7, 30.1), (34.5, 39.8), (41.1, 44.5), (56.2, 0.1), (63.2, -10.6), (49.2, -14.1)]),
    'cks': dict(ll=(121.521781, 25.034655), L=147.2, W=123.9, ang=151.8, ring=[(87.6, -23.3), (-21.1, -81.5), (-41.0, -44.8), (-61.6, -55.8), (-80.6, -20.9), (-60.0, -9.8), (-80.2, 27.3), (28.5, 85.5)]),
    'sys': dict(ll=(121.560292, 25.04001), L=112.2, W=108.5, ang=88.1, ring=[(52.5, 55.0), (49.8, 45.0), (51.3, -0.1), (52.7, -43.8), (56.1, -53.6), (46.0, -50.9), (-42.5, -53.8), (-52.4, -57.1), (-49.7, -47.1), (-51.2, -2.6), (-52.7, 41.6), (-56.0, 51.5), (-45.9, 48.8), (-19.1, 49.7), (-16.8, 56.2), (11.9, 57.2), (15.9, 50.8), (42.6, 51.7)]),
    'pres': dict(ll=(121.511982, 25.039981), L=131.6, W=92.9, ang=84.0, ring=[(-51.3, 47.5), (-47.9, 54.6), (-43.4, 55.1), (-43.9, 60.5), (-33.8, 61.4), (-33.7, 59.5), (30.7, 67.0), (31.1, 61.7), (36.2, 62.1), (39.7, 59.3), (40.4, 54.2), (33.5, 50.6), (36.6, 14.4), (40.3, 14.7), (40.5, -5.2), (42.5, -10.7), (38.8, -11.0), (42.0, -47.3), (45.3, -47.0), (50.3, -51.7), (46.5, -58.2), (41.1, -58.7), (41.5, -62.7), (31.2, -63.8), (30.8, -59.7), (-19.9, -65.2), (-19.5, -69.2), (-30.4, -70.5), (-31.0, -65.0), (-35.2, -65.4), (-39.0, -62.8), (-39.6, -57.8), (-36.5, -54.5), (-32.2, -54.1), (-35.9, -18.3), (-38.5, -18.5), (-39.1, -12.7), (-37.4, -12.5), (-41.2, 7.3), (-38.6, 7.6), (-42.3, 44.2), (-46.8, 43.8)]),
    'arena': dict(ll=(121.5501, 25.050721), L=159.0, W=156.1, ang=81.8, ring=[(-67.9, -55.0), (-53.6, -41.9), (-62.6, -32.0), (-74.3, -8.2), (-76.3, 18.3), (-73.5, 31.4), (-60.9, 54.7), (-40.4, 71.8), (-28.1, 77.2), (-1.6, 80.7), (24.3, 74.2), (46.0, 58.7), (66.4, 33.8), (81.8, 0.1), (82.2, -50.4), (42.9, -50.6), (24.6, -68.2), (1.2, -78.1), (-11.4, -79.7), (-36.6, -76.2), (-58.8, -63.9)]),
    'opera': dict(ll=(120.640517, 24.162926), L=121.8, W=71.6, ang=-122.2, ring=[(2.0, -70.2), (-62.8, 32.4), (-2.0, 70.2), (62.8, -32.4)]),
    'tcold': dict(ll=(120.685266, 24.136915), L=58.0, W=14.7, ang=23.3, ring=[(23.7, -18.2), (-29.5, 4.7), (-23.6, 18.2), (29.5, -4.7)]),
    'roundhouse': dict(ll=(120.540099, 24.085886), L=87.5, W=44.7, ang=-168.9, ring=[(-20.8, -8.1), (-40.7, 15.3), (-30.0, 21.1), (-31.3, 23.9), (-22.0, 27.6), (-17.4, 19.7), (-3.0, 8.2), (16.5, 7.6), (25.0, 12.2), (23.6, 14.3), (29.0, 17.6), (44.3, -6.1), (26.0, -13.7), (6.8, -17.0), (6.9, -22.0), (-0.7, -22.1), (-19.3, -15.5), (-18.3, -13.5), (-22.4, -10.7)]),
    'wenchang': dict(ll=(120.202658, 22.997633), L=18.6, W=18.4, ang=-11.1, ring=[(10.9, -7.2), (-7.3, -10.8), (-10.9, 7.2), (7.3, 10.8)]),
    'haishen': dict(ll=(120.202567, 22.997477), L=19.1, W=16.6, ang=-9.3, ring=[(10.8, -6.6), (-8.1, -9.7), (-10.7, 6.6), (8.0, 9.7)]),
    'chimei': dict(ll=(120.226294, 22.934395), L=171.6, W=157.2, ang=178.0, ring=[(-66.0, -39.3), (-66.0, -29.3), (-53.1, -29.4), (-53.1, -22.8), (-67.9, -22.8), (-67.9, -0.7), (-53.0, -0.7), (-53.0, 6.2), (-65.9, 6.2), (-65.8, 16.2), (-63.2, 16.2), (-63.1, 55.7), (-65.7, 55.7), (-65.7, 65.3), (-55.6, 65.2), (-55.6, 61.7), (-20.5, 61.6), (-20.5, 69.9), (-5.1, 69.9), (-5.1, 61.5), (20.6, 61.4), (20.7, 71.4), (50.5, 71.3), (50.5, 60.9), (57.5, 60.9), (57.5, 53.5), (50.5, 53.5), (50.4, 47.2), (63.9, 47.2), (63.8, -1.1), (102.5, -1.2), (102.4, -25.5), (63.6, -25.4), (63.5, -41.1), (20.4, -41.0), (20.4, -56.3), (-15.6, -56.2), (-15.7, -79.4), (-56.5, -79.3), (-56.5, -88.6), (-66.2, -88.6), (-66.1, -78.7), (-63.5, -78.7), (-63.4, -39.3)]),
    'dragon': dict(ll=(120.292514, 22.680568), L=16.2, W=15.5, ang=-113.3, ring=[(4.5, -3.6), (3.2, -7.4), (-1.8, -7.9), (-3.8, -4.3), (-6.1, -5.3), (-8.1, -0.7), (-5.8, 0.3), (-7.0, 4.2), (-3.2, 7.4), (0.5, 5.7), (1.8, 7.9), (6.1, 5.3), (5.7, 1.3), (8.1, 0.7), (7.0, -4.2)]),
    'tiger': dict(ll=(120.292444, 22.680385), L=16.3, W=15.4, ang=30.7, ring=[(5.7, 1.3), (8.1, 0.7), (7.0, -4.2), (4.6, -3.6), (3.2, -7.4), (-1.8, -7.9), (-2.0, -5.4), (-6.1, -5.3), (-8.1, -0.7), (-5.8, 0.3), (-7.0, 4.1), (-3.2, 7.4), (0.5, 5.7), (1.8, 7.9), (6.1, 5.3)]),
    'weiwuying': dict(ll=(120.342396, 22.622918), L=223.3, W=158.3, ang=-19.6, ring=[(131.0, -36.6), (-79.4, -111.4), (-129.7, 36.2), (76.8, 112.2)]),
    'eluanbi': dict(ll=(120.852659, 21.902236), L=7.2, W=7.2, ang=-11.6, ring=[(3.6, 0.5), (0.2, -3.6), (-3.6, -0.1), (-0.9, 3.5)]),
}


def rect(L, W, ang=0.0, cx=0.0, cy=0.0):
    """長 L、寬 W 的長方形；ang 是長邊從東邊逆時針轉的角度（度，跟 OSM 外框一樣），輸出 y 往南"""
    a = math.radians(ang)
    u = (math.cos(a), -math.sin(a)); v = (-u[1], u[0])
    return [(cx + u[0] * s * L / 2 + v[0] * t * W / 2, cy + u[1] * s * L / 2 + v[1] * t * W / 2) for s, t in ((1, 1), (-1, 1), (-1, -1), (1, -1))]


def ngon(r, n, cx=0.0, cy=0.0, rot=0.0):
    return [(cx + r * math.cos(rot + i / n * math.tau), cy + r * math.sin(rot + i / n * math.tau)) for i in range(n)]


def hip_roof(m, pts0, pts1, z0, z1, role='tile', eave=1.2, ez=0.6):
    """中式屋頂：先一圈往外伸的簷，再往內收到屋脊"""
    cx = sum(p[0] for p in pts0) / len(pts0); cy = sum(p[1] for p in pts0) / len(pts0)
    out = [(cx + (x - cx) * eave, cy + (y - cy) * eave) for x, y in pts0]
    frustum(m, pts0, out, z0, z0 + ez, role)
    # 簷口微微上翹：中段往內收得快、上段慢
    mid = [(cx + (x - cx) * 0.62, cy + (y - cy) * 0.62) for x, y in pts1] if pts1 else None
    frustum(m, out, [(cx + (x - cx) * 0.75, cy + (y - cy) * 0.75) for x, y in out], z0 + ez, z0 + (z1 - z0) * 0.45, role)
    top = pts1 or [(cx, cy)] * len(pts0)
    frustum(m, [(cx + (x - cx) * 0.75, cy + (y - cy) * 0.75) for x, y in out], top, z0 + (z1 - z0) * 0.45, z1, role)
    if pts1: m.poly([(p[0], p[1], z1) for p in pts1], role)


def colonnade(m, pts, z0, z1, r, step, role='red'):
    """沿外框一圈柱子"""
    n = len(pts)
    for i in range(n):
        a, b = Vector(pts[i]), Vector(pts[(i + 1) % n])
        k = max(1, int((b - a).length / step))
        for j in range(k):
            p = a.lerp(b, j / k)
            m.cyl((p.x, p.y, z0), (p.x, p.y, z1), r, r, 8, role, False)


def G(k): return GEO[k]


# ---------------------------------------------------------------- 台北
def shinkong():
    """新光摩天大樓：244 公尺、51 層的扁長板狀大樓，古銅色玻璃，頂上一圈機房"""
    m = Model('lm-shinkong'); g = G('shinkong')
    P = rect(g['L'] * 0.92, g['W'] * 0.9, g['ang'])
    prism(m, rect(g['L'], g['W'], g['ang']), 0, 12, 'frame')
    banded(m, P, P, 12, 236, 50)
    mullions(m, P, P, 12, 236, 5)
    Q = rect(g['L'] * 0.7, g['W'] * 0.7, g['ang'])
    prism(m, Q, 236, 244, 'frame')
    for s in (-0.3, 0.3):
        a = math.radians(g['ang']); x, y = math.cos(a) * g['L'] * s, -math.sin(a) * g['L'] * s
        m.cyl((x, y, 244), (x, y, 252), 0.4, 0.2, 6, 'spire')
        m.sphere((x, y, 252), 0.6, 0.6, 0.6, 'beacon', 8, 4)
    return m


def grand():
    """圓山大飯店：紅柱金黃瓦的宮殿式大樓（約 87 公尺），兩層歇山頂"""
    m = Model('lm-grand'); g = G('grand-main')
    prism(m, g['ring'], 0, 9, 'white')
    a = g['ang']
    body = rect(96, 22, a)
    banded(m, body, body, 9, 62, 12, pane='pane', slab='red')
    colonnade(m, rect(100, 26, a), 9, 62, 0.9, 6)
    hip_roof(m, rect(100, 26, a), rect(84, 6, a), 62, 72, eave=1.12)
    top = rect(60, 16, a)
    prism(m, top, 72, 78, 'red')
    hip_roof(m, top, rect(48, 3, a), 78, 87, eave=1.18)
    return m


def cks():
    """中正紀念堂：三層白色台基，白牆、八角形藍色琉璃瓦屋頂（約 70 公尺）"""
    m = Model('lm-cks'); g = G('cks')
    rot = math.radians(28.0)
    sq = lambda w: [(x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot)) for x, y in rect(w, w)]
    prism(m, g['ring'], 0, 3, 'white')
    prism(m, sq(76), 3, 9, 'white'); prism(m, sq(70), 9, 15, 'white')
    prism(m, sq(52), 15, 44, 'white')
    for w, z in ((54, 30), (54, 40)):
        frustum(m, sq(w), sq(w), z, z + 0.8, 'frame')
    oc = lambda r: ngon(r, 8, rot=math.pi / 8 + rot)
    hip_roof(m, oc(31), oc(22), 44, 52, eave=1.1)
    prism(m, oc(22), 52, 56, 'white')
    hip_roof(m, oc(23), oc(2.5), 56, 69, eave=1.12)
    m.sphere((0, 0, 70), 1.6, 1.6, 2.0, 'gold', 8, 5)
    return m


def sys_memorial():
    """國父紀念館：近百公尺見方，一圈紅柱，金黃色琉璃瓦大屋頂（約 30 公尺）"""
    m = Model('lm-sys'); g = G('sys')
    a = g['ang'] - 90
    prism(m, rect(96, 96, a), 0, 2.5, 'white')
    prism(m, rect(80, 80, a), 2.5, 21, 'pane')
    colonnade(m, rect(88, 88, a), 2.5, 21, 1.0, 7)
    hip_roof(m, rect(88, 88, a), rect(46, 46, a), 21, 27, eave=1.12)
    hip_roof(m, rect(46, 46, a), rect(14, 14, a), 27, 32, eave=1.0, ez=0.3)
    return m


def presidential():
    """總統府：紅磚白色飾帶的五層巴洛克建築，正面（東側）中央一座 60 公尺高塔"""
    m = Model('lm-pres'); g = G('pres')
    R = g['ring']
    for k in range(5):
        z = k * 4.6
        prism(m, R, z, z + 3.8, 'brick'); prism(m, R, z + 3.8, z + 4.6, 'white')
    tx, ty = 38, 0.0
    T = rect(14, 14, 0, tx, ty)
    prism(m, T, 0, 40, 'brick')
    for z in (12, 24, 36): prism(m, rect(14.6, 14.6, 0, tx, ty), z, z + 1, 'white')
    prism(m, rect(11, 11, 0, tx, ty), 40, 50, 'white')
    prism(m, rect(8, 8, 0, tx, ty), 50, 56, 'brick')
    m.sphere((tx, ty, 56), 4.5, 4.5, 4, 'tile', 10, 5, 2.0, 0, 1)
    m.cyl((tx, ty, 59.5), (tx, ty, 62), 0.3, 0.1, 6, 'spire')
    return m


def arena():
    """台北小巨蛋：橢圓形量體，深色玻璃立面，白色弧形屋頂"""
    m = Model('lm-arena'); g = G('arena')
    R = g['ring']
    prism(m, R, 0, 22, 'glass')
    prism(m, [(x * 1.01, y * 1.01) for x, y in R], 22, 25, 'shell')
    m.sphere((0, 0, 25), 80, 79, 13, 'shell', 24, 6, 2.4, 0, 1)
    return m


# ---------------------------------------------------------------- 台中、彰化
def opera():
    """台中國家歌劇院：白色方盒子，牆上一個個曲面大洞（「美聲涵洞」）"""
    m = Model('lm-opera'); g = G('opera')
    a = g['ang']; L, W, H = 118, 70, 28
    prism(m, rect(L, W, a), 0, H, 'shell')
    ar = math.radians(a); u = Vector((math.cos(ar), -math.sin(ar), 0)); v = Vector((-u.y, u.x, 0))
    for side, along, half, n in ((v, u, W / 2, 5), (-v, u, W / 2, 5), (u, v, L / 2, 3), (-u, v, L / 2, 3)):
        span = (L if along is u else W) - 16
        for i in range(n):
            t = (i + 0.5) / n - 0.5
            c = side * (half + 0.2) + along * (t * span)
            zc = 10 + 6 * (i % 2)
            # 洞：深色半橢球貼在牆上
            rx = span / n * 0.46
            m.cyl(tuple(c - side * 0.6 + Vector((0, 0, zc))), tuple(c + side * 0.3 + Vector((0, 0, zc))), rx, rx, 16, 'glass', True, rz0=10, rz1=10)
    return m


def taichung_old():
    """台中舊火車站：紅磚白飾帶的兩層建築，中央鐘塔、深色尖屋頂"""
    m = Model('lm-tcold'); g = G('tcold')
    a = g['ang']
    B = rect(g['L'], g['W'], a)
    prism(m, B, 0, 4.2, 'brick'); prism(m, B, 4.2, 5, 'white'); prism(m, B, 5, 9, 'brick'); prism(m, B, 9, 9.8, 'white')
    hip_roof(m, B, rect(g['L'] - 8, 1.5, a), 9.8, 14, eave=1.04, ez=0.3)
    T = rect(8, 8, a)
    prism(m, T, 9.8, 19, 'brick'); prism(m, rect(8.6, 8.6, a), 19, 20, 'white')
    hip_roof(m, rect(8.6, 8.6, a), None, 20, 27, eave=1.04, ez=0.3)
    m.cyl((0, 0, 27), (0, 0, 29), 0.15, 0.05, 6, 'spire')
    return m


def roundhouse():
    """彰化扇形車庫：一排扇形展開的紅磚車庫（全台唯一還在用的扇形車庫）"""
    m = Model('lm-roundhouse'); g = G('roundhouse')
    prism(m, g['ring'], 0, 7.5, 'brick', top_role='tile')
    prism(m, g['ring'], 7.5, 8.2, 'tile')
    return m


# ---------------------------------------------------------------- 台南、高雄、屏東
def pavilion(m, cx, cy, ang, w):
    """赤崁樓的一座樓閣：石基、紅牆、兩層歇山頂"""
    S = lambda k: rect(w * k, w * k, ang, cx, cy)
    prism(m, S(1.0), 0, 4, 'stone')
    prism(m, S(0.74), 4, 11, 'red')
    colonnade(m, S(0.84), 4, 11, 0.35, 3)
    hip_roof(m, S(0.84), S(0.5), 11, 14.5, eave=1.16)
    prism(m, S(0.5), 14.5, 18, 'red')
    hip_roof(m, S(0.56), rect(w * 0.4, 1, ang, cx, cy), 18, 23, eave=1.25)


def chihkan():
    """赤崁樓：文昌閣與海神廟兩座樓閣"""
    m = Model('lm-chihkan'); g, h = G('wenchang'), G('haishen')
    pavilion(m, 0, 0, g['ang'], 17)
    hx, hy = local(*h['ll'], *g['ll'])
    pavilion(m, hx, hy, h['ang'], 17)
    return m


def chimei():
    """奇美博物館：白色新古典建築，中央圓頂（頂上一尊雕像）、正面一排柱廊"""
    m = Model('lm-chimei'); g = G('chimei')
    prism(m, g['ring'], 0, 18, 'white')
    prism(m, [(x * 1.005, y * 1.005) for x, y in g['ring']], 18, 19.5, 'white')
    m.cyl((0, 0, 19.5), (0, 0, 27), 17, 17, 24, 'white')
    colonnade(m, ngon(17.8, 24), 19.5, 27, 0.5, 2.4, 'white')
    m.sphere((0, 0, 27), 16, 16, 13, 'tile', 24, 8, 2.0, 0, 1)
    m.cyl((0, 0, 39.5), (0, 0, 44), 1.4, 0.6, 8, 'gold')
    return m


def pagoda(m, cx, cy, floors=7):
    """龍虎塔的一座：七層八角塔，黃牆、紅色屋簷"""
    z = 3.0; prism(m, ngon(8, 8, cx, cy, math.pi / 8), 0, z, 'stone')
    for k in range(floors):
        r = 6.6 - k * 0.42; hgt = 4.2 - k * 0.12
        prism(m, ngon(r, 8, cx, cy, math.pi / 8), z, z + hgt * 0.72, 'gold')
        hip_roof(m, ngon(r, 8, cx, cy, math.pi / 8), ngon(r - 0.6, 8, cx, cy, math.pi / 8), z + hgt * 0.72, z + hgt, eave=1.32, ez=0.25)
        z += hgt
    frustum(m, ngon(r - 0.6, 8, cx, cy, math.pi / 8), [(cx, cy)] * 8, z, z + 3, 'tile')
    m.cyl((cx, cy, z + 3), (cx, cy, z + 6), 0.35, 0.1, 6, 'gold')


def lianchi():
    """蓮池潭龍虎塔：左龍右虎兩座七層塔，立在潭上"""
    m = Model('lm-lianchi'); g, t = G('dragon'), G('tiger')
    pagoda(m, 0, 0)
    tx, ty = local(*t['ll'], *g['ll'])
    pagoda(m, tx, ty)
    return m


def weiwuying():
    """衛武營國家藝術文化中心：白色起伏的大屋頂像榕樹樹冠，底下深色玻璃量體"""
    m = Model('lm-weiwuying'); g = G('weiwuying')
    a = g['ang']; L, W = 220, 155
    prism(m, rect(L * 0.82, W * 0.78, a), 0, 16, 'glass')
    ar = math.radians(a); u = Vector((math.cos(ar), -math.sin(ar))); v = Vector((-u.y, u.x))
    N, M = 28, 20
    def P(i, j, dz=0.0):
        s, t = i / N - 0.5, j / M - 0.5
        z = 24 + 7 * math.sin(s * 9.0 + 0.6) * math.cos(t * 6.0) + 4 * math.cos(s * 4.2 - t * 5.0) + dz
        q = u * (s * L) + v * (t * W)
        return (q.x, q.y, z)
    m.grid([[P(i, j) for i in range(N + 1)] for j in range(M + 1)], 'shell')
    m.grid([[P(i, j, -1.2) for i in range(N + 1)] for j in reversed(range(M + 1))], 'shell')
    # 樹冠落地的幾根「樹幹」
    for s, t in ((-0.42, -0.4), (0.44, 0.38), (-0.1, 0.45), (0.2, -0.45)):
        q = u * (s * L) + v * (t * W)
        z = P(int((s + 0.5) * N), int((t + 0.5) * M))[2]
        m.cyl((q.x * 1.0, q.y * 1.0, 0), (q.x * 0.97, q.y * 0.97, z), 7, 12, 12, 'shell', False)
    return m


def eluanbi():
    """鵝鑾鼻燈塔：白色圓柱塔身（約 21 公尺），頂上黑色燈籠室"""
    m = Model('lm-eluanbi')
    m.cyl((0, 0, 0), (0, 0, 2), 5.5, 5.5, 20, 'white')
    m.cyl((0, 0, 2), (0, 0, 19), 3.6, 2.9, 20, 'white')
    m.cyl((0, 0, 19), (0, 0, 19.6), 3.8, 3.8, 20, 'frame')
    m.cyl((0, 0, 19.6), (0, 0, 22.4), 2.0, 2.0, 16, 'lamp')
    m.sphere((0, 0, 22.4), 2.2, 2.2, 1.6, 'frame', 16, 4, 2.0, 0, 1)
    m.cyl((0, 0, 24), (0, 0, 25.2), 0.2, 0.05, 6, 'spire')
    return m


MODELS = (shinkong, grand, cks, sys_memorial, presidential, arena, opera, taichung_old, roundhouse, chihkan, chimei, lianchi, weiwuying, eluanbi)
