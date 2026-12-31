# OS327 G03 · Importação Godot 3.6 de Mahjong

## Resultado

Importei os quatro SVGs da OS327 no editor Godot 3.6 desktop, em 1×, 0,75× e 0,5×. Conferi a escala nos .import, os cabeçalhos e os pixels dos 12 .stex efetivamente gerados. Os PNGs em results/run02/png são decodificações desses contêineres. A [folha comparativa](results/run02/comparison.png) coloca Godot à esquerda e Qt à direita, em tamanho nativo, sobre fundos claro e escuro.

| Recurso | Pixels diferentes Godot/Qt a 1× | 0,75× | 0,5× |
| --- | ---: | ---: | ---: |
| Peça | 1847 | 1211 | 566 |
| Raio | 1324 | 962 | 625 |
| Fogo | 1523 | 1105 | 686 |
| Vento | 2066 | 1531 | 841 |

A contagem RGBA inclui diferenças em pixels transparentes. As métricas por fundo e o erro médio por canal estão em results/run02/metrics.json. A 0,5×, o vento apresentou erro médio RGB de 3,168 no fundo claro. As diferenças envolvem rasterizadores distintos e o processamento de borda alfa do importador. A folha não estabelece reconhecimento humano em jogo.

A peça importada mede 96×128, 72×96 e 48×64. Cada efeito mede 64×64, 48×48 e 32×32. Em RGBA8 sem mipmaps, são 49.152/27.648/12.288 bytes por peça e 16.384/9.216/4.096 por efeito. São estimativas do payload, sem overhead de CPU/GPU, alocação ou compressão do APK.

## Condições

Godot 3.6 oficial desktop, SHA-256 aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97. O contexto GLES2 abriu na RX 6600 com ciclo de renderização desativado. A importação foi feita pelo editor e a inspeção dos pixels ocorreu em CPU, pela decodificação dos .stex. Não renderizei uma cena.

Os parâmetros reais estão em results/run02/import-metadata.json. A configuração manteve fix_alpha_border=true, mipmaps=false e detect_3d=true. A detecção 3D não foi exercitada. Antes de empregar estes recursos em 2D, convém confirmar a configuração desejada e verificar que o uso no jogo não dispara uma reimportação inesperada.

## Controles e limites

O primeiro ensaio alterou apenas os .import e conservou .stex antigos. Por isso os tamanhos não mudaram. O ensaio foi interrompido antes de obter saída do probe de leitura. Seus logs e metadados permanecem na raiz de results como evidência da tentativa inválida. No segundo ensaio, um espaço final nos SVGs de staging forçou a reimportação. Os elementos originais ficaram intactos. O extrator compara os bytes staged com os originais mais uma quebra de linha.

A verificação offline confere origem registrada, escala, dimensão, hash, decodificação e pixels. Cinco testes unitários passaram. A importação desktop não demonstra equivalência do fork, Android, GLES2 em aparelho ou desempenho sob carga. A próxima validação deve comparar capturas dos recursos em jogo com filtragem e escala reais, priorizando reconhecimento e memória em dispositivo.

## Referência

[Importação de imagens no Godot 3.6](https://docs.godotengine.org/en/3.6/tutorials/assets_pipeline/importing_images.html) e [opções do importador 3.6](https://github.com/godotengine/godot/blob/3.6-stable/editor/import/resource_importer_texture.cpp).

## Terceira via sem correção de borda

Importei os mesmos 12 casos com compress/mode=3, fix_alpha_border=false e detect_3d=false. Os .stex dessa via contêm RGBA8 bruto. O editor usa o mesmo ImageLoader para rasterizar SVG e só depois aplica a correção opcional de borda. Assim, esta via isola a importação sem esse processamento. Ela compartilha o rasterizador Godot com a via importada.

Nos 12 casos, a diferença de alfa entre o raster sem correção e a textura importada foi zero. Sobre fundo claro, o maior erro médio RGB entre essas vias foi 0,0215 na escala 0–255, no vento a 0,5×. Há diferenças de RGB oculto em pixels transparentes. A comparação com Qt permanece distinta.

A [folha de três vias](results/run02/native-comparison.png), native-metadata.json, native-comparison.json e three-way.json registram os resultados. O comparador independente B confirmou a estrutura dos 12 casos. Não houve renderização de jogo ou medição em Android.

O primeiro ensaio da terceira via falhou por escape incorreto na configuração gerada. O log native-import-failed.log foi preservado. Corrigi o gerador e repeti no staging identificado. O log native-import.log registra a execução válida.
