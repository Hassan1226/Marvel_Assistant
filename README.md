# Marvel Movies Q&A Assistant

A small command-line assistant that answers questions about Marvel movies using keyword matching. Plain Python 3, with no language model or third-party packages.

## How it works

It splits the documents in `knowledge_base/` into sections by `##` and `###` headings, finds the section that best matches your question, and returns one sentence from it. If the match is too weak, it says it doesn't know.

## Usage

```bash
python marvel_rag.py         # chat (type 'quit' to stop)
python marvel_rag.py eval    # run the tests
```

Add your own `.md` or `.txt` files to `knowledge_base/`.

## Evaluation

`eval_set.json` has 15 questions, including 3 the documents shouldn't answer. The report shows how often the right section is in the top 3, and how often the assistant correctly says "I don't know".

## Limitations

Matching is by exact word, so rephrased questions can be missed.
