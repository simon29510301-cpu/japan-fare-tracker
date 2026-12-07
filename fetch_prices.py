#!/usr/bin/env python3
"""每天查一次三條路線的最低直飛總價，附加到 data/prices.csv。

資料來源：SerpApi 的 Google Flights API（需要環境變數 SERPAPI_KEY）。
測試用：設定 MOCK_DIR 時改讀該資料夾裡的 JSON，不會連網。
"""
import csv, json, os, sys, urllib.parse, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(ROOT, "data", "prices.csv")
FIELDS = ["query_date", "query_time", "route_id", "route_name", "total_twd", "fare_twd", "bag_fee_twd",
          "outbound", "return", "searches_used", "note"]
API = "https://serpapi.com/search.json"


class Client:
    def __init__(self, key, mock_dir=None):
        self.key, self.mock_dir, self.used = key, mock_dir, 0

    def search(self, params):
        self.used += 1
        if self.mock_dir:
            name = params.get("departure_token") or params.get("_mock")
            with open(os.path.join(self.mock_dir, f"{name}.json"), encoding="utf-8") as f:
                data = json.load(f)
        else:
            q = {k: v for k, v in params.items() if not k.startswith("_")}
            q["api_key"] = self.key
            url = API + "?" + urllib.parse.urlencode(q)
            with urllib.request.urlopen(url, timeout=120) as r:
                data = json.load(r)
        if data.get("error"):
            # 「沒有結果」也會以 error 回傳，交由呼叫端處理
            return {"_error": data["error"]}
        return data

    def searches_left(self):
        if self.mock_dir:
            return 999
        try:
            with urllib.request.urlopen("https://serpapi.com/account.json?api_key=" + self.key, timeout=60) as r:
                return json.load(r).get("total_searches_left", 999)
        except Exception:
            return 999


def options(data):
    return (data.get("best_flights") or []) + (data.get("other_flights") or [])


def carrier(opt):
    fn = (opt["flights"][0].get("flight_number") or "").replace(" ", "")
    return fn[:2].upper()


def describe(opt):
    f = opt["flights"][0]
    return (f"{f.get('flight_number','')} {f.get('airline','')} "
            f"{f['departure_airport']['id']} {f['departure_airport']['time']}→"
            f"{f['arrival_airport']['id']} {f['arrival_airport']['time'][-5:]}")


def ok_leg(opt, date, earliest=None, latest=None):
    """只接受單一航段（直飛），並再次確認起飛日期與時間。"""
    fl = opt.get("flights") or []
    if len(fl) != 1 or not opt.get("price"):
        return False
    t = fl[0]["departure_airport"]["time"]  # "2027-04-26 08:30"
    d, hm = t[:10], t[11:16].zfill(5)
    if d != date:
        return False
    if earliest and hm < earliest:
        return False
    if latest and hm > latest:
        return False
    return True


def run_two_one_ways(cli, cfg, route, base, bag):
    """開口行程拆成兩張單程票分開買：去程 台灣→japan_in，回程 japan_out→台灣。"""
    tw = cfg["taiwan_airports"]
    legs = [("out", tw, route["japan_in"], cfg["outbound_date"], cfg["outbound_times"], None, cfg["outbound_latest_hhmm"]),
            ("ret", route["japan_out"], tw, cfg["return_date"], cfg["return_times"], cfg["return_earliest_hhmm"], None)]
    picked = {}
    for name, dep, arr, date, times, earliest, latest in legs:
        params = dict(base, type=2, departure_id=dep, arrival_id=arr, outbound_date=date, outbound_times=times,
                      _mock=f"{route['id']}-{name}")
        data = cli.search(params)
        opts = [o for o in options(data) if ok_leg(o, date, earliest=earliest, latest=latest)]
        if not opts:
            return None, data.get("_error", "沒有符合條件的" + ("去程" if name == "out" else "回程") + "直飛")
        picked[name] = min(opts, key=lambda o: o["price"] + bag(carrier(o)))
    o, r = picked["out"], picked["ret"]
    fee = bag(carrier(o)) + bag(carrier(r))
    return {"total_twd": o["price"] + r["price"] + fee, "fare_twd": o["price"] + r["price"], "bag_fee_twd": fee,
            "outbound": describe(o), "return": describe(r)}, "兩張單程票"


def run_route(cli, cfg, route, allow_followups):
    n = cfg["passengers"]["adults"]
    fees = {k: v for k, v in cfg["checked_bag_fee_twd_per_person_per_leg"].items() if not k.startswith("_")}
    bag = lambda code: fees.get(code, 0) * n
    tw = cfg["taiwan_airports"]
    base = {"engine": "google_flights", "adults": n, "currency": cfg["currency"], "hl": "zh-TW", "gl": "tw",
            "stops": 1}
    if route["type"] == "two_one_ways":
        return run_two_one_ways(cli, cfg, route, base, bag)
    if route["type"] == "round_trip":
        params = dict(base, type=1, departure_id=tw, arrival_id=route["japan_in"],
                      outbound_date=cfg["outbound_date"], return_date=cfg["return_date"],
                      outbound_times=cfg["outbound_times"], return_times=cfg["return_times"])
    else:
        legs = [{"departure_id": tw, "arrival_id": route["japan_in"], "date": cfg["outbound_date"],
                 "times": cfg["outbound_times"]},
                {"departure_id": route["japan_out"], "arrival_id": tw, "date": cfg["return_date"],
                 "times": cfg["return_times"]}]
        params = dict(base, type=3, multi_city_json=json.dumps(legs, separators=(",", ":")))
    params["_mock"] = route["id"]

    data = cli.search(params)
    outs = [o for o in options(data) if ok_leg(o, cfg["outbound_date"], latest=cfg["outbound_latest_hhmm"])]
    if not outs:
        return None, data.get("_error", "沒有符合條件的去程直飛")
    outs.sort(key=lambda o: o["price"] + bag(carrier(o)))

    k = route.get("followups", 0) if allow_followups else 0
    if k == 0:
        o = outs[0]
        fee = bag(carrier(o)) * 2  # 假設回程同一家航空
        return {"total_twd": o["price"] + fee, "fare_twd": o["price"], "bag_fee_twd": fee,
                "outbound": describe(o), "return": "（未查回程，假設同航空）"}, ""

    # 去程候選：依「票價＋去程行李費」最便宜的前 k 個，且航空公司不重複
    cands, seen = [], set()
    for o in outs:
        if carrier(o) not in seen and o.get("departure_token"):
            cands.append(o); seen.add(carrier(o))
        if len(cands) >= k:
            break
    best = None
    for o in cands:
        p2 = {kk: vv for kk, vv in params.items() if kk != "_mock"}
        p2["departure_token"] = o["departure_token"]
        rets = [r for r in options(cli.search(p2))
                if ok_leg(r, cfg["return_date"], earliest=cfg["return_earliest_hhmm"])]
        for r in rets:
            fee = bag(carrier(o)) + bag(carrier(r))
            tot = r["price"] + fee  # 第二步回傳的 price 是整趟行程總價
            if best is None or tot < best["total_twd"]:
                best = {"total_twd": tot, "fare_twd": r["price"], "bag_fee_twd": fee,
                        "outbound": describe(o), "return": describe(r)}
    if best is None:
        return None, "沒有符合條件的回程直飛"
    return best, ""


def main():
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    mock = os.environ.get("MOCK_DIR")
    key = os.environ.get("SERPAPI_KEY", "")
    if not key and not mock:
        sys.exit("缺少 SERPAPI_KEY")
    cli = Client(key, mock)
    now = datetime.now(ZoneInfo("Asia/Taipei"))
    today = now.strftime("%Y-%m-%d")

    rows = []
    if os.path.exists(CSV_PATH):
        rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8")))
    done = {(r["query_date"], r["route_id"]) for r in rows if r["total_twd"]}

    left = cli.searches_left()
    allow = left >= cfg["min_searches_left_for_followups"]
    new = []
    for route in cfg["routes"]:
        if (today, route["id"]) in done and not os.environ.get("FORCE"):
            print(f"{route['id']}: 今天已有資料，略過"); continue
        before = cli.used
        try:
            res, note = run_route(cli, cfg, route, allow)
        except Exception as e:  # 單一路線失敗不影響其他路線
            res, note = None, f"錯誤：{e}"
        row = {f: "" for f in FIELDS}
        row.update(query_date=today, query_time=now.strftime("%H:%M"), route_id=route["id"],
                   route_name=route["name"], searches_used=cli.used - before, note=note)
        if not allow and route.get("followups"):
            row["note"] = (row["note"] + "；本月查詢額度將盡，未查回程").lstrip("；")
        if res:
            row.update(res)
        new.append(row)
        print(route["id"], row["total_twd"] or "—", row["outbound"], "|", row["return"], row["note"])

    rows = [r for r in rows if (r["query_date"], r["route_id"]) not in {(n["query_date"], n["route_id"]) for n in new}] + new
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    print(f"本次用掉 {cli.used} 次查詢；執行前剩 {left} 次")


if __name__ == "__main__":
    main()
