# AGENTS.md

This folder is a wiki of capstone requirements: what the department and its
evaluation panels ask of any BE CSED capstone team. It is the place to look
up evaluator requirements without any project context.

## Scope

Every page here is about capstones in general. Material about the specific
project this repo builds (its design, status, proposal, team) belongs in
[`../project/`](../project/README.md); put it there and link to it from the
root `CLAUDE.md` instead.

## Layout

The same requirement often comes back in later evaluations, so content lives
by topic and evaluations only point at it.

- `sources/`: department documents as received, named `YYYY-MM-short-name`, each with a `.txt` copy. Never edit these.
- `topics/`: one page per thing a team produces. Requirement text lives here and nowhere else. Each page has an "Across evaluations" table with one row per thing an evaluation asks, and its source.
- `evaluations/`: one page per evaluation, named `YYYY-MM-DD-short-name` (or `YYYY-MM` until the day is known). It holds the format, marks, what's new since the last evaluation, the order of slides or report sections, and team notes. Each item links to a topic instead of restating it.
- `defense/`: team practice for the oral defense (questions to prepare for, how to back a decision). Applies to every evaluation, so it stays out of the topics and the matrix.
- `README.md`: the topic-by-evaluation matrix, and the sources table.

## Sourcing

Every row, rule, number, deadline and format is either **official** or
**team**. Official means it links to the file in `sources/` it came from,
ideally the `.txt` copy. Team means the Source column says `team`, or it
sits under an evaluation page's "Team notes" heading, or on a page that says
at the top that it is team practice, like
[`defense/panel-questions.md`](defense/panel-questions.md). Facts the team recorded
but no document states, such as marks and dates, say "(team record)". When
nothing covers something, write "not in any source yet" and stop there. When
a page and a source disagree, fix the page.

## Adding a source

1. Copy the document into `sources/` as `YYYY-MM-short-name.ext`, dated by when the team received it.
   A source made of several files (a LaTeX template and its images) goes in a folder named `YYYY-MM-short-name/`, with the files keeping the names they reference each other by.
2. Make the text copy next to it: `pdftotext -layout x.pdf x.txt` for PDFs, `soffice --headless --convert-to 'txt:Text (encoded):UTF8' --outdir sources x.doc` for Word files. Plain-text sources (`.md`, `.tex`) are their own text copy. Replace any em dash in a text copy with `-`; the original stays as received.
3. Read the text copy for personal data. Department templates with placeholder names are fine. Documents naming real students (another team's proposal, a filled-in form) stay out of the repo.
4. Add a row to the sources table in `README.md`.
5. Fold what it asks for into the topics and evaluation pages, as below.

## Adding an evaluation

1. Create its page in `evaluations/`, following an existing one.
2. For each thing it asks, add a row to the matching topic's "Across evaluations" table. Create a topic page only for something no existing topic covers, and add it to the matrix.
3. Add a column for the evaluation to the matrix in `README.md`.

## Writing

Plain prose, the way a student documenting their own coursework would:
short sentences, sentence-case headings, relative Markdown links, IEEE style
for any citations. Use commas, colons, semicolons or full stops where an em
dash would go; the root `CLAUDE.md` bans the em dash repo-wide, and bans any
mention of AI tools in files and commit messages.

## Done when

- `grep -rniE 'carla|quest|driving|CPG ?(no\.? )?[0-9]' Capstone --include='*.md'` returns nothing project-specific.
- `grep -rnIP '\x{2014}' Capstone` (the em dash, text files only) returns nothing.
- Every relative link in the pages points at a file that exists.
- Every topic that an evaluation page links to has a row for that evaluation, and the README matrix agrees.
