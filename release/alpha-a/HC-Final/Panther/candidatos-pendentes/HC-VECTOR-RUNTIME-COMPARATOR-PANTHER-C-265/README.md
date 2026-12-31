# OS265 — comparação pareada de animação vetorial

## Entrega

comparator.py valida dois conjuntos de quadros, compara RGBA e cobertura alfa, verifica sequência, tempo de animação e diferença de relógio de captura. Os perfis referenciam os projetos selados OS252 e OS256, sem copiar ativos. selftest.json registra testes sintéticos em memória. Não recebi capturas reais autorizadas para anexar. Equivalência de runtime e desempenho permanecem NÃO VERIFICADOS.

## Uso

Execute python -B comparator.py describe os252 ou describe os256 para obter o perfil e seu SHA-256 canônico. O comando selftest --output NOVO_JSON reproduz o teste sintético. Para comparar:

    python -B comparator.py compare --profile os256 --baseline PASTA_A --candidate PASTA_B --baseline-sha256 HASH_A --candidate-sha256 HASH_B --output NOVO_JSON

Os argumentos --baseline-binary e --candidate-binary verificam opcionalmente os arquivos nativos locais contra os hashes fornecidos. Sem eles, a identidade é apenas declarada no recibo. O relatório informa se os arquivos foram conferidos. Saída 0 indica aprovação, 1 divergência e 2 entrada inválida. O arquivo de saída deve ser novo.

## Contrato

Cada pasta contém capture.json e arquivos CASE-TICK.rgba e CASE-TICK.alpha. A ordem dos casos e ticks é a de describe. RGBA8 é top-down, composto sobre RGB 20,25,36 com alfa 255. O arquivo alpha contém um byte de cobertura por pixel antes do fundo. Não derive cobertura do RGBA opaco. As dimensões são do perfil.

capture.json usa format hc265-capture/1. Campos obrigatórios são kind (runtime ou synthetic), native_sha256, profile, profile_sha256, width, height, pixel_format (RGBA8), orientation (top-down), background ([20,25,36]), alpha_format (coverage-u8-pre-background), clock (animation-us-and-monotonic-wall-us), engine, backend, device e frames. Cada frame contém case, tick, elapsed_us, capture_us, rgba, alpha, rgba_sha256 e alpha_sha256. Os nomes dos arquivos são relativos e fixos. O perfil é o objeto profile de describe e seu hash é SHA-256 do JSON UTF-8 com chaves ordenadas, separadores compactos e ensure_ascii.

elapsed_us é o tempo de animação efetivamente amostrado no desenho. capture_us é o tempo monotônico de parede desde o início do caso até a leitura. Reinicie a origem de ambos por caso. A ordem deve ser estritamente crescente em cada caso. A tolerância de canal padrão é 3, com divergência quando o erro excede 3. O limite padrão de desvio temporal é 2000 µs para cada lado e para o par. --tolerance e --time-tolerance-us ajustam esses limites. A diferença de parede é informativa por padrão; --wall-tolerance-us a torna condição de aprovação. Tempos de parede não estabelecem desempenho sem protocolo controlado.

## Integração Android

O integrador precisa de binários e fontes identificados, mesma versão de engine, backend e dispositivo, configuração de importação e cena iguais, relógio de animação determinístico e leitura top-down sincronizada após desenho. Deve registrar o tempo efetivamente desenhado e a cobertura em alvo transparente separado, com a mesma composição e transformação. O perfil OS256 descreve um cenário CPU sintético baseado nos insumos; não existe aqui uma cena Android que o execute. O perfil OS252 usa outros SVGs e ticks de 1/60 s. A correspondência entre cena real e perfil deve ser validada pelo integrador.

Os recibos e hashes detectam alterações e inconsistências. Eles não autenticam a origem da captura, a execução do binário ou a fidelidade do relógio. Capturas idênticas podem estar igualmente erradas. O comparador não mede CPU, GPU, RAM ou fluidez sob carga. Nenhum motor, ADB ou AVD foi executado.

## Evidência

O teste positivo usa 32 quadros gerados em memória pelo modelo CPU OS252. Os negativos alteram um canal de cor, cobertura e tempo, além de testar ordem, hash, backend e quadro ausente. Os insumos OS256 são vinculados ao relatório selado da revisão anterior. Nenhum pixel Android foi obtido nesta tarefa.

O teste rápido do protocolo OS256 é python -B test_os256.py. Para gravar um novo recibo, informe um caminho novo como argumento. Usa pixels artificiais e não valida a renderização OS256.
