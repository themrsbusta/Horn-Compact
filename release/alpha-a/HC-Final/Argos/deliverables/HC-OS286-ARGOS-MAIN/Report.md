# HC-OS286 — auditoria offline de proveniência OS270/279

## Resultado

A entrada de autoridade OS285 corresponde ao SHA-256 fixado no board e passou no CRC. O manifesto cobre 51 de 51 membros de payload, com tamanhos e hashes conferidos. O ZIP auxiliar OS270 também passou no CRC e seu manifesto interno confere em 4/4 arquivos; porém, o board não fixa o hash completo desse ZIP. Ele foi tratado apenas como comparação auxiliar: digest observado `fc89eb7b683b93366575e40f56f06099e4b784f42086f694259648223ca62685`, com os 16 primeiros caracteres iguais ao prefixo do nome.

O patch tem 11.115 bytes, SHA-256 `0fa3e2df1d46fb22bc7e243bdcd6f6447691a3c120e1c6e19c21ca18289d93fc`, e os bytes coincidem entre o ZIP auxiliar OS270 e a entrada OS285 fixada. Os registros de preparação, build e recheck repetem os hashes dos dois arquivos-fonte pós-patch. O `.so` ARMv7 de 12.460.652 bytes, SHA-256 `15ebdb720ed415eb32dc1fcd7d50d851dc2cebf3da785d1c96bbea481ed73cec`, confere com os registros arquivados e com a biblioteca embutida no APK OS270.

Essa cadeia é consistente documentalmente, mas não comprova de forma independente a execução exata do wrapper nem a proveniência binária completa: o relatório de build não grava diretamente o hash do patch ou do wrapper, e a árvore Godot completa e parte das dependências não estão disponíveis.

## APKs, ELF e notices

Os APKs OS220 e OS270 têm 7.600.389 bytes e 199 membros cada. Os nomes dos membros e o `AndroidManifest.xml` são iguais. A comparação direta encontrou quatro diferenças: `lib/armeabi-v7a/libgodot_android.so` e três arquivos `META-INF` de assinatura. Os outros 195 membros de aplicação coincidem. O `.so` OS270 independente é byte idêntico ao membro nativo do APK.

As duas ELF são ELF32 little-endian, ARM (`e_machine=40`), `ET_DYN`, com quatro segmentos `PT_LOAD` alinhados a 16 KiB. Isso confirma a estrutura observada; não prova execução ou compatibilidade em aparelho.

Cada APK contém duas cópias de `AUTHORS.md`, `COPYRIGHT.txt`, `LICENSE.txt` e `LOGO_LICENSE.md`, sob `assets/licenses/` e `assets/hc-licenses/`. As cópias dos três arquivos Godot coincidem byte a byte com as fontes incluídas em OS285; `LOGO_LICENSE.md` está presente e é idêntico nos dois APKs, mas não há fonte correspondente no bundle. A presença foi verificada; suficiência legal não foi inferida.

## Build e assinatura

`build-report.json` registra SCons Android/ARMv7, NEON desligado, Android 19, ThinLTO e exit code 0; o hash arquivado de `build.log` confere. Os APKs contêm estruturas v1 e pares no APK Signing Block para v2/v3 e source stamp. `verification.json` registra resultados positivos de verificação v1/v2/v3 e zipalign de 16 KiB. Esta tarefa não reexecutou `apksigner`, `zipalign` ou validação criptográfica; esses pontos permanecem evidência documental/estrutural.

## Negativos e verificação reproduzível

O verificador principal executou somente leitura e passou cinco negativos em memória:

- Um byte alterado no patch, na ELF e no APK foi rejeitado pelos hashes correspondentes.
- A troca dos papéis OS220/OS270 foi rejeitada pelos hashes distintos.
- A remoção de `assets/licenses/LICENSE.txt` do inventário temporário foi detectada como notice ausente.

Argos C também verificou negativos de APK trocado, ELF alterada e licença ausente. Os insumos não foram modificados nem extraídos para o disco. Nenhum script de entrada, build, Git, rede, ferramenta Android, APK, emulador ou aparelho foi executado.

O comando reproduzível no host com Python 3 é:

```sh
python3 verify_os286.py > verification-run.txt
```

O script usa somente a biblioteca padrão, valida a entrada OS285, manifesta os APKs e fontes, compara os dois pacotes, verifica ELF/notices, revalida os relatórios B/C e seus SHA256SUMS e grava `artifact-audit.json`.

## Evidências de B e C

- Argos B: [relatório](/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS286-B-PATCH-SOURCE-AUDIT/Report.md), SHA-256 `c7c2b64999155b2b8a2b11a96e7c4106783134a4b7529299de2b0a23844c541e`.
- Argos C: [relatório](/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS286-C-APK-ELF-NOTICE-AUDIT/Report.md), SHA-256 `9666c6e21bde7040f45af3adacf571789ead6cbf89417e422c403c065f4fea07`.

O verificador principal conferiu os checksums dos artefatos dos dois ajudantes, os formatos JSON/YAML reportados e os invariantes de hash, manifesto, patch, APK, ELF e negativos. Cada diretório tem seu próprio `cleanup.yaml`; ambos listam zero temporários removíveis.

## Limites

- O hash completo do ZIP auxiliar OS270 não está ancorado no board; só seu digest observado, prefixo de nome, CRC e manifesto interno foram conferidos.
- O código Godot completo, hashes-base fonte recalculáveis e fechamento das dependências de build estão ausentes; não há prova independente de reprodução histórica da compilação.
- Os resultados de assinatura e zipalign foram lidos dos registros e da estrutura dos APKs, sem revalidação criptográfica.
- Não foi feita instalação, execução Android, benchmark ou avaliação de desempenho em dispositivo.
- A existência e igualdade dos notices não certificam sua completude legal para todas as dependências.

## Entregáveis principais

- `verify_os286.py` — verificador offline e somente leitura.
- `artifact-audit.json` — inventário determinístico e resultados verificados.
- `verification-run.txt` — saída da execução do verificador.
- `cleanup.yaml` — `temporary_paths` vazio.
- `SHA256SUMS` — checksums dos entregáveis principais.
