# T2: versão paralela (MPI em Go)

Multiplicação C = A × B, N = 5000, com `github.com/mvneves/gompi`.
As funções `geraMatrizes`, `multiplica` e `verifica` são cópia idêntica das da
pasta `sequencial/` (conferir com `diff`).

## Compilar (no frontend)

```bash
export PKG_CONFIG_PATH=/LADAPPs/OpenMPI/openmpi-4.1.1/lib/pkgconfig   # ou: source ~/lad-go-mpi/setup.sh
cd paralelo
go build -o paralelo .
```

## Executar

Só para testes (nunca para medir): dentro de uma alocação,

```bash
mpirun -np 4 ./paralelo -n 500
```

Medições: sempre por `sbatch`, a partir da pasta `paralelo/`.

| Job | Configuração (nós × proc./nó) | Séries |
|---|---|---|
| `par-1x2.job`, `par-1x4.job`, `par-1x6.job` | 1×2, 1×4, 1×6 | escalabilidade |
| `par-1x8.job` | 1×8 | escalabilidade, rede, proc./núcleo |
| `par-2x8.job`, `par-4x8.job` | 2×8, 4×8 | escalabilidade |
| `par-2x4.job`, `par-4x2.job` | 2×4, 4×2 | rede |
| `par-1x16.job`, `par-1x32.job` | 1×16, 1×32 | proc./núcleo |
| `ambiente.job` | hello em 2 nós + lscpu | entrega |
| `teste.job` | smoke test com N = 500 | não é medição |

Ordem sugerida (a fila aceita 2 jobs por usuário): `ambiente.job` e `teste.job`
primeiro; depois as medições, a partir de `par-1x8.job`.

Cada job faz 10 repetições e imprime data, `SLURM_JOB_ID` e `SLURM_JOB_NODELIST`
no início e a data no fim. O `.out` fica como `<nome>.<jobid>.out`: guarde sem editar.

## Divisão do trabalho e medição

* **Decomposição por linhas.** O rank r fica com `N/P` linhas de A e de C, e os
  `N%P` primeiros ranks com uma linha a mais. Se N < P, os ranks sobrantes ficam
  sem linhas e não participam (funciona com qualquer P).
* **Distribuição.** O rank 0 envia a cada rank seu bloco de A (`Send`/`Recv`).
  B inteira é difundida por árvore binomial: ceil(log2 P) etapas, em vez de P-1
  envios saindo do rank 0.
* **Coleta.** O rank 0 recebe os blocos de C, na ordem dos ranks, direto na
  posição final de C, e chama `verifica`.
* **Tempos.** Há uma barreira antes de iniciar o relógio e uma entre fases. Cada
  fase é o tempo no rank 0 entre duas barreiras, ou seja, o do processo mais lento
  da fase. `Tempo total` = fim da coleta − início da geração = soma das quatro
  fases (o rank 0 só termina a coleta depois de todos). O tempo de cálculo de cada
  processo é medido em torno de `multiplica` e vem na lista "Cálculo por processo".
  O envio desses tempos ao rank 0 e a verificação ficam fora do total.

## Verificação

Para qualquer N e P a saída "Verificação" é idêntica à da versão sequencial
(cada elemento de C é calculado na mesma ordem de somas):

```bash
./sequencial -n 500 | sed -n '/^Verificação/,$p' > ref.txt
mpirun -np 7 ./paralelo -n 500 | sed -n '/^Verificação/,$p' | diff - ref.txt && echo OK
```
