# Skill aliases eval

- date: `2026-08-11`
- model: `n/a (deterministic resolve_alias)`
- goldens: `evals/goldens/skill_aliases.jsonl`
- cases_run: `30`
- accuracy: `1.000` (30/30)
- target: accuracy ≥ 0.95

| id | raw | expected_slug | actual_slug | ok | notes |
|---|---|---|---|---|---|
| sa_01 | `js` | javascript | javascript | yes | nickname |
| sa_02 | `JS` | javascript | javascript | yes | casing |
| sa_03 | `JavaScript` | javascript | javascript | yes | identity |
| sa_04 | `ts` | typescript | typescript | yes | nickname |
| sa_05 | `TypeScript` | typescript | typescript | yes | identity |
| sa_06 | `py` | python | python | yes | nickname |
| sa_07 | `PYTHON` | python | python | yes | casing |
| sa_08 | `golang` | go | go | yes | synonym |
| sa_09 | `Go` | go | go | yes | identity |
| sa_10 | `c++` | cpp | cpp | yes | symbol name |
| sa_11 | `cpp` | cpp | cpp | yes | alias |
| sa_12 | `c#` | csharp | csharp | yes | symbol |
| sa_13 | `csharp` | csharp | csharp | yes | alias |
| sa_14 | `c-sharp` | csharp | csharp | yes | hyphenated |
| sa_15 | `k8s` | kubernetes | kubernetes | yes | nickname |
| sa_16 | `Kubernetes` | kubernetes | kubernetes | yes | identity |
| sa_17 | `postgres` | postgresql | postgresql | yes | synonym |
| sa_18 | `PostgreSQL` | postgresql | postgresql | yes | identity |
| sa_19 | `psql` | postgresql | postgresql | yes | cli nickname if seeded |
| sa_20 | `react.js` | react | react | yes | dotted form if seeded |
| sa_21 | `React` | react | react | yes | identity |
| sa_22 | `node` | nodejs | nodejs | yes | nickname |
| sa_23 | `nodejs` | nodejs | nodejs | yes | slug-like |
| sa_24 | `Node.js` | nodejs | nodejs | yes | canonical form |
| sa_25 | `tf` | terraform | terraform | yes | ambiguous nickname — only if seeded as terraform |
| sa_26 | `AWS` | aws | aws | yes | casing |
| sa_27 | `amazon web services` | aws | aws | yes | long form if seeded |
| sa_28 | `fastapi` | fastapi | fastapi | yes | lowercase |
| sa_29 | `FastAPI` | fastapi | fastapi | yes | identity |
| sa_30 | `  Python  ` | python | python | yes | whitespace normalize |
