#!/usr/bin/env python3
"""Independent scalar reference; checks real C++ serial output cell-by-cell and each step."""
import csv, tempfile, json, argparse
from pathlib import Path
from common import ROOT,run
MASK=(1<<64)-1

def mix(x):
    x=(x+0x9e3779b97f4a7c15)&MASK
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&MASK
    x=((x^(x>>27))*0x94d049bb133111eb)&MASK
    return x^(x>>31)

def draw(seed,idx,step,d,prob):
    v=mix(seed^mix(idx)^mix(step+0xabc123)^mix(d+0xdef456))
    return (v>>32)<prob*(1<<32)//100

def ref(rows,cols,steps,seed,prob,initial,recovery):
    grid=[[int(draw(seed,y*cols+x,0,4,initial)) for x in range(cols)] for y in range(rows)]
    def counts():
        flat=[c for row in grid for c in row]; return [sum(c==0 for c in flat),sum(c>0 for c in flat),sum(c<0 for c in flat)]
    history=[counts()]
    for step in range(1,steps+1):
        nxt=[row.copy() for row in grid]
        for y in range(rows):
            for x in range(cols):
                cell=grid[y][x]
                if cell>0: nxt[y][x]=-1 if cell>=recovery else cell+1
                elif cell==0:
                    for d,(yy,xx) in enumerate(((y-1,x),(y+1,x),(y,x-1),(y,x+1))):
                        if 0<=yy<rows and 0<=xx<cols and grid[yy][xx]>0 and draw(seed,y*cols+x,step,d,prob):
                            nxt[y][x]=1; break
        grid=nxt; history.append(counts())
    return grid,history

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',type=Path,default=ROOT/'results'/'serial_checks.json'); a=ap.parse_args()
    cases=[(13,17,20,42,25,10,7),(19,23,21,7,25,10,7),(8,13,13,42,100,10,3),(9,1,12,42,100,25,2),(11,9,15,42,0,0,7),(9,7,5,42,100,100,1),(9,11,0,42,25,10,7),(1,1,5,42,100,100,2),(7,11,10,18446744073709551615,50,20,4)]
    evidence=[]
    with tempfile.TemporaryDirectory() as tmp:
        for c in cases:
            rows,cols,steps,seed,prob,initial,recovery=c
            dest=Path(tmp); r=run('serial',1,['--rows',rows,'--cols',cols,'--steps',steps,'--seed',seed,'--infection',prob,'--initial',initial,'--recovery',recovery,'--out',dest])
            grid,history=ref(*c)
            with (dest/'final_grid.csv').open() as f: got=[[int(x) for x in row] for row in csv.reader(f)]
            with (dest/'statistics.csv').open() as f: stats=[[int(row[k]) for k in ('susceptible','infected','recovered')] for row in csv.DictReader(f)]
            assert got==grid and stats==history,c
            evidence.append(dict(rows=rows,cols=cols,steps=steps,seed=seed,infection=prob,initial=initial,recovery=recovery,checksum=r['checksum'],status='PASS'))
            print('PASS serial vs independent reference:',c)
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(evidence,indent=2)+'\n')
if __name__=='__main__': main()
