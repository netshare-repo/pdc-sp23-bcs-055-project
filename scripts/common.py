"""Shared launcher and machine-readable output parser for project 4."""
import os, shlex, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['mode','ranks','rows','cols','steps','checksum','susceptible','infected','recovered','total_s','compute_s','halo_s','stats_s','gather_s']

def run(mode, ranks, opts, launcher=None, timeout=180):
    binary = ROOT / 'bin' / ('serial' if mode=='serial' else 'mpi_'+mode)
    if not binary.is_file():
        raise RuntimeError(f'Missing {binary.name}; run make first.')
    prefix = [] if mode=='serial' else shlex.split(launcher or os.environ.get('MPIEXEC','mpiexec --oversubscribe')) + ['-n',str(ranks)]
    command = prefix + [str(binary)] + list(map(str,opts))
    p = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"Command failed ({p.returncode}): {shlex.join(command)}\n{p.stdout}\n{p.stderr}")
    lines = [line for line in p.stdout.splitlines() if line.startswith('RESULT,')]
    if len(lines)!=1: raise RuntimeError(f'Expected one RESULT line:\n{p.stdout}\n{p.stderr}')
    values=lines[0].split(',')[1:]
    if len(values)!=len(FIELDS): raise RuntimeError('Invalid result schema')
    result=dict(zip(FIELDS,values))
    for key in FIELDS[1:9]: result[key]=int(result[key])
    for key in FIELDS[9:]: result[key]=float(result[key])
    if (result['mode'],result['ranks'])!=(mode,ranks): raise RuntimeError('Unexpected mode or rank count')
    if sum(result[k] for k in ('susceptible','infected','recovered'))!=result['rows']*result['cols']:
        raise RuntimeError('Population is not conserved')
    return result

def signature(result):
    return tuple(result[k] for k in ('checksum','susceptible','infected','recovered'))
