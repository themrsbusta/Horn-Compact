# Horn Compact Android DEX opt-in

Experimento OS222 de remoção de metadados de depuração de um template Android Godot 3.6. A opção permanece desativada por padrão. O fluxo preserva nomes, classes, campos, métodos e código. Não implementa remoção de classes ou ofuscação.

## Resultado

| Medida | Controle | Opt-in |
| --- | ---: | ---: |
| DEX em bytes | 5.008.024 | 4.874.748 |
| APK assinado em bytes | 7.477.422 | 7.326.484 |
| Classes definidas | 3.723 | 3.723 |
| Métodos JNI | 36 | 36 |
| Itens de depuração | 19.846 | 0 |

O DEX economizou 133.276 bytes (2,66%). O APK assinado economizou 150.938 bytes (2,02%). A diferença inclui a recompressão dos perfis AndroidX e o alinhamento do ZIP. Os dois APKs usam o mesmo certificado local de teste. Não são pacotes de produção nem podem atualizar uma instalação assinada com outra chave.

As tabelas indexadas de tipos, protótipos, campos e métodos permaneceram idênticas. A ordem das definições de classe mudou. O fluxo reescreve o CRC de `baseline.prof` e remapeia as 91 identidades em `baseline.profm`. A conversão inversa recuperou os conteúdos descomprimidos originais. Os demais recursos, manifesto e biblioteca nativa permaneceram iguais.

A comparação de disassembly sem debug cobriu 3.723 classes. Uma instrução alterada em um DEX exclusivamente de teste foi rejeitada. Assinaturas v1/v2, alinhamento e manifesto foram verificados. A execução em Android, a aceitação do perfil pelo ART, o desempenho e a compatibilidade de atualização continuam sem teste.

## Arquivos

- `transform.py` aplica a transformação opcional a um DEX antes da assinatura do APK. Sem `--enable`, copia o DEX intacto.
- `build.py` reproduz o par específico da OS222, incluindo perfis e assinatura de teste.
- `profile.py` verifica índices e adapta apenas os formatos AndroidX 010 e 002 de um único DEX. Formatos incompatíveis são recusados.
- `verify_pair.py` verifica o par assinado e as associações dos perfis. `verify_apk_c.py` é uma cópia intacta do verificador independente de Panther C, com SHA-256 `bbbeb56f4d209f93a613012d2218c9f632fc5eb83ea534fc46e012213a04e4c0`.
- `test_profile.py` cobre ida e volta, CRC inválido e formatos inválidos.
- `results/` contém o par assinado, o mapa de identidade das classes, os resultados e os comandos registrados.
- `toolchain.json` fixa caminhos e hashes das ferramentas locais. `input-provenance.json` identifica os insumos privados.

## Reprodução local

Use Python 3.11, JDK 17 e as ferramentas locais indicadas em `toolchain.json`. O programa não baixa dependências. Crie um diretório novo terminado em `.tempd` e registre nele `stage.json` com o conteúdo abaixo. O diretório deve ser exclusivo da execução.

```json
{"owner":"Panther","task":"HC-ANDROID-DEX-SHRINK-222"}
```

```powershell
python -B fetch_input.py --stage C:/caminho/HC222.tempd
python -B build.py --stage C:/caminho/HC222.tempd --enable
python -B verify_pair.py C:/caminho/HC222.tempd/repro-build/control.apk C:/caminho/HC222.tempd/repro-build/opt-in.apk --java C:/caminho/java.exe --cert-sha256 CERTIFICADO_DO_REPORT
python -B test_profile.py C:/caminho/HC222.tempd/repro-build/control.apk C:/caminho/HC222.tempd/repro-build/opt-in.apk
```

O certificado é informado em `report.json` de cada execução. A chave aleatória é exclusiva do teste e permanece apenas no estágio temporário. A assinatura muda a cada execução. O DEX transformado e os perfis têm resultados determinísticos com as ferramentas fixadas.

Para usar em um pipeline, aplique `transform.py` antes de empacotar e assinar. Um DEX com perfil existente exige também a adaptação dos perfis, conforme `profile.py`. A integração automática ao exportador Godot ainda não foi feita. A redução adicional por remoção ou renomeação de classes exige fontes ou classfiles Java apropriados e validação específica.

`profile.py --help` descreve a conversão dos dois arquivos de perfil. O comando exige caminhos de saída novos. A transformação deve ocorrer antes da assinatura do APK.

## Revisão

Panther B identificou o CRC desatualizado no primeiro par. O par entregue incorpora a correção. B revisou o remapeamento estrutural e Panther C revisou a verificação do par corrigido. A consulta local à Jewel terminou com parada graciosa confirmada. O resultado técnico dela está em `review.json`.
