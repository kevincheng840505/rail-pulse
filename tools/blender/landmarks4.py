"""全台地標（第四批）：北部其餘 16 處（台北、新北、新竹、宜蘭）。

座標、角色同 landmarks.py：原點是外框中心（地面；橋是兩端點的中點），x 東、y 南、z 上，公尺。
位置與外框取自 OpenStreetMap（經 Overture Maps 2026-11-18 版，ODbL），造型依公開照片簡化。
桃園機場航廈已由 air.js 的機場模型畫出，這批不另做。
"""
import math
from mathutils import Vector, Matrix
from lib import Model
from landmarks import prism, frustum, banded, mullions, local
from landmarks2 import rect, ngon, hip_roof, colonnade
from landmarks3 import axes, at, vault, gable, mid_ll

GEO = {
    'agora': dict(ll=(121.570361, 25.038539)),
    'dome': dict(ll=(121.559552, 25.042375), L=226.9, W=168.3, ang=-4.3),
    'tpac': dict(ll=(121.524209, 25.08511), L=122.6, W=96.7, ang=99.1),
    'npm': dict(ll=(121.548553, 25.102211), L=135.5, W=90.0, ang=25.7),
    'miramar': dict(ll=(121.557472, 25.083269), L=164.3, W=110.0, ang=0.4),
    'banqiao': dict(ll=(121.463893, 25.014318), L=199.0, W=121.5, ang=-128.0),
    'hsinchu': dict(ll=(120.971641, 24.801596), L=143.6, W=16.7, ang=32.0),
    'eastgate': dict(ll=(120.968620, 24.804030), ang=-55.0),
    'lanyang': dict(ll=(121.832633, 24.868688), L=139.8, W=96.6, ang=-2.3),
    'yilan': dict(ll=(121.758039, 24.754575), L=37.0, W=16.6, ang=-110.2),
    'sandiao': dict(ll=(122.001497, 25.007564)),
    'jiufen': dict(ll=(121.84350, 25.10900)),
    'guishan': dict(ll=(121.9500, 24.8430)),
    'lover': dict(a=(121.410943, 25.182792), b=(121.410784, 25.184357)),
    'bitan': dict(a=(121.538800, 24.958000), b=(121.536800, 24.958600)),
    'nfa': dict(a=(121.866800, 24.586200), b=(121.865500, 24.585200)),
}


def G(k): return GEO[k]


def ends(g):
    lon0, lat0 = mid_ll(g)
    A, B = Vector((*local(*g['a'], lon0, lat0), 0)), Vector((*local(*g['b'], lon0, lat0), 0))
    u = (B - A).normalized()
    return A, B, u, Vector((-u.y, u.x, 0)), (B - A).length / 2


def wedge(m, pts, zs, role, top_role=None):
    """四邊形外框，每個角各自的屋頂高度（斜屋頂量體）"""
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        m.grid([[(*a, 0), (*b, 0)], [(*a, zs[i]), (*b, zs[(i + 1) % n])]], role)
    m.poly([(*p, z) for p, z in zip(pts, zs)], top_role or role)


# ---------------------------------------------------------------- 台北
def agora():
    """陶朱隱園：93 公尺、21 層，每層轉 4.5 度，整棟扭轉 90 度像 DNA 雙螺旋，陽台種滿樹"""
    m = Model('lm-agora')
    for i in range(21):
        z = i * 4.4; a = 40 + i * 4.5
        prism(m, rect(42, 42, a), z, z + 0.7, 'white')
        prism(m, rect(38, 38, a), z + 0.7, z + 4.4, 'glass')
        for s in (-1, 1):
            prism(m, rect(30, 4, a, *at(a, 0, s * 22)), z + 0.7, z + 2.0, 'tile')
    prism(m, rect(40, 40, 130), 92.4, 93.2, 'frame')
    return m


def dome():
    """台北大巨蛋：橢圓形大圓頂（約 80 公尺高），銀白色金屬屋面，底下一圈玻璃帷幕"""
    m = Model('lm-dome'); g = G('dome')
    rx, ry = g['L'] * 0.46, g['W'] * 0.46
    ring = [(rx * math.cos(t), ry * math.sin(t)) for t in [i / 40 * math.tau for i in range(40)]]
    prism(m, ring, 0, 22, 'glass')
    mullions(m, ring, ring, 0, 22, 2)
    m.sphere((0, 0, 22), rx * 1.01, ry * 1.01, 58, 'shell', 40, 10, 2.0, 0, 1)
    return m


def tpac():
    """台北表演藝術中心：中央方塊主體，一側插入一顆大圓球（球劇場），另一側凸出一個方盒"""
    m = Model('lm-tpac'); g = G('tpac'); a = g['ang']
    core = rect(64, 64, a)
    banded(m, core, core, 0, 42, 8, pane='glass', slab='frame')
    m.sphere((*at(a, 34, 0), 26), 21, 21, 21, 'shell', 20, 12)
    box = rect(36, 34, a, *at(a, -40, 8))
    prism(m, box, 14, 44, 'frame')
    prism(m, rect(18, 18, a, *at(a, -40, 8)), 0, 14, 'glass')
    return m


def npm():
    """國立故宮博物院：仿北京宮殿的四層正館，米白牆面、綠色琉璃瓦，正中央升高的主屋頂，前方寬闊台階"""
    m = Model('lm-npm'); g = G('npm'); a = g['ang']
    L, W = g['L'] * 0.92, g['W'] * 0.55
    prism(m, rect(L + 6, W + 30, a, *at(a, 0, 10)), 0, 3, 'stone')
    body = rect(L, W, a)
    banded(m, body, body, 3, 21, 3, pane='pane', slab='white')
    hip_roof(m, body, rect(L * 0.7, W * 0.25, a), 21, 27, eave=1.08)
    core = rect(L * 0.36, W * 0.8, a)
    prism(m, core, 21, 30, 'white')
    hip_roof(m, core, rect(L * 0.24, 2.5, a), 30, 37, eave=1.12)
    for s in (-1, 1):
        w = rect(L * 0.16, W * 0.7, a, *at(a, s * L * 0.38, 0))
        prism(m, w, 21, 26, 'white')
        hip_roof(m, w, rect(L * 0.08, 2, a, *at(a, s * L * 0.38, 0)), 26, 31, eave=1.12)
    return m


def miramar():
    """美麗華百樂園：商場屋頂上的紅色摩天輪，直徑約 70 公尺，最高點離地 100 公尺"""
    m = Model('lm-miramar'); g = G('miramar'); a = g['ang']
    body = rect(g['L'], g['W'], a)
    banded(m, body, body, 0, 30, 6, pane='glass', slab='frame')
    c = Vector((*at(a, g['L'] * 0.28, 0), 66)); R = 35.0
    u = Vector((*axes(a)[0], 0))  # 輪子所在平面：u 與 z
    rim = [tuple(c + u * math.cos(t) * R + Vector((0, 0, math.sin(t) * R))) for t in [i / 48 * math.tau for i in range(49)]]
    off = Vector((*axes(a)[1], 0)) * 2.5
    for s in (-1, 1):
        m.ring_tube([tuple(Vector(p) + off * s) for p in rim], 0.7, 6, 'red')
    for i in range(16):
        t = i / 16 * math.tau
        p = c + u * math.cos(t) * R + Vector((0, 0, math.sin(t) * R))
        m.cyl(tuple(c), tuple(p), 0.25, 0.25, 4, 'frame', False)
        q = c + u * math.cos(t) * (R + 2.2) + Vector((0, 0, math.sin(t) * (R + 2.2) - 1.5))
        m.box(tuple(q), (3.0, 3.0, 2.6), 'pane')
    for s in (-1, 1):
        base = c + Vector((*axes(a)[1], 0)) * 6 * s
        for k in (-1, 1):
            m.cyl((*(base + u * 16 * k).xy, 30), tuple(c + off * s), 0.9, 0.7, 6, 'red')
    m.cyl(tuple(c - off * 2.5), tuple(c + off * 2.5), 1.5, 1.5, 10, 'frame')
    return m


# ---------------------------------------------------------------- 新北
def lover_bridge():
    """淡水漁人碼頭情人橋：白色斜張人行橋，一支往後傾的白色橋塔像船帆，鋼纜拉住橋面"""
    m = Model('lm-lover'); g = G('lover')
    A, B, u, n, half = ends(g)
    Z = 6.0
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    m.grid([[P(-half, -3, Z), P(half, -3, Z)], [P(-half, 3, Z), P(half, 3, Z)]], 'deck')
    m.grid([[P(-half, 3, Z - 1.2), P(half, 3, Z - 1.2)], [P(-half, -3, Z - 1.2), P(half, -3, Z - 1.2)]], 'shell')
    for o in (-3, 3):
        m.grid([[P(-half, o, Z - 1.2), P(half, o, Z - 1.2)], [P(-half, o, Z + 1.1), P(half, o, Z + 1.1)]], 'rail')
    for s in (-half * 0.6, -half * 0.2, half * 0.2, half * 0.6):
        m.box(P(s, 0, Z / 2 - 2), (3, 4, Z + 2), 'pier')
    top = P(-half * 0.55, 0, 52)
    m.cyl(P(-half * 0.3, 0, 0), top, 1.6, 0.6, 8, 'shell')
    for k in range(12):
        s = -half * 0.2 + k * half * 1.1 / 12
        for o in (-2.6, 2.6):
            m.cyl(tuple(Vector(top) + Vector((0, 0, -k * 2.2))), P(s, o, Z), 0.12, 0.12, 4, 'cable', False)
    return m


def bitan():
    """碧潭吊橋：跨新店溪約 200 公尺的人行吊橋，兩端各一對門形橋塔，主纜下垂成弧"""
    m = Model('lm-bitan'); g = G('bitan')
    A, B, u, n, half = ends(g)
    Z, H, W = 9.0, 26.0, 2.2
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    sag = lambda s: Z + 3 + (H - Z - 3) * (s / (half * 0.85)) ** 2
    m.grid([[P(-half, -W, Z), P(half, -W, Z)], [P(-half, W, Z), P(half, W, Z)]], 'deck')
    m.grid([[P(-half, W, Z - 0.8), P(half, W, Z - 0.8)], [P(-half, -W, Z - 0.8), P(half, -W, Z - 0.8)]], 'pier')
    T = half * 0.85
    for s in (-T, T):
        for o in (-W - 0.6, W + 0.6):
            m.box(P(s, o, H / 2 - 4), (1.6, 1.6, H + 8), 'white')
        m.box(P(s, 0, H - 1), (1.6, W * 2 + 2.8, 1.6), 'white')
    for o in (-W - 0.3, W + 0.3):
        path = [P(s, o, sag(s)) for s in [x * 4.0 for x in range(int(-T / 4), int(T / 4) + 1)]]
        m.ring_tube(path, 0.25, 5, 'cable')
        for s in range(int(-T) + 6, int(T) - 5, 6):
            m.cyl(P(s, o, Z), P(s, o, sag(s)), 0.06, 0.06, 3, 'cable', False)
        m.ring_tube([P(-half, o, Z + 1.1), P(half, o, Z + 1.1)], 0.08, 3, 'rail')
    return m


def banqiao():
    """板橋車站大樓：車站上的 25 層、117 公尺辦公大樓，下方是寬大的車站量體"""
    m = Model('lm-banqiao'); g = G('banqiao'); a = g['ang']
    base = rect(g['L'] * 0.95, g['W'] * 0.9, a)
    banded(m, base, base, 0, 26, 4, pane='glass', slab='white')
    t = rect(g['L'] * 0.55, g['W'] * 0.42, a)
    banded(m, t, t, 26, 112, 20)
    mullions(m, t, t, 26, 112, 6)
    prism(m, rect(g['L'] * 0.5, g['W'] * 0.36, a), 112, 117, 'frame')
    return m


def sandiao():
    """三貂角燈塔：台灣本島最東點，白色圓柱燈塔（16.5 公尺），頂上黑色燈籠"""
    m = Model('lm-sandiao')
    prism(m, rect(14, 9, 0, -6, 0), 0, 4, 'white')
    m.cyl((0, 0, 0), (0, 0, 14), 3.2, 2.6, 16, 'white')
    m.cyl((0, 0, 14), (0, 0, 14.6), 3.3, 3.3, 16, 'frame')
    m.cyl((0, 0, 14.6), (0, 0, 16.6), 1.8, 1.8, 12, 'pane')
    m.sphere((0, 0, 16.6), 1.9, 1.9, 1.3, 'frame', 12, 4, 2.0, 0, 1)
    return m


def jiufen():
    """九份山城：沿山坡層層疊疊的老房子、茶樓，屋簷掛滿紅燈籠"""
    m = Model('lm-jiufen')
    import random
    rnd = random.Random(9)
    for i in range(46):
        r = 15 + rnd.random() * 95; t = rnd.random() * math.tau
        x, y = math.cos(t) * r, math.sin(t) * r * 0.7
        z0 = -y * 0.25  # 山坡往北（y 負）升高
        w, d, h = 8 + rnd.random() * 8, 7 + rnd.random() * 6, 6 + rnd.random() * 7
        a = rnd.choice((30, 30, 120)) + rnd.random() * 10
        prism(m, rect(w, d, a, x, y), z0 - 14, z0 + h, rnd.choice(('white', 'brick', 'stone', 'white')))
        gable(m, a, w, d, z0 + h, z0 + h + 2.6, cx=x, cy=y, over=0.6)
        for k in range(3):
            q = at(a, -w / 2 + w * (k + 0.5) / 3, d / 2 + 0.9, x, y)
            m.sphere((*q, z0 + h - 0.8), 0.45, 0.45, 0.55, 'beacon', 6, 4)
    return m


# ---------------------------------------------------------------- 新竹、宜蘭
def hsinchu_station():
    """新竹車站：1913 年的巴洛克式站房，灰綠色斜屋頂，正中央一座鐘塔"""
    m = Model('lm-hsinchu'); g = G('hsinchu'); a = g['ang']
    L, W = 80.0, 16.0
    wing = rect(L, W, a)
    prism(m, wing, 0, 1.2, 'stone')
    banded(m, wing, wing, 1.2, 10, 2, pane='pane', slab='white')
    hip_roof(m, wing, rect(L * 0.9, 2, a), 10, 16, eave=1.05)
    core = rect(18, W + 4, a)
    prism(m, core, 0, 16, 'white')
    gable(m, a + 90, W + 4, 18, 16, 21, over=0.8)
    tw = rect(9, 9, a)
    prism(m, tw, 16, 27, 'white')
    for s in (-1, 1):
        for t in (-1, 1):
            m.box((*at(a, s * 4.6, t * 4.6), 21.5), (1.0, 1.0, 11), 'stone')
    hip_roof(m, tw, rect(1.2, 1.2, a), 27, 33, eave=1.15)
    m.cyl((0, 0, 33), (0, 0, 35.5), 0.2, 0.05, 6, 'spire')
    return m


def eastgate():
    """新竹東門城（迎曦門）：石砌城門，城上一座紅柱歇山頂城樓，周圍圓環"""
    m = Model('lm-eastgate'); a = G('eastgate')['ang']
    prism(m, rect(22, 16, a), 0, 6.5, 'stone')
    prism(m, rect(23, 17, a), 6.5, 7.2, 'stone')
    hall = rect(14, 9, a)
    prism(m, hall, 7.2, 11.5, 'brick')
    colonnade(m, rect(16, 11, a), 7.2, 11.5, 0.35, 3.0)
    hip_roof(m, rect(16, 11, a), rect(9, 1.5, a), 11.5, 15, eave=1.15)
    return m


def lanyang():
    """蘭陽博物館：頭城烏石港的「單面山」斜屋頂量體，一面斜斜插入地面，灰色石材外牆有長條窗"""
    m = Model('lm-lanyang'); g = G('lanyang'); a = g['ang']
    P = rect(g['L'] * 0.8, g['W'] * 0.6, a)
    # P 的四角依 rect 順序 (+,+) (-,+) (-,-) (+,-)：長邊 +s 那端高、-s 那端貼地
    wedge(m, P, [34, 2, 2, 34], 'stone', top_role='frame')
    for k in range(6):
        z = 4 + k * 4.8
        m.grid([[(*at(a, g['L'] * 0.4 + 0.2, -g['W'] * 0.3 + 6), z), (*at(a, g['L'] * 0.4 + 0.2, g['W'] * 0.3 - 6), z)],
                [(*at(a, g['L'] * 0.4 + 0.2, -g['W'] * 0.3 + 6), z + 1.2), (*at(a, g['L'] * 0.4 + 0.2, g['W'] * 0.3 - 6), z + 1.2)]], 'pane')
    return m


def yilan_station():
    """宜蘭車站：白牆紅框的木構站房，中央高起的山牆；站前幾米廣場的大型列車裝置"""
    m = Model('lm-yilan'); g = G('yilan'); a = g['ang']
    L, W = g['L'], g['W']
    prism(m, rect(L, W, a), 0, 7, 'white')
    banded(m, rect(L * 1.01, W * 1.03, a), rect(L * 1.01, W * 1.03, a), 1, 6, 1, pane='pane', slab='white')  # 窗帶要包在牆外才看得到
    gable(m, a, L, W, 7, 12, over=1.2)
    prism(m, rect(9, W + 2, a), 0, 10, 'white')
    gable(m, a + 90, W + 2, 9, 10, 15, over=0.8)
    # 幾米廣場：一節翹起來、像要飛上天的列車
    for k in range(3):
        c = at(a, -10 + k * 12, W / 2 + 24)
        m.box((*c, 4 + k * 3.5), (11, 3, 3.2), 'pane', rot=Matrix.Rotation(math.radians(-a), 3, 'Z') @ Matrix.Rotation(math.radians(-16), 3, 'Y'))
    return m


def guishan():
    """龜山島：頭城外海的火山島，龜身（約 400 公尺高）朝西南、龜首在東側低低伸入海中。
    只在沒開 3D 地形時畫（開地形時高程資料本身就有這座島）"""
    m = Model('lm-guishan')
    m.sphere((-200, 0, 0), 1250, 700, 398, 'tile', 28, 10, 2.0, 0, 1)
    m.sphere((1150, -80, 0), 380, 220, 70, 'tile', 16, 6, 2.0, 0, 1)
    return m


def nanfangao():
    """南方澳跨港大橋（2022 重建）：橫跨港口的白色鋼拱橋，拱圈從兩岸斜斜升起，在中間交會"""
    m = Model('lm-nfa'); g = G('nfa')
    A, B, u, n, half = ends(g)
    Z, HW = 8.0, 8.0
    P = lambda s, o, z: tuple(u * s + n * o + Vector((0, 0, z)))
    m.grid([[P(-half - 20, -HW, Z), P(half + 20, -HW, Z)], [P(-half - 20, HW, Z), P(half + 20, HW, Z)]], 'deck')
    m.grid([[P(-half - 20, HW, Z - 2), P(half + 20, HW, Z - 2)], [P(-half - 20, -HW, Z - 2), P(half + 20, -HW, Z - 2)]], 'shell')
    S, R = half + 8, 40.0
    for o0 in (-HW - 2, HW + 2):
        path = [P(s, o0 * (1 - 0.85 * (1 - (s / S) ** 2)), Z + R * (1 - (s / S) ** 2)) for s in [S * (i / 20 - 1) * 1.0 for i in range(41)]]
        m.ring_tube(path, 1.3, 8, 'shell')
        for i in range(2, 39, 3):
            s = S * (i / 20 - 1)
            m.cyl(P(s, HW * (1 if o0 > 0 else -1), Z), path[i], 0.12, 0.12, 4, 'cable', False)
    return m


MODELS = ((agora, 'agora'), (dome, 'dome'), (tpac, 'tpac'), (npm, 'npm'), (miramar, 'miramar'),
          (lover_bridge, 'lover'), (bitan, 'bitan'), (banqiao, 'banqiao'), (sandiao, 'sandiao'), (jiufen, 'jiufen'),
          (hsinchu_station, 'hsinchu'), (eastgate, 'eastgate'), (lanyang, 'lanyang'), (yilan_station, 'yilan'),
          (guishan, 'guishan'), (nanfangao, 'nfa'))


def ll_of(key):
    g = GEO[key]
    return g['ll'] if 'll' in g else mid_ll(g)
