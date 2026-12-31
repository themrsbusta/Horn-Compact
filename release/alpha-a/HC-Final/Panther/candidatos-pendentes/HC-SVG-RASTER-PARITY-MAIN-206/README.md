# Paridade de rasterização SVG

A fonte OS168 foi reutilizada por caminho e hash. As variantes autorais exercitam alfa, transformação e recorte retangular. O rasterizador CPU OS188 e o compilador OS128 foram reutilizados sem cópias.

As 30 combinações de cinco variantes, três escalas e dois modos de alfa preservaram os pixels após normalização. Os 84 controles negativos foram detectados. Os painéis em images mostram entrada, saída normalizada e diferença absoluta em vermelho.

Para reproduzir, execute python -B parity.py. O comando compara os resultados e imagens existentes. A opção --build exige um diretório de resultados vazio. A igualdade refere-se ao rasterizador CPU utilizado. Não foi validada em Android físico.

As revisões independentes de B e C estão indicadas em lousa.yaml.
