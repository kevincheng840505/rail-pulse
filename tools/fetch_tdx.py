"""用 GitHub Secrets 裡的 TDX 金鑰抓網站需要的資料，存成靜態 JSON（給 GitHub Actions 定時執行）。

金鑰只存在 GitHub 的 Secrets，不會出現在網站或 repo 裡；網站改讀這裡產生的檔案，
訪客不需要自己的金鑰，也不會有大家共用一把金鑰而超過頻率限制的問題。

用法：TDX_CLIENT_ID=… TDX_CLIENT_SECRET=… python3 tools/fetch_tdx.py <輸出資料夾>
輸出資料夾裡已經有的檔案會沿用，只重抓到期的項目（間隔見 JOBS）。"""
import json, os, sys, time, urllib.parse, urllib.request

# NTMC 新北捷運環狀線、NTDLRT 淡海輕軌、NTALRT 安坑輕軌：TDX 沒有的項目抓不到就略過，網站改用推估班表
OPS = ["TRTC", "TYMC", "TMRT", "KRTC", "KLRT", "NTMC", "NTDLRT", "NTALRT"]
# (路徑, 多久重抓一次（秒）)。TDX 每把金鑰有呼叫額度（原本每 10 分鐘全抓一次，一天約 2,500 次就被停用），
# 所以只有台鐵誤點每一輪都抓，其他變動慢的資料拉長間隔，一天約 600 次
JOBS = [("v2/Rail/TRA/LiveTrainDelay", 0)]
JOBS += [(f"v2/Air/FIDS/Airport/{k}/{ap}", 1800) for ap in ["TPE", "TSA", "KHH", "RMQ"] for k in ["Departure", "Arrival"]]
JOBS += [("v3/Rail/TRA/Alert", 3600), ("v2/Rail/THSR/AlertInfo", 3600)] + [(f"v2/Rail/Metro/Alert/{op}", 3600) for op in OPS]
DAILY = {"v3/Rail/TRA/DailyTrainTimetable/Today", "v2/Rail/THSR/DailyTimetable/Today"}  # 換日後一定重抓
JOBS += [(p, 3 * 3600) for p in sorted(DAILY)]
JOBS += [(f"v2/Rail/Metro/{kind}/{op}", 20 * 3600) for kind in ["S2STravelTime", "Frequency", "FirstLastTimetable"] for op in OPS
         if not (kind == "Frequency" and op == "KLRT")]  # 輕軌沒有班距資料（TDX 回 400）
NIGHT = (1, 5)  # 台灣時間 1:00～5:00 沒有列車，不抓
TW = 8 * 3600
EXIT_NIGHT, EXIT_AUTH = 2, 3  # 給接力 workflow 判斷：夜間略過／金鑰被拒（暫停幾小時，不要一直重試）


def fname(path):
    return path.replace("/", "_") + ".json"


def token():
    """token 有效 24 小時：存在 TDX_TOKEN_CACHE 指的檔案（runner 暫存區，不在要推上去的資料夾裡）重複使用"""
    cache = os.environ.get("TDX_TOKEN_CACHE")
    if cache:
        try:
            c = json.load(open(cache))
            if c["exp"] > time.time() + 600:
                return c["token"]
        except Exception:
            pass
    cid, secret = os.environ.get("TDX_CLIENT_ID", "").strip(), os.environ.get("TDX_CLIENT_SECRET", "").strip()
    if not cid or not secret:
        sys.exit("::error::沒有 TDX 金鑰：請到 repo 的 Settings → Secrets and variables → Actions 設定 TDX_CLIENT_ID 與 TDX_CLIENT_SECRET")
    body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": cid, "client_secret": secret}).encode()
    for attempt in range(3):
        req = urllib.request.Request("https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token", data=body, headers={"content-type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.load(r)
            if cache:
                with open(cache, "w") as fp:
                    json.dump({"token": j["access_token"], "exp": time.time() + int(j.get("expires_in", 3600))}, fp)
            return j["access_token"]
        except urllib.error.HTTPError as e:
            # 印出 TDX 回的錯誤說明（例如 invalid_client、Account disabled），不含金鑰本身
            detail = e.read()[:500].decode("utf-8", "replace").replace(cid, "<id>").replace(secret, "<secret>")
            print(f"TDX 登入失敗 HTTP {e.code}：{detail}")
            if e.code >= 500 or e.code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            print(f"::error::TDX 登入失敗 HTTP {e.code}：{detail}")
            sys.exit(EXIT_AUTH)
    sys.exit("::error::TDX 登入伺服器一直沒回應")


def get(tk, path):
    for attempt in range(5):
        req = urllib.request.Request("https://tdx.transportdata.tw/api/basic/" + path + "?$format=JSON", headers={"authorization": "Bearer " + tk, "accept-encoding": "identity"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 4:
                # 超過頻率限制：照 Retry-After 等，沒給就 5、10、20、40 秒
                try:
                    wait = float(e.headers.get("Retry-After") or 0)
                except ValueError:
                    wait = 0
                time.sleep(max(wait, 5 * 2 ** attempt))
                continue
            raise


def slim(o):
    """拿掉網站用不到的英日韓文名稱（只讀 Zh_tw），台鐵時刻表從 4.4 MB 減到 3.3 MB，手機解析也快一些"""
    if isinstance(o, dict):
        if "Zh_tw" in o:
            o = {k: v for k, v in o.items() if k not in ("En", "Ja", "Kr")}
        return {k: slim(v) for k, v in o.items()}
    if isinstance(o, list):
        return [slim(x) for x in o]
    return o


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "tdx-out"
    os.makedirs(out, exist_ok=True)
    meta_path = os.path.join(out, "meta.json")
    try:
        meta = json.load(open(meta_path, encoding="utf-8"))
    except Exception:
        meta = {}
    files = meta.setdefault("files", {})
    tried = meta.setdefault("failed", {})  # 失敗的項目也記時間，照同樣間隔再試（TDX 沒有的資料不會每輪都白打）
    now = time.time()
    hour = time.gmtime(now + TW).tm_hour
    if NIGHT[0] <= hour < NIGHT[1] and not os.environ.get("TDX_FORCE"):
        print(f"台灣時間 {hour} 點，夜間沒有列車，這輪不抓")
        sys.exit(EXIT_NIGHT)
    today = int((now + TW) // 86400)
    todo = []
    for path, every in JOBS:
        f = fname(path)
        if every and f in files and os.path.exists(os.path.join(out, f)) and now - files[f] < every - 60 \
                and not (path in DAILY and int((files[f] + TW) // 86400) != today):
            continue
        if every and now - tried.get(f, 0) < max(every, 1800) - 60:
            continue
        todo.append((path, f))
    tk, ok, fail = token(), 0, 0
    for path, f in todo:
        try:
            data = get(tk, path)
        except Exception as e:  # 單一項目失敗就沿用舊檔
            print("失敗", path, e)
            tried[f] = int(now)
            fail += 1
            continue
        with open(os.path.join(out, f), "w", encoding="utf-8") as fp:
            json.dump(slim(data), fp, ensure_ascii=False, separators=(",", ":"))
        files[f] = int(now)
        tried.pop(f, None)
        ok += 1
        time.sleep(1.0)  # TDX 對每把金鑰有頻率限制，一秒最多一個請求比較保險
    meta["updated"] = int(now)
    with open(meta_path, "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False, indent=1)
    print(f"更新 {ok} 項，失敗 {fail} 項")
    if ok == 0 and fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
