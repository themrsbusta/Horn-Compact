# HC Export Gate Integration — OS194

## Resultado

Implementei um ponto de integração separado e opt-in em `export_gate.py`. Ele mantém os wrappers existentes sem alterações. Sem `--hc-strict`, encaminha ao processo indicado exatamente a lista de argumentos recebida. Com `--hc-strict`, roda a pré-verificação OS189 do projeto antes de iniciar o comando de exportação, empacotamento ou assinatura.

O gate só libera a CLI Godot direta quando o OS189 retorna `certified_subset` e as listas `rejected` e `unverified` estão vazias. Capacidades proibidas e WebP retornam código 1. Dados indeterminados, caminho inválido, pacote-fonte inválido e falhas de configuração retornam código 2. Depois que o gate passa, o código de saída do exportador é propagado. O relatório guarda apenas o basename do executável e a contagem de argumentos; não persiste o vetor completo, que pode conter senha de assinatura.

O modo strict vincula a pasta examinada ao comando filho: valida `--path`/`-p` quando fornecido e rejeita divergências ou múltiplos caminhos; sem essa opção, inicia o filho com `cwd` igual à pasta preflightada. O modo padrão só é ativado quando `--hc-strict` aparece como primeiro argumento do wrapper, então uma flag com esse nome passada depois ao comando filho continua no passthrough literal.

Essa vinculação cobre a CLI Godot direta, que honra `--path` ou o diretório de trabalho. O modo estrito rejeita executáveis com nome que não corresponda a uma CLI Godot. Um script de build que ignora `cwd` e deriva o projeto de `ROOT/app` não é aceito por este wrapper genérico; para esse script é necessário um adaptador específico que valide essa relação antes de usar strict.

## Uso

Exemplo estrito para o perfil OS181:

```text
python3 export_gate.py --hc-strict --project /caminho/do/projeto --profile 181 --report /caminho/novo/gate-report.json -- godot --path /caminho/do/projeto --headless --export-release Android /caminho/game.apk
```

O perfil 173 usa a mesma forma com `--profile 173`. Os caminhos padrão apontam para os bundles OS189 e perfil já arquivados em `armazenamento`; `--os189-bundle` e `--profile-bundle` permitem especificá-los. O relatório é criado sem sobrescrever um arquivo existente.

Sem `--hc-strict`, o exemplo é um passthrough literal:

```text
python3 export_gate.py godot --headless --export-release Android /caminho/game.apk
```

Nesse modo não se carrega o auditor nem se reescrevem opções; o executável e todos os argumentos são passados ao processo filho na mesma ordem. O wrapper não modifica os exportadores existentes.

## Integridade e reutilização do OS189

- Bundle OS189: 79.298 bytes; SHA-256 `1d07ca5853d65d511cf40a775ec056dbaa5290b1862ffc066b2d3e164b2f8096`; 34 membros ZIP; CRC passou.
- O manifesto contém 33 payloads. O carregador estrito verifica conjunto de nomes, tamanhos e SHA-256 de todos os payloads antes de importar scripts.
- Bundle OS173: 5.380.126 bytes; SHA-256 `09b29b11f3093f6b9a4b30bf61117bc5b914aeddb61e28d383151351fa65aeaf`; perfil `godot36-hc-canvas-no-freetype-173.py` confere SHA-256 `93441a709180c5519a840e1ca6c3f593db7ba000122c34e531dfc3c0f783e821`.
- Bundle OS181: 5.280.865 bytes; SHA-256 `255cd73077666c39a60bf931c15564bc950edb8ef6dbaea9c6825245bdc5be8b`; perfil `godot36-hc-canvas-no-regex-181.py` confere SHA-256 `b413709e5f8726bf1c80dec5dda0bbed5b978fff82677cf600d2a4e4a46f9f7e`.
- Os scripts OS189 e os perfis fixados são carregados em uma pasta temporária autocontida, removida ao sair do contexto. Os bundles originais são lidos, sem extração ou alteração persistente.

O OS189 chama o resolvedor OS163 de opções SCons dentro do verificador OS186. A auditoria B confirmou que os scripts/perfis estão distribuídos em bundles separados, que os tarballs OS59 têm `SConstruct` e a fonte Godot, mas que SCons não está nos bundles pesquisados nem disponível para `/usr/bin/python3`; também não há benchmark `benchmarks/mahjong36` no layout local. A integração valida os hashes dos bundles e do perfil, confere por AST os flags fixados (`freetype`, `regex` e `webp`) e fornece ao auditor a política registrada para esses perfis. **Ela não executa o resolvedor SCons OS163 nesta máquina** e não afirma revalidar essa resolução. Esse limite permanece visível no código e deve ser retirado somente quando a closure SCons correspondente estiver disponível para verificação reproduzível.

## Ponto do fluxo Android

A auditoria C encontrou wrappers que geram primeiro `game.zip` e só depois compõem, alinham e assinam o APK. Alguns derivam o projeto de `ROOT/app`, por isso não são automaticamente cobertos pela vinculação genérica a `cwd`. O OS189 permite analisar um ZIP já gerado, mas o controle limpo fornecido pelo próprio OS189 fica `not_certified` quando o ZIP contém `project.binary`, que o auditor classifica como recurso opaco. O teste OS194 reproduz esse resultado. Portanto, passar o ZIP ao OS189 em modo `--certify` bloquearia até o controle limpo.

O gate desta entrega roda no projeto fonte antes de chamar um comando Godot com projeto explicitamente vinculado. Assim, uma falha estrita bloqueia a criação do ZIP, APK/AAB e qualquer etapa que venha depois no fluxo chamado. A integração não afirma certificar a saída APK/AAB; o OS189 atual não demonstra isso para esses pacotes. Uma futura validação pós-ZIP exige ampliar primeiro o subconjunto certificável do OS189 para `project.binary` sem enfraquecer o fail-closed.

## Testes

Comando executado localmente:

```text
PYTHONDONTWRITEBYTECODE=1 python3 -B test_export_gate.py
```

Resultado observado: **17 testes passaram em 2,056 s; `OK`**. A suíte cobre passthrough, os dois perfis fixados, capacidade proibida, WebP, resultado opaco, projeto ausente/divergente, bundle por symlink, limite de `project.binary`, relatório determinístico, erro `zlib.error`, executável que não corresponde à CLI Godot, retorno/ausência do filho e não persistência de argumento de senha.

Foi acrescentado `test_runtime_cleans_temp_directory_when_import_fails`. O teste envolve `TemporaryDirectory` para guardar o caminho criado e injeta um `ImportError` sintético em `importlib.util.module_from_spec` após o staging dos membros. Confirma que `PreflightRuntime.__enter__` relança a falha, remove o diretório e deixa `runtime._temp` nulo. Usa apenas `unittest.mock`, sem dependência externa. A suíte inteira passou após a inclusão.

O comando de teste não executa Godot, Android Build Tools, AVD ou assinatura real. O preflight usa fixtures locais OS189 e um processo filho controlado. Nenhum APK ou archive original foi aberto para escrita ou alterado.

## Limites e coordenação

A pré-verificação é estática e conserva os limites documentados pelo OS189: não prova comportamento dinâmico, execução no dispositivo, decodificação completa de STEX nem compatibilidade final Android. O gate cobre o projeto fonte antes do comando de exportação; não inspeciona um APK/AAB que ainda não foi produzido. Ele também não valida o hash do executável/templates Godot nem prova que o binário usa o perfil 173/181 fixado. O projeto pode mudar depois da leitura estática e antes de o processo filho consumi-lo; o wrapper não congela uma cópia do projeto. O relatório final é escrito depois que o filho termina, então uma interrupção ou falha de escrita nessa etapa pode deixar a execução sem relatório durável.

As auditorias C do fluxo e B da closure concluíram. C encontrou wrappers que emitem `game.zip` antes de compor, alinhar e assinar APK; o controle limpo `game.zip` do OS189 ainda retorna `not_certified` por `project.binary` opaco. B confirmou que a closure literal OS163/SCons não foi demonstrada por falta de SCons disponível e de uma raiz montada. A revisão de política B e a revisão final independente C também concluíram; C confirmou a política `certified_subset`, os 17 métodos, as 17 entradas do JSON e os checksums do snapshot. C observou que alguns estados de revisão ainda estavam marcados `in_progress`; Argos reconciliou essa metadata neste fechamento. O teste final passou antes desta atualização documental, e nenhum código ou teste mudou depois dele. OS194 fica `completed_with_findings`, com os limites de closure SCons e certificação de APK/AAB explícitos. Os relatórios de revisão permanecem em pastas próprias.
