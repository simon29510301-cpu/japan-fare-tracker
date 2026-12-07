#!/usr/bin/env python3
"""讀 data/prices.csv，產生 docs/index.html（互動折線圖）與 docs/chart.png（README 用）。"""
import csv, json, os

ROOT = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(ROOT, "data", "prices.csv")
DOCS = os.path.join(ROOT, "docs")
# 已用色盲模擬驗證過的三色（藍、橘、青綠），顏色固定跟著路線走
COLORS = {"TOY": ("#257de0", "#338ced"), "NGO": ("#f47230", "#e76624"), "NGO-KMQ": ("#00b894", "#00a888")}


def load():
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8"))) if os.path.exists(CSV_PATH) else []
    series = []
    for r in cfg["routes"]:
        pts = [{"d": x["query_date"], "v": int(float(x["total_twd"])), "fare": x["fare_twd"], "bag": x["bag_fee_twd"],
                "out": x["outbound"], "ret": x["return"]}
               for x in rows if x["route_id"] == r["id"] and x["total_twd"]]
        pts.sort(key=lambda p: p["d"])
        series.append({"id": r["id"], "name": r["name"], "light": COLORS[r["id"]][0], "dark": COLORS[r["id"]][1],
                       "pts": pts})
    return cfg, series


HTML = r"""<!DOCTYPE html>
<html lang="zh-Hant-TW"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#257de0">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="機票追蹤">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="icon-180.png">
<link rel="icon" href="icon-192.png">
<title>2027/4/26–5/3 日本機票每日價格</title>
<style>
:root{--surface:#fff;--page:#f9f9f9;--ink:#191919;--ink2:#666;--grid:#e7e7e7;--axis:#c2c2c2;--border:rgba(11,11,11,.1)}
@media (prefers-color-scheme:dark){:root{--surface:#191919;--page:#0b0b0b;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--border:rgba(255,255,255,.1)}}
body{margin:0;background:var(--page);color:var(--ink);font:15px/1.5 -apple-system,"PingFang TC","Noto Sans TC","Microsoft JhengHei",sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px;overflow-x:hidden}#chart svg{display:block;max-width:100%}
@media (max-width:600px){.tile .v{font-size:20px}.tiles{gap:8px}.card{padding:12px}}
h1{font-size:22px;margin:0 0 4px}.sub{color:var(--ink2);margin:0 0 16px;font-size:14px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px;margin-bottom:16px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));gap:12px;margin-bottom:16px}
.tile .k{color:var(--ink2);font-size:13px;display:flex;align-items:center;gap:6px}.tile .v{font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.tile .d{font-size:13px;color:var(--ink2)}
.sw{width:10px;height:10px;border-radius:50%;display:inline-block}
.legend{display:flex;gap:16px;flex-wrap:wrap;color:var(--ink2);font-size:13px;margin-bottom:8px}
svg text{fill:var(--ink2);font-size:12px}
#tip{position:fixed;pointer-events:none;background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:8px 10px;font-size:13px;box-shadow:0 4px 16px rgba(0,0,0,.12);display:none;max-width:360px}
#tip .row{display:flex;gap:6px;align-items:baseline}#tip .row b{font-variant-numeric:tabular-nums;margin-left:auto;padding-left:12px}
#tip .det{color:var(--ink2);font-size:12px;margin:0 0 4px 16px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--grid)}td.n{text-align:right;font-variant-numeric:tabular-nums}
details summary{cursor:pointer;color:var(--ink2)}
.empty{color:var(--ink2);padding:40px;text-align:center}
</style></head><body><main>
<h1>日本機票每日最低總價</h1>
<p class="sub">去程 2027/4/25 22:00 至 4/26 12:00 從台灣起飛，回程 2027/5/3 12:00 後從日本起飛、當晚 24:00 前抵達台灣。只算直飛，2 位成人，含每人 1 件托運（廉航已加行李費，估計值）。資料來源 Google Flights（經 SerpApi），每天台灣時間約 10:00 更新。</p>
<div class="tiles" id="tiles"></div>
<div class="card"><div class="legend" id="legend"></div><div id="chart"></div></div>
<div class="card"><details><summary>表格檢視與航班明細</summary><div id="table" style="overflow-x:auto"></div></details></div>
<p class="sub">最後更新：__UPDATED__</p>
</main><div id="tip"></div>
<script>
const S=__DATA__;
const dark=matchMedia('(prefers-color-scheme: dark)').matches;
const col=s=>dark?s.dark:s.light;
const fmt=v=>'NT$'+v.toLocaleString('en-US');
const ns='http://www.w3.org/2000/svg';
function el(t,a,p){const e=document.createElementNS(ns,t);for(const k in a)e.setAttribute(k,a[k]);p&&p.appendChild(e);return e}
// 摘要
const tiles=document.getElementById('tiles');
S.forEach(s=>{const p=s.pts,last=p[p.length-1];let h=`<div class="k"><span class="sw" style="background:${col(s)}"></span>${s.name}</div>`;
 if(last){const min=Math.min(...p.map(x=>x.v));const prev=p[p.length-2];const dd=prev?last.v-prev.v:null;
  h+=`<div class="v">${fmt(last.v)}</div><div class="d">${dd===null?'首日資料':(dd===0?'與前一天相同':(dd>0?'比前一天 +':'比前一天 −')+Math.abs(dd).toLocaleString())}　｜　期間最低 ${fmt(min)}</div>`}
 else h+='<div class="v">—</div><div class="d">尚無資料</div>';
 tiles.insertAdjacentHTML('beforeend',`<div class="card tile" style="margin:0">${h}</div>`)});
document.getElementById('legend').innerHTML=S.map(s=>`<span><span class="sw" style="background:${col(s)}"></span> ${s.name}</span>`).join('');
// 折線圖
const dates=[...new Set(S.flatMap(s=>s.pts.map(p=>p.d)))].sort();
const box=document.getElementById('chart');
if(!dates.length){box.innerHTML='<div class="empty">還沒有資料，第一次執行後就會出現。</div>'}else{
const narrow=box.clientWidth<600,W=Math.max(box.clientWidth,280),H=narrow?300:380,m={l:narrow?44:72,r:narrow?12:110,t:12,b:36},iw=W-m.l-m.r,ih=H-m.t-m.b;
const vals=S.flatMap(s=>s.pts.map(p=>p.v));let lo=Math.min(...vals),hi=Math.max(...vals);const pad=Math.max((hi-lo)*.15,2000);lo-=pad;hi+=pad;
const step=[1000,2000,5000,10000,20000,50000].find(x=>(hi-lo)/x<=6)||100000;lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
const x=i=>m.l+(dates.length===1?iw/2:i*iw/(dates.length-1)),y=v=>m.t+ih-(v-lo)/(hi-lo)*ih;
const svg=el('svg',{viewBox:`0 0 ${W} ${H}`,width:'100%',role:'img','aria-label':'三條路線每日最低機票總價折線圖'},box);
for(let v=lo;v<=hi;v+=step){el('line',{x1:m.l,x2:m.l+iw,y1:y(v),y2:y(v),stroke:v===lo?'var(--axis)':'var(--grid)','stroke-width':1},svg);
 el('text',{x:m.l-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=(v/1000).toLocaleString()+'k'}
const every=Math.ceil(dates.length/Math.floor(iw/70));
dates.forEach((d,i)=>{if(i%every===0||i===dates.length-1)el('text',{x:x(i),y:H-12,'text-anchor':'middle'},svg).textContent=d.slice(5).replace('-','/')});
const cross=el('line',{y1:m.t,y2:m.t+ih,stroke:'var(--axis)','stroke-width':1,visibility:'hidden'},svg);
const labels=[];
S.forEach(s=>{const pts=s.pts.map(p=>[x(dates.indexOf(p.d)),y(p.v)]);if(!pts.length)return;
 if(pts.length>1)el('path',{d:'M'+pts.map(p=>p.join(',')).join('L'),fill:'none',stroke:col(s),'stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'},svg);
 const lp=pts[pts.length-1];el('circle',{cx:lp[0],cy:lp[1],r:4,fill:col(s),stroke:'var(--surface)','stroke-width':2},svg);
 labels.push({y:lp[1],x:lp[0],t:s.name})});
labels.sort((a,b)=>a.y-b.y);for(let i=1;i<labels.length;i++)if(labels[i].y-labels[i-1].y<16)labels[i].y=labels[i-1].y+16;
if(!narrow)labels.forEach(l=>{const t=el('text',{x:l.x+10,y:l.y+4},svg);t.textContent=l.t;t.style.fill='var(--ink)'});
const dots=S.map(s=>el('circle',{r:5,fill:col(s),stroke:'var(--surface)','stroke-width':2,visibility:'hidden'},svg));
const tip=document.getElementById('tip');
const hit=el('rect',{x:m.l-10,y:m.t,width:iw+20,height:ih,fill:'transparent'},svg);
const show=e=>{const r=svg.getBoundingClientRect();const px=(e.clientX-r.left)*W/r.width;
 let i=dates.length===1?0:Math.round((px-m.l)/iw*(dates.length-1));i=Math.max(0,Math.min(dates.length-1,i));const d=dates[i];
 cross.setAttribute('x1',x(i));cross.setAttribute('x2',x(i));cross.setAttribute('visibility','visible');
 let h=`<div style="margin-bottom:4px"><b>查詢日期 ${d}</b></div>`;
 S.map((s,k)=>({s,k,p:s.pts.find(p=>p.d===d)})).sort((a,b)=>(a.p?a.p.v:1e12)-(b.p?b.p.v:1e12)).forEach(({s,k,p})=>{
  if(p){dots[k].setAttribute('cx',x(i));dots[k].setAttribute('cy',y(p.v));dots[k].setAttribute('visibility','visible')}else dots[k].setAttribute('visibility','hidden');
  h+=`<div class="row"><span class="sw" style="background:${col(s)}"></span>${s.name}<b>${p?fmt(p.v):'—'}</b></div>`;
  if(p)h+=`<div class="det">去 ${p.out}<br>回 ${p.ret}${+p.bag?`<br>含行李費 ${fmt(+p.bag)}`:''}</div>`});
 tip.innerHTML=h;tip.style.display='block';const tw=tip.offsetWidth;tip.style.left=(e.clientX+16+tw>innerWidth?e.clientX-tw-16:e.clientX+16)+'px';tip.style.top=(e.clientY+12)+'px'};hit.addEventListener('pointermove',show);hit.addEventListener('pointerdown',show);
hit.addEventListener('pointerleave',()=>{tip.style.display='none';cross.setAttribute('visibility','hidden');dots.forEach(d=>d.setAttribute('visibility','hidden'))});
}
// 表格
let t='<table><tr><th>查詢日期</th><th>路線</th><th style="text-align:right">總價</th><th style="text-align:right">行李費</th><th>去程</th><th>回程</th></tr>';
S.flatMap(s=>s.pts.map(p=>({s,p}))).sort((a,b)=>b.p.d.localeCompare(a.p.d)||a.p.v-b.p.v).forEach(({s,p})=>{
 t+=`<tr><td>${p.d}</td><td>${s.name}</td><td class="n">${fmt(p.v)}</td><td class="n">${+p.bag?fmt(+p.bag):'—'}</td><td>${p.out}</td><td>${p.ret}</td></tr>`});
document.getElementById('table').innerHTML=t+'</table>';
</script></body></html>"""


def make_png(series):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
    except ImportError:
        print("沒有 matplotlib，略過 PNG"); return
    for name in ["Noto Sans CJK TC", "Noto Sans CJK JP", "Noto Sans TC", "PingFang TC", "Microsoft JhengHei"]:
        if any(name == f.name for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = name; break
    from datetime import date
    fig, ax = plt.subplots(figsize=(10, 5), dpi=120)
    ends = []
    alld = []
    for s in series:
        if not s["pts"]:
            ax.plot([], [], color=s["light"], lw=2, marker="o", ms=4, label=f"{s['name']}（今日無符合條件的直飛）")
            continue
        xs = [date.fromisoformat(p["d"]) for p in s["pts"]]; ys = [p["v"] for p in s["pts"]]
        ax.plot(xs, ys, color=s["light"], lw=2, marker="o" if len(xs) < 30 else None, ms=4, label=s["name"])
        ends.append([ys[-1], xs[-1], f"{s['name']} {ys[-1]:,}"]); alld += xs
    if alld:  # 資料天數少時，X 軸至少顯示一週，避免自動縮放成好幾年
        from datetime import timedelta
        import matplotlib.dates as mdates
        a, b = min(alld), max(alld)
        ax.set_xlim(a - timedelta(days=1), max(b + timedelta(days=2), a + timedelta(days=7)))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=10))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d"))
        lo, hi = ax.get_ylim(); pad = max((hi - lo) * 0.1, 2000)
        ax.set_ylim(lo - pad, hi + pad)
    # 末端標籤：依高度排序，太近就往上推，避免重疊
    lo, hi = ax.get_ylim(); gap = (hi - lo) * 0.05
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + gap)
    for yv, xv, txt in ends:
        ax.annotate(txt, (xv, yv), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9,
                    color="#191919", annotation_clip=False)
    ax.set_title("日本機票每日最低總價（2 人來回、直飛、含托運）", loc="left", fontsize=12, pad=28)
    ax.set_xlabel("查詢日期", color="#666"); ax.set_ylabel("總價（新台幣）", color="#666")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.grid(axis="y", color="#e7e7e7"); ax.set_axisbelow(True)
    for sp in ["top", "right", "left"]:
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2"); ax.tick_params(colors="#666")
    if any(s["pts"] for s in series):
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, fontsize=9)
    fig.autofmt_xdate(); fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "chart.png")); plt.close(fig)


def main():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    cfg, series = load()
    os.makedirs(DOCS, exist_ok=True)
    html = HTML.replace("__DATA__", json.dumps(series, ensure_ascii=False).replace("</", "<\\/")) \
               .replace("__UPDATED__", datetime.now(ZoneInfo("Asia/Taipei")).strftime("%Y-%m-%d %H:%M（台灣時間）"))
    open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8").write(html)
    open(os.path.join(DOCS, ".nojekyll"), "w").close()
    make_png(series)
    print("已產生 docs/index.html 與 docs/chart.png")


if __name__ == "__main__":
    main()
