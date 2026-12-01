"""用 Blender（bpy 模組，無介面）重建網站上所有的 3D 模型。

  pip install bpy            # Blender 5.x 的 Python 模組
  node tools/blender/specs.mjs > tools/blender/specs.json
  python3 tools/blender/build.py [組名…]

輸出到 models/：每組一個 .bin（網站讀的壓縮網格）和 models/glb/ 底下同名的 .glb（給人用 Blender 打開看）。
不給組名就全部重建。組名：tr-<車型>-hi、tr-<車型>-lo、pl-<機型>-hi、pl-<機型>-lo、people、props、landmarks、lm-n／lm-c／lm-s／lm-e（第三批以後依地區分包的地標）
"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import lib
from lib import Pack

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'models')
specs = json.load(open(os.path.join(HERE, 'specs.json')))


def groups():
    import trains, planes, people, props, landmarks
    g = {}
    for key in specs['LIVERY']:
        g['tr-%s' % key] = (lambda k: lambda: build_pair(lambda hi, lo, rep: trains.build_train(k, specs, hi, lo, rep), 'tr-' + k))(key)
    for t in specs['AC_TYPES']:
        g['pl-%s' % t] = (lambda k: lambda: build_pair(lambda hi, lo, rep: planes.build_plane(k, specs, hi, lo, rep), 'pl-' + k))(t)
    g['people'] = lambda: build_one(lambda p: people.build(p, specs), 'people')
    g['props'] = lambda: build_one(lambda p: props.build(p, specs), 'props')
    g['landmarks'] = lambda: build_one(lambda p: landmarks.build(p, specs), 'landmarks')
    # 第三批以後依地區分包：北 n、中 c、南 s、東 e（含綠島），外島 i（澎湖、金門、馬祖）
    import landmarks3
    for r in 'ncsei':
        g['lm-' + r] = (lambda r: lambda: build_one(lambda p: landmarks3.build_region(p, r, LM_MODULES()), 'lm-' + r))(r)
    return g


def LM_MODULES():
    import landmarks3, landmarks4, landmarks5, landmarks6, landmarks7
    return [landmarks3, landmarks4, landmarks5, landmarks6, landmarks7]


manifest = {}


def build_pair(fn, name):
    lib.reset()
    hi, lo = Pack(name + '-hi'), Pack(name + '-lo')
    rep = {}
    fn(hi, lo, rep)
    for p in (hi, lo):
        path, tris, size = p.write(OUT)
        manifest[p.name] = {'models': [m[0] for m in p.models], 'tris': tris, 'bytes': size}
        print('  %-22s %6d 三角形  %7.1f KB' % (p.name, tris, size / 1024))


def build_one(fn, name):
    lib.reset()
    p = Pack(name)
    fn(p)
    path, tris, size = p.write(OUT)
    manifest[p.name] = {'models': [m[0] for m in p.models], 'tris': tris, 'bytes': size}
    print('  %-22s %6d 三角形  %7.1f KB' % (p.name, tris, size / 1024))


if __name__ == '__main__':
    want = sys.argv[1:]
    G = groups()
    mp = os.path.join(OUT, 'manifest.json')
    if os.path.exists(mp): manifest.update(json.load(open(mp)))
    for name, fn in G.items():
        if want and not any(name == w or name.startswith(w) for w in want): continue
        t = time.time()
        print(name)
        fn()
        print('  （%.1f 秒）' % (time.time() - t))
    json.dump(dict(sorted(manifest.items())), open(mp, 'w'), ensure_ascii=False, indent=1)
