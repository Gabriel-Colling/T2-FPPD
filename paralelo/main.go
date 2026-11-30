// Multiplicação de matrizes C = A × B com MPI (gompi): versão paralela.
//
// Uso: mpirun -np P ./paralelo [-n 5000]
//
// Divisão do trabalho (decomposição por linhas):
//   - o rank 0 gera A e B e envia a cada processo o seu bloco de linhas de A;
//   - B é necessária inteira por todos e é difundida por uma árvore binomial
//     (Send/Recv), em ceil(log2 P) etapas, em vez de P-1 envios do rank 0;
//   - cada processo calcula o seu bloco de linhas de C com multiplica();
//   - o rank 0 recebe os blocos de C na ordem dos ranks e chama verifica().
//
// As funções geraMatrizes, multiplica e verifica ao final deste arquivo são
// cópia idêntica das da versão sequencial. Não altere.
package main

import (
	"flag"
	"fmt"
	"math/rand"
	"os"

	mpi "github.com/mvneves/gompi"
	"github.com/mvneves/gompi/comm"
)

// Semente fixa: as duas versões geram as mesmas matrizes.
const semente = 42

// Tags das mensagens.
const (
	tagA     = 1 // bloco de linhas de A (rank 0 -> demais)
	tagB     = 2 // matriz B inteira (árvore binomial)
	tagC     = 3 // bloco de linhas de C (demais -> rank 0)
	tagTempo = 4 // tempo de cálculo do processo
	tagHost  = 5 // nome do nó do processo
)

// linhasDoRank devolve a primeira linha e a quantidade de linhas do rank r
// quando n linhas são divididas entre p processos. As n%p primeiras ranks
// recebem uma linha a mais; se n < p, os ranks a partir de n ficam com 0 linhas.
func linhasDoRank(r, p, n int) (inicio, qtd int) {
	base, resto := n/p, n%p
	qtd = base
	if r < resto {
		qtd++
	}
	inicio = r*base + min(r, resto)
	return inicio, qtd
}

// difundeB envia B do rank 0 a todos os ranks 0..ativos-1 por uma árvore
// binomial. Cada rank recebe uma única vez do seu pai e repassa aos filhos.
func difundeB(world comm.Communicator, B []float64, rank, ativos int) {
	mask := 1
	for mask < ativos {
		if rank&mask != 0 {
			world.Recv(B, rank-mask, tagB)
			break
		}
		mask <<= 1
	}
	for mask >>= 1; mask > 0; mask >>= 1 {
		if rank+mask < ativos {
			world.Send(B, rank+mask, tagB)
		}
	}
}

func main() {
	n := flag.Int("n", 5000, "dimensão das matrizes")
	flag.Parse()
	N := *n

	mpi.Init()
	defer mpi.Finalize()

	world := mpi.NewComm(true)
	rank := world.GetRank()
	size := world.GetSize()
	host, _ := os.Hostname()

	if N < 1 {
		world.Abort("N deve ser >= 1")
	}
	ativos := min(size, N) // ranks que recebem pelo menos uma linha
	_, linhas := linhasDoRank(rank, size, N)

	// ---- Medição ----------------------------------------------------------
	// Barreiras separam as fases; cada fase é medida pelo rank 0 entre duas
	// barreiras e, portanto, corresponde ao processo mais lento da fase.
	// O relógio só começa depois da primeira barreira (todos já iniciados).
	// Tempo total = t4 - t0 = soma das quatro fases (sem lacunas).
	world.Barrier()
	t0 := mpi.WTime()

	// Fase 1: geração (somente o rank 0; os demais esperam na barreira).
	var A, B, C []float64
	if rank == 0 {
		A, B = geraMatrizes(N)
		C = make([]float64, N*N)
	}
	world.Barrier()
	t1 := mpi.WTime()

	// Fase 2: distribuição. Todos recebem primeiro o bloco de A e depois
	// participam da difusão de B (mesma ordem em todos os ranks, sem deadlock).
	var aLoc, cLoc []float64
	if rank == 0 {
		for dest := 1; dest < ativos; dest++ {
			ini, qtd := linhasDoRank(dest, size, N)
			world.Send(A[ini*N:(ini+qtd)*N], dest, tagA)
		}
		aLoc = A[:linhas*N]
		cLoc = C[:linhas*N]
	} else if linhas > 0 {
		aLoc = make([]float64, linhas*N)
		world.Recv(aLoc, 0, tagA)
		B = make([]float64, N*N)
		cLoc = make([]float64, linhas*N)
	}
	if linhas > 0 {
		difundeB(world, B, rank, ativos)
	}
	world.Barrier()
	t2 := mpi.WTime()

	// Fase 3: cálculo. Cada processo mede o seu próprio tempo.
	tc0 := mpi.WTime()
	if linhas > 0 {
		multiplica(aLoc, B, cLoc, N)
	}
	tCalculo := mpi.WTime() - tc0
	world.Barrier()
	t3 := mpi.WTime()

	// Fase 4: coleta. O rank 0 recebe cada bloco direto na posição final de C.
	if rank == 0 {
		for src := 1; src < ativos; src++ {
			ini, qtd := linhasDoRank(src, size, N)
			world.Recv(C[ini*N:(ini+qtd)*N], src, tagC)
		}
	} else if linhas > 0 {
		world.Send(cLoc, 0, tagC)
	}
	t4 := mpi.WTime()
	// ---- Fim da medição ---------------------------------------------------

	// Tempo de cálculo e nó de cada processo (fora do tempo total).
	if rank != 0 {
		world.Send([]float64{tCalculo}, 0, tagTempo)
		world.Send(host, 0, tagHost)
		return
	}

	calc := make([]float64, size)
	hosts := make([]string, size)
	calc[0], hosts[0] = tCalculo, host
	for src := 1; src < size; src++ {
		buf := make([]float64, 1)
		world.Recv(buf, src, tagTempo)
		calc[src] = buf[0]
		var h string
		world.Recv(&h, src, tagHost)
		hosts[src] = h
	}

	fmt.Printf("Paralelo: N=%d, processos=%d, host(rank0)=%s\n", N, size, host)
	fmt.Printf("Tempo de geração:       %.3f s\n", t1-t0)
	fmt.Printf("Tempo de distribuição:  %.3f s\n", t2-t1)
	fmt.Printf("Tempo de cálculo:       %.3f s\n", t3-t2)
	fmt.Printf("Tempo de coleta:        %.3f s\n", t4-t3)
	fmt.Printf("Tempo total:            %.3f s\n", t4-t0)

	fmt.Println("Cálculo por processo:")
	cmin, cmax, soma := calc[0], calc[0], 0.0
	for r := 0; r < size; r++ {
		_, qtd := linhasDoRank(r, size, N)
		fmt.Printf("  Processo %3d  host=%s  linhas=%d  cálculo=%.3f s\n", r, hosts[r], qtd, calc[r])
		cmin, cmax, soma = min(cmin, calc[r]), max(cmax, calc[r]), soma+calc[r]
	}
	fmt.Printf("Cálculo mínimo/máximo/média: %.3f / %.3f / %.3f s\n", cmin, cmax, soma/float64(size))

	verifica(C, N)
}

// geraMatrizes devolve as matrizes A e B, de dimensão n×n, guardadas em
// slices unidimensionais linha a linha: o elemento [i][j] fica na posição i*n + j.
func geraMatrizes(n int) (A, B []float64) {
	rng := rand.New(rand.NewSource(semente))
	A = make([]float64, n*n)
	B = make([]float64, n*n)
	for i := range A {
		A[i] = rng.Float64()
	}
	for i := range B {
		B[i] = rng.Float64()
	}
	return A, B
}

// multiplica calcula C = A × B para um bloco de linhas de A.
// A e C têm o mesmo número de linhas (len(A)/n); B é a matriz n×n inteira.
//
// Os laços estão na ordem i-k-j: o laço interno percorre uma linha de B e
// uma linha de C, posições contíguas na memória, o que aproveita a cache.
func multiplica(A, B, C []float64, n int) {
	linhas := len(A) / n
	for i := 0; i < linhas; i++ {
		ci := C[i*n : (i+1)*n]
		for j := range ci {
			ci[j] = 0
		}
		for k := 0; k < n; k++ {
			a := A[i*n+k]
			bk := B[k*n : (k+1)*n]
			for j := range ci {
				ci[j] += a * bk[j]
			}
		}
	}
}

// verifica imprime os quatro cantos de C e a soma de todos os elementos.
// A saída deve ser idêntica nas versões sequencial e paralela.
func verifica(C []float64, n int) {
	fmt.Println("Verificação:")
	fmt.Printf("  C[0][0]     = %.15f\n", C[0])
	fmt.Printf("  C[0][N-1]   = %.15f\n", C[n-1])
	fmt.Printf("  C[N-1][0]   = %.15f\n", C[(n-1)*n])
	fmt.Printf("  C[N-1][N-1] = %.15f\n", C[(n-1)*n+n-1])
	soma := 0.0
	for _, v := range C {
		soma += v
	}
	fmt.Printf("  Checksum    = %.15f\n", soma)
}
