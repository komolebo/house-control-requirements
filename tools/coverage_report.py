#!/usr/bin/env python3
"""Save today's test coverage and make the page with the charts.

Called by ./report.sh --format coverage. The counting is done by
tools/req_index.py, the same code as ./index.sh, so the numbers never differ.
Stops without saving anything if that finds an error.

History: docs/coverage-history.csv, kept in git. One line for each day and
type; a later run on the same day replaces that day's lines.

Usage: python tools/coverage_report.py OUTPUT.html
"""

import csv
import datetime as dt
import json
import os
import sys

import req_index

HISTORY = os.path.join(req_index.ROOT, "docs", "coverage-history.csv")
COLUMNS = ["date", "type", "total"] + list(req_index.STATES) + ["percent"]


def read_history():
    if not os.path.isfile(HISTORY):
        return []
    with open(HISTORY, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError("the columns must be " + ",".join(COLUMNS))
        rows = []
        for r in reader:
            dt.date.fromisoformat(r["date"])
            for k in ["total"] + list(req_index.STATES):
                r[k] = int(r[k])
            if r["total"] < 1:
                raise ValueError("a total below 1")
            rows.append(r)
    return rows


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    code, cover = req_index.build(quiet=True)
    if code:
        print("Fix the errors first: nothing was saved.")
        return code
    try:
        rows = read_history()
    except (ValueError, TypeError) as e:
        print("Error in docs/coverage-history.csv: %s" % e)
        return 1

    today = dt.date.today().isoformat()
    rows = [r for r in rows if r["date"] != today]
    for name, c in req_index.coverage_counts(cover).items():
        total = sum(c.values())
        if total:
            rows.append(dict(c, date=today, type=name, total=total,
                             percent="%.1f" % (100 * c["covered"] / total)))
    rows.sort(key=lambda r: r["date"])      # stable: keeps the type order
    with open(HISTORY, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # Show the types that exist today, in today's order.
    names = [r["type"] for r in rows if r["date"] == today]
    data = {"days": sorted({r["date"] for r in rows}),
            "groups": [{"name": n, "points": [r for r in rows
                                              if r["type"] == n]}
                       for n in names]}
    out = sys.argv[1]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(PAGE.replace("__DATA__",
                             json.dumps(data).replace("<", "\\u003c")))
    print("History saved: docs/coverage-history.csv (days: %d)"
          % len(data["days"]))
    return 0


PAGE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Test coverage</title>
<style>
:root{color-scheme:light;--bg:#f6f6f6;--card:#fff;--t1:#191919;--t2:#666;--grid:#e4e4e4;--s:#257de0}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#101010;--card:#191919;--t1:#efefef;--t2:#9c9c9c;--grid:#333;--s:#338ced}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--t1);font:15px/1.45 system-ui,"Segoe UI",sans-serif}
main{max-width:1000px;margin:auto;padding:28px 20px 48px}h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 10px}p{margin:0;color:var(--t2)}
.when{margin:0 0 18px}
.card{background:var(--card);border-radius:8px;padding:16px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}@media(max-width:700px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:440px){.grid{grid-template-columns:1fr}}
.big{font-size:40px;font-weight:600;line-height:1.1}.mid{font-size:24px;font-weight:600}.name{font-weight:600}
svg{display:block;width:100%;margin-top:8px;outline-offset:4px}svg text{fill:var(--t2);font-size:12px}
.tip{position:fixed;pointer-events:none;background:var(--card);border:1px solid var(--grid);border-radius:6px;padding:6px 9px;font-size:13px;box-shadow:0 2px 8px #0003;display:none}
.tip b{display:block;font-size:15px}.tip span{color:var(--t2)}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{padding:7px 10px;text-align:right;border-bottom:1px solid var(--grid);font-variant-numeric:tabular-nums}th{color:var(--t2);font-weight:500}th:first-child,td:first-child{text-align:left}
</style></head><body><main>
<h1>Test coverage</h1><p>Share of requirements that are fully covered by approved tests</p>
<p class="when" id="when"></p>
<div class="card" id="all"></div><h2>By type of requirement</h2><div class="grid" id="grid"></div>
<h2>Latest numbers</h2><div class="card scroll"><table id="tab"></table></div></main><div class="tip" id="tip"></div>
<script>
const DATA=__DATA__;
const NS="http://www.w3.org/2000/svg",tip=document.getElementById("tip");
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const sv=(t,a,x)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);if(x!=null)e.textContent=x;return e};
const pct=p=>100*p.covered/p.total,f=v=>v.toFixed(v>0&&v<10||v>99&&v<100?1:0)+"%";
const ms=d=>Date.parse(d+"T12:00Z"),day=d=>new Date(ms(d)).toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
const first=DATA.days[0],last=DATA.days[DATA.days.length-1],span=ms(last)-ms(first);
document.getElementById("when").textContent="Counted on "+day(last);
function chart(g,box,W,H,ticks){
 const P=g.points,N=P.length-1,L=40,R=8,T=8,B=22,x=i=>L+(W-L-R)*(span?(ms(P[i].date)-ms(first))/span:0),y=v=>T+(H-T-B)*(1-v/100),v=i=>pct(P[i]);
 const s=sv("svg",{viewBox:`0 0 ${W} ${H}`,role:"img",tabindex:0,"aria-label":`${g.name}: ${f(v(0))} on ${day(P[0].date)}, ${f(v(N))} on ${day(P[N].date)}`});
 for(const t of ticks){s.append(sv("line",{x1:L,x2:W-R,y1:y(t),y2:y(t),stroke:"var(--grid)"}),sv("text",{x:L-6,y:y(t)+4,"text-anchor":"end"},t+"%"))}
 s.append(sv("text",{x:L,y:H-4},day(first)));if(span)s.append(sv("text",{x:W-R,y:H-4,"text-anchor":"end"},day(last)));
 const pts=P.map((_,i)=>x(i)+","+y(v(i)));
 if(N)s.append(sv("polygon",{points:`${x(0)},${y(0)} ${pts.join(" ")} ${x(N)},${y(0)}`,fill:"var(--s)",opacity:.1}),
  sv("polyline",{points:pts.join(" "),fill:"none",stroke:"var(--s)","stroke-width":2,"stroke-linejoin":"round","stroke-linecap":"round"}));
 const h=sv("line",{y1:T,y2:H-B,stroke:"var(--t2)",visibility:"hidden"}),dot=sv("circle",{r:4,fill:"var(--s)",stroke:"var(--card)","stroke-width":2});s.append(h,dot);
 let at=N;const put=i=>{dot.setAttribute("cx",x(i));dot.setAttribute("cy",y(v(i)))};put(N);
 const show=(i,cx,cy)=>{at=i;put(i);h.setAttribute("x1",x(i));h.setAttribute("x2",x(i));h.setAttribute("visibility","visible");
  tip.replaceChildren(el("b","",f(v(i))),el("span","",`${P[i].covered} of ${P[i].total}, ${day(P[i].date)}`));tip.style.display="block";
  tip.style.left=Math.max(4,Math.min(cx+14,innerWidth-tip.offsetWidth-8))+"px";tip.style.top=Math.max(4,cy-tip.offsetHeight-10)+"px"};
 const hide=()=>{put(N);h.setAttribute("visibility","hidden");tip.style.display="none"};
 const key=i=>{const r=s.getBoundingClientRect();show(i,r.left+x(i)*r.width/W,r.top+y(v(i))*r.height/H)};
 const near=px=>{let b=0;for(let i=1;i<=N;i++)if(Math.abs(x(i)-px)<Math.abs(x(b)-px))b=i;return b};
 s.addEventListener("pointermove",e=>{const r=s.getBoundingClientRect();show(near((e.clientX-r.left)*W/r.width),e.clientX,e.clientY)});
 s.addEventListener("pointerleave",hide);s.addEventListener("blur",hide);
 s.addEventListener("keydown",e=>{const d={ArrowLeft:-1,ArrowRight:1}[e.key];if(d){e.preventDefault();key(Math.max(0,Math.min(N,at+d)))}});
 box.append(s)}
const now=g=>g.points[g.points.length-1];
const [all,...rest]=DATA.groups,a=document.getElementById("all");
a.append(el("div","name","All requirements"),el("div","big",f(pct(now(all)))),el("p","",`${now(all).covered} of ${now(all).total} fully covered`));chart(all,a,920,240,[0,25,50,75,100]);
for(const g of rest){const c=el("div","card");c.append(el("div","name",g.name),el("div","mid",f(pct(now(g)))),el("p","",`${now(g).covered} of ${now(g).total}`));chart(g,c,300,130,[0,50,100]);document.getElementById("grid").append(c)}
const tab=document.getElementById("tab"),row=(v,t)=>{const r=el("tr");v.forEach(x=>r.append(el(t,"",x)));tab.append(r)};
const diff=g=>{const P=g.points;if(P.length<2)return"–";const d=pct(now(g))-pct(P[P.length-2]);return(d>0?"+":d<0?"−":"")+Math.abs(d).toFixed(1)+" points"};
row(["Type","Total","Fully covered","Only own tests complete","Planned","No test","Coverage","Since last report"],"th");
for(const g of [...rest,all]){const p=now(g);row([g.name,p.total,p.covered,p.own,p.planned,p.none,f(pct(p)),diff(g)],"td")}
</script></body></html>
'''


if __name__ == "__main__":
    sys.exit(main())
