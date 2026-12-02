import re, glob, statistics as st
from collections import defaultdict
pat = re.compile(r"Processo\s+\d+\s+host=(\S+)\s+linhas=(\d+)\s+cálculo=([\d.]+)")
N = 5000
GB_LINHA = N * N * 8 / 1e9   # B inteira (200 MB) é lida a cada linha de A
print(f"{'config':>6} {'job':>6} {'nó':>12} {'proc':>4} {'calc_max(s)':>11} {'GB/s no nó':>10}")
for f in sorted(glob.glob("saidas/par-*.out")):
    cfg, job = re.search(r"par-(\w+)\.(\d+)\.out", f).groups()
    reps, cur = [], None
    for l in open(f, encoding="utf-8"):
        if l.startswith("== Repetição"):
            cur = defaultdict(list); reps.append(cur)
        elif cur is not None:
            m = pat.search(l)
            if m: cur[m.group(1)].append((int(m.group(2)), float(m.group(3))))
    for host in sorted(reps[0]):
        nproc = len(reps[0][host])
        tmax = st.median(max(t for _, t in r[host]) for r in reps)
        bw = st.median(sum(n for n, _ in r[host]) * GB_LINHA / max(t for _, t in r[host]) for r in reps)
        print(f"{cfg:>6} {job:>6} {host:>12} {nproc:>4} {tmax:>11.1f} {bw:>10.1f}")
