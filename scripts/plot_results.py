#!/usr/bin/env python3
"""Generate charts and a short evidence-based summary from completed measurements."""
import argparse,csv
from pathlib import Path
from common import ROOT

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--input',type=Path,default=ROOT/'results'/'benchmark'); ap.add_argument('--output',type=Path,default=ROOT/'charts'); a=ap.parse_args()
    if not (a.input/'COMPLETE.txt').exists(): raise SystemExit('Run a complete benchmark first; no charts from incomplete data.')
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    with (a.input/'summary.csv').open() as f: data=list(csv.DictReader(f))
    for r in data:
        for k in ('ranks','rows','cols','interval'): r[k]=int(r[k])
        for k in ('total_s','speedup','efficiency','representative_compute_s','representative_halo_s','representative_stats_s','representative_other_s'): r[k]=float(r[k])
    a.output.mkdir(parents=True,exist_ok=True)
    modes=['blocking','nonblocking']; strong=[r for r in data if r['experiment']=='strong' and r['mode'] in modes]; sizes=sorted({r['rows'] for r in strong}); ranks=sorted({r['ranks'] for r in strong})
    def plot(name,title,xlabel,ylabel,groups,x,y):
        fig,ax=plt.subplots(figsize=(8,4.8))
        for label,rows in groups:
            rows=sorted(rows,key=x); ax.plot([x(r) for r in rows],[y(r) for r in rows],marker='o',label=label)
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel); ax.grid(alpha=.25); ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(a.output/name,dpi=150); plt.close(fig)
    rankgroups=[(f'{m} {n}×{n}',[r for r in strong if r['mode']==m and r['rows']==n]) for n in sizes for m in modes]
    sizegroups=[(f'{m} p={p}',[r for r in strong if r['mode']==m and r['ranks']==p]) for p in ranks for m in modes]
    for key,label in [('speedup','Speed-up'),('efficiency','Efficiency (%)')]:
        y=lambda r,k=key:r[k]*(100 if k=='efficiency' else 1)
        plot(f'{key}_ranks.png',f'Strong scaling: {label}','MPI ranks',label,rankgroups,lambda r:r['ranks'],y)
        plot(f'{key}_size.png',f'{label} by problem size','Grid cells',label,sizegroups,lambda r:r['rows']*r['cols'],y)
    weak=[r for r in data if r['experiment']=='weak' and r['mode'] in modes]; wg=[(m,[r for r in weak if r['mode']==m]) for m in modes]
    plot('weak_time.png','Weak scaling (fixed cells per rank)','MPI ranks','Median seconds',wg,lambda r:r['ranks'],lambda r:r['total_s'])
    plot('weak_efficiency.png','Weak-scaling efficiency','MPI ranks','Efficiency (%)',wg,lambda r:r['ranks'],lambda r:100*float(r['weak_efficiency']))
    selected=sorted([r for r in strong if r['rows']==sizes[-1]],key=lambda r:(r['ranks'],r['mode'])); fig,ax=plt.subplots(figsize=(9,5)); bottom=[0]*len(selected)
    for k,label in [('compute','Compute'),('halo','Halo post / wait'),('stats','Statistics'),('other','Other')]:
        vals=[r[f'representative_{k}_s'] for r in selected]; ax.bar(range(len(vals)),vals,bottom=bottom,label=label); bottom=[b+v for b,v in zip(bottom,vals)]
    ax.set_xticks(range(len(selected)),[f"{r['mode']}\np={r['ranks']}" for r in selected],rotation=20); ax.set(ylabel='Seconds',title=f'Critical-rank breakdown: {sizes[-1]}×{sizes[-1]}'); ax.legend(); fig.tight_layout(); fig.savefig(a.output/'time_breakdown.png',dpi=150); plt.close(fig)
    intervals=[r for r in data if r['experiment']=='interval' and r['mode'] in modes]
    plot('statistics_interval.png','Statistics frequency trade-off','Steps between reductions','Median seconds',[(m,[r for r in intervals if r['mode']==m]) for m in modes],lambda r:r['interval'],lambda r:r['total_s'])
    lines=['# Measured benchmark summary','', 'These values come from summary.csv, not estimates. Times exclude initialization, final gather and file I/O. See hardware.json for machine details.','', '| Grid | Best mode | Ranks | Median seconds | Speed-up | Efficiency |','|---|---|---:|---:|---:|---:|']
    for n in sizes:
        b=min((r for r in strong if r['rows']==n),key=lambda r:r['total_s']); lines.append(f"| {n}×{n} | {b['mode']} | {b['ranks']} | {b['total_s']:.6f} | {b['speedup']:.3f} | {b['efficiency']:.1%} |")
    lines+=['','## Blocking versus nonblocking (largest grid)','', '| Ranks | Blocking seconds | Nonblocking seconds | Faster |','|---:|---:|---:|---|']
    for p in ranks:
        b,n=[next(r for r in selected if r['ranks']==p and r['mode']==m) for m in modes]; lines.append(f"| {p} | {b['total_s']:.6f} | {n['total_s']:.6f} | {'blocking' if b['total_s']<n['total_s'] else 'nonblocking' if n['total_s']<b['total_s'] else 'tie'} |")
    lines+=['','Interpret these observations with the CPU quota/core count, time breakdown, MPI progress and memory limits. A faster nonblocking run alone does not prove communication overlap. Review before final submission.']
    (a.output/'measured_summary.md').write_text('\n'.join(lines)+'\n'); print(f'Charts and measured summary: {a.output}')
if __name__=='__main__': main()
