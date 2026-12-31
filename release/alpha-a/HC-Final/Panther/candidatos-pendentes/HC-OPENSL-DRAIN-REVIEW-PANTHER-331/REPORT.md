# OS331 · Revisão do candidato de drenagem OpenSL

## Conclusão

O candidato reduz as duas janelas identificadas na OS306 para callbacks concorrentes de outra thread, sob a hipótese de que stopping permaneça verdadeiro durante a finalização e que o objeto continue vivo. Os mutexes permanecem adquiridos durante o uso dos buffers e a chamada Enqueue. A finalização sinaliza parada e espera cada mutex separadamente antes de destruir recursos.

A revisão não demonstra segurança geral. Reentrância na mesma thread, espera síncrona de outro callback, reinício com callback antigo e capture_stop exigem verificação adicional. Não recomendo promover o patch sem testes de ciclo de vida em plataforma. Não alterei a engine nem executei OpenSL.

## Identidade

- ZIP OS331 SHA-256 90bbc68b17e04c95bdad156c9bc4c25bb6dfd4ac1e8cc515ba6a70e1682c8212. O manifesto e seus dez membros foram conferidos.
- Reconstruí em memória o CPP e o header a partir da base OS306 e do patch OS329. Os hashes coincidem com o relatório de compilação sintática OS330.
- CPP 8224488f8d0ff8cf6d9fa69cb0699f63d9f658320cb4ed680d5a659c7e966576
- Header 1bc8224041c629e5b1b5a4ff7ef1ff172cae494d055c6b4c55ca00ecf30e12bb
- O header base foi inferido na OS306. A correspondência dos hashes confirma a reconstrução com os pins fornecidos. O relatório OS330 registra sintaxe ARMv7 e ARM64. Não houve linkedição ou execução do binário.

## Observações no código candidato

As linhas referem-se ao CPP reconstruído com OS306 e OS329.

1. Em 42–43 e 76–77, reprodução adquire playback_callback_mutex antes da guarda e mantém o lock até depois de Enqueue. Em 199–212, captura faz o mesmo com capture_callback_mutex. Em 336–339, finish sinaliza stopping e adquire/libera cada mutex. Um callback de outra thread já dentro da região impede a drenagem daquele canal até sair.
2. A hipótese de mutex não recursivo levantada em C não corresponde à base com threads do Godot 3.6, que usa std::recursive_mutex. Um finish reentrante na mesma thread pode adquirir o lock que o callback já possui. O modelo mostra acesso inválido se o callback retomar após a destruição. Não identifiquei um caminho real que invoque finish dessa forma.
3. Enqueue ocorre com o mutex adquirido. Se a chamada aguardar sincronicamente um callback em outra thread que tente adquirir o mesmo mutex, forma-se espera circular. O modelo demonstra a condição, sem afirmar que o OpenSL implementa esse comportamento. A chamada de finish não mantém os dois locks simultaneamente durante a destruição.
4. init volta a limpar stopping em 95. Um callback antigo que pudesse chegar após Destroy e novo init encontraria a guarda aberta. A validade do contexto e a garantia de cancelamento dependem do contrato da plataforma. Não há identificador de geração na guarda.
5. capture_stop em 298–310 para e limpa a fila sem usar capture_callback_mutex ou stopping. Em 199–212 o callback usa o membro recordBufferQueueItf. Se houver callback antigo após Stop/Clear e novo capture_start, pode usar a nova fila. É um risco do caminho de captura que o patch de finish não cobre.
6. Em 341–380, Stop e Clear não têm seus resultados verificados. A limpeza de handles nulos ajuda em falhas parciais sob a inicialização inferida da base. A sequência de falhas e reinício precisa de teste específico. O patch não modifica a inicialização parcial.

## Evidência e limites

A execução do modelo OS329 foi reproduzida e os resultados coincidem com o JSON fornecido. O modelo guardado não encontra as duas violações na hipótese restrita de um callback e uma finalização. A extensão local modela drenagem entre threads, lock recursivo, espera circular condicional e geração antiga. Ela não executa código C++ nem OpenSL.

## Verificações propostas

- Instrumentar entrada/saída, geração e chamadas OpenSL com barreiras determinísticas em reprodução e captura. Validar bloqueio e drenagem entre threads.
- Verificar reentrância, comportamento de Enqueue/Destroy, Stop/Clear com erro e callbacks pendentes após reinício. Confirmar se a plataforma permite os cenários condicionais antes de tratá-los como defeitos reproduzidos.
- Testar falhas de inicialização e captura, dupla finalização e recursos balanceados. Em Android autorizado, medir latência, underruns, memória e saída de áudio sob carga equivalente.

## Fontes de contrato

- [Godot 3.6, mutex.h](https://raw.githubusercontent.com/godotengine/godot/3.6-stable/core/os/mutex.h), cópia MIT preservada em evidence/.
- [Android NDK, OpenSL ES programming notes](https://developer.android.com/ndk/guides/audio/opensl/opensl-prog-notes).
- [Android NDK, OpenSL ES extensions](https://developer.android.com/ndk/guides/audio/opensl/android-extensions).

## Revisão independente

Jewel destacou a dependência do runtime e o caráter condicional dos cenários. A resposta conjunta está em ../HC-MAHJONG-LOWRES-REVIEW-PANTHER-327/jewel-review.json e a avaliação em jewel-notes.md nessa mesma pasta. Priorizar barreiras e rastreamento de geração antes de estresse amplo.
