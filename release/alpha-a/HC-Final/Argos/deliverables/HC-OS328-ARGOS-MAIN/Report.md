# HC-OS328 — auditoria source-bound offline

## Resultado

**Concluída com achados.** Os dois ZIPs de entrada passaram CRC, verificação de caminhos, cobertura dos manifests e conferência de tamanho/SHA-256 de cada membro. O `project.zip` do OS315 no bundle 324 e o `project.zip` do OS323 no bundle 325 têm SHA-256 `4f48575a0341415f24eac9935eb0c5454de4a24eb36769fa03484f2e3c8ce976` e são byte a byte idênticos. Os 115 membros do pacote conferem em hash e método de compressão com `export-members.json`; `source_315.py` é byte a byte igual nos dois bundles.

Os APKs stock e OS220 conferem em tamanho e SHA-256 com `verification.json`. Cada APK contém os 115 payloads do `project.zip` sob `assets/`, com bytes e método de compressão iguais ao pack. Os dois APKs têm o mesmo conjunto de membros; os quatro caminhos de payload que diferem são três entradas de assinatura e `lib/armeabi-v7a/libgodot_android.so`. Ignoradas as entradas de assinatura, a única diferença é `lib/armeabi-v7a/libgodot_android.so`. O hash da biblioteca OS220 confere também com `export.json`, e os oito arquivos de aviso/licença indicados estão presentes e têm bytes iguais nos dois APKs. Os quatro controles negativos em memória rejeitaram troca de papéis dos APKs, payload nativo alterado, aviso removido e relatório adulterado.

Os APKs e os oito avisos são lidos do bundle 324. O bundle 325 e seu `project.zip` não contêm APK/AAB, `AndroidManifest.xml`, `.so` nem caminhos de avisos/licenças; esse ZIP sustenta a rechecagem do pacote de projeto, não a composição dos APKs.

O mapa original de `snapshot.json` tem 143 caminhos. Seu SHA-256 canônico confere com `export.json` e `recheck.json`; os 14 caminhos compartilhados por nome com o pack têm hashes coincidentes. Isso confirma coerência dos registros e desses membros incluídos, sem substituir a árvore original ausente.

## Artefatos

| Entrada | Bytes | SHA-256 | Membros | Arquivos cobertos pelo manifest |
|---|---:|---|---:|---:|
| ZIP 324 source-bound | 21789949 | `c64415c4169026d184b6887c5bbb0ec8ca109c8b9caf0a17ecbf1a7965d79013` | 29 | 28 |
| ZIP 325 export-repro | 178590 | `466e6017ca58beab85a8af62fd7eac36a53cb46b3ec3033c586a79560eab8e28` | 27 | 26 |
| Pacote OS315/OS323 | 149543 | `4f48575a0341415f24eac9935eb0c5454de4a24eb36769fa03484f2e3c8ce976` | 115 | 115 |
| APK stock | 14502591 | `6b4a8c4495e537eab1d123b1e2ebbed3573f013790eddb54a1d38f4b2c3a7beb` | 204 | — |
| APK OS220 | 8211135 | `e4f9ab8c36cd1a86f0e1863f7d557bad62dd7eefc45cfee71c1d4a4da633693f` | 204 | — |

ELF stock observado: classe 1, máquina 40, `PT_LOAD p_align` `[4096, 4096, 4096, 4096]`. ELF OS220 observado: classe 1, máquina 40, `PT_LOAD p_align` `[16384, 16384, 16384, 16384]`.

## Limites

É uma validação estática dos bytes fornecidos. O APK stock é descrito como derivado da OS100, mas a referência OS100 não está nestes insumos. O certificado, os esquemas de assinatura e sua validade aparecem nos relatórios, mas não foram verificados de novo com `apksigner` ou chave/certificado de referência. Não houve instalação ou execução Android. A presença dos oito avisos não prova completude legal. Os manifests dos bundles são coerentes com os bytes, mas não são assinaturas externas de origem.

O pacote contém 115 membros exportados, não uma árvore-fonte completa. Os hashes do snapshot declarados não permitem reconstruir de forma independente todo o checkout e o cache de importação ausentes.

## Reexecução

```sh
python3 verify_source_bound_328.py
sha256sum -c SHA256SUMS
```

O verificador usa apenas a biblioteca padrão do Python e mantém inputs intactos. Não extraiu arquivos nem executou scripts dentro dos ZIPs.
