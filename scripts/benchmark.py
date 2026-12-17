#!/usr/bin/env python3
"""Repeat measurements, keep raw data, median timings, and checked scaling results."""
import argparse, csv, json, os, platform, statistics, subprocess, time
from pathlib import Path
from common import ROOT, run, signature, FIELDS

def positive_list(s):
    xs=[int(x) for x in s.split(',')]
    if not xs or min(xs)<1 or len(set(xs))!=len(xs): raise argparse.ArgumentTypeError('Use unique positive comma-separated integers')
    return xs

def hardware(launcher):
    def cmd(args):
        try: return subprocess.run(args,capture_output=True,text=True,timeout=5).stdout.strip()
        except (OSError,subprocess.TimeoutExpired): return ''
    def read(path):
        try: return Path(path).read_text().strip()
        except OSError: return 'unavailable'
    return {'timestamp':time.strftime('%Y-%m-%d %H:%M:%S %z'),'platform':platform.platform(), 'logical_cpus':os.cpu_count(), 'affinity_cpus':len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,'cpu_info':cmd(['lscpu']), 'memory':cmd(['free','-h']), 'cpu_quota':read('/sys/fs/cgroup/cpu.max'),'memory_limit':read('/sys/fs/cgroup/memory.max'),'compiler':cmd(['g++','--version']), 'mpi_wrapper':cmd(['mpic++','-show']), 'launcher':launcher or os.environ.get('MPIEXEC','mpiexec --oversubscribe')}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--ranks',type=positive_list,default=[1,2,4,8]); ap.add_argument('--sizes',type=positive_list,default=[256,512,1024]); ap.add_argument('--weak-rows',type=int,default=128); ap.add_argument('--weak-cols',type=int,default=512); ap.add_argument('--steps',type=int,default=60); ap.add_argument('--repeat',type=int,default=5); ap.add_argument('--interval',type=int,default=5); ap.add_argument('--intervals',type=positive_list,default=[1,5,10]); ap.add_argument('--launcher'); ap.add_argument('--output',type=Path,default=ROOT/'results'/'benchmark'); args=ap.parse_args()
    if args.repeat<5 or min(args.weak_rows,args.weak_cols,args.steps,args.interval)<1 or min(args.sizes)<max(args.ranks) or 1 not in args.ranks: ap.error('Need >=5 repetitions, rank 1, positive settings, and sizes >= max ranks')
    out=args.output; out.mkdir(parents=True,exist_ok=True)
    # Remove stale derived artifacts before starting; keep raw evidence if a later case fails.
    for f in ('summary.csv','hardware.json','COMPLETE.txt'):
        (out/f).unlink(missing_ok=True)
    (out/'hardware.json').write_text(json.dumps(hardware(args.launcher),indent=2)+'\n')
    rows=[]; refs={}; cache={}
    with (out/'raw.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=['experiment','interval','trial']+FIELDS); wr.writeheader()
        def measure(experiment,mode,p,r,c,k):
            key=(experiment,mode,p,r,c,k)
            if key in cache: return cache[key]
            trials=[]
            for i in range(args.repeat):
                res=run(mode,p,['--rows',r,'--cols',c,'--steps',args.steps,'--interval',k,'--seed',42],args.launcher)
                refkey=(r,c)
                if mode=='serial':
                    if refkey in refs and refs[refkey]!=signature(res): raise RuntimeError('Serial nondeterminism')
                    refs[refkey]=signature(res)
                elif signature(res)!=refs[refkey]: raise RuntimeError(f'Incorrect benchmark result {key}')
                wr.writerow(dict(experiment=experiment,interval=k,trial=i+1,**res)); f.flush(); trials.append(res)
            result={key:trials[0][key] for key in FIELDS[:9]}
            result.update({key:statistics.median(t[key] for t in trials) for key in FIELDS[9:]})
            # Component breakdown taken from the middle-total-time trial so components are additive.
            representative=sorted(trials,key=lambda t:t['total_s'])[len(trials)//2]
            for field in ('total_s','compute_s','halo_s','stats_s'): result['representative_'+field]=representative[field]
            result['representative_other_s']=max(0,representative['total_s']-sum(representative[k] for k in ('compute_s','halo_s','stats_s')))
            result.update(experiment=experiment,interval=k,repetitions=args.repeat)
            rows.append(result); cache[key]=result
            print(f'{experiment:9s} {mode:11s} p={p} {r}x{c} k={k}: median {result["total_s"]:.6f}s',flush=True)
            return result
        def compare(experiment,p,r,c,k):
            measure(experiment,'serial',1,r,c,k)
            for mode in ('blocking','nonblocking'): measure(experiment,mode,p,r,c,k)
        for n in args.sizes:
            for p in args.ranks: compare('strong',p,n,n,args.interval)
        for p in args.ranks: compare('weak',p,args.weak_rows*p,args.weak_cols,args.interval)
        p=min(args.ranks,key=lambda x:abs(x-4)); n=args.sizes[len(args.sizes)//2]
        for k in args.intervals: compare('interval',p,n,n,k)
    serial={(r['experiment'],r['rows'],r['cols'],r['interval']):r['total_s'] for r in rows if r['mode']=='serial'}
    weak1={r['mode']:r['total_s'] for r in rows if r['experiment']=='weak' and r['ranks']==1 and r['rows']==args.weak_rows and r['mode']!='serial'}
    for r in rows:
        s=serial[(r['experiment'],r['rows'],r['cols'],r['interval'])]/r['total_s']; r['speedup']=s; r['efficiency']=s/r['ranks']; r['weak_efficiency']=weak1[r['mode']]/r['total_s'] if r['experiment']=='weak' and r['mode']!='serial' else ''
    with (out/'summary.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    (out/'COMPLETE.txt').write_text(f'All benchmark cases completed. {len(rows)} configurations; {args.repeat} runs each. Each run checked against serial.\n')
    print(f'Saved {out}/summary.csv and raw.csv. Run scripts/plot_results.py next.')
if __name__=='__main__': main()
