## Diretório Oficial de Saídas e Scripts Auxiliares

- **Fonte oficial de dados:** Utilize sempre o diretório `../saidas/` como entrada (`PASTA_COM_OS_OUT=../saidas`), onde estão centralizados todos os arquivos `.out` sem duplicação.
- **`analise.py`:** Lê os `.out` de `saidas/` e gera `execucoes.csv`, `tabela.csv` e `fases.csv`.
- **`por_no.py`:** Lê os tempos individuais por processo nos arquivos `.out` para calcular o desbalanceamento (razão máx./média) e a vazão por nó/socket (dados das Tabelas 5 e 6 do relatório).