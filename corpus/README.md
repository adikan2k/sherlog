# The document corpus

Short Markdown documents the agent can search (decision D-055). Each starts with YAML
front matter: `id`, `kind`, `title`, `valid_from`, `valid_to` and `simulated`.

| Kind | Where it comes from | Real or simulated |
|---|---|---|
| `table_note` | hand-written, one per table and view: what a row is, its date columns, known gaps | real: facts from the dataset config and Sherlog's own measurements |
| `event` | hand-written, one per entry in `context/<dataset>/events.yaml`, same dates and source | real public events, or facts measured in the data |
| `incident` | hand-written past incidents in the company's voice | **simulated**: invented for this project; nothing in them happened at Olist. Each says so in its first line |
| `definition` | not a file: generated from the dataset config, one per metric version (`agent/corpus.py`) | the definitions the code computes |

Simulated owners and pipelines named in the documents come from the simulated owners file
and pipeline config; Olist publishes neither.

Corpus text is untrusted data. It reaches the model inside `<data>` and is never an
instruction, like the change log (CLAUDE.md).
