"""街景與設施：行道樹（兩種）、路燈、頂樓水塔、冷氣室外機、電車線桿、高架橋墩與帽梁、月台柱、塔台、登機廊橋。
這些東西數量多（行道樹上百棵），每個模型都控制在幾百個三角形內。座標：原點在地面中心，z 往上，公尺。"""
import math, random
from mathutils import Vector, Matrix
from lib import Model


def blob(m, c, r, role, seed, sub=1):
    """不規則的樹冠團：二十面體細分一次，頂點隨機推出推進"""
    import bmesh
    rnd = random.Random(seed)
    res = bmesh.ops.create_icosphere(m.bm, subdivisions=sub, radius=1.0)
    vs = res['verts']
    for v in vs:
        k = 1 + (rnd.random() - 0.5) * 0.2
        v.co = Vector((c[0] + v.co.x * r[0] * k, c[1] + v.co.y * r[1] * k, c[2] + v.co.z * r[2] * k * (0.85 if v.co.z < 0 else 1)))
    m.setrole(m._faces_of(vs), role)


def tree_broad(seed):
    """闊葉行道樹（樟樹、榕樹一類）：微彎的樹幹、兩根分枝、三團樹冠，單位：樹高 1、冠幅半徑 1 再由網站縮放"""
    m = Model('tree%d' % seed); m.sharp = 180
    rnd = random.Random(seed)
    m.lathe([(0, 0.075), (0.03, 0.05), (0.3, 0.04), (0.55, 0.032), (0.62, 0.0)], (0, 0, 0), (0, 0, 1), 6, 'trunk')
    for k in range(2):
        g = rnd.random() * math.tau + k * math.pi
        m.cyl((0, 0, 0.42), (math.cos(g) * 0.22, math.sin(g) * 0.22, 0.66), 0.022, 0.012, 5, 'trunk', False)
    blob(m, (0, 0, 0.7), (0.95, 0.95, 0.3), 'leaf', seed, 2)
    g = rnd.random() * math.tau
    blob(m, (math.cos(g) * 0.4, math.sin(g) * 0.4, 0.8), (0.6, 0.6, 0.25), 'leaf2', seed + 1, 2)
    blob(m, (-math.cos(g) * 0.25, -math.sin(g) * 0.3, 0.92), (0.5, 0.5, 0.18), 'leaf', seed + 2, 1)
    return m


def tree_round(seed):
    """圓冠樹（台灣欒樹、小葉欖仁一類）：直樹幹、一團高高的圓樹冠，上下兩種綠"""
    m = Model('treeR%d' % seed); m.sharp = 180
    m.lathe([(0, 0.07), (0.04, 0.045), (0.5, 0.035), (0.6, 0.0)], (0, 0, 0), (0, 0, 1), 6, 'trunk')
    blob(m, (0, 0, 0.66), (0.82, 0.82, 0.36), 'leaf2', seed, 2)
    blob(m, (0.08, 0.05, 0.84), (0.66, 0.66, 0.2), 'leaf', seed + 5, 1)
    return m


def build(pack, specs):
    for s in (1, 2):
        pack.add(tree_broad(s))
    pack.add(tree_round(3))

    # 路燈：錐形燈桿、底座、彎出去的燈臂、扁長的燈頭（底面是燈罩，夜裡發光）
    m = Model('lamp'); m.sharp = 40
    m.cyl((0, 0, 0), (0, 0, 0.5), 0.17, 0.15, 8, 'pole', True)
    m.cyl((0, 0, 0.5), (0, 0, 7.0), 0.1, 0.07, 8, 'pole', False)
    arc = [(0, math.sin(t) * 1.0 * 0 + 0, 0) for t in range(0)]
    pts = [(1.4 * (1 - math.cos(t)) * 0 + 0, 0, 0) for t in range(0)]
    path = [(1.5 * math.sin(a) * 0 + 0, 0, 0) for a in range(0)]
    path = []
    for k in range(7):
        a = k / 6 * math.pi / 2
        path.append((0.6 * (1 - math.cos(a)) + 0.9 * (k / 6), 0, 7.0 + 0.6 * math.sin(a) - 0.25 * (k / 6) ** 2))
    m.ring_tube([(0, 0, 6.6)] + path[::2], 0.055, 5, 'pole')
    hx, hz = path[-1][0] + 0.25, path[-1][2] - 0.05
    m.sphere((hx, 0, hz), 0.5, 0.2, 0.1, 'pole', 8, 3, 3.0, -0.1, 1)
    m.sphere((hx, 0, hz - 0.01), 0.42, 0.15, 0.05, 'bulb', 8, 2, 3.0, -1, 0)
    pack.add(m)

    # 頂樓水塔：不鏽鋼圓桶（上下圓頂、兩道加強環）、四腳鐵架加斜撐、小爬梯
    m = Model('tank'); m.sharp = 40
    for dx, dy in ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)):
        m.box((dx, dy, 0.52), (0.07, 0.07, 1.05), 'legs')
    for a, b in (((-0.6, -0.6), (0.6, -0.6)), ((0.6, 0.6), (-0.6, 0.6))):
        m.cyl((a[0], a[1], 0.1), (b[0], b[1], 0.95), 0.025, 0.025, 3, 'legs', False)
    m.box((0, 0, 1.0), (1.35, 1.35, 0.08), 'legs')
    m.lathe([(1.02, 0.0), (1.08, 0.9), (1.35, 1.0), (1.4, 1.03), (1.46, 1.0), (2.32, 1.0), (2.38, 1.03), (2.44, 1.0), (2.8, 0.95), (2.98, 0.6), (3.02, 0.0)],
            (0, 0, 0), (0, 0, 1), 12, 'steel')
    m.cyl((1.05, 0, 1.1), (1.05, 0, 2.8), 0.05, 0.05, 3, 'legs', False)
    pack.add(m)

    # 冷氣室外機：機殼、正面圓形風扇護網、下方托架（數量很多，保持精簡）
    m = Model('acunit'); m.sharp = 40
    m.box((0, 0, 0.33), (0.36, 0.86, 0.62), 'acc')
    m.cyl((0.18, 0.12, 0.35), (0.2, 0.12, 0.35), 0.24, 0.24, 10, 'grille', True)
    m.box((0.0, 0, -0.02), (0.5, 0.7, 0.04), 'legs')
    pack.add(m)

    # 電車線桿（台鐵、高鐵）：H 型鋼柱、水平懸臂、斜撐、礙子、定位臂。立在原點，懸臂往 +y 伸 3 公尺
    m = Model('mast'); m.sharp = 40
    m.box((0, 0, 3.7), (0.28, 0.16, 7.4), 'mast')
    m.box((0, 0, 0.12), (0.6, 0.5, 0.24), 'concrete')
    m.cyl((0, 0.1, 6.9), (0, 3.0, 6.6), 0.05, 0.05, 6, 'mast', False)
    m.cyl((0, 0.1, 5.9), (0, 3.0, 5.75), 0.04, 0.04, 6, 'mast', False)
    m.cyl((0, 0.1, 6.0), (0, 1.8, 6.8), 0.03, 0.03, 5, 'mast', False)
    for y, z in ((0.25, 6.88), (0.25, 5.89)):
        prof = [(0, 0.05)] + [(0.03 + k * 0.03, 0.08 if k % 2 == 0 else 0.05) for k in range(5)] + [(0.18, 0.04)]
        m.lathe(prof, (0, y, z), (0, 1, 0), 8, 'ins')
    m.cyl((0, 3.0, 5.75), (0, 3.0, 6.6), 0.02, 0.02, 4, 'mast', False)
    m.cyl((0, 2.6, 5.72), (0, 3.15, 5.69), 0.025, 0.025, 4, 'mast', False)
    pack.add(m)

    # 高架橋墩：圓角方柱（高度 1，網站依實際高度縮放）＋上端外擴
    m = Model('pier'); m.sharp = 35
    rows = []
    for z, s in ((0, 1.0), (0.02, 1.05), (0.04, 1.0), (0.85, 0.96), (0.95, 1.05), (1.0, 1.08)):
        ring = []
        for j in range(21):
            g = j / 20 * math.tau
            c, sn = math.cos(g), math.sin(g)
            ex = 4.0
            r = 1 / ((abs(c) ** ex + abs(sn) ** ex) ** (1 / ex))
            ring.append((c * r * 0.9 * s, sn * r * 0.75 * s, z))
        rows.append(ring)
    m.grid(rows, 'pier', wrap=True)
    pack.add(m)
    # 橋墩帽梁：沿 y（橫跨軌道）的倒梯形，頂上兩塊支承墊
    m = Model('piercap'); m.sharp = 35
    rows = []
    for x in (-1, 1):
        rows.append([(x * 0.9, -1.0, 0.15), (x * 0.9, -1.0, 0.5), (x * 0.9, 1.0, 0.5), (x * 0.9, 1.0, 0.15), (x * 0.9, 0.45, -0.5), (x * 0.9, -0.45, -0.5), (x * 0.9, -1.0, 0.15)])
    m.grid(rows, 'pier', cap0=True, cap1=True)
    for y in (-0.6, 0.6):
        m.box((0, y, 0.56), (0.5, 0.25, 0.12), 'legs')
    pack.add(m)

    # 月台雨棚柱：底座、圓柱、頂端托架
    m = Model('column'); m.sharp = 40
    m.box((0, 0, 0.05), (0.42, 0.42, 0.1), 'concrete', bevel=0.02)
    m.cyl((0, 0, 0.1), (0, 0, 3.3), 0.15, 0.13, 10, 'metal', False)
    m.cyl((0, 0, 3.3), (0, 0, 3.5), 0.13, 0.2, 10, 'metal', True)
    m.cyl((0, -0.6, 3.45), (0, 0.6, 3.45), 0.05, 0.05, 6, 'metal', True)
    pack.add(m)

    # 塔台（以 40 公尺高建模，網站依各機場高度縮放）：基座建築、有直條紋的塔身、外擴的管制室（斜玻璃）、走道欄杆、屋頂天線
    m = Model('tower'); m.sharp = 35
    H = 40.0
    m.cyl((0, 0, 0), (0, 0, 6), 13, 13, 24, 'base', True)
    m.cyl((0, 0, 6), (0, 0, 6.4), 13.4, 13.4, 24, 'twr', True)
    prof = [(6.4, 6.6), (H - 11, 3.7), (H - 9.6, 4.0), (H - 9, 8.5), (H - 8.8, 8.8)]
    m.lathe(prof, (0, 0, 0), (0, 0, 1), 24, 'twr')
    for k in range(8):
        g = k / 8 * math.tau
        m.box((math.cos(g) * 5.2, math.sin(g) * 5.2, (H - 11 + 6.4) / 2), (0.5, 0.5, H - 11 - 6.4), 'twr2', rot=Matrix.Rotation(g, 3, 'Z'))
    m.lathe([(H - 8.8, 8.6), (H - 2.6, 10.0)], (0, 0, 0), (0, 0, 1), 24, 'cab')
    for k in range(12):
        g = k / 12 * math.tau
        m.cyl((math.cos(g) * 8.65, math.sin(g) * 8.65, H - 8.8), (math.cos(g) * 10.05, math.sin(g) * 10.05, H - 2.6), 0.09, 0.09, 4, 'frame', False)
    m.cyl((0, 0, H - 2.6), (0, 0, H - 1.7), 10.6, 10.6, 24, 'twr', True)
    m.sphere((0, 0, H - 1.7), 8.8, 8.8, 2.0, 'twr', 24, 4, 2.0, 0, 1)
    m.cyl((0, 0, H - 9.2), (0, 0, H - 8.9), 9.6, 9.6, 24, 'frame', True)  # 走道
    m.cyl((0, 0, H - 8.0), (0, 0, H - 7.95), 9.6, 9.6, 24, 'frame', False)  # 欄杆
    m.cyl((0, 0, H), (0, 0, H + 9), 0.35, 0.12, 6, 'frame', False)
    m.sphere((2.5, 2.5, H + 0.5), 1.0, 1.0, 1.0, 'twr', 10, 6)  # 雷達罩
    m.sphere((0, 0, H + 9.1), 0.25, 0.25, 0.25, 'beacon', 6, 4)
    pack.add(m)

    # 登機廊橋：圓形旋轉台、伸縮的三節方管（一節比一節大）、升降柱與輪子、接機艙。從航廈邊往 +y 伸 38 公尺
    m = Model('jetbridge'); m.sharp = 35
    m.cyl((0, 1.5, 0), (0, 1.5, 7.8), 2.4, 2.4, 14, 'roof', True)
    for k, (y0, y1, w, hh) in enumerate(((2.5, 15, 1.5, 2.8), (14.6, 26, 1.62, 3.0), (25.6, 34.5, 1.74, 3.2))):
        z0 = 4.4 - k * 0.12
        m.box((0, (y0 + y1) / 2, z0 + hh / 2), (w * 2, y1 - y0, hh), 'roof', bevel=0.08)
        for s in (-1, 1):
            m.box((s * w * 1.005, (y0 + y1) / 2, z0 + hh * 0.62), (0.02, (y1 - y0) * 0.92, hh * 0.45), 'glass')
    m.cyl((0, 33, 0.7), (0, 33, 4.2), 0.32, 0.32, 8, 'frame', False)
    m.box((0, 33, 0.55), (2.6, 1.0, 0.4), 'frame', bevel=0.05)
    for s in (-1, 1):
        m.cyl((s * 1.1, 32.6, 0.4), (s * 1.1, 33.4, 0.4), 0.4, 0.4, 10, 'tire', True)
    m.box((0, 36.3, 6.0), (5.0, 3.6, 3.8), 'frame', bevel=0.15)
    m.box((0, 38.05, 6.0), (3.6, 0.2, 3.2), 'rubber', bevel=0.1)
    m.box((0, 36.3, 7.95), (5.2, 3.8, 0.12), 'roof')
    pack.add(m)
