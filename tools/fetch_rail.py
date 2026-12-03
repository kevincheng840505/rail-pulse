"""從 OpenStreetMap（Overpass API）下載台灣軌道線形，算出每兩個相鄰車站之間沿著真實軌道的路徑。

輸出 data/rail.json：
  {"segments": {"TRA:基隆|三坑": [[lon, lat], ...], ...}, "source": ..., "generated": ...}
鍵值的車站順序與 src/data.js 中路線的列車順序相同；反方向由前端自行反轉。
找不到合理路徑的區間不輸出，前端會改用兩站直線。

用法：python3 tools/fetch_rail.py [overpass.json]
  給了檔案就直接讀檔（離線測試用），否則向 Overpass API 下載。
"""
import heapq
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BBOX = (21.85, 119.95, 25.35, 122.05)  # 台灣本島（南, 西, 北, 東）
ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
QUERY = """[out:json][timeout:600];
(
  way["railway"~"^(rail|subway|light_rail|narrow_gauge|monorail)$"]({s},{w},{n},{e});
  node["railway"~"^(station|halt|stop)$"]["name"]({s},{w},{n},{e});
  node["railway"="level_crossing"]({s},{w},{n},{e});
);
out body geom;""".format(s=BBOX[0], w=BBOX[1], n=BBOX[2], e=BBOX[3])

# 阿里山林鐵各站里程（公里），補洞時依比例放車站
AFR_KM = {"嘉義": 0, "北門": 1.6, "鹿麻產": 6.9, "竹崎": 14.2, "木屐寮": 17.1, "樟腦寮": 21.6, "獨立山": 27.3, "梨園寮": 30.7,
          "交力坪": 34.0, "水社寮": 37.6, "奮起湖": 45.7, "多林": 49.6, "十字路": 54.1, "屏遮那": 59.1, "二萬平": 66.6, "阿里山": 71.4}

# 不適合用來規劃營運路線的側線
SKIP_SERVICE = {"yard", "siding", "spur"}


def download():
    body = urllib.parse.urlencode({"data": QUERY}).encode()
    last = None
    for url in ENDPOINTS:
        for attempt in range(2):
            try:
                print("下載", url, "第", attempt + 1, "次", flush=True)
                req = urllib.request.Request(url, data=body, headers={"User-Agent": "waiting-room/1.0 (github.com/kevincheng840505/waiting-room)"})
                with urllib.request.urlopen(req, timeout=900) as r:
                    return json.load(r)
            except Exception as e:  # noqa: BLE001 - 換下一個伺服器
                last = e
                print("失敗：", e, flush=True)
                time.sleep(20)
    raise SystemExit("所有 Overpass 伺服器都失敗：%s" % last)


def haversine(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def load_network():
    """從 src/data.js 讀出各系統車站座標與路線車站順序。"""
    js = (ROOT / "src" / "data.js").read_text(encoding="utf-8")
    stations = {}
    for sys_, block in re.findall(r"^(\w+): `([^`]*)`", js, re.M):
        for row in block.strip().splitlines():
            name, lat, lon = row.split(",")
            stations[(sys_, name.strip())] = (float(lon), float(lat))
    lines = []
    for sys_, st in re.findall(r"\{ sys:'(\w+)', id:'\w+',[^}]*?st:'([^']+)'", js):
        lines.append((sys_, st.split(" ")))
    return stations, lines


def norm(name):
    """把站名正規化，方便比對 OSM 與本專案的命名差異。"""
    n = name.replace("臺", "台").replace(" ", "")
    n = re.sub(r"^(高鐵|台鐵|捷運)", "", n)
    n = re.sub(r"[（(].*?[)）]", "", n)
    n = re.sub(r"(車站|站)$", "", n)
    return n


def way_class(tags):
    rw = tags.get("railway")
    if rw in ("subway", "light_rail", "monorail"):
        return "metro"
    if rw == "narrow_gauge":
        return "ng"  # 762 mm 窄軌：阿里山林鐵（台鐵是 1067 mm，在 OSM 是 railway=rail）
    if tags.get("highspeed") == "yes":
        return "hsr"
    return "rail"


# 各系統可走的軌道類別（依序嘗試）
SYSTEM_CLASSES = {
    "TRA": [("rail",)],
    "THSR": [("hsr",), ("hsr", "rail")],
    "TRTC": [("metro",), ("metro", "rail")],
    "TYMC": [("metro", "rail")],
    "TMRT": [("metro",), ("metro", "rail")],
    "KRTC": [("metro",), ("metro", "rail")],
    "KLRT": [("metro",), ("metro", "rail")],
    "NTM": [("metro",), ("metro", "rail")],
    "AFR": [("ng",), ("ng", "rail")],
}


class Graph:
    def __init__(self, ways, classes):
        self.coord = {}
        self.adj = {}
        for w in ways:
            if w["cls"] not in classes:
                continue
            ids, geom = w["nodes"], w["geometry"]
            for i, nid in enumerate(ids):
                self.coord[nid] = (geom[i]["lon"], geom[i]["lat"])
            for a, b in zip(ids, ids[1:]):
                d = haversine(self.coord[a], self.coord[b])
                self.adj.setdefault(a, []).append((b, d))
                self.adj.setdefault(b, []).append((a, d))
        # 0.01 度格網，加速找最近節點
        self.grid = {}
        for nid, (lon, lat) in self.coord.items():
            self.grid.setdefault((int(lon * 100), int(lat * 100)), []).append(nid)

    def near(self, p, max_m):
        """回傳 max_m 公尺內所有軌道節點與距離（同一站附近常有多條路線的軌道）。"""
        cells = int(max_m / 1000) + 1
        gx, gy = int(p[0] * 100), int(p[1] * 100)
        out = []
        for dx in range(-cells, cells + 1):
            for dy in range(-cells, cells + 1):
                for nid in self.grid.get((gx + dx, gy + dy), ()):
                    d = haversine(p, self.coord[nid])
                    if d < max_m:
                        out.append((nid, d))
        return out

    def path(self, pa, pb, radius, limit):
        """從 A 站附近任一軌道節點走到 B 站附近任一節點的最短路徑。

        離站的距離也算進成本，避免吸附到隔壁路線的軌道；總長超過 limit 視為繞路，不採用。
        """
        src, dst = self.near(pa, radius), dict(self.near(pb, radius))
        if not src or not dst:
            return None, None
        dist, prev, pq = {}, {}, []
        for nid, d in src:
            c = d * 2
            if c < dist.get(nid, 1e18):
                dist[nid] = c
                heapq.heappush(pq, (c, nid))
        best, best_n = 1e18, None
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, 1e18) or d > limit or d >= best:
                continue
            if u in dst and d + dst[u] * 2 < best:
                best, best_n = d + dst[u] * 2, u
            for v, w in self.adj.get(u, ()):
                nd = d + w
                if nd < dist.get(v, 1e18):
                    dist[v], prev[v] = nd, u
                    heapq.heappush(pq, (nd, v))
        if best_n is None or best > limit:
            return None, None
        out = [best_n]
        while out[-1] in prev:
            out.append(prev[out[-1]])
        out.reverse()
        return [self.coord[n] for n in out], best


def seg_dist(p, a, b):
    """點 p 到線段 ab 的距離（公尺，近似平面）。"""
    kx, ky = 111320 * math.cos(math.radians(p[1])), 110570
    ax, ay, bx, by = (a[0] - p[0]) * kx, (a[1] - p[1]) * ky, (b[0] - p[0]) * kx, (b[1] - p[1]) * ky
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, -(ax * dx + ay * dy) / L2))
    return math.hypot(ax + dx * t, ay + dy * t)


def simplify(pts, tol_m=12):
    """Douglas-Peucker（以公尺為單位的近似平面）。"""
    if len(pts) < 3:
        return pts
    lat0 = math.radians(pts[0][1])
    kx, ky = 111320 * math.cos(lat0), 110570
    xy = [(p[0] * kx, p[1] * ky) for p in pts]
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = xy[i], xy[j]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy) or 1e-9
        best, bi = 0, -1
        for k in range(i + 1, j):
            d = abs(dy * (xy[k][0] - x1) - dx * (xy[k][1] - y1)) / L
            if d > best:
                best, bi = d, k
        if best > tol_m:
            keep[bi] = True
            stack += [(i, bi), (bi, j)]
    return [p for p, k in zip(pts, keep) if k]


def main():
    raw = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else download()
    ways, osm_st, xings = [], {}, []
    for el in raw.get("elements", []):
        if el.get("type") == "node":
            if el.get("tags", {}).get("railway") == "level_crossing":
                xings.append((el["lon"], el["lat"]))
                continue
            nm = el.get("tags", {}).get("name")
            if nm:
                osm_st.setdefault(norm(nm), []).append((el["lon"], el["lat"]))
            continue
        if el.get("type") != "way" or "geometry" not in el or "nodes" not in el:
            continue
        tags = el.get("tags", {})
        if tags.get("service") in SKIP_SERVICE or tags.get("usage") in ("industrial", "military"):
            continue
        # 觀光鐵道只留窄軌（阿里山林鐵），其他（糖鐵、園區小火車）不要拿來規劃台鐵路線
        if tags.get("usage") == "tourism" and tags.get("railway") != "narrow_gauge":
            continue
        ways.append({"nodes": el["nodes"], "geometry": el["geometry"], "cls": way_class(tags)})
    print("軌道路段", len(ways), flush=True)

    stations, lines = load_network()
    # 以 OSM 車站位置校正本專案的近似座標（同名且 3 公里內）
    moved = 0
    for key, p in list(stations.items()):
        cands = [q for q in osm_st.get(norm(key[1]), []) if haversine(p, q) < 3000]
        if cands:
            stations[key] = min(cands, key=lambda q: haversine(p, q))
            moved += 1
    print("以 OSM 校正車站位置", moved, "/", len(stations), flush=True)
    graphs = {}
    snapped = {}
    segments, missing = {}, []
    for sys_, names in lines:
        options = SYSTEM_CLASSES[sys_]
        for a, b in zip(names, names[1:]):
            key = "%s:%s|%s" % (sys_, a, b)
            rkey = "%s:%s|%s" % (sys_, b, a)
            if key in segments or rkey in segments:
                continue
            pa, pb = stations[(sys_, a)], stations[(sys_, b)]
            straight = haversine(pa, pb)
            found = None
            for classes in options:
                g = graphs.get(classes) or graphs.setdefault(classes, Graph(ways, set(classes)))
                pts = None
                # 先在車站附近 400 公尺找，找不到再放寬；繞路超過直線 1.45 倍不採用
                for radius in (400, 1200):
                    pts, _ = g.path(pa, pb, radius, limit=straight * 1.45 + radius * 2 + 800)
                    if pts:
                        break
                if pts:
                    found = pts
                    snapped.setdefault("%s:%s" % (sys_, a), pts[0])
                    snapped.setdefault("%s:%s" % (sys_, b), pts[-1])
                    break
            if not found:
                missing.append(key)
                continue
            # 區間頭尾接到車站位置，前端列車停站與行駛時才不會跳動
            sa, sb = snapped["%s:%s" % (sys_, a)], snapped["%s:%s" % (sys_, b)]
            found = [sa] + [q for q in found if q != sa and q != sb] + [sb]
            segments[key] = [[round(x, 5), round(y, 5)] for x, y in simplify(found)]

    # 補洞：連續幾個區間找不到線形（通常是中間的車站在 OSM 沒有站名、座標又差太遠，例如阿里山林鐵獨立山的螺旋線），
    # 改從前後有線形的車站之間整段找路，再把中間的車站放到路徑上離它最近的點、切成一段段
    filled = 0
    for sys_, names in lines:
        i = 0
        while i < len(names) - 1:
            if ("%s:%s|%s" % (sys_, names[i], names[i + 1])) not in missing:
                i += 1
                continue
            j = i + 1
            while j < len(names) - 1 and ("%s:%s|%s" % (sys_, names[j], names[j + 1])) in missing:
                j += 1
            a, b = names[i], names[j]
            pa = snapped.get("%s:%s" % (sys_, a), stations[(sys_, a)])
            pb = snapped.get("%s:%s" % (sys_, b), stations[(sys_, b)])
            chain = sum(haversine(stations[(sys_, names[k])], stations[(sys_, names[k + 1])]) for k in range(i, j))
            k_lim = 3.5 if sys_ == "AFR" else 1.6
            pts = None
            for classes in SYSTEM_CLASSES[sys_]:
                g = graphs.get(classes) or graphs.setdefault(classes, Graph(ways, set(classes)))
                pts, _ = g.path(pa, pb, 400, limit=chain * k_lim + 2000)
                if pts:
                    break
            if pts and sys_ == "AFR" and all(names[k] in AFR_KM for k in range(i, j + 1)):
                # 林鐵山區車站座標不準：依官方里程比例切
                cum = [0]
                for m in range(1, len(pts)):
                    cum.append(cum[-1] + haversine(pts[m - 1], pts[m]))
                k0, k1 = AFR_KM[names[i]], AFR_KM[names[j]]
                cuts = [0]
                for k in range(i + 1, j):
                    want = cum[-1] * (AFR_KM[names[k]] - k0) / (k1 - k0)
                    cuts.append(max(cuts[-1] + 1, min(len(pts) - 2, min(range(len(pts)), key=lambda m: abs(cum[m] - want)))))
                cuts.append(len(pts) - 1)
            elif pts:
                cuts, lo = [0], 0
                for k in range(i + 1, j):
                    q = stations[(sys_, names[k])]
                    best = min(range(lo, len(pts)), key=lambda m: haversine(pts[m], q))
                    best = max(best, lo + 1) if best < len(pts) - 1 else len(pts) - 2
                    cuts.append(best)
                    lo = best
                cuts.append(len(pts) - 1)
            if pts and all(cuts[m] < cuts[m + 1] for m in range(len(cuts) - 1)):
                for m in range(len(cuts) - 1):
                    key = "%s:%s|%s" % (sys_, names[i + m], names[i + m + 1])
                    seg = pts[cuts[m]:cuts[m + 1] + 1]
                    segments[key] = [[round(x, 5), round(y, 5)] for x, y in simplify(seg)]
                    missing.remove(key)
                    filled += 1
                for m in range(1, len(cuts) - 1):
                    snapped["%s:%s" % (sys_, names[i + m])] = pts[cuts[m]]
            i = j
    print("補洞", filled, "個區間", flush=True)

    # 平交道：OSM 的 railway=level_crossing（道路與鐵路平面交叉），只留落在台鐵、林鐵區間線形 20 公尺內的
    crossings = {}
    grid = {}
    for key, pts in segments.items():
        if not key.startswith(("TRA:", "AFR:")):
            continue
        for i, p in enumerate(pts):
            grid.setdefault((int(p[0] * 200), int(p[1] * 200)), []).append((key, i))
    for q in xings:
        gx, gy = int(q[0] * 200), int(q[1] * 200)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for key, i in grid.get((gx + dx, gy + dy), ()):
                    pts = segments[key]
                    for j in (i - 1, i):
                        if j < 0 or j + 1 >= len(pts):
                            continue
                        d = seg_dist(q, pts[j], pts[j + 1])
                        if d < 20 and (best is None or d < best[0]):
                            best = (d, key)
        if best:
            crossings.setdefault(best[1], []).append([round(q[0], 6), round(q[1], 6)])
    print("平交道", sum(len(v) for v in crossings.values()), "/", len(xings), flush=True)

    out = {
        "source": "© OpenStreetMap contributors (ODbL)",
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "segments": segments,
        "crossings": crossings,
        # 車站在軌道上的位置；沒有軌道線形的車站用 OSM 校正後的座標
        "stations": {k: [round(v[0], 5), round(v[1], 5)] for k, v in
                     {**{"%s:%s" % k: v for k, v in stations.items()}, **snapped}.items()},
    }
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "rail.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("完成：%d 個區間有軌道線形，%d 個改用直線" % (len(segments), len(missing)))
    for k in missing:
        print("  直線：", k)


if __name__ == "__main__":
    main()
