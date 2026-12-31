# OS222 — Preservação JNI, manifesto e reflexão

Analisei os APKs stock e v17 do diretório de insumos OS148. Os SHA-256 coincidem com os valores OS100 registrados na tarefa. Os arquivos originais permaneceram intactos. A análise lê DEX e tabelas de símbolos ELF diretamente dos ZIPs e usa aapt local para decodificar o manifesto.

## Resultado

Cada APK contém um DEX com 3.723 classes e 36 métodos nativos. Os 36 nomes JNI têm exportações correspondentes na biblioteca Godot observada. Os manifestos binários e o classes.dex coincidem entre os perfis. O inventário lista oito classes de manifesto presentes no DEX, incluindo a Activity, componentes AndroidX e inicializador de perfil. Há 11 referências de APIs de reflexão por APK.

As strings de classe na biblioteca nativa incluem cinco classes presentes no DEX e três nomes não resolvidos no inventário. Strings isoladas são indícios e podem pertencer a caminhos opcionais. A correspondência de nomes JNI não demonstra compatibilidade de assinaturas em execução nem cobre registro dinâmico ou callbacks arbitrários.

keep-opt-in.pro propõe preservação conservadora de nomes e membros nativos, descritores, classes Godot, pacote do consumidor e componentes do manifesto. O pacote Godot e o pacote do app são mantidos integralmente para proteger callbacks ainda não mapeados. Isso limita a redução possível. A regra é proposta para o build opt-in e não foi aplicada a nenhum template.

## Ferramentas

O SDK local contém ProGuard 4.7 e regras antigas em tools/proguard. O cache Gradle contém proguard-base 5.3.3. As versões foram lidas das classes dos JARs. As regras padrão antigas incluem proteção de nomes nativos, atributos de anotação, Parcelable e métodos de View. Elas não comprovam preservação de todos os callbacks JNI e usos de reflexão específicos do Godot. Não localizei JAR R8 independente no SDK e cache Gradle examinados. Os arquivos mainDexClasses.rules tratam seleção do DEX principal e não substituem regras de retenção.

## Reprodução

```powershell
python -B dex_inventory.py --output inventory.json --verify
python -B derive_rules.py --verify
python -B check_rules.py
python -B -m unittest -v test_rules
```

Os testes removem regras ou vínculos em memória e verificam rejeição. Não executam shrinker. O verificador reconhece somente o subconjunto conservador de regras emitido aqui.

## Limites e integração

O template disponível é um APK compilado. Redução real requer os fontes Java/Kotlin ou classes de entrada e configuração de build compatível. ProGuard não recebe diretamente o DEX final como entrada equivalente a classes Java. A origem de reflexão dinâmica, plugins adicionais, anotações e callbacks deve ser revisada no código fonte. Depois de integrar, conferir DEX, manifesto, JNI e testes Android em execução autorizada. Não executei build, R8, ProGuard, AVD, downloads ou publicação.
