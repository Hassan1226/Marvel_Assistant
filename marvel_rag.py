"""
Simple Marvel movies Q&A assistant.

How it works (the whole idea in 4 steps):
  1. Read the documents in the knowledge_base folder.
  2. Cut them into small sections (one section per heading).
  3. For a question, count how many of its words appear in each section.
  4. Return the best-matching section's best sentence.
     If nothing matches well, say "I don't know".

Folder layout:
    marvel_assistant/
        marvel_rag.py        <- this file
        eval_set.json        <- test questions
        knowledge_base/      <- your .md or .txt documents
            marvel_movies.md

Run:
    python marvel_rag.py          # chat with the assistant
    python marvel_rag.py eval     # test how well it works
"""
import json
import re
import sys
from pathlib import Path

# Folders and files, found relative to this script (so it works from anywhere).
BASE_DIR = Path(__file__).parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge_base"
EVAL_FILE = BASE_DIR / "eval_set.json"

# Very common words that don't help us find the right section.
STOPWORDS = {
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "from", "by", "with",
    "and", "or", "is", "are", "was", "were", "be", "been", "who", "what", "which",
    "when", "where", "why", "how", "did", "does", "do", "has", "have", "had", "it",
    "its", "this", "that", "as", "about", "tell", "me", "i", "you",
}

# If the best section matches fewer than this many points, we say "I don't know".
MIN_SCORE = 3


# ---------------------------------------------------------------
# Step 1 and 2: read the documents and cut them into sections
# ---------------------------------------------------------------
def make_id(title):
    """Turn a heading into a short ID, e.g. 'Black Panther (2018)' -> 'black-panther-2018'."""
    lowercase = title.lower()
    # Replace every group of characters that isn't a letter or digit with a dash.
    with_dashes = re.sub(r"[^a-z0-9]+", "-", lowercase)
    return with_dashes.strip("-")


def load_sections():
    """Read every .md/.txt file in the knowledge_base folder.
    Each heading that starts with '## ' or '### ' begins a new section."""
    sections = []

    # Go through each file in the folder.
    for file in sorted(KNOWLEDGE_DIR.glob("*")):
        if file.suffix not in (".md", ".txt"):
            continue  # skip anything that isn't a text document

        current = None  # the section we are currently filling in
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.startswith("## ") or line.startswith("### "):
                # A heading: start a new section.
                title = line.lstrip("#").strip()
                current = {"id": make_id(title), "title": title, "text": ""}
                sections.append(current)
            elif current is not None and line.strip() and not line.startswith("# "):
                # A normal line of text: add it to the current section.
                current["text"] += " " + line.strip()

    if len(sections) == 0:
        sys.exit(f"No sections found. Put .md or .txt files with '##' headings in: {KNOWLEDGE_DIR}")
    return sections


# ---------------------------------------------------------------
# Step 3: find the best section for a question
# ---------------------------------------------------------------
def get_words(text):
    """Split text into lowercase words, dropping stopwords and trailing plural 's'."""
    words = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOPWORDS:
            continue
        if len(word) > 3 and word.endswith("s"):
            word = word[:-1]  # 'oscars' -> 'oscar', so it matches 'oscar'
        words.append(word)
    return words


def score_section(question_words, section):
    """Give a section points for each question word it contains.
    +1 if the word is in the section's text, +2 more if it is in the title."""
    text_words = set(get_words(section["title"] + " " + section["text"]))
    title_words = set(get_words(section["title"]))

    score = 0
    for word in set(question_words):
        if word in text_words:
            score += 1
        if word in title_words:
            score += 2
    return score


def find_best_sections(question, sections, how_many=3):
    """Return the top sections for a question as a list of (score, section)."""
    question_words = get_words(question)
    scored = []
    for section in sections:
        scored.append((score_section(question_words, section), section))
    scored.sort(key=lambda pair: pair[0], reverse=True)  # highest score first
    return scored[:how_many]


# ---------------------------------------------------------------
# Step 4: pick the answer sentence
# ---------------------------------------------------------------
def answer_question(question, sections):
    """Return (answer_text, list_of_source_ids)."""
    best = find_best_sections(question, sections)
    top_score, top_section = best[0]

    # Not enough matching words: we probably don't have the answer.
    if top_score < MIN_SCORE:
        return "I don't know based on the documents.", []

    # Split the section into sentences, and pick the one sharing the most words with the question.
    question_words = set(get_words(question))
    sentences = re.split(r"(?<=[.!?])\s+", top_section["text"].strip())
    best_sentence = sentences[0]
    best_matches = -1
    for sentence in sentences:
        matches = len(question_words & set(get_words(sentence)))
        if matches > best_matches:
            best_matches = matches
            best_sentence = sentence

    sources = [section["id"] for _, section in best]
    return f"[{top_section['title']}] {best_sentence}", sources


# ---------------------------------------------------------------
# Testing: how often do we find the right section?
# ---------------------------------------------------------------
def run_eval(sections):
    """Run every question in eval_set.json and report how many we got right."""
    questions = json.loads(EVAL_FILE.read_text(encoding="utf-8"))

    # Check that every expected ID really exists in the knowledge base.
    all_ids = [s["id"] for s in sections]
    for item in questions:
        if item["relevant_id"] is not None and item["relevant_id"] not in all_ids:
            sys.exit(f"eval_set.json uses an unknown ID: {item['relevant_id']}")

    found = 0           # answerable questions where the right section was in the top 3
    answerable = 0      # how many answerable questions there are
    said_dont_know = 0  # unanswerable questions where we correctly said "I don't know"
    unanswerable = 0
    misses = []

    for item in questions:
        question = item["question"]
        expected = item["relevant_id"]

        if expected is None:
            # This question has no answer in the documents. We should say "I don't know".
            unanswerable += 1
            reply, _ = answer_question(question, sections)
            if reply.startswith("I don't know"):
                said_dont_know += 1
            else:
                misses.append(f"{question}  -> should have said 'I don't know'")
        else:
            # This question has an answer. The right section should be in the top 3.
            answerable += 1
            top3 = [section["id"] for _, section in find_best_sections(question, sections)]
            if expected in top3:
                found += 1
            else:
                misses.append(f"{question}  -> expected '{expected}', got {top3}")

    print(f"Sections in knowledge base: {len(sections)}")
    print(f"Right section in top 3: {found} of {answerable}")
    print(f"Correctly said 'I don't know': {said_dont_know} of {unanswerable}")
    if misses:
        print("\nMisses:")
        for miss in misses:
            print("  -", miss)


# ---------------------------------------------------------------
# Start the program
# ---------------------------------------------------------------
if __name__ == "__main__":
    sections = load_sections()

    if len(sys.argv) > 1 and sys.argv[1] == "eval":
        run_eval(sections)
    else:
        print(f"Loaded {len(sections)} sections. Ask a question (type 'quit' to stop).")
        while True:
            question = input("\nYou: ").strip()
            if question.lower() in ("quit", "exit", ""):
                break
            reply, sources = answer_question(question, sections)
            print("\nAssistant:", reply)
            if sources:
                print("(sources:", ", ".join(sources) + ")")