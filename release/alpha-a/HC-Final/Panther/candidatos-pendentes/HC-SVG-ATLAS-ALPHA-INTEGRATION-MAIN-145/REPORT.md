# Resultado OS145

AVD Android API 28 x86 com tradução ARMv7, GLES2 por SwiftShader. Foram capturados 14 casos em cada perfil control e HC v17. A origem e o hash dos APKs instalados conferem com results/verified-apks/. O código compilado main.gdc confere com o pack do build final.

O oráculo CPU confirma a normalização de origem e do mutante. A leitura transparente do viewport é RGBA premultiplicado. A comparação com referências premultiplicadas e a composição opaca sobre ambos os fundos apresentaram zero pixels divergentes com tolerância 3 por canal, erro máximo 3. Região trocada divergiu em 560 pixels na caixa [4,4,32,24]; alfa alterado divergiu em 280 pixels na caixa [32,4,46,24]. As comparações entre perfis também passaram.

Os arquivos RGBA mantêm a leitura original. As prévias PNG de android-verified/ convertem alfa premultiplicado em alfa direto para visualização. O diagnóstico inicial registra também a diferença obtida quando se interpreta o buffer como alfa direto. Os testes cobrem apenas o subconjunto autoral de retângulos e o ambiente emulado. Não houve aparelho físico.
