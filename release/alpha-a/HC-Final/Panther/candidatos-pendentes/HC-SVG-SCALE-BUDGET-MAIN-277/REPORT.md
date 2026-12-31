# OS277 — rasterização e residência lógica de SVG

Medi três SVGs autorais OS256 em 0,5×, 1× e 2× com o Godot 3.6
desktop. A origem e o executável foram verificados por SHA-256. B forneceu
o medidor de processo e C a transformação de viewport. Seus selos foram
conferidos antes da execução. Os arquivos originais permaneceram intactos.

| Recurso | Escala | Dimensões | SVG (bytes) | RGBA8 lógico (bytes) | Mediana quente (µs) | RSS amostrado (bytes) |
|---|---:|---:|---:|---:|---:|---:|
| color | 0,5× | 8 × 8 | 133 | 256 | 485,5 | 111104000 |
| color | 1× | 16 × 16 | 115 | 1024 | 491 | 112205824 |
| color | 2× | 32 × 32 | 135 | 4096 | 571 | 107180032 |
| badge | 0,5× | 48 × 32 | 422 | 6144 | 616 | 111476736 |
| badge | 1× | 96 × 64 | 422 | 24576 | 902,5 | 105062400 |
| badge | 2× | 192 × 128 | 424 | 98304 | 2085 | 110379008 |
| floor | 0,5× | 400 × 240 | 8369 | 384000 | 8218 | 113913856 |
| floor | 1× | 800 × 480 | 8369 | 1536000 | 30130 | 118366208 |
| floor | 2× | 1600 × 960 | 8370 | 6144000 | 115561,5 | 141463552 |

Cada ponto usa um processo novo e cinco chamadas `Image.load`. A tabela
mostra a mediana das quatro chamadas posteriores à primeira. Os tempos
individuais, CPU, parede, versões, hashes e PNG codificado estão em
metrics.json. O medidor amostra o working set a cada 20 ms. Esse valor inclui
inicialização, driver, buffers e páginas compartilhadas. Não representa
memória exclusiva do SVG. O processo também converte e grava RGBA para
verificação. O hash do executável é calculado fora do intervalo medido.

## Pixels e limites

Comparei cada rasterização com a imagem 1× redimensionada por bilinear.
Em 0,5×/2×, color teve 0/0 pixels diferentes, badge 386/3528 e floor
8631/91228. Os três ativos são opacos nesta amostra. A comparação alfa
não demonstra comportamento com bordas transparentes. Um controle sintético
alterou cor e alfa de um pixel em cada ponto e foi detectado nos nove casos.
scales.png mostra as prévias reduzidas.

RGBA8 lógico é largura × altura × 4, sem mipmaps, alinhamento, cópias ou
alocação da GPU. O custo de um processo inteiro não pode ser atribuído apenas
à rasterização. Os resultados são uma amostra desktop, sujeitos a cache e
ruído. Não medimos Android, GPU, energia ou fluidez. O Godot inicializou
GLES2 sem janela e com o loop de renderização desativado.

## Reprodução e limpeza

Execute `python -B run.py --output <diretório-novo>` neste projeto com os
dois projetos auxiliares selados na pasta pai, Godot instalado e acesso
SSH de leitura ao Argos. A rotina cria um diretório .tempd e pode criar um
diretório vazio de dados de usuário do Godot. Confira o manifesto e use
exclusivamente CleanUp Express via MCP para removê-los.

Na execução entregue, CleanUp Express removeu os cinco arquivos temporários
e os dois diretórios, com zero falhas e ausência dos alvos confirmada.

## Revisão local

A Jewel identificou o risco de confundir RSS total com o custo do ativo.
O processo de `floor` 2× registrou 141.463.552 bytes, contra 111.104.000
no processo de `color` 0,5×. A diferença entre processos não isola o custo
da rasterização. Uma atribuição causal exigiria controles repetidos com
inicialização e carga equivalentes. Não extrapolei os dados para Android.
O worker local encerrou pelo ciclo oficial. Os comentários de tom estão em
jewel-notes.md.
