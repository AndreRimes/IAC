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

## Interfaces públicas
<As interfaces pelas quais os testes verificam os critérios de aceite.>

## Partes

### Parte 1: <comportamento que fica pronto>
- Critérios de aceite: <quais critérios do SPEC.md esta parte cumpre>
- Depende de: <parte anterior, ou nada>
- Passos:
  1. <passo, com os arquivos que ele toca>

## Riscos
- <risco e como mitigar>
````

Rules:
- Fácil and Médio have 1 part, built by one Dev. Difícil may have 2 to 4, each with its own
  Dev and a clean context, only when each part is big enough to earn the handoff. When in
  doubt, use 1.
- Plan for a PR the user can review in one sitting. If the task holds features that work on
  their own, or would touch more than about 25 files, plan only the first piece and propose
  the others to the user as separate Notion tasks. Mechanical changes that must land
  together, such as a rename, may be bigger.
- Cut parts by behavior, never by role or layer: each part delivers its code and its
  tests, and leaves build, lint and tests passing. Order them by dependency.
- Every acceptance criterion belongs to exactly one part.
- Prefer few modules with a small interface that hides a lot of behavior. If deleting
  a module would only move its complexity elsewhere, leave it out of the plan.
- Use the terms in the project's GLOSSARY.md when there is one. If the task adds or
  changes a domain term, list the glossary update as a step.
- The diagram and the tree list only what the task creates or changes. If the
  task adds no module, write "Sem módulos novos" under Arquitetura and skip the
  diagram.
- The tree marks each file `(novo)` or `(alterado)`, with one line on what it does.
