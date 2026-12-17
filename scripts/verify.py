#!/usr/bin/env python3
"""Exact full-grid (including ages) and sampled-statistics comparison."""
import argparse, csv, json, tempfile
from pathlib import Path
from common import ROOT, run, signature

def series(path):
    with path.open() as f:
        return {int(row['step']):tuple(int(row[k]) for k in ('susceptible','infected','recovered')) for row in csv.DictReader(f)}

def validate_series(values,rows,cols):
    prev=None
    for step, c in sorted(values.items()):
        assert sum(c)==rows*cols and min(c)>=0, f'Population at step {step}'
        if prev: assert c[0]<=prev[0] and c[2]>=prev[2], 'Invalid SIR transition'
        prev=c

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--launcher'); ap.add_argument('--output',type=Path,default=ROOT/'results'/'verification.json'); args=ap.parse_args()
    # Odd dimensions, one row per rank, one column, no infection, all infected,
    # zero steps, and interval that does not divide total steps.
    cases=[('regular',32,40,24,1,25,10,7),('uneven',19,23,21,5,25,10,7),('one_row_per_rank',8,13,13,1,100,10,3),('one_column',9,1,12,1,100,25,2),('no_infection',11,9,15,4,0,0,7),('all_infected',9,7,5,2,100,100,1),('zero_steps',9,11,0,5,25,10,7)]
    args.output.unlink(missing_ok=True) # Never leave stale success evidence after a failed rerun.
    records=[]
    with tempfile.TemporaryDirectory(prefix='sir_verify_') as tmp:
        root=Path(tmp)
        for name,r,c,steps,k,prob,initial,recovery in cases:
            opts=['--rows',r,'--cols',c,'--steps',steps,'--interval',k,'--seed',42,'--infection',prob,'--initial',initial,'--recovery',recovery]
            base=root/'serial'; ref=run('serial',1,opts+['--out',base]); refgrid=(base/'final_grid.csv').read_bytes(); refstats=series(base/'statistics.csv')
            assert list(refstats)==list(range(steps+1)); validate_series(refstats,r,c)
            if name=='no_infection': assert signature(ref)[1:]==(r*c,0,0)
            if name=='all_infected': assert signature(ref)[1:]==(0,0,r*c)
            expected={s:v for s,v in refstats.items() if s==0 or s==steps or s%k==0}
            for mode in ('blocking','nonblocking'):
                for p in (1,2,4,8):
                    dest=root/'parallel'; actual=run(mode,p,opts+['--out',dest],args.launcher)
                    assert signature(actual)==signature(ref), f'{name}/{mode}/{p}: checksum/count mismatch'
                    assert (dest/'final_grid.csv').read_bytes()==refgrid, f'{name}/{mode}/{p}: full-grid mismatch'
                    got=series(dest/'statistics.csv'); assert got==expected, f'{name}/{mode}/{p}: statistics mismatch'
                    validate_series(got,r,c)
                    records.append(dict(case=name,mode=mode,ranks=p,checksum=actual['checksum'],status='PASS'))
                    print(f'PASS {name:17s} {mode:11s} ranks={p}',flush=True)
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(records,indent=2)+'\n')
    print(f'All {len(records)} MPI comparisons passed. Evidence: {args.output}')
if __name__=='__main__': main()
