"""全台地標（第七批）：東部與離島 11 處（花蓮、台東、綠島、澎湖、金門、馬祖）。

座標、角色同 landmarks.py：原點是外框中心（地面；橋是兩端點的中點），x 東、y 南、z 上，公尺。
位置取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），造型依公開照片簡化。
清水斷崖、七星潭是自然地景，開 3D 地形時高程與海岸線本身就畫得出來，這批不另做模型。
"""
import math, random
from mathutils import Vector
from lib import Model
from landmarks import prism, frustum, banded
from landmarks2 import rect, ngon, hip_roof, colonnade
from landmarks3 import at, gable, mid_ll
from landmarks4 import ends

GEO = {
    'changchun': dict(ll=(121.602236, 24.161139), ang=0.0),
    'browntree': dict(ll=(121.214900, 23.117600)),
    'duoliang': dict(ll=(120.948270, 22.527320), ang=72.0),
    'tiehua': dict(ll=(121.146181, 22.753339), ang=30.0),
    'sanxian': dict(a=(121.411110, 23.123250), b=(121.414200, 23.123980)),
    'greenisl': dict(ll=(121.466000, 22.676500)),
    'penghu': dict(a=(119.554726, 23.658002), b=(119.537806, 23.637462)),
    'shuangxin': dict(ll=(119.446161, 23.219455)),
    'juguang': dict(ll=(118.319065, 24.425052), ang=0.0),
    'kmbridge': dict(a=(118.305787, 24.452124), b=(118.257780, 24.443931)),
    'qinbi': dict(ll=(119.983300, 26.224700)),
}


def G(k): return GEO[k]


def ll_of(key):
    g = GEO[key]
    return g['ll'] if 'll' in g else mid_ll(g)


def deck_and_piers(m, g, Z, HW, step, ext=0.0, pier_role='pier'):
    A, B, u, n, half = ends(g)
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    h = half + ext
    m.grid([[P(-h, -HW, Z), P(h, -HW, Z)], [P(-h, HW, Z), P(h, HW, Z)]], 'deck')
    m.grid([[P(-h, HW, Z - 1.5), P(h, HW, Z - 1.5)], [P(-h, -HW, Z - 1.5), P(h, -HW, Z - 1.5)]], 'shell')
    for o in (-HW, HW):
        m.grid([[P(-h, o, Z - 1.5), P(h, o, Z - 1.5)], [P(-h, o, Z + 1.0), P(h, o, Z + 1.0)]], 'rail')
    k = int(2 * h / step)
    for i in range(1, k):
        m.box(P(-h + i * step, 0, (Z - 1.5) / 2), (2.4, HW * 1.4, Z - 1.5), pier_role)
    return P, h


# ---------------------------------------------------------------- 花蓮、台東
def changchun():
    """太魯閣長春祠：立霧溪峭壁上紀念開路殉職者的祠堂，紅柱綠瓦，祠旁一道瀑布從山壁流下"""
    m = Model('lm-changchun'); a = G('changchun')['ang']
    prism(m, rect(14, 9, a), 0, 1.2, 'stone')
    prism(m, rect(10, 6, a), 1.2, 5.2, 'white')
    colonnade(m, rect(11.5, 7.5, a), 1.2, 5.2, 0.3, 2.8)
    hip_roof(m, rect(11.5, 7.5, a), rect(5, 1, a), 5.2, 8.6, eave=1.18)
    # 祠旁的瀑布：一道細細的白水從上方山壁落下
    for k in range(4):
        m.box((9 + k * 0.5, -3, 11 - k * 2.6), (0.8, 1.6, 2.8), 'white')
    return m


def browntree():
    """池上伯朗大道「金城武樹」：稻田中間小路旁一棵孤零零的大茄苳樹"""
    m = Model('lm-browntree')
    m.cyl((0, 0, 0), (0, 0, 6), 0.9, 0.6, 8, 'brick')
    for (dx, dy, dz, r) in ((0, 0, 9, 6.5), (3, 2, 8, 4.5), (-3, -1.5, 8.5, 4.8), (1, -3, 10.5, 4.0)):
        m.sphere((dx, dy, dz), r, r, r * 0.75, 'tile', 10, 6)
    m.grid([[(-160, -2.5, 0.15), (160, -2.5, 0.15)], [(-160, 2.5, 0.15), (160, 2.5, 0.15)]], 'deck')
    return m


def duoliang():
    """多良車站：南迴線上蓋在海崖邊高架上的小站，月台一側就是太平洋，北端接著隧道口"""
    m = Model('lm-duoliang'); a = G('duoliang')['ang']
    Z = 14.0
    prism(m, rect(180, 12, a), Z - 1.2, Z, 'slab')
    for s in range(-80, 81, 20):
        m.box((*at(a, s, 0), (Z - 1.2) / 2), (2.4, 9, Z - 1.2), 'pier')
    prism(m, rect(120, 4, a, *at(a, 0, 4.5)), Z, Z + 1.0, 'stone')
    for s in range(-55, 56, 10):
        p = at(a, s, 5.8)
        m.cyl((*p, Z + 1), (*p, Z + 2.1), 0.05, 0.05, 3, 'rail', False)
    m.ring_tube([(*at(a, -60, 6.2), Z + 2.1), (*at(a, 60, 6.2), Z + 2.1)], 0.06, 3, 'rail')
    prism(m, rect(10, 5, a, *at(a, -20, -9)), Z - 6, Z + 3.5, 'white')
    gable(m, a, 10, 5, Z + 3.5, Z + 5.5, cx=at(a, -20, -9)[0], cy=at(a, -20, -9)[1], over=0.6)
    c = at(a, 96, 0)
    prism(m, rect(6, 14, a, *c), 0, Z + 9, 'stone')
    return m


def tiehua():
    """台東鐵花村：舊鐵道宿舍與倉庫改成的音樂聚落，夜裡滿天熱氣球形狀的彩色燈籠"""
    m = Model('lm-tiehua'); a = G('tiehua')['ang']
    for k, (s, t) in enumerate(((-25, -14), (5, -16), (32, -12))):
        c = at(a, s, t)
        prism(m, rect(20, 10, a, *c), 0, 4.5, 'brick')
        gable(m, a, 20, 10, 4.5, 7, cx=c[0], cy=c[1], over=0.6)
    rnd = random.Random(7)
    for i in range(6):
        for j in range(4):
            s, t = -45 + i * 18 + rnd.uniform(-3, 3), -2 + j * 9 + rnd.uniform(-2, 2)
            z = 6.5 + rnd.uniform(-0.6, 0.6)
            m.sphere((*at(a, s, t), z), 1.1, 1.1, 1.4, 'beacon', 8, 5)
    for j in range(4):
        m.ring_tube([(*at(a, -48, -2 + j * 9), 7.9), (*at(a, 48, -2 + j * 9), 7.9)], 0.05, 3, 'cable')
    for s in (-48, 48):
        for j in range(4):
            p = at(a, s, -2 + j * 9)
            m.cyl((*p, 0), (*p, 8), 0.15, 0.15, 5, 'frame', False)
    return m


def sanxian():
    """三仙台跨海步橋：連到三仙台離島的八孔拱橋，橋面隨拱起伏像海浪，也像龍脊"""
    m = Model('lm-sanxian'); g = G('sanxian')
    A, B, u, n, half = ends(g)
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    N = 8; S = 2 * half / N; HW = 1.8
    top, bot = [], []
    for i in range(N * 8 + 1):
        s = -half + 2 * half * i / (N * 8)
        f = ((s + half) % S) / S
        z = 3.0 + 6.5 * math.sin(math.pi * f)
        top.append((s, z))
    m.grid([[P(s, -HW, z) for s, z in top], [P(s, HW, z) for s, z in top]], 'deck')
    for o in (-HW, HW):
        m.grid([[P(s, o, z - 1.2) for s, z in top], [P(s, o, z + 1.0) for s, z in top]], 'white')
    for k in range(N + 1):
        m.box(P(-half + k * S, 0, 1.5), (3.5, HW * 2.5, 3.0), 'pier')
    return m


def greenisl():
    """綠島燈塔：島嶼西北角的白色圓柱燈塔（33 公尺），頂上黑色燈籠"""
    m = Model('lm-greenisl')
    prism(m, ngon(5.5, 16), 0, 2, 'white')
    m.cyl((0, 0, 2), (0, 0, 28), 3.4, 2.4, 16, 'white')
    m.cyl((0, 0, 28), (0, 0, 28.8), 3.2, 3.2, 16, 'frame')
    m.cyl((0, 0, 28.8), (0, 0, 31.4), 1.7, 1.7, 12, 'pane')
    m.sphere((0, 0, 31.4), 1.8, 1.8, 1.5, 'frame', 12, 4, 2.0, 0, 1)
    return m


# ---------------------------------------------------------------- 澎湖、金門、馬祖
def penghu():
    """澎湖跨海大橋：連接白沙島與西嶼、約 2.5 公里的長橋，中段一座隆起的拱形橋孔讓船通過"""
    m = Model('lm-penghu'); g = G('penghu')
    A, B, u, n, half = ends(g)
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    HW = 6.0
    prof = []
    for i in range(81):
        s = -half + 2 * half * i / 80
        z = 6.0 + 10.0 * max(0.0, 1 - (s / 220) ** 2)
        prof.append((s, z))
    m.grid([[P(s, -HW, z) for s, z in prof], [P(s, HW, z) for s, z in prof]], 'deck')
    m.grid([[P(s, HW, z - 1.4) for s, z in prof], [P(s, -HW, z - 1.4) for s, z in prof]], 'shell')
    for o in (-HW, HW):
        m.grid([[P(s, o, z - 1.4) for s, z in prof], [P(s, o, z + 0.9) for s, z in prof]], 'white')
    for i in range(1, 80):
        s, z = prof[i]
        if i % 2 == 0: m.box(P(s, 0, (z - 1.4) / 2), (2.2, HW * 1.4, z - 1.4), 'pier')
    for s in (-90, 90):
        z = 6.0 + 10.0 * max(0.0, 1 - (s / 220) ** 2)
        for o in (-HW, HW):
            m.cyl(P(s, o, z), P(s, o, z + 5), 0.4, 0.4, 6, 'white')
    return m


def shuangxin():
    """七美雙心石滬：海岸潮間帶用玄武岩疊成的兩顆相連愛心形捕魚石牆，退潮時才完整露出"""
    m = Model('lm-shuangxin')
    def heart(cx, sc):
        pts = []
        for i in range(41):
            t = i / 40 * math.tau
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((cx + x * sc, -y * sc, 0.8))
        return pts
    m.ring_tube(heart(0, 2.2), 0.9, 5, 'stone', closed=True)
    m.ring_tube(heart(0, 1.2), 0.7, 5, 'stone', closed=True)
    m.ring_tube([(-60, 30, 0.8), (-30, 22, 0.8), (0, 30, 0.8), (35, 22, 0.8), (65, 32, 0.8)], 0.9, 5, 'stone')
    return m


def juguang():
    """金門莒光樓：1953 年的三層宮殿式樓閣，米黃牆身、紅柱、橙紅琉璃瓦飛簷，金門的地標"""
    m = Model('lm-juguang'); a = G('juguang')['ang']
    prism(m, rect(26, 20, a), 0, 1.6, 'stone')
    z = 1.6
    for k, (w, d, h) in enumerate(((20, 14, 6), (15, 11, 5), (11, 8, 4.5))):
        prism(m, rect(w, d, a), z, z + h, 'stone')
        colonnade(m, rect(w + 1.5, d + 1.5, a), z, z + h, 0.3, 2.8)
        hip_roof(m, rect(w + 1.5, d + 1.5, a), rect(w * 0.6, d * 0.6, a) if k < 2 else rect(w * 0.4, 1, a), z + h, z + h + 2.2, eave=1.2)
        z += h + 2.2
    m.cyl((0, 0, z), (0, 0, z + 2), 0.4, 0.1, 6, 'gold')
    return m


def kmbridge():
    """金門大橋：連接大金門與小金門、約 5.4 公里的跨海大橋（2022 通車），主橋一排矮塔脊背式斜張"""
    m = Model('lm-kmbridge'); g = G('kmbridge')
    P, h = deck_and_piers(m, g, 18.0, 8.0, 70.0)
    A, B, u, n, half = ends(g)
    for k in range(6):
        s = -500 + k * 200
        m.cyl(P(s, 0, 0), P(s, 0, 48), 2.2, 1.4, 8, 'white')
        for j in range(1, 8):
            for side in (-1, 1):
                m.cyl(P(s, 0, 48 - j * 3.2), P(s + side * (12 + j * 10), 0, 18.5), 0.12, 0.12, 4, 'cable', False)
    return m


def qinbi():
    """馬祖北竿芹壁聚落：沿山坡層層排列的閩東石頭屋，花崗岩牆、紅瓦屋頂壓著石塊，面向海灣"""
    m = Model('lm-qinbi')
    rnd = random.Random(26)
    for i in range(34):
        r = 10 + rnd.random() * 70; t = rnd.uniform(-0.2, 1.0) * math.pi
        x, y = math.cos(t) * r, -math.sin(t) * r * 0.6
        z0 = -y * 0.35
        w, d, h = 8 + rnd.random() * 5, 7 + rnd.random() * 4, 5 + rnd.random() * 3
        a = rnd.choice((10, 10, 100)) + rnd.random() * 8
        prism(m, rect(w, d, a, x, y), z0 - 10, z0 + h, 'stone')
        hip_roof(m, rect(w, d, a, x, y), rect(w * 0.5, 0.8, a, x, y), z0 + h, z0 + h + 2.6, role='red', eave=1.06)
    return m


MODELS = ((changchun, 'changchun'), (browntree, 'browntree'), (duoliang, 'duoliang'), (tiehua, 'tiehua'),
          (sanxian, 'sanxian'), (greenisl, 'greenisl'), (penghu, 'penghu'), (shuangxin, 'shuangxin'),
          (juguang, 'juguang'), (kmbridge, 'kmbridge'), (qinbi, 'qinbi'))
