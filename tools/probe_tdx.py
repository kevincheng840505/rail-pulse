"""暫時：探測 TDX 有哪些資料可用（只印筆數與第一筆的欄位，不印金鑰）"""
import json, sys, time, urllib.request, urllib.error
sys.path.insert(0, "tools")
import fetch_tdx as F
tk = F.token()
paths = sys.argv[1:]
for p in paths:
    req = urllib.request.Request("https://tdx.transportdata.tw/api/basic/" + p + ("&" if "?" in p else "?") + "$format=JSON", headers={"authorization": "Bearer " + tk})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.load(r)
        n = len(d) if isinstance(d, list) else ("dict:" + ",".join(list(d.keys())[:8]))
        first = d[0] if isinstance(d, list) and d else d
        if isinstance(first, dict):
            for k in ("TrainTimetables", "StationLiveBoards", "Stations", "TrainLiveBoards", "Lines", "Shapes"):
                if k in first and isinstance(first[k], list):
                    n = f"{n} {k}={len(first[k])}"; first = first[k][0] if first[k] else first
        s = json.dumps(first, ensure_ascii=False)
        print(f"OK  {p}  n={n}  {s[:900]}")
    except urllib.error.HTTPError as e:
        print(f"ERR {p}  HTTP {e.code} {e.read()[:150]!r}")
    except Exception as e:
        print(f"ERR {p}  {e}")
    time.sleep(1.2)
