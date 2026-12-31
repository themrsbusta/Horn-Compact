# OS247 retomada com fontes OS256

## Evidência

O Godot 3.6 desktop carregou o SVG original de color.svg em 16 × 16.
Os 256 pixels RGBA8 coincidiram com os PNGs embutidos nos STEX dos
APK OS196 e OS220. A correção de bordas alfa não alterou os bytes.
Bundles, APKs, STEX e fontes foram validados por SHA-256.

badge.svg (96 × 64) e floor.svg (800 × 480) também foram carregados
no desktop. A prévia mostra os resultados. Não foi encontrado um STEX
correspondente verificável para esses dois ativos. A igualdade de
importação deles permanece **NÃO VERIFICADA**.

## Tema

Reutilizei as 12 decisões visuais OS233 e os dados OS247, conferindo
os hashes de cada imagem. Os 12 recursos originais somam 24.272 bytes
RGBA8 teóricos. As duas variantes 2× somam 97.088 bytes cada.
Os PNGs codificados somam 4.058 bytes nos originais, 14.250 em HQ2x
e 17.883 em bilinear. Esses valores não representam consumo real de RAM.
As escolhas por elemento e suas justificativas estão em theme-decisions.json.

## Limites e próximas evidências

A igualdade de pixels da fixture não demonstra equivalência de outros SVGs,
filtragem em jogo ou regressão do runtime Android. O carregamento foi feito
com o Godot desktop original, em processo breve sem janela. Não houve
benchmark de RAM, CPU, GPU ou fluidez. A ausência desses dados impede
conclusões de desempenho. Nenhuma alteração do runtime foi feita.

As comparações raster e de animação foram executadas em frentes distintas
por B e C. Seus relatórios ficam nos projetos selados
HC-RASTER-SOURCE-IMPORT-AUDIT-PANTHER-B-256 e
HC-SVG-ANIMATION-OS220-REVIEW-PANTHER-C-256.

## Reprodução

Execute com Python 3.11, Pillow, OpenSSH e acesso de leitura ao Argos

~~~powershell
python -B run_probe.py
python -B consolidate_theme.py
~~~

A prova cria uma área .tempd com manifesto de limpeza. O Godot pode criar
um diretório vazio em seu caminho de dados de usuário. Ambos devem ser
inspecionados e removidos exclusivamente pelo CleanUp Express via MCP.
O script recusa entradas inesperadas na área de trabalho temporária.
review_jewel.py é uma revisão textual opcional com ciclo de vida controlado.

## Revisão da Jewel

A Jewel destacou corretamente que igualdade de pixels não mede consumo
ou fluidez sob carga. A sugestão de medir carregamento pode orientar um
teste específico futuro. A afirmação de que os dados seriam não confiáveis
não decorre das evidências, que foram verificadas por hash. O teste desktop
foi executado e não sustenta uma conclusão Android. A parada do worker
foi confirmada pelo ciclo do Bridge.
