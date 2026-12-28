# SPEC.md template

SPEC.md says why the task exists, what counts as done and where the work is now.
How to build it belongs in PLAN.md. Write it in Brazilian Portuguese with exactly
these sections. Keep the part above "Status" short enough to read in a couple of
minutes: the user approves the task from it.

````markdown
# <título da task>

Notion: <link da task>

## Objetivo
<Uma ou duas frases: o problema que a task resolve e o resultado para o usuário.>

## Features
- <2 a 5 bullets, cada um uma coisa que o usuário consegue fazer ou ver>

## Decisões
| Decisão | Escolha | Alternativa descartada |
| --- | --- | --- |
| <o que precisava ser decidido> | <o que foi escolhido e por quê> | <o que não foi e por quê> |

## Critérios de aceite
- [ ] <comportamento verificável, pela interface pública; se aparece no app, escrito como o usuário o vê na tela>

## Fora do escopo
- <item>

## Tamanho
<Fácil | Médio | Difícil>: <uma frase de justificativa>.

---

## Status

- Fase: <planejamento | implementação | teste no navegador | conselho | PR | ajustes da PR | retro>
- Próximo passo: <a próxima ação, ou o que falta o usuário decidir>
- Branch e base: <agent/slug, a partir de base>
- Modelos: <Dev, Testador e revisores em uso, e as trocas com o motivo>
- Aprovação do plano: <pendente | aprovado em data | dispensada, task Fácil>
- Último commit revisado: <SHA>
- Início dos ajustes da PR: <SHA, quando houver>
- PR: <link, quando houver>

### Partes
| Parte | Dev | Estado | Commits | O que o próximo Dev precisa saber |
| --- | --- | --- | --- | --- |
| 1 | <id do delegate e passes já feitos> | <pendente, em andamento ou pronta> | <SHAs> | <interfaces criadas, desvios, cuidados> |

### Mudanças depois da aprovação
- <data>: <o que mudou, quem pediu e por quê>

### Teste no navegador
<a tabela do Testador, com o commit testado, ou por que não se aplica>

### Conselho
| Delegate | Rodada 1 |
| --- | --- |
| <modelo> | C <nota> / R <nota> |

- Achados abertos: <achado, ou nenhum>
- Achados rejeitados: <achado e motivo, ou nenhum>

### Follow-ups e lições
- <item>
````

Rules:
- Every decision the user answered during grilling goes in the Decisões table.
- Describe behavior the user can see. Files, modules and libraries belong in PLAN.md,
  unless the user asked for a specific one.
- Status holds the current state, not a log: replace old values. Only the parts,
  changes, council rounds, rejected findings, follow-ups and lessons accumulate.
