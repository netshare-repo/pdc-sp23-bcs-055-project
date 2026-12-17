#!/usr/bin/env python3
"""Run a small real simulation, then export a standalone HTML visualization."""
import argparse, subprocess, sys
from pathlib import Path
from common import ROOT,run,signature

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--serial-only',action='store_true'); ap.add_argument('--ranks',type=int,default=4); ap.add_argument('--launcher'); ap.add_argument('--output',type=Path,default=ROOT/'results'/'demo'); a=ap.parse_args()
    opts=['--rows',64,'--cols',96,'--steps',50,'--interval',1,'--seed',42]
    ref=run('serial',1,opts+['--out',a.output/'serial']); print('Serial:',signature(ref))
    dest=a.output/'serial'
    if not a.serial_only:
        for mode in ('blocking','nonblocking'):
            dest=a.output/mode; got=run(mode,a.ranks,opts+['--out',dest],a.launcher)
            assert signature(ref)==signature(got) and (dest/'final_grid.csv').read_bytes()==(a.output/'serial'/'final_grid.csv').read_bytes()
            print(mode,signature(got),'matches serial')
    subprocess.run([sys.executable,str(ROOT/'dashboard'/'render.py'),str(dest),'--output',str(a.output/'dashboard.html')],check=True)
if __name__=='__main__': main()
