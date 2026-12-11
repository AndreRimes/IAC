# PLAN.md template

Write PLAN.md in Brazilian Portuguese with exactly these sections. The part above
"Detalhes para o Dev" is what the user reads to approve the plan: keep it short
enough to read in a couple of minutes. The part below is for the Dev and the
reviewers.

````markdown
# <título da task>

Notion: <link da task>

## O quê
<Uma frase sobre o resultado para o usuário.>

## Features
- <2 a 5 bullets, cada um uma coisa que o usuário consegue fazer ou ver>

## Decisões
| Decisão | Escolha | Alternativa descartada |
| --- | --- | --- |
| <o que precisava ser decidido> | <o que foi escolhido e por quê> | <o que não foi e por quê> |

## Arquitetura
```mermaid
flowchart LR
  A[Módulo ou tela] -->|dado| B[Módulo]
```
<Uma ou duas frases sobre o fluxo. Só módulos que a task cria ou muda, e os vizinhos diretos.>

## Estrutura de código
```
src/
├── feature/
│   ├── invites.ts        (novo) cria e valida convites
│   └── invites.test.ts   (novo) testes pelos critérios de aceite
└── api/routes.ts         (alterado) expõe POST /invites
```

## Tamanho
<Fácil | Médio | Difícil>: <uma frase de justificativa>.

## Critérios de aceite
- [ ] <comportamento verificável, pela interface pública>

---

## Detalhes para o Dev

### Interfaces públicas
<As interfaces pelas quais os testes verificam os critérios de aceite.>

### Passos
1. <passo, com os arquivos que ele toca>

### Riscos
- <risco e como mitigar>

### Fora do escopo
- <item>
````

Rules:
- Every decision the user answered during grilling goes in the Decisões table.
- The diagram and the tree list only what the task creates or changes. If the
  task adds no module, write "Sem módulos novos" under Arquitetura and skip the
  diagram.
- The tree marks each file `(novo)` or `(alterado)`, with one line on what it does.
