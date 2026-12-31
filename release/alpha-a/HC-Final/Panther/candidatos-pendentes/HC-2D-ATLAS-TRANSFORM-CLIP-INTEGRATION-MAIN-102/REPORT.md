# OS102 — Atlas, transformação e recorte 2D

A cena original usa atlas de 32 × 32, com quatro células de bordas contrastantes. Os 23 casos exercitam escala, rotação, recorte de região, recorte geométrico, modulação, sobreposição e filtragem nearest/linear. A referência foi produzida pelo Godot 3.6 original em desktop, GLES2, RX 6600.

Duas capturas independentes coincidiram em todas as regiões, com erro máximo zero. O deslocamento de um pixel da região de comparação detectou 23.098 pixels divergentes. Os dois casos de recorte geométrico mantiveram zero pixels fora do retângulo. Os pares de filtragem ampliada e rotação produziram diferenças mensuráveis.

Na sonda ampliada, a borda ciano do atlas recebeu contribuição do texel vermelho vizinho. Em (32,32), tanto clip_uv habilitado quanto desabilitado produziram RGBA 96/156/186/255. A versão com inset de meio texel produziu 9/222/248/255. A observação se limita ao backend testado. O relatório edge-audit.json inclui os valores e a projeção de cor como indicador aproximado de mistura. O inset altera a amostragem da região e merece avaliação visual para uso em produção.

O tempo de cada caso inclui espera de quadros e leitura do viewport. Não representa tempo puro de GPU. A comparação entre binários HC e controle no Android permanece pendente neste relatório.

## Reprodução

Use uma cópia de trabalho sem resultados gerados e um diretório .tempd novo.

```powershell
python -B generate_atlas.py
python -B test_compare.py
python -B run_render.py --stage G:/Horn-Compact/HC-2D-ATLAS-TRANSFORM-CLIP-INTEGRATION-MAIN-102-RUN.tempd --engine G:/Horn-Compact/Toolchain-Godot-3.6/Godot_v3.6-stable_win64.exe
```

O ZIP contém duas séries de RGBA8 top-down e logs. contact-sheet.png e contact-index.json permitem inspeção visual. A comparação pode ser executada com compare.py sobre duas pastas extraídas, usando --control, --candidate e --output.

## Origem

A cena e o atlas foram preparados por Panther B. O comparador independente foi preparado por Panther C. Integrei os arquivos verificados, acrescentei recorte geométrico e sondas de borda e executei os testes. Os hashes das entradas constam em source-provenance.json.
