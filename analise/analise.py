#!/usr/bin/env python3
"""T2: extrai os tempos dos arquivos .out dos jobs e gera CSV, tabela e gráficos.

Uso:  python3 analise.py PASTA_COM_OS_OUT [PASTA_SAIDA]

Só lê o que está nos .out; nada é estimado nem preenchido. Os nomes esperados são
os dos jobs: sequencial.<jobid>.out e par-<nós>x<proc/nó>.<jobid>.out.
Se uma configuração tiver mais de um .out, todas as execuções entram no CSV
(a coluna 'job' identifica a origem) e as estatísticas usam todas elas.
"""
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter, ScalarFormatter
import numpy as np
import pandas as pd

NOME_SEQ = re.compile(r"^sequencial\.(\d+)\.out$")
NOME_PAR = re.compile(r"^par-(\d+)x(\d+)\.(\d+)\.out$")

NUM = r"([0-9]+\.[0-9]+)"
RE_REP = re.compile(r"^== Repetição (\d+)")
RE_CAMPOS = {
    "t_geracao": re.compile(r"^Tempo de geração:\s+" + NUM),
    "t_distribuicao": re.compile(r"^Tempo de distribuição:\s+" + NUM),
    "t_calculo": re.compile(r"^Tempo de cálculo:\s+" + NUM),
    "t_coleta": re.compile(r"^Tempo de coleta:\s+" + NUM),
    "t_multiplicacao": re.compile(r"^Tempo de multiplicação:\s+" + NUM),
    "t_total": re.compile(r"^Tempo total:\s+" + NUM),
}
RE_PROC = re.compile(r"^\s+Processo\s+(\d+)\s+host=(\S+)\s+linhas=(\d+)\s+cálculo=" + NUM)
RE_CHECK = re.compile(r"^\s+Checksum\s+=\s+(\S+)")
RE_JOB = re.compile(r"^Job:\s+(\d+)")
RE_NOS = re.compile(r"^Nós:\s+(.*)")


def le_out(caminho, nos, ppn, jobid_nome):
    """Devolve a lista de execuções (uma por '== Repetição') de um .out."""
    execs, atual, job, nodelist = [], None, jobid_nome, ""
    for linha in caminho.read_text(encoding="utf-8", errors="replace").splitlines():
        if m := RE_JOB.match(linha):
            job = m.group(1)
        elif m := RE_NOS.match(linha):
            nodelist = m.group(1).strip()
        elif m := RE_REP.match(linha):
            atual = {"nos": nos, "ppn": ppn, "procs": nos * ppn, "repeticao": int(m.group(1)),
                     "job": job, "nodelist": nodelist, "calc_proc": []}
            execs.append(atual)
        elif atual is not None:
            for campo, rx in RE_CAMPOS.items():
                if m := rx.match(linha):
                    atual[campo] = float(m.group(1))
            if m := RE_PROC.match(linha):
                atual["calc_proc"].append(float(m.group(4)))
            if m := RE_CHECK.match(linha):
                atual["checksum"] = m.group(1)
    return execs


def carrega(pasta):
    linhas = []
    for f in sorted(pasta.glob("*.out")):
        if m := NOME_SEQ.match(f.name):
            for e in le_out(f, 1, 1, m.group(1)):
                e["config"] = "seq"
                e["procs"] = 1
                linhas.append(e)
        elif m := NOME_PAR.match(f.name):
            nos, ppn = int(m.group(1)), int(m.group(2))
            for e in le_out(f, nos, ppn, m.group(3)):
                e["config"] = f"{nos}x{ppn}"
                linhas.append(e)
    if not linhas:
        sys.exit(f"Nenhum .out reconhecido em {pasta}")
    df = pd.DataFrame(linhas)
    cp = df["calc_proc"].apply(lambda v: v if len(v) else [np.nan])
    df["calc_min"] = cp.apply(min)
    df["calc_max"] = cp.apply(max)
    df["calc_media"] = cp.apply(lambda v: float(np.mean(v)))
    df["desbalanceamento"] = df["calc_max"] / df["calc_media"]
    return df


def estat(s):
    return pd.Series({"mediana": s.median(), "min": s.min(), "max": s.max(), "n": s.count()})


def main():
    pasta = Path(sys.argv[1])
    saida = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("resultados")
    saida.mkdir(parents=True, exist_ok=True)
    df = carrega(pasta)

    # CSV: uma linha por execução (calc_proc vira texto com os tempos por processo).
    csv = df.copy()
    csv["calc_proc"] = csv["calc_proc"].apply(lambda v: " ".join(f"{x:.3f}" for x in v))
    cols = ["config", "nos", "ppn", "procs", "repeticao", "job", "nodelist", "t_geracao",
            "t_distribuicao", "t_calculo", "t_coleta", "t_multiplicacao", "t_total",
            "calc_min", "calc_max", "calc_media", "desbalanceamento", "checksum", "calc_proc"]
    csv[[c for c in cols if c in csv.columns]].to_csv(saida / "execucoes.csv", index=False)

    # Verificação: todos os checksums devem coincidir com o da versão sequencial.
    seq = df[df.config == "seq"]
    if seq.empty:
        sys.exit("Faltam as execuções da versão sequencial (referência do speedup).")
    ref_check = seq["checksum"].iloc[0]
    n_dif = int((df["checksum"] != ref_check).sum())
    print(f"Execuções lidas: {len(df)}  |  checksum diferente da referência: {n_dif}")

    # Referência e fração sequencial (Amdahl), a partir da versão sequencial medida.
    t_seq = seq["t_total"].median()
    f_seq = (seq["t_geracao"] / seq["t_total"]).median()
    teto = 1.0 / f_seq
    print(f"Sequencial: total (mediana) = {t_seq:.3f} s | geração = {seq['t_geracao'].median():.3f} s "
          f"| fração sequencial f = {f_seq:.4%} | teto de Amdahl = 1/f = {teto:.1f}")

    # Tabela por configuração.
    par = df[df.config != "seq"]
    linhas = [{"config": "seq", "nos": 1, "procs": 1, **{f"total_{k}": v for k, v in estat(seq["t_total"]).items()}}]
    for cfg, g in par.groupby("config"):
        linhas.append({"config": cfg, "nos": g["nos"].iloc[0], "procs": g["procs"].iloc[0],
                       **{f"total_{k}": v for k, v in estat(g["t_total"]).items()}})
    tab = pd.DataFrame(linhas).sort_values(["procs", "nos"]).reset_index(drop=True)
    tab["speedup"] = t_seq / tab["total_mediana"]
    tab["eficiencia"] = tab["speedup"] / tab["procs"]
    tab.to_csv(saida / "tabela.csv", index=False)
    pd.set_option("display.width", 200)
    print(tab.round(3).to_string(index=False))

    # Tempo médio por fase (mediana entre repetições), por configuração.
    fases = ["t_geracao", "t_distribuicao", "t_calculo", "t_coleta"]
    por_fase = par.groupby("config")[fases + ["calc_min", "calc_max", "desbalanceamento"]].median()
    por_fase.to_csv(saida / "fases.csv")

    # Gráficos --------------------------------------------------------------
    esc = tab[tab.config.isin(["1x2", "1x4", "1x6", "1x8", "2x8", "4x8"])].sort_values("procs")
    if len(esc):
        p = esc["procs"].to_numpy()
        fig, ax = plt.subplots(figsize=(6, 4.5))
        ax.loglog(p, esc["speedup"], "o-", label="medido (mediana)")
        yerr = [esc["speedup"] - t_seq / esc["total_max"], t_seq / esc["total_min"] - esc["speedup"]]
        ax.errorbar(p, esc["speedup"], yerr=yerr, fmt="none", capsize=3, ecolor="gray")
        ax.loglog(p, p, "k--", label="ideal (S = p)")
        ax.axhline(teto, color="r", ls=":", label=f"teto de Amdahl (1/f = {teto:.1f})")
        ax.set_xticks(p, [str(x) for x in p])
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_formatter(ScalarFormatter())
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_xlabel("processos (p)")
        ax.set_ylabel("speedup")
        ax.set_title("Escalabilidade: speedup (log-log)")
        ax.legend()
        ax.grid(True, which="both", alpha=0.3)
        fig.tight_layout()
        fig.savefig(saida / "speedup.png", dpi=150)

        fig, ax = plt.subplots(figsize=(6, 4.5))
        ax.plot(range(len(p)), esc["eficiencia"], "o-")
        ax.set_xticks(range(len(p)), [f"{c}\n(p={q})" for c, q in zip(esc["config"], p)])
        ax.axhline(1.0, color="k", ls="--", lw=0.8)
        ax.set_ylim(0, max(1.1, float(esc["eficiencia"].max()) * 1.05))
        ax.set_xlabel("configuração (nós × proc./nó)")
        ax.set_ylabel("eficiência (S / p)")
        ax.set_title("Escalabilidade: eficiência")
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(saida / "eficiencia.png", dpi=150)

    def barras_fases(configs, titulo, arquivo):
        cs = [c for c in configs if c in por_fase.index]
        if not cs:
            return
        fig, ax = plt.subplots(figsize=(6.5, 4.5))
        base = np.zeros(len(cs))
        for fase, rot in zip(fases, ["geração", "distribuição", "cálculo", "coleta"]):
            v = por_fase.loc[cs, fase].to_numpy()
            ax.bar(cs, v, bottom=base, label=rot)
            base += v
        ax.set_xlabel("configuração (nós × proc./nó)")
        ax.set_ylabel("tempo (s), mediana")
        ax.set_title(titulo)
        ax.legend()
        fig.tight_layout()
        fig.savefig(saida / arquivo, dpi=150)

        # Mesmas fases sem o cálculo, para enxergar geração, distribuição e coleta.
        fig, ax = plt.subplots(figsize=(6.5, 4.5))
        x = np.arange(len(cs))
        for i, (fase, rot) in enumerate(zip(["t_geracao", "t_distribuicao", "t_coleta"],
                                            ["geração", "distribuição", "coleta"])):
            ax.bar(x + (i - 1) * 0.27, por_fase.loc[cs, fase], 0.27, label=rot)
        ax.set_xticks(x, cs)
        ax.set_xlabel("configuração (nós × proc./nó)")
        ax.set_ylabel("tempo (s), mediana")
        ax.set_title(titulo + " (sem o cálculo)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(saida / arquivo.replace(".png", "_sem_calculo.png"), dpi=150)

    barras_fases(["1x8", "2x4", "4x2"], "Série de rede: tempo por fase (8 processos)", "fases_rede.png")
    barras_fases(["1x8", "1x16", "1x32"], "Série de processos por núcleo: tempo por fase", "fases_ppn.png")

    print(f"\nArquivos gerados em {saida}/: execucoes.csv, tabela.csv, fases.csv, *.png")


if __name__ == "__main__":
    main()
