# AGENTS.md

This folder is a wiki of capstone requirements: what the department and its
evaluation panels ask of any BE third-year CSED capstone team. It is the
place to look up evaluator requirements without any project context.

## Scope

Every page here is about capstones in general. Material about the specific
project this repo builds (its design, status, proposal, team) belongs in
[`../project/`](../project/README.md); put it there and link to it from the
root `CLAUDE.md` instead.

## Sourcing

Each rule, number, deadline or format in a page is **sourced**: it links to
the file in [`sources/`](sources/) it came from, ideally the `.txt` copy.
When the sources don't cover something (marks, end-sem format, dates), write
"not in any source yet" and stop there. Team habits are allowed only on a
page that says at the top that it is team practice, like
[`defending-decisions.md`](defending-decisions.md). When a page and a source
disagree, fix the page.

## Adding a source

1. Copy the document into `sources/` as `YYYY-MM-short-name.ext`, dated by when the team received it.
2. Make the text copy next to it: `pdftotext -layout x.pdf x.txt` for PDFs, `soffice --headless --convert-to 'txt:Text (encoded):UTF8' --outdir sources x.doc` for Word files.
3. Read the text copy for personal data. Department templates with placeholder names are fine. Documents naming real students (another team's proposal, a filled-in form) stay out of the repo.
4. Add a row to the sources table in `README.md`.

## Adding or editing a page

One topic per page. Link each new page from the "Pages" list in `README.md`.
Write plain prose, the way a student documenting their own coursework would:
short sentences, sentence-case headings, relative Markdown links, IEEE style
for any citations. Use commas, colons, semicolons or full stops where an em
dash would go; the root `CLAUDE.md` bans the em dash repo-wide, and bans any
mention of AI tools in files and commit messages.

## Done when

- `grep -rniE 'carla|quest|driving|CPG ?(no\.? )?[0-9]' Capstone/*.md` returns nothing project-specific.
- `grep -rnP '\x{2014}' Capstone` (the em dash) returns nothing.
- Every relative link in the pages points at a file that exists.
