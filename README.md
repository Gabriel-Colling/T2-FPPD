# T2-FPPD
# T2 - Multiplicação de Matrizes com MPI em Go (FPPD 98713-04)

**Integrantes:** Gabriel Colling e Gabriel Postay  
**Contas do LAD:** `fppd33021@atlantica.lad.pucrs.br` (execuções oficiais e diagnóstico) e `fppd33019@atlantica.lad.pucrs.br` (testes preliminares)

## Estrutura do Repositório e Ordem de Leitura

1. **`relatorio/` (ou PDF na raiz):** Relatório final com metodologia, gráficos e análise de desempenho.
2. **`sequencial/`:** Código-fonte (`main.go`), `go.mod`, script Slurm (`sequencial.job`) e instruções da versão sequencial de referência ($N = 5000$).
3. **`paralelo/`:** Código-fonte (`main.go`), `go.mod`, scripts Slurm (`par-1x2.job` até `par-4x8.job` e o script de diagnóstico `diag-1x4.job`) e instruções de execução.
4. **`saidas/`:** Diretório oficial contendo todas as saídas brutas (`.out`) geradas pelo Slurm no cluster Atlântica, incluindo `ambiente.48787.out` e `diag-1x4.48985.out`.
5. **`analise/`:** Scripts Python (`analise.py` e `por_no.py`) que processam os arquivos de `saidas/` para gerar os CSVs consolidados (`execucoes.csv`, `tabela.csv`, `fases.csv`) e as métricas por nó/socket.
6. **`ref_n500.txt`:** Arquivo auxiliar de checksum gerado na etapa de validação rápida com $N = 500$.