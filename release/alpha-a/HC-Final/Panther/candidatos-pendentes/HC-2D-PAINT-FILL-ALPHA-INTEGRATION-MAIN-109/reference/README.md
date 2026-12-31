# OS109 — Paint fill alpha

Fixture original de 64 × 48, gerada integralmente em CPU com Python stdlib. `labels.bin` contém um byte por pixel, 0 para barreira/exterior e 1–3 para regiões adjacentes. `coverage.bin` contém a cobertura do contorno AA, calculada por 16 amostras por pixel em uma grade inteira 4 × 4. As coordenadas são top-down.

`fixture.json` define cores, paleta RGBA, sementes e caixas de alteração. Cada bbox é [x,y,largura,altura] em pixels do paint, em relação ao passo anterior. O passo zero não tem alteração e usa null. Os passos 1, 2 e 3 acumulam preenchimentos por BFS de quatro vizinhos com o mesmo label da semente.

## Composição

O paint é RGBA8 straight. Para cobertura ia e alpha de preenchimento fa, usa `a = ia + round(fa*(255-ia)/255)`. Cada canal RGB usa `round((ink*ia*255 + fill*fa*(255-ia))/(a*255))` quando a > 0. Para a = 0, RGB é zero. Todo arredondamento é inteiro half-up.

`paint-0.rgba` a `paint-3.rgba` contêm 64 × 48 × 4 bytes. `expected-0.rgba` a `expected-7.rgba` contêm 128 × 96 × 4 bytes, com composição sobre o fundo opaco. Cada passo tem escala 1 no canto superior esquerdo com fundo restante e escala 2 nearest ocupando a imagem inteira. `manifest.json` lista as oito imagens esperadas, ROI, passo e escala. O elapsed_us fixo em zero identifica uma fixture, sem medição de renderização.

## Verificação

```powershell
python -B generate.py --check
python -B verify.py
python -B test_reference.py
```

Para reproduzir em um diretório novo terminado em .tempd, use `python -B generate.py --output CAMINHO_NOVO.tempd`. O gerador recusa diretório existente. A limpeza de temporários deve seguir o CleanUp Express via MCP.

O teste negativo ignora a igualdade de label durante o BFS e atravessa as regiões não nulas. `verification.json` registra a quantidade de pixels vazados e a caixa da diferença. `SHA256SUMS` identifica os arquivos entregues. Nenhum motor, GPU ou AVD é usado.
