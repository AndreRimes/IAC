# PLAN.md template

PLAN.md says how to build what SPEC.md describes. Write it in Brazilian Portuguese
with exactly these sections. Refer to the objective, decisions and acceptance
criteria in SPEC.md instead of repeating them.

````markdown
# Plano: <título da task>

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

## Decisões técnicas
- <escolha e motivo, em uma linha>

## Interfaces públicas
<As interfaces pelas quais os testes verificam os critérios de aceite.>

## Passos
1. <passo, com os arquivos que ele toca>

## Riscos
- <risco e como mitigar>
````

Rules:
- Prefer few modules with a small interface that hides a lot of behavior. If deleting
  a module would only move its complexity elsewhere, leave it out of the plan.
- Use the terms in the project's GLOSSARY.md when there is one. If the task adds or
  changes a domain term, list the glossary update as a step.
- The diagram and the tree list only what the task creates or changes. If the
  task adds no module, write "Sem módulos novos" under Arquitetura and skip the
  diagram.
- The tree marks each file `(novo)` or `(alterado)`, with one line on what it does.
