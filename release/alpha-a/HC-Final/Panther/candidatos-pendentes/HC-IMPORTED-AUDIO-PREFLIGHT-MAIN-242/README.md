# OS242 — fidelidade dos payloads de áudio

O preflight consulta versões, hashes e capacidades declaradas do FFmpeg e do
FFprobe já instalados. A comparação posterior lê os payloads existentes da OS239
e decodifica o Ogg em memória. Não há instalação, build, AVD, ADB ou operação Git.

Execute `python -B preflight.py` para consultar o ambiente atual. Use
`--ffmpeg caminho --ffprobe caminho` para fixar executáveis específicos.
`--output arquivo-novo.json` grava uma evidência sem sobrescrever arquivos.
O resultado registrado está em `preflight.json`.

O par padrão em C:/Python311/Scripts e o par FFmpeg-AMF-9.1 foram
verificados por consultas de capacidades e SHA-256. Os resultados estão em
`preflight.json` e `alternate-preflight.json`. Ambos declaram WAV/Ogg e
PCM, Vorbis e Opus. Prefiro o par padrão por já estar no PATH.

As instâncias B e C verificaram caminhos independentes. Conferi os hashes dos
dois pares e do SDL2_mixer.dll relatado por C. A inicialização de Vorbis no
SDL_mixer foi observada por C, sem áudio. Essa alternativa pode converter para
16 bits e é menos apropriada para medir diferenças. A rota principal usa FFmpeg.
O suporte a WAVE_FORMAT_EXTENSIBLE do módulo wave varia com a versão do Python.

## Comparação dirigida

Execute `python -B verify_payloads.py` para repetir a leitura privada do ZIP OS239
por SSH e a comparação em memória. Use `--output arquivo-novo.json` para gravar
somente o relatório. O script fixa os hashes do ZIP, APKs, recursos, ferramentas
e PCM de referência. O script lê a referência OS36 já arquivada no Argos.
Quando a cópia local OS36 existe, também confere sua igualdade com a arquivada.

Nos dois APKs, o PCM do recurso AudioStreamSample recompõe um WAV canônico em
memória cujo SHA-256 coincide com o WAV original registrado pela OS239.
São 22.050 quadros mono, 16 bits, 22.050 Hz e 1 segundo. O WAV tem origem
distinta do Ogg e não foi usado como referência de fidelidade deste último.

O recurso AudioStreamOGGVorbis contém os bytes exatos do Ogg original.
O FFmpeg decodificou ambos para float64 em memória, sem mudar taxa ou canais,
produzindo PCM idêntico. Contra o PCM original da OS36, a correlação é
0,99992784, o atraso medido é zero e o SNR é 38,40 dB. Nenhuma amostra
atingiu ou excedeu a escala cheia na saída decodificada. O relatório registra
picos, erros e hashes. O Ogg é um codec com perdas.

## Limites

Os recursos dos dois perfis coincidem nesta inspeção. Não executei Android,
não medi reprodução física e não há prova de comportamento do runtime OS231.
Não gravei arquivos de áudio durante a análise. A reconstrução do cabeçalho WAV
serve apenas à verificação de identidade por hash.

O parecer textual de preflight e a revisão dos resultados estão em
`review.json` e `review-results.json`. Os pareceres não substituem as medições.
O parecer sobre os resultados recomenda limitar a conclusão aos dados comparados.
Os bytes do Ogg são idênticos aos da fonte, e as duas decodificações pelo mesmo
FFmpeg coincidiram. O PCM do Ogg difere do PCM original pela codificação com perdas.
Para repetir a consulta textual, use `python -B review_jewel.py --results`.
Esse comando exige o HAME local, o auxiliar compartilhado da OS233 e um ID de
tarefa ainda não usado no Bridge.
