"""Render the publication figures using only data/results.json."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator, StrMethodFormatter
from PIL import Image, ImageDraw, ImageFont

BENCHES = ("aime", "olymmath-hard")
BENCH = {"aime": "AIME", "olymmath-hard": "OlymMATH-Hard"}
PANELS = [(c,b) for c in ("main","repeat") for b in BENCHES]
NAMES = {"B1":"B1","M1":"M1","M2":"M2","M3-V1":"V1","M3-V2":"V2-Min","V1":"V1","V2":"V2-Min",
         "V2-Min":"V2-Min","V3 ORM 0.6B":"ORM 0.6B","V3 ORM 1.7B":"ORM 1.7B","V4 PRM-Min":"PRM-Min",
         "Oracle":"Oracle","Trajectory oracle":"Trajectory oracle"}
COLORS = {"B1":"#505965","M1":"#0072B2","M2":"#009E73","V1":"#D55E00","V2-Min":"#8E4B93",
          "ORM 0.6B":"#008284","ORM 1.7B":"#5470AB","PRM-Min":"#B64068","Oracle":"#24282B","Trajectory oracle":"#24282B"}
MARKS = dict(zip(COLORS, ("X","o","s","^","D","v","P","h","*","*"),strict=True))
CORE = ("B1","M1","M2","M3-V1","M3-V2")
LOCAL = ("V3 ORM 0.6B","V3 ORM 1.7B","V4 PRM-Min")
JUDGES = ("V1","V2-Min",*LOCAL)
CAPS = (5,10,30,50)

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8,"axes.titlesize":9,"axes.labelsize":8,
                     "xtick.labelsize":7.2,"ytick.labelsize":7.2,"legend.fontsize":7.2,
                     "axes.spines.right":False,"axes.spines.top":False,"axes.linewidth":.65,
                     "axes.labelcolor":"#172333","text.color":"#172333","axes.edgecolor":"#65798b",
                     "pdf.fonttype":42,"lines.linewidth":1.35,"savefig.facecolor":"white"})


def get(rows, **match):
    hits=[r for r in rows if all(r.get(k)==v for k,v in match.items())]
    if len(hits)!=1:
        raise ValueError(f"{len(hits)} matches for {match}")
    return hits[0]


def panel(c,b,n=None):
    return f"{BENCH[b]} · {'main' if c=='main' else 'repeat'}" + (f" (n={n})" if n else "")


def fig_axes(nrows,ncols,size):
    return plt.subplots(nrows,ncols,figsize=size,squeeze=False,layout="constrained")


def grid(ax, axis="y"):
    ax.grid(axis=axis,color="#dfe6ed",linewidth=.55)
    ax.set_axisbelow(True)


def accuracy_axis(ax, label=True):
    ax.set_ylim(0,103)
    ax.yaxis.set_major_locator(MultipleLocator(20))
    if label:
        ax.set_ylabel("Accuracy (%)")
    grid(ax)


def legend(fig, methods, ncol=4):
    labels=list(dict.fromkeys(NAMES[m] for m in methods))
    handles=[Line2D([],[],color=COLORS[m],marker=MARKS[m],markersize=3.7,label=m,
                    linestyle=":" if m=="B1" and "Oracle" in labels else "--" if "oracle" in m.lower() else "-")
             for m in labels]
    fig.legend(handles=handles,loc="outside lower center",ncols=ncol,frameon=False)


def line(ax, rows, method, x, y, interval=None, shift=0.0):
    cname=NAMES[method]
    color=COLORS[cname]
    ls="--" if "oracle" in cname.lower() else "-"
    xs=np.array([r[x] for r in rows])+shift
    ys=np.array([100*r[y] for r in rows])
    ax.plot(xs,ys,color=color,marker=MARKS[cname],markersize=3,linestyle=ls,zorder=3)
    if interval:
        lo,hi=interval
        ax.errorbar(xs,ys,yerr=np.array([ys-100*np.array([r[lo] for r in rows]),
                   100*np.array([r[hi] for r in rows])-ys]),fmt="none",ecolor=color,alpha=.55,
                    elinewidth=.65,capsize=1.35,zorder=2)


def save(fig,out,name):
    fig.savefig(out/f"{name}.pdf",metadata={"CreationDate":None,"ModDate":None})
    fig.savefig(out/f"{name}.png",dpi=350)
    plt.close(fig)


def scaling(t,out):
    fig,axs=fig_axes(2,2,(7.05,5.5))
    for idx,b in enumerate(BENCHES):
        for col,(methods,unit) in enumerate(((("M1","V1","V2-Min","Oracle"),"N"),(("M2","Trajectory oracle"),"D"))):
            ax=axs[idx,col]
            source=[r for r in t["fixed-prefix-results"] if r["cohort"]=="main" and r["benchmark"]==b
                    and r["role"]!="exploratory"]
            rows=lambda m: sorted((r for r in source if r["method"]==m),key=lambda r:r["budget"])
            base=rows("B1")[0]
            ax.axhline(100*base["accuracy"],color=COLORS["B1"],linestyle=":",linewidth=1)
            for j,m in enumerate(methods):
                line(ax,rows(m),m,"budget","accuracy",("wilson_low","wilson_high"),shift=(j-(len(methods)-1)/2)*.065)
            ax.set_title(f"{BENCH[b]} (n={base['planned_denominator']}) · {'candidate prefix' if unit=='N' else 'refinement depth'}")
            ax.set_xlabel("Candidates, N" if unit=="N" else "Total generations, D")
            ax.set_xticks([1,2,4,6,8,10,12] if unit=="N" else [1,2,3,4])
            accuracy_axis(ax,col==0)
    legend(fig,("B1","M1","M2","V1","V2-Min","Oracle","Trajectory oracle"),4)
    save(fig,out,"01-accuracy-scaling")


def frontiers(t,out,latency=False):
    objective="estimated_latency_mean_s" if latency else "known_usd_per_question"
    scope=("main_matched","repeat_matched") if latency else ("main_full",)
    fig,axs=fig_axes(len(scope),2,(7.05,5.25 if latency else 3.15))
    for i,pop in enumerate(scope):
        for j,b in enumerate(BENCHES):
            ax=axs[i,j]
            rows=[r for r in t["core-frontiers"] if r["population"]==pop and r["benchmark"]==b and r["objective"]==objective]
            assert rows
            frontier=sorted({(r["resource_value"],100*r["accuracy"]) for r in rows if r["nondominated"]})
            factor=1 if latency else 1000
            if frontier:
                ax.plot([p[0]*factor for p in frontier],[p[1] for p in frontier],color="#444c54",ls="--",lw=.9,zorder=2)
            for method in CORE:
                m=NAMES[method]
                for solid in (False,True):
                    rr=[r for r in rows if r["method"]==method and r["nondominated"] is solid]
                    ax.scatter([factor*r["resource_value"] for r in rr],[100*r["accuracy"] for r in rr],
                               color=COLORS[m],marker=MARKS[m],s=24 if solid else 13,alpha=1 if solid else .38,
                               linewidths=.45,zorder=3 if solid else 1)
            ax.set_title(panel("repeat" if pop=="repeat_matched" else "main",b,rows[0]["questions"]))
            ax.set_xlabel("Estimated latency (s/question)" if latency else "Known API cost (milli-USD/question, log)")
            if not latency:
                ax.set_xscale("log")
                lo,hi=ax.get_xlim()
                ax.set_xticks([v for v in (1,2,5,10,20,40,80) if lo<v<hi], minor=False)
                ax.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
            accuracy_axis(ax,j==0)
    legend(fig,CORE,5)
    save(fig,out,"03-latency-frontiers" if latency else "02-cost-frontiers")


def n10(t,out,compact=False):
    fig,axs=fig_axes(2,1 if compact else 2,(3.45,4.8) if compact else (7.05,5.4))
    methods=("M1",*JUDGES,"Oracle")
    panels=PANELS[:2] if compact else PANELS
    for i,(c,b) in enumerate(panels):
        ax=axs.flat[i]
        rows=[get(t["matched-n10-results"],cohort=c,benchmark=b,method=m) for m in methods]
        for j,(m,r) in enumerate(zip(methods,rows,strict=True)):
            name=NAMES[m]
            y=100*r["accuracy"]
            ax.errorbar(y,j,xerr=[[y-100*r["wilson_low"]],[100*r["wilson_high"]-y]],color=COLORS[name],
                        marker=MARKS[name],capsize=2,markersize=4)
            ax.text(102,j,f"{r['correct']}/{r['questions']}",va="center",fontsize=7,clip_on=False)
        ax.set_yticks(range(len(methods)),[NAMES[m] for m in methods])
        ax.invert_yaxis()
        ax.set_xlim(0,119)
        ax.set_xticks([0,20,40,60,80,100])
        ax.set_xlabel("Accuracy (%)")
        ax.set_title(panel(c,b,rows[0]["questions"]))
        grid(ax,"x")
    save(fig,out,"04-matched-n10-main-single-column" if compact else "04-matched-n10")


def coverage(t,out):
    fig,axs=fig_axes(1,2,(7.05,3.4))
    ticks=np.arange(4)
    for j,m in enumerate(("V1","V2")):
        r=[get(t["core-verifier-coverage"],cohort=c,benchmark=b,method=m) for c,b in PANELS]
        col=COLORS[NAMES[m]]
        shifts=ticks+(-.18 if j==0 else .18)
        strict=100*np.array([row["strict_parser_coverage"] for row in r])
        recovery=100*np.array([row["corrected_coverage"] for row in r])-strict
        axs[0,0].bar(shifts,strict,.31,color=col)
        axs[0,0].bar(shifts,recovery,.31,bottom=strict,color="#fff",edgecolor=col,hatch="////",linewidth=.6)
        axs[0,1].bar(shifts,[1000*row["known_usd"]/row["eligible"] for row in r],.31,color=col)
    for i,ax in enumerate(axs[0]):
        ax.set_xticks(ticks,["Main\nAIME","Main\nOlymMATH","Repeat\nAIME","Repeat\nOlymMATH"])
        ax.set_ylabel("Usable scores (% of eligible)" if i==0 else "Verifier cost (milli-USD/eligible slot)")
        ax.set_title("Score extraction" if i==0 else "Standardized known verifier cost")
        grid(ax)
    axs[0,0].set_ylim(0,105)
    legend(fig,("V1","V2-Min"),2)
    save(fig,out,"05-prompted-coverage-cost")


def gate_accuracy(t,out):
    fig,axs=fig_axes(2,2,(7.05,5.35))
    for ax,(c,b) in zip(axs.flat,PANELS,strict=True):
        for m in JUDGES:
            rows=[get(t["bcav-complete-grid"],cohort=c,benchmark=b,method=m,fraction_pct=f) for f in CAPS]
            ax.plot(range(4),[100*r["accuracy"] for r in rows],color=COLORS[NAMES[m]],marker=MARKS[NAMES[m]],markersize=3)
        vote=get(t["matched-n10-results"],cohort=c,benchmark=b,method="BCAV vote")
        ax.axhline(100*vote["accuracy"],color="#505965",ls=":",lw=1)
        ax.set_title(panel(c,b,vote["questions"]))
        ax.set_xticks(range(4),[f"{f}%" for f in CAPS])
        ax.set_xlabel("Frozen verification cap")
        accuracy_axis(ax)
    legend(fig,JUDGES,5)
    save(fig,out,"06-bcav-budget-grid")


def gate_resources(t,out):
    fig,axs=fig_axes(2,2,(7.05,5.45))
    for j,b in enumerate(BENCHES):
        ax=axs[0,j]
        for m in JUDGES[:2]:
            gas=[get(t["bcav-complete-grid"],cohort="main",benchmark=b,method=m,fraction_pct=f) for f in CAPS]
            xs=[1000*r["known_standalone_api_usd"]/r["questions"] for r in gas]
            ys=[100*r["accuracy"] for r in gas]
            name=NAMES[m]
            ax.plot(xs,ys,color=COLORS[name],marker=MARKS[name],markersize=3)
            full=gas[0]
            ax.scatter(1000*full["full_known_standalone_api_usd"]/full["questions"],100*full["full_accuracy"],
                       marker=MARKS[name],s=42,facecolors="none",edgecolors=COLORS[name],zorder=5)
        ax.set_title(f"{BENCH[b]} · prompted replay")
        ax.set_xlabel("Known API cost (milli-USD/question)")
        accuracy_axis(ax)
        if j == 0:
            ax.legend(handles=[
                Line2D([],[],color="#505965",marker="o",markersize=3,label="Gated"),
                Line2D([],[],color="#505965",marker="o",markersize=4,markerfacecolor="none",ls="none",label="Full verification"),
            ],frameon=False,loc="lower right")
        ax=axs[1,j]
        rows=[get(t["bcav-complete-grid"],cohort="main",benchmark=b,method=m,fraction_pct=f)
              for m in LOCAL for f in CAPS]
        for m in LOCAL:
            r=[x for x in rows if x["method"]==m]
            name=NAMES[m]
            ax.plot(range(4),[100*x["gpu_scoring_time_reduction_replay"] for x in r],color=COLORS[name],
                    marker=MARKS[name],markersize=3)
        ax.plot(range(4),[100*x["call_reduction"] for x in rows[:4]],color="#333b41",ls="--",lw=1)
        ax.set_title(f"{BENCH[b]} · local resource replay")
        ax.set_ylabel("Saved vs full scoring (%)")
        ax.set_ylim(0,103)
        ax.yaxis.set_major_locator(MultipleLocator(20))
        ax.set_xticks(range(4),[f"{f}%" for f in CAPS])
        ax.set_xlabel("Frozen verification cap")
        grid(ax)
        if j == 0:
            ax.legend(handles=[Line2D([],[],color="#333b41",ls="--",lw=1,label="Scoring calls"),
                               Line2D([],[],color="#505965",lw=1,label="Scorer time")],frameon=False,loc="lower right")
    legend(fig,JUDGES,5)
    save(fig,out,"07-bcav-resource-comparison")


def independent_repeat(t,out):
    fig,axs=fig_axes(1,2,(7.05,3.2))
    budgets={"B1":1,"M1":12,"M2":4,"M3-V1":10,"M3-V2":10}
    labels=["B1","M1 N=12","M2 D=4","V1 N=10","V2-Min N=10"]
    for i,(b,ax) in enumerate(zip(BENCHES,axs[0],strict=True)):
        ax.axvline(0,color="#444c54",ls=":",lw=1)
        for j,(method,k) in enumerate(budgets.items()):
            r=get(t["core-independent-repeat"],benchmark=b,method=method,budget=k)
            y=r["difference_pp"]
            ax.errorbar(y,j,xerr=[[y-r["paired_ci_low_pp"]],[r["paired_ci_high_pp"]-y]],
                        marker=MARKS[NAMES[method]],color=COLORS[NAMES[method]],capsize=2,markersize=4)
        ax.set_yticks(range(5),labels if i==0 else [""]*5)
        ax.invert_yaxis()
        ax.set_xlim(-45,45)
        ax.set_xlabel("Repeat minus main (percentage points)")
        ax.set_title(f"{BENCH[b]} (25 matched questions)")
        grid(ax,"x")
    save(fig,out,"08-independent-repeat")


def diagnostics(t,out):
    fig,axs=fig_axes(1,2,(7.05,3.6))
    blocks=[]
    for c,b in PANELS:
        a=get(t["core-verifier-coverage"],cohort=c,benchmark=b,method="V1")
        d=get(t["core-verifier-coverage"],cohort=c,benchmark=b,method="V2")
        blocks.extend((a,d))
    ax=axs[0,0]
    yy=np.arange(8)
    tr=[100*r["truncation_rate"] for r in blocks]
    invalid=[100*r["other_invalid_rate"] for r in blocks]
    ax.barh(yy,tr,color="#476e93",label="Output truncated")
    ax.barh(yy,invalid,left=tr,color="#d99048",label="Other invalid")
    ax.set_yticks(yy,[f"{c.title()[0]} · {'AIME' if b=='aime' else 'Olym'} · {m}" for c,b in PANELS for m in ("V1","V2")])
    ax.invert_yaxis()
    ax.set_title("Prompted verifier failures")
    ax.set_xlabel("Failure rate (% of eligible slots)")
    ax.legend(frameon=False,loc="lower right")
    grid(ax,"x")
    ax=axs[0,1]
    vals=[[100*get(t["local-ranking"],cohort=c,benchmark=b,method=m,support="common_all_five")["within_pair_accuracy_micro"]
           for c,b in PANELS] for m in ("v1","v2","orm_0.6b","orm_1.7b","prm")]
    image=ax.pcolormesh(np.arange(5)-.5,np.arange(6)-.5,vals,vmin=0,vmax=100,cmap="Blues",shading="flat")
    ax.invert_yaxis()
    for i,rr in enumerate(vals):
        for j,val in enumerate(rr):
            ax.text(j,i,f"{val:.0f}",ha="center",va="center",color="white" if val>67 else "#101e2d")
    ax.set_title("Ranking on shared support")
    ax.set_yticks(range(5),[NAMES[m] for m in JUDGES])
    ax.set_xticks(range(4),["Main\nAIME","Main\nOlym","Repeat\nAIME","Repeat\nOlym"])
    colorbar=fig.colorbar(image,ax=ax,shrink=.78,label="Within-question pair accuracy (%)")
    colorbar.solids.set_rasterized(False)
    save(fig,out,"09-verifier-diagnostics")


def contact_sheet(out):
    files=sorted(out.glob("[0-9]*.png"))
    tile_w,tile_h=590,425
    sheet=Image.new("RGB",(3*tile_w,((len(files)+2)//3)*tile_h+72),"#eaf0f4")
    fontfile=Path(matplotlib.get_data_path())/"fonts/ttf/DejaVuSans.ttf"
    title=ImageFont.truetype(str(fontfile),31)
    label=ImageFont.truetype(str(fontfile),20)
    draw=ImageDraw.Draw(sheet)
    draw.text((22,18),"A6 publication figure contact sheet",font=title,fill="#172333")
    for i,p in enumerate(files):
        x,y=(i%3)*tile_w+12,(i//3)*tile_h+72
        draw.rounded_rectangle((x,y,x+tile_w-24,y+tile_h-16),radius=8,fill="white")
        with Image.open(p) as image:
            image.thumbnail((tile_w-44,tile_h-65),Image.Resampling.LANCZOS)
            sheet.paste(image,(x+(tile_w-24-image.width)//2,y+44+(tile_h-65-image.height)//2))
        draw.text((x+12,y+12),p.stem.replace("-"," "),font=label,fill="#172333")
    sheet.save(out/"contact-sheet.png",dpi=(350,350))


def main():
    root=Path(__file__).resolve().parents[2]
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,default=root/"results/data/results.json")
    p.add_argument("--out",type=Path,default=root/"artifacts/reproduction/figures")
    a=p.parse_args()
    t=json.loads(a.data.read_bytes())["tables"]
    a.out.mkdir(parents=True,exist_ok=True)
    scaling(t,a.out)
    frontiers(t,a.out)
    frontiers(t,a.out,latency=True)
    n10(t,a.out)
    n10(t,a.out,compact=True)
    coverage(t,a.out)
    gate_accuracy(t,a.out)
    gate_resources(t,a.out)
    independent_repeat(t,a.out)
    diagnostics(t,a.out)
    contact_sheet(a.out)


if __name__=="__main__":
    main()
