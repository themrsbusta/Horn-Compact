# OS327 · Revisão visual de Mahjong em baixa resolução

## Resultado

Conferi os quatro SVGs contra o snapshot OS324 e o arquivo OS327, e reproduzi as métricas da instância B. Comparei a rasterização direta em Qt com a redução suave da imagem 1× em 12 casos. A folha [comparação](results/comparison.png) mostra as duas versões em tamanho nativo, sobre fundos claro e escuro. Os PNGs diretos estão no projeto B327 e as referências reduzidas estão em results/.

| Recurso | 1× | 0,75× | 0,5× |
| --- | --- | --- | --- |
| Peça | 0 | 526 | 199 |
| Raio | 0 | 545 | 214 |
| Fogo | 0 | 661 | 281 |
| Vento | 0 | 1068 | 263 |

Os valores contam pixels RGBA diferentes entre as duas rotas, sem indicar por si só perda de legibilidade. A 1× a comparação é idêntica por construção. Na peça, os cinco componentes vermelhos de pelo menos dois pixels permanecem em ambas as rotas nas três escalas. Os limites de alfa diferem em alguns casos dos efeitos a 0,75×. A folha e os dados completos permitem avaliar esses contornos antes de decidir a escala de importação.

A peça ocupa 49.152, 27.648 e 12.288 bytes em RGBA sem compressão nas três escalas. Cada efeito ocupa 16.384, 9.216 e 4.096 bytes. Esses valores excluem mipmaps, alinhamento, compressão e overhead do motor.

## Verificação

O script confere o selo de B327, os hashes de pixels, os recortes e os controles negativos de alfa e recorte. Com --archives também confere os arquivos de origem e os membros do manifesto no Argos. Os testes unitários cobrem diferenças por canal, imagens incompatíveis, conectividade e alfa.

## Limites e próximo teste

Qt não reproduz necessariamente o importador SVG, filtros ou GLES2 do Godot 3.6. Componentes de cor e limites de alfa são indicadores descritivos. Não medi legibilidade humana, RAM, CPU, GPU ou tamanho de APK em Android. Antes de escolher uma escala, compare capturas do jogo com as mesmas texturas, filtragem, escala de tela e fundo no dispositivo-alvo. Verifique reconhecimento das peças e dos efeitos, além de memória sob carga equivalente.

## Revisão independente

Jewel revisou o escopo e os limites da análise. A resposta e a avaliação estão em [jewel-notes.md](jewel-notes.md).
