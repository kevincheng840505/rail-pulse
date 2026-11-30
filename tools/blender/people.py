"""旅客：Blender 做的身體零件（鞋、腿、骨盆、裙子、上身、肩、手臂、前臂與手、脖子、頭、頭髮、帽子、包包、行李箱），
每個零件都做在 [-1, 1] 的方塊裡。網站沿用原本的走路動作程式，把每個零件縮放、擺到原本橢球的位置，
所以十種角色、走路姿勢都不變，只是每個部位的形狀更像人（鞋底、膝蓋、衣領、臉上的鼻子與耳朵、帽沿）。
角色：main = 傳進來的顏色（衣服、褲子、皮膚……），dark = 同色深一點，sole 鞋底，eye 眼睛，white 衣領。"""
import math
from mathutils import Vector, Matrix
from lib import Model


def part(name):
    m = Model('p-' + name)
    m.sharp = 50
    return m


def build(pack, specs):
    # 鞋：鞋底（深色）＋鞋面，前端圓、後跟略高
    m = part('shoe')
    m.box((0.05, 0, -0.78), (2.0, 1.85, 0.42), 'sole', bevel=0.25, seg=2)
    m.sphere((0.12, 0, -0.2), 0.9, 0.9, 0.75, 'main', 12, 6, 2.6, -0.6, 1)
    m.sphere((-0.55, 0, 0.1), 0.42, 0.8, 0.85, 'main', 8, 5, 3)
    pack.add(m)
    # 腿（小腿、大腿）：上粗下細，膝蓋略收
    m = part('leg')
    prof = [(-1, 0.0), (-1, 0.72), (-0.8, 0.8), (-0.3, 0.92), (0.2, 0.98), (0.7, 1.0), (1, 0.9), (1, 0.0)]
    m.lathe([(z, r) for z, r in prof], (0, 0, 0), (0, 0, 1), 10, 'main')
    pack.add(m)
    # 骨盆／褲腰：前後扁的圓角塊，腰帶一圈深色
    m = part('pelvis')
    m.sphere((0, 0, 0), 1, 1, 1, 'main', 12, 6, 2.8, -1, 0.75)
    m.lathe([(0.7, 1.0), (0.95, 0.98), (0.95, 0.0)], (0, 0, 0), (0, 0, 1), 12, 'dark', scale_y=1.0)
    pack.add(m)
    # 裙子：腰小、下襬張開
    m = part('skirt')
    prof = [(1, 0), (1, 0.62), (0.6, 0.72), (0.0, 0.84), (-0.6, 0.95), (-1, 1.0), (-1, 0.0)]
    m.lathe(prof, (0, 0, 0), (0, 0, 1), 14, 'main')
    pack.add(m)
    # 上身：胸口略前凸、腰收，領口一圈白（襯衫領子）
    m = part('torso')
    rows = []
    for k, (z, w, d) in enumerate([(-1, 0.86, 0.85), (-0.6, 0.84, 0.86), (-0.1, 0.92, 0.95), (0.4, 1.0, 1.0), (0.8, 0.98, 0.92), (1.0, 0.7, 0.62)]):
        rows.append([(d * math.cos(g) * (1.06 if math.cos(g) > 0 else 0.96), w * math.sin(g), z) for g in [j / 14 * math.tau for j in range(15)]])
    m.grid(rows, 'main', wrap=True, cap0=True)
    pack.add(m)
    # 肩：圓角塊
    m = part('shoulder')
    m.sphere((0, 0, 0), 1, 1, 1, 'main', 12, 6, 3.2)
    pack.add(m)
    # 上臂：膠囊
    m = part('arm')
    m.lathe([(-1, 0), (-0.9, 0.7), (-0.5, 0.9), (0.4, 1.0), (0.85, 0.85), (1, 0)], (0, 0, 0), (0, 0, 1), 8, 'main')
    pack.add(m)
    # 前臂＋手：下端是手掌（稍扁、比手腕寬）
    m = part('forearm')
    m.lathe([(1, 0), (0.92, 0.8), (0.4, 0.92), (-0.35, 0.72), (-0.45, 0.7)], (0, 0, 0), (0, 0, 1), 8, 'main')
    m.sphere((0, 0, -0.72), 0.85, 1.0, 0.3, 'main', 8, 5)
    pack.add(m)
    # 脖子
    m = part('neck')
    m.cyl((0, 0, -1), (0, 0, 1), 1, 0.92, 8, 'main', False)
    pack.add(m)
    # 頭：下巴略收，鼻子、耳朵、眼睛
    m = part('head')
    rows = []
    for i in range(9):
        th = -math.pi / 2 + math.pi * i / 8
        z = math.sin(th); cr = math.cos(th)
        jaw = 0.82 if z < -0.3 else 1.0
        rows.append([(cr * math.cos(g) * jaw * (1.04 if math.cos(g) > 0 else 1), cr * math.sin(g) * jaw, z) for g in [j / 14 * math.tau for j in range(15)]])
    m.grid(rows, 'main', wrap=True)
    m.sphere((0.98, 0, -0.08), 0.16, 0.13, 0.2, 'main', 6, 4)              # 鼻子
    for s in (-1, 1):
        m.sphere((0, s * 0.97, 0.0), 0.12, 0.08, 0.22, 'main', 6, 4)      # 耳朵
        m.sphere((0.9, s * 0.33, 0.18), 0.06, 0.12, 0.07, 'eye', 6, 3)     # 眼睛
    pack.add(m)
    # 頭髮：蓋住頭頂與後腦，前面留出臉
    m = part('hair')
    rows = []
    for i in range(7):
        th = -0.25 + (math.pi / 2 + 0.25) * i / 6
        row = []
        for j in range(15):
            g = j / 14 * math.tau
            cut = 0.55 if math.cos(g) > 0.35 else 1.0  # 前額只留瀏海
            t2 = -0.25 + (math.pi / 2 + 0.25) * (1 - (1 - i / 6) * cut)
            row.append((math.cos(t2) * math.cos(g) * 1.04, math.cos(t2) * math.sin(g) * 1.04, math.sin(t2) * 1.02))
        rows.append(row)
    m.grid(rows, 'main', wrap=True)
    pack.add(m)
    # 長髮：垂在後面，下端微微外翻
    m = part('hairlong')
    m.sphere((0, 0, 0), 1, 1, 1, 'main', 10, 6, 2.4)
    pack.add(m)
    # 帽子：帽頂＋前方帽沿
    m = part('cap')
    m.sphere((0, 0, -0.3), 1, 1, 1.3, 'main', 12, 5, 2.2, 0, 1)
    m.box((0.95, 0, -0.28), (0.9, 1.3, 0.12), 'main', bevel=0.04)
    m.sphere((0, 0, 1.0), 0.12, 0.12, 0.08, 'dark', 6, 3)
    pack.add(m)
    # 包包：圓角塊＋蓋子＋扣環
    m = part('bag')
    m.box((0, 0, 0), (2, 2, 2), 'main', bevel=0.35, seg=2)
    m.box((0, 0, 0.55), (2.08, 2.08, 0.9), 'dark', bevel=0.3, seg=2)
    m.box((1.04, 0, 0.1), (0.1, 0.4, 0.3), 'white')
    pack.add(m)
    # 行李箱：直條紋的硬殼、四角圓
    m = part('suitcase')
    m.box((0, 0, 0), (2, 2, 2), 'main', bevel=0.25, seg=2)
    for y in (-0.5, 0, 0.5):
        m.box((0, y, 0), (2.04, 0.08, 1.8), 'dark')
    m.box((0, 0, 1.03), (0.5, 0.5, 0.08), 'dark')
    pack.add(m)
