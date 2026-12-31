# OS252 retomada — revisão OS256 / contrato OS220

## Resultado

Verifiquei por SSH, em memória, o SHA-256 do bundle OS256 e os hashes e tamanhos dos nove membros usados contra o manifesto interno. Não copiei APKs nem extraí fontes. O selo OS252 e o hash de animate.py foram verificados antes de reutilizar suas funções de métricas e PNG. O projeto OS252 permaneceu intacto.

O modelo CPU executou 12 instantes de dois ciclos. A comparação por canal usa limiar estritamente maior que 3. O negativo de interpolação por degraus divergiu em 9 dos 12 instantes. O negativo de opacidade fixa também é medido no canal alfa. Os resultados por quadro, caixas e hashes estão em metrics.json.

## Contratos e evidências

- vector_player.gd recebe descritores de formas, aplica posição, rotação e escala e multiplica o preenchimento pelo tint, com alfa multiplicado pela opacidade. No modo raster usa textura e tint. O script não importa SVG automaticamente.
- timeline.gd interpola posição, escala e cor, oferece linear, smoothstep e step, limita opacidade e usa o fim da duração no término. O exemplo sintético usa smoothstep, cor branca e rotação zero. O relógio de 1 s e os eventos são escolhas do modelo. O teste compara avanço único e particionado, incluindo os eventos coincidentes na fronteira dos ciclos.
- actor_frames.tres define 16 regiões de 64 × 64 com filter_clip e quatro direções de quatro quadros a 8 fps em loop. O índice calculado pressupõe reprodução contínua a partir de zero. Esse relógio é independente do vector_player. O PNG do atlas não foi decodificado, portanto não se comprova a aparência dos sprites.
- badge.svg tem fundo retangular e três polígonos com contorno. O modelo usa somente os preenchimentos; omite os strokes e transforma as formas em descritores sintéticos. floor.svg contém 81 polígonos e três retângulos em 800 × 480, apenas inventariados. Não há renderização do piso.
- O contrato OS220 documentado preserva o carregador SVG, CanvasItem e GDScript no runtime reduzido. A retenção dessas interfaces não demonstra equivalência visual ou desempenho. O registro OS256 docs/vector-android-ab-verification.json relata três execuções por modo em Android 9 com carga sintética de 144 componentes, 3 draw calls medianas em ambos. Os valores relatados de FPS, p95 e PSS constam desse registro; não são medições desta revisão nem comprovam execução do binário OS220 neste cenário. O hash native_sha256 do registro é f851b5cb429a1de528da4b19415b912d7105a74d02a83afb774a016389ca9b6a; não foi vinculado ao candidato OS220 por esta revisão.

## Limites

O rasterizador restrito foi verificado com testes de interior/exterior, extremos de ciclo, partição de eventos e negativos. A amostragem é no centro do pixel, sem antialiasing. O modelo interpola RGBA straight em valores sRGB, com extensão de borda por clamp dentro do retângulo da textura. A composição usa fundo RGB 20,25,36 e alfa por forma. Não reproduz importador SVG, strokes, correção de bordas do Godot, espaço linear, precisão do driver ou rasterização real. Os retângulos de textura são 96 × 64, uma escolha do modelo. As folhas são imagens CPU, não capturas. A evidência OS157/128 referida pelo OS252 é histórica e cobre outras fixtures.

As colunas seguem os tempos de metrics.json. As linhas são vetor CPU, nearest, linear e negativo step. sheet-0.png contém os seis primeiros tempos e sheet-6.png os seis restantes. As diferenças de filtragem observadas são entre modelos e não demonstram regressão do OS220. Uma conclusão de runtime exige capturas pareadas com identidade nativa, backend, importação, configuração e tempos comprovados.

Não executei Godot, GPU, AVD/ADB, builds, Git, downloads ou publicação. Não alterei projetos de origem.
