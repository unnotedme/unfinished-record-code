# Contributing

Thank you for helping document this history.

## Before you start

- Read [research/methodology/methodology.md](research/methodology/methodology.md). Every record must pass the five inclusion tests and carry a traceable source.
- Read [AI_GOVERNANCE.md](AI_GOVERNANCE.md) if your change touches models or AI output.

## Kinds of contribution

| Kind | Label | Notes |
| --- | --- | --- |
| Research records | `area:research` | Cite a primary source; mark legal force and status precisely. |
| Connectors / pipelines | `area:data-engineering` | Subclass `BaseConnector`; respect each source's terms and rate limits. |
| Models | `area:machine-learning`, `area:ai` | Register the model; report per-language and per-period metrics. |
| Interface | `area:frontend`, `area:accessibility` | WCAG 2.2 AA; test with a screen reader. |

## Workflow

`Backlog → Ready → In Progress → Review → Validation → Done`

Each issue states: objective, context, acceptance criteria, dependencies, research sources and test requirements.

## Development

```bash
make test
make db-check
```

## Language

Preserve source wording without endorsing it. Do not infer any individual's gender identity, sexuality, race or disability. Distinguish historical legal categories from contemporary identity terms.
