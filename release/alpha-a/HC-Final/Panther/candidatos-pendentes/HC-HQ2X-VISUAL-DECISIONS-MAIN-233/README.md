# OS233 — decisões visuais do tema

Revisei as 12 comparações originais da OS211 nas três pranchas da instância B.
As decisões são recomendações qualitativas para o perfil sem HQ2x em execução.
Quando indicado, a saída HQ2x já produzida pode ser mantida como textura estática,
sem exigir a operação HQ2x em tempo de execução. A integração e o tamanho final
ainda dependem de decisão e validação do projeto.

## Comparação

As pranchas estão em
[página 1](../HC-THEME-RESIZE-VISUAL-PANTHER-B-233/visual/page-1.png),
[página 2](../HC-THEME-RESIZE-VISUAL-PANTHER-B-233/visual/page-2.png) e
[página 3](../HC-THEME-RESIZE-VISUAL-PANTHER-B-233/visual/page-3.png).
Os PNGs sem ampliação de apresentação estão em original/, hq/ e linear/ no mesmo
projeto de entrada. A procedência e os avisos de licença estão em
[provenance.json](../HC-THEME-RESIZE-VISUAL-PANTHER-B-233/provenance.json) e
[licenses](../HC-THEME-RESIZE-VISUAL-PANTHER-B-233/licenses/).

| Elemento | Recomendação | Observação |
| --- | --- | --- |
| arrow_down | Bilinear | Triângulo reconhecível com borda suave. |
| checked | HQ2x já gerado | Marca mais definida. |
| unchecked | Bilinear | Contorno legível com cantos suaves. |
| button_normal | Bilinear | Preserva forma e transição suave. |
| button_focus | HQ2x já gerado | Borda azul mais definida. |
| close | HQ2x já gerado | X mais nítido, conferir contraste no fundo real. |
| dropdown | HQ2x já gerado | Ponta mais definida. |
| tree_bg | Bilinear | Diferença discreta e transição suave. |
| toggle_on | HQ2x já gerado | Texto ON e anel mais definidos. |
| toggle_off | HQ2x já gerado | Texto OFF e anel mais definidos. |
| error_icon | Idênticos | Ambas as saídas são transparentes, conferir a intenção de uso. |
| updown | HQ2x já gerado | Setas mais distintas. |

São sete saídas HQ2x existentes, quatro bilineares e um empate. A OS211 registra
diferenças RGBA em 11 elementos. A revisão usa saídas do editor desktop.
Não foi executada a interface Android, nem medida a memória ou o tempo no dispositivo.
Essas observações não certificam a apresentação em diferentes densidades.

## Verificação

Execute `python -B make_decisions.py` para verificar os 36 PNGs e emitir as
decisões. Use `--output caminho-novo.json` para gravar em arquivo inexistente.
O script verifica também o hash do relatório OS211. As escolhas são manuais.

## Revisão da Jewel

O parecer textual em `review.json` aponta a necessidade de verificar apresentação
e desempenho em Android e a intenção de uso de `error_icon`. A transparência
observada não comprova um defeito. A Jewel não examinou as imagens nem executou
Android. A validação no dispositivo permanece pendente de escopo autorizado.
O worker iniciado para a consulta foi encerrado pelo ciclo oficial.

## Trabalho relacionado

A comparação BC1 está bloqueada por falta de uma fixture dirigida identificada nos
dois APKs existentes. A inspeção e os hashes constam em [BC1.md](BC1.md) e
`bc1-inventory.json`. Não houve build ou execução de Android.

Os temporários desta revisão foram removidos pelo CleanUp Express via MCP.
`cleanup-plan.json` registra os caminhos e hashes aprovados e
`cleanup-result.json` registra a conclusão e a ausência dos alvos.
