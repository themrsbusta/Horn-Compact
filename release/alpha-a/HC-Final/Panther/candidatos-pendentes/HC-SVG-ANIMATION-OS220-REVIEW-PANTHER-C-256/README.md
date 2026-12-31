# Reprodução

Execute python -B review.py --check neste diretório. A verificação lê apenas os membros pequenos indicados do ZIP remoto via SSH, após conferir o SHA-256 do arquivo, e verifica os hashes do manifesto interno. Requer OpenSSH Windows, acesso autorizado ao Argos e o projeto OS252 no caminho registrado. Não extrai arquivos nem executa Godot.

Sem argumentos, o programa cria os resultados exclusivamente se ainda não existirem. --refresh valida os hashes das folhas anteriores antes de atualizar os resultados próprios. Consulte REPORT.md para as hipóteses e limites. Os arquivos SVG e GDScript permanecem no bundle de origem.
