# HC-APK-NOTICES-158 — avisos de terceiros no fluxo Android

**Estado:** `completed_with_findings`; o estágio pré-assinatura foi reproduzido em memória. A validação de um APK assinado, alinhado e inicializado continua bloqueada pelas ferramentas ausentes neste host.

## Resultado

A auditoria OS155 nomeia quatro avisos. Os quatro payloads também foram encontrados byte a byte na AAR `com.panthera.hc:runtime:17.0` da entrada Maven OS98. O scan independente de B examinou 32 AAR/JAR e não encontrou aviso adicional pelos nomes solicitados; o inventário OS104 confirma `AUTHORS.md`, que faltava no índice OS98. Isso delimita os nomes observados, mas não certifica completude legal.

A C inseriu os quatro arquivos numa cópia de `arm64-control.apk` em memória, antes de nova assinatura. O CRC passou, 81 entradas preexistentes mantiveram payloads e metadados de compressão, três entradas JAR de assinatura foram removidas e quatro avisos foram acrescentados em `assets/licenses/hc-startup-64-gc/`. Essa cópia foi descartada e nunca foi um APK distribuível.

Argos também implementou [integrate_notices_presign.py](integrate_notices_presign.py), que valida os hashes dos quatro arquivos e reconstrói uma cópia sem assinatura. O CLI não grava APK se `--out-apk` for omitido. Sua auditoria em memória preservou hashes dos payloads mantidos, passou CRC e confirmou que o bundle original não mudou. Três testes locais passaram: preservação/inclusão, rejeição de destino duplicado e rejeição de caminho inseguro.

## Avisos e proveniência

| Membro OS127 | Bytes | SHA-256 |
|---|---:|---|
| `licenses/hc-startup-64-gc/AUTHORS.md` | 7.609 | `c8de74006eae89f295b47b6be2e49fc7ca795937a07d9ef895a93c79a8a1cb84` |
| `licenses/hc-startup-64-gc/COPYRIGHT.txt` | 70.362 | `99fe137bab2c1f182fed0d6bf8ca5eef5261a3fd600b85ee1a3ae157aba16971` |
| `licenses/hc-startup-64-gc/LICENSE.txt` | 1.149 | `b0435e3b3e4e55238f05f4b306f30524a1b2e20147810d436eaa554fa6855c80` |
| `licenses/hc-startup-64-gc/LOGO_LICENSE.md` | 213 | `a79a0ba4bc3dddb74b26be48241700575e0a8abdee13066a8bee931353c041cd` |

Total bruto: **79.333 bytes**. `notice-manifest.json` liga cada cópia staged ao membro original do bundle OS127, tamanho e SHA-256. O destino proposto para recursos soltos no APK é `assets/licenses/hc-startup-64-gc/`.

B conferiu a AAR OS98 (12.606.044 bytes; SHA-256 `95ac875e8f33c82bb36cab9a4b737296c385581f8598e76108aad54b58ca0c6c`) e seus 51 membros. O pacote Maven contém 32 artefatos e 2.757 membros internos, com CRCs válidos e sem nomes internos duplicados. O scan por `NOTICE`, `LICENSE`, `COPYRIGHT`, `COPYING` ou `AUTHORS` encontrou somente os quatro membros da AAR Godot. OS98 lista os três payloads COPYRIGHT, LICENSE e LOGO_LICENSE; OS104 registra AUTHORS. Essa busca é por nome e não cobre avisos com outros nomes ou conteúdo.

O bundle OS155 tem SHA-256 `7215d3bc263e6bd812107aa13a6d465bd81ea834f3bd269958b21f7b476df211`; seus 43 itens do `EVIDENCE-MANIFEST.json` conferem. A cópia da auditoria OS127 no bundle é idêntica à auditoria arquivada. Os quatro APKs inspecionados não têm entradas ZIP com nomes reconhecíveis de aviso; isso não prova que não haja texto embutido em outros recursos.

## Ponto de inserção e medição

O fluxo GC V3 exporta o fixture, cria templates/pacotes ainda não assinados e depois alinha e assina. O ponto seguro para esses arquivos soltos é o estágio do ZIP **antes** de `zipalign` e da assinatura nova. Alterar um APK já assinado invalida os metadados de assinatura; adicionar recursos no projeto Godot é outra opção, mas pode embuti-los em `assets/project.binary` e não garante arquivos legíveis separados.

A execução reproduzível usada para esta auditoria, a partir desta pasta, foi:

```sh
python3 -B -m unittest -v test_integrate_notices_presign.py
python3 -B integrate_notices_presign.py \
  --bundle /home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-STARTUP-INTEGRATION-GC-V3-53e752a21d920167-d432e8c4.zip \
  --apk-member artifacts/experiments/hc-startup-64-gc-v3-apks/arm64-control.apk \
  --notice-manifest notice-manifest.json \
  --notice-dir notices/hc-startup-64-gc \
  --audit-out presign-repack-audit.json
```

A entrada `arm64-control.apk` tem 15.082.483 bytes, SHA-256 `2da3f1f70d41acf5652178b560f6085b0dd9ed5768532e1222d9bd0f4b7a4ee0` e 84 membros. O helper remove três entradas JAR de assinatura, mantém 81 payloads com os mesmos hashes e acrescenta quatro notices como `STORE`; o resultado em memória tem 85 membros, CRC aprovado e não está assinado. O delta bruto das entradas é **+79.333 bytes**.

O helper Python recompacta algumas entradas ao reconstruir o ZIP: nessa execução, o tamanho total em memória foi 15.064.154 bytes, delta **−18.329 bytes** contra o APK-fonte, e a soma comprimida das entradas mudou −5.710 bytes. Esse número mistura remoção de assinatura, recompressão e notices; não é uma estimativa do APK final assinado. A experiência independente de C preservou os bytes comprimidos das 81 entradas e mediu 15.149.522 bytes, delta +67.039, também numa cópia não assinada descartada. Os métodos diferem; o tamanho final só pode ser conhecido depois de alinhamento e assinatura reais.

`presign-repack-audit.json` registra hashes, inventário, CRC, deltas e hashes do bundle antes/depois. Nenhum APK derivado foi gravado.

## Limites e próximo passo

Neste host não foram encontrados `godot`, `zipalign`, `apksigner`, `keytool`, Java, `bundletool` ou AVD. `adb` existe, mas não foi invocado. Não foi aberto nenhum conteúdo de chave privada e nenhuma keystore foi encontrada nos diretórios de projeto ou em `~/.android`. Por isso não foi possível gerar um APK novo alinhado/assinado, repetir verificação criptográfica, instalar ou demonstrar startup.

Para fechar o gate de distribuição, executar o helper no estágio não assinado de um fluxo Android autorizado, depois aplicar `zipalign -P 16`, assinar com a identidade de teste aprovada, verificar assinatura/alinhamento/inventário e repetir os testes de inicialização. A identidade de certificado necessária ainda precisa ser definida/confirmada. Não foi feito AVD, rede, Git, publicação ou alteração dos insumos.

Os relatórios auxiliares completos estão em [Argos B](../HC-APK-NOTICES-158-ARGOS-B/Report.md) e [Argos C](../HC-APK-NOTICES-158-ARGOS-C/Report.md). Ambos os `SHA256SUMS` foram verificados.
