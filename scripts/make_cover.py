import os

import matplotlib
import psycopg

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

with psycopg.connect(os.getenv("WAREHOUSE_DSN", "postgresql://postgres@localhost:5432/shop")) as c:
    rows = c.execute("""select month, sum(net_revenue), sum(plan_net_revenue) from marts.mart_plan_vs_actual
        where territory_id='T10' and channel='Retail' and month between '2026-01-01' and '2026-11-01' group by 1 order by 1""").fetchall()
months=[r[0].strftime("%b") for r in rows]; act=[float(r[1])/1000 for r in rows]; plan=[float(r[2])/1000 for r in rows]
INK="#191919"; SEC="#666666"; GRID="#e6e6e6"; BLUE="#257de0"; GRAY="#9a9a9a"
fig=plt.figure(figsize=(16,9),dpi=100); fig.patch.set_facecolor("white")
fig.text(0.05,0.89,"Retail ELT pipeline: messy sources in, a tested P&L out",fontsize=30,weight="bold",color=INK)
fig.text(0.05,0.835,"Store API + 20 distributor drops + marketplace  →  S3  →  Postgres  →  dbt  →  Airflow",fontsize=17,color=SEC)
tiles=[("821","files loaded in ~20 s"),("85","dbt checks, 0 errors"),("7 of 7","planted data problems caught"),("to the cent","revenue reconciles to source")]
for i,(big,small) in enumerate(tiles):
    y=0.63-i*0.155
    fig.patches.append(FancyBboxPatch((0.05,y),0.3,0.125,boxstyle="round,pad=0.004,rounding_size=0.012",transform=fig.transFigure,fc="#f5f7fa",ec="none"))
    fig.text(0.07,y+0.06,big,fontsize=30,weight="bold",color=INK,va="center")
    fig.text(0.07,y+0.022,small,fontsize=14,color=SEC,va="center")
ax=fig.add_axes([0.43,0.16,0.53,0.56])
x=range(len(months))
ax.plot(x,plan,color=GRAY,lw=2,ls=(0,(4,3)))
ax.plot(x,act,color=BLUE,lw=2.5,marker="o",ms=8,mec="white",mew=2)
ax.text(len(months)-0.85,plan[-1],"Plan",color=SEC,fontsize=14,va="center")
ax.text(len(months)-0.85,act[-1],"Actual",color=INK,fontsize=14,va="center",weight="bold")
ax.annotate("Distributor loses a chain:\n-40% vs plan from Sep",xy=(8,act[8]),xytext=(3.2,min(act)*0.93),fontsize=13,color=INK,
            arrowprops={"arrowstyle": "-", "color": SEC, "lw": 1})
ax.set_xticks(list(x)); ax.set_xticklabels(months,fontsize=12,color=SEC)
ax.tick_params(axis="y",labelsize=12,colors=SEC,length=0); ax.tick_params(axis="x",length=0)
ax.yaxis.set_major_formatter(lambda v,p:f"${v:.0f}k")
for s in ax.spines.values(): s.set_visible(False)
ax.grid(axis="y",color=GRID,lw=1); ax.set_axisbelow(True); ax.set_xlim(-0.4,len(months)+0.6); ax.set_ylim(0,max(plan+act)*1.15)
fig.text(0.43,0.76,"Pacific Northwest retail revenue, 2026 ($ thousands)",fontsize=16,color=INK,weight="bold")
fig.text(0.05,0.05,"Portfolio project on synthetic data · Brightvale is a fictional brand · Python, FastAPI, S3/MinIO, PostgreSQL, dbt, Airflow, GitHub Actions",fontsize=12,color=SEC)
out="docs/img/cover.png"
fig.savefig(out,facecolor="white"); print(out)
