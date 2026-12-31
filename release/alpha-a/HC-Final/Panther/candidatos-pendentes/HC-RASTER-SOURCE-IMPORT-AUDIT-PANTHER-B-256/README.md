# OS247 — comparação raster com fontes OS256

## Resultado

Comparei as fontes color.png e color.jpg da fixture OS231, fornecidas no
bundle OS256, aos PNG embutidos nos STEX dos APKs OS239. Os dois bundles,
os APKs e os payloads foram validados por SHA-256. As fontes também conferem
com docs/hc-art-inputs-256.json. O JPEG bruto da OS239 coincide com a fonte OS231.

| Comparação 16 × 16 | Pixels diferentes | Erro máximo | Erro médio RGBA |
| --- | ---: | ---: | ---: |
| PNG original × OS196 | 0 | 0 | 0 |
| PNG original × OS220 | 0 | 0 | 0 |
| JPEG original × OS196 | 60 | 36 | 1,4893 |
| JPEG original × OS220 | 60 | 36 | 1,4893 |

Os recursos importados dos dois perfis coincidem. Todos os pixels são opacos.
As métricas de bordas e as ampliações nearest/bilinear estão em results/metrics.json.
As pranchas results/comparison.png e results/scale.png mostram os dados decodificados.

## Limitações

A comparação JPEG usa o decodificador Pillow local para a fonte JPEG e os PNG
embutidos. A diferença observada não identifica sua causa. O limiar de borda é
32 em qualquer canal RGBA entre vizinhos. A fonte em gradiente pode não atingir
esse limiar. A ampliação é feita pelo Pillow e não mede o renderer Godot.

actor.png, badge.png, badge.jpg e pillar.png existem no OS256 com sidecars.
Os STEX correspondentes não foram encontrados no OS256 ou nos APKs OS239.
Não comparei sprite25d sem pares importados verificáveis. Não medi Android,
memória, desempenho ou comportamento de filtragem do runtime.

## Reprodução

Com Pillow, Python, OpenSSH e acesso de leitura ao Argos

~~~powershell
python -B audit.py --output <diretorio-novo>
~~~

O auditor reutiliza métricas do projeto OS247 e verifica o hash de analyze.py
antes da importação. O padrão --replace atualiza apenas os três resultados no
diretório escolhido. Os bundles e APKs são lidos em memória. Somente os pequenos
payloads raster passam por SSH. Nenhum APK é gravado localmente.

## Procedência e licenças

O bundle OS256 contém a licença da fixture em
docs/agents/gc-c-231-lean-runtime/fixture/LICENSE.txt. A OS239 preserva avisos
do shell em assets/hc-licenses e assets/licenses. Os originais permanecem nos
bundles verificados. Não redistribuo os arquivos fonte neste projeto.
