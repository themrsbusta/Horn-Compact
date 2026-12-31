# Preparação OS151

Preparei um PCK v1 com quatro streams OS132 e uma sonda Godot 3.6. O PCK contém arquivos WAV/Ogg brutos, verificados por SHA-256 antes e depois da montagem. A sonda registra duas cargas por stream, seek, loop, stop, weakref e memória observável. O teste de arquivo ausente é explícito.

Quatro testes offline passaram. O verificador leu os quatro arquivos do PCK, conferiu hashes e verificou os metadados PCM e Vorbis, incluindo CRC das páginas Ogg. Os testes negativos detectaram cabeçalho/payload corrompidos, ausência de casos e perda de evidência de seek, duração e descarte.

Não executei Godot, GPU, ADB ou AVD. A compatibilidade de montagem e os estados reais da sonda permanecem NÃO VERIFICADOS até a execução pelo integrador. Não há medição acústica.
