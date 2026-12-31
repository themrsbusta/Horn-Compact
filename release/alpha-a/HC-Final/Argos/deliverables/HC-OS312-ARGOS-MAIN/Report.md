# HC-OS312 — candidato AAR experimental dual-ABI

## Resultado

Montei um AAR em [horn-compact-gles2-fork-2d-dual-os312.aar](/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS312-ARGOS-MAIN/horn-compact-gles2-fork-2d-dual-os312.aar) com os membros não-JNI do AAR local OS39 e os `.so` arm64/armv7 do input OS312. Todos os 49 membros não-JNI do ZIP (34 arquivos e 15 diretórios) foram comparados byte a byte com o AAR candidato já incluído no input e são idênticos. Os dois membros JNI do AAR antigo não conferiam com os fontes OS220/OS245; foram substituídos.

A saída contém 49 membros não-JNI mais dois membros JNI. Tamanho: 10,615,469 bytes. SHA-256: `26f95e0401467b810c1886e204749cbbcf1070918eea19f6c7ab67b244625718`. Ela é 3,963,714 bytes (27.1875%) menor que o AAR do input; como os payloads nativos diferem, isso não isola o efeito da embalagem. O JSON discrimina as diferenças de metadados ZIP por campo; a recompressão pode alterar o tamanho comprimido mesmo com conteúdo idêntico. Os hashes por ABI, identidade ELF e todos os `PT_LOAD p_align` foram verificados pelo builder. Os casos negativos de troca de ABI e alteração de 1 byte foram rejeitados.

## Inputs fixados e proveniência

- ZIP GC OS312: `/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-DUAL-AAR-INPUTS-312-63eb7dcb9f16a0b0-8bcde203.zip` — 24,680,467 bytes, SHA-256 `63eb7dcb9f16a0b00bdccdd3a277b5ab1fee3f5024b3ae8924039b30332eae1e`; CRC e 12 entradas de `EVIDENCE-MANIFEST.json` conferem.
- AAR base OS39: `/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OFFLINE-DUAL-AAR-39/horn-compact-gles2-offline-modules-dual-experimental.aar` — 12,147,219 bytes, SHA-256 `cb58fd7ae4d539188418c8012cffd80a37588fded8bac700c8c1c66616e79a16`.
- O input OS312 já continha um AAR candidato de 14,579,183 bytes, SHA-256 `cc8da2d9f3b3590518aa3671b9195e7162cf3c70452bd50b76ee6ef2b565c36b`. Seus 49 membros não-JNI coincidem byte a byte com o AAR OS39. Os hashes JNI antigos eram arm64 `04072dc31c4e5d89dd2155bb7c6fd13be94069ccb5930268aa2ad7192168ad91` e armv7 `eebc7b140b179290eda5b79983ff9a742465574af68372c27dacdacfd15fc822`, diferentes do par-fonte esperado.
- A igualdade dos atuais 49 membros não-JNI prova preservação do conteúdo que veio no candidato e está no OS39; não prova que o AAR OS39 seja historicamente o caminho-base nomeado pelo helper `tools/build-hc-fork-2d-aar.py`, que não está incluído com hash fixo.

| ABI | Arquivo de fonte | bytes | SHA-256 | ELF class | e_machine | PT_LOAD p_align |
|---|---|---:|---|---:|---:|---|
| arm64-v8a | `artifacts/experiments/arm64-hc-canvas-lean-245/os220/libgodot_android.so` | 11,659,896 | `ad6f9e7d8341524e0825a4e789ad093eb3c2f444cd1946d39bf380098437584a` | 2 | 183 | [16384, 16384, 16384, 16384] |
| armeabi-v7a | `artifacts/experiments/armv7-hc-canvas-lean-formats-220/libgodot_android.so` | 12,460,380 | `0b946921da646bad36f4720aef29ba8edfb23a782d81a62492bd1c0e70a8571b` | 1 | 40 | [16384, 16384, 16384, 16384] |

## Negativos

- Troca de payload arm64 e armv7 mantendo os nomes de ABI: rejeitada pela verificação de hash/identidade ELF.
- Um byte alterado em `jni/arm64-v8a/libgodot_android.so`: rejeitado pela verificação de hash.

## QA independente

- **Argos B** confirmou CRC e inventário de 51 membros, 49 não-JNI (34 arquivos e 15 diretórios). Os 49 payloads são iguais byte a byte ao OS39 e ao candidato original OS312. Só `compress_size` difere: 11 registros contra OS39 (delta total −140 bytes) e 5 contra o candidato de entrada (−148 bytes); os demais campos ZIP comparados coincidem. Reporte: `/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS312-B-OUTPUT-FINAL-QA/Report.md`, SHA-256 `fdf1c6b0348b4d03ac2b20b45a29be24af0f7ef88a1a45d071f5a33d8315640c`.
- **Argos C** confirmou os hashes JNI finais, ELF class/machine, quatro `PT_LOAD p_align=16384` por ABI e rejeição em memória de troca de ABI e alteração de byte. Reporte: `/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS312-C-OUTPUT-FINAL-QA/Report.md`, SHA-256 `6c8c463e6807b42ddbc015bbf98f03435f04c94ff21b433b289381dc69becb8b`.

## Limites

Este é um AAR experimental montado localmente; não foi compilado, integrado a app Android, instalado nem executado. O helper de build do pacote nomeia um AAR-base e arquivos de auditoria nativa que não estão no ZIP OS312. Usei o AAR OS39 somente após verificar igualdade byte a byte dos 49 membros não-JNI do ZIP com o candidato do OS312. A verificação de consumidores Gradle e runtime continua pendente.

Sem Git, rede, downloads, AVD ou serviços comerciais. Os inputs permaneceram intactos.
