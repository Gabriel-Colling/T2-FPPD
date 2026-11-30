# Análise dos resultados

```bash
python3 analise.py PASTA_COM_OS_OUT resultados/
```
Gera execucoes.csv (uma linha por execução), tabela.csv (mediana/mín/máx, speedup,
eficiência), fases.csv e os gráficos. Requer pandas, numpy e matplotlib.
Imprime a fração sequencial medida (geração/total na versão sequencial) e o teto 1/f.
