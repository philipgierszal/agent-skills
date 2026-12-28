---
name: request-to-card
description: Use for every request that may become work - a chat message, a ticket, an interview answer, an audit finding, a sentence from the owner - before anyone plans or builds, to turn it into one task card that a stranger can start. Also use when a card is vague, holds several results, or waits because nobody knows whether it is ready.
license: MIT
metadata:
  author: philipgierszal
  compatibility: Requires Git and Python 3.10+ (standard library only). Needs a task tracker and the organisation's site profile naming the card form and its writer, the process pages, the register and how questions reach people.
---

# From a request to a ready card

One request in, one card out, or a plain reason why there is none. The facts go into a small request file; a program refuses to print a card while the source, the kind or the analysis is missing. Never write a card by hand.

Read the site profile first: tracker and card writer, card form, process pages, register, who is asked and how. It wins over this skill.

```bash
python3 scripts/request_card.py new error > request.json   # empty file; kinds are in references/lists.json
python3 scripts/request_card.py check request.json         # everything still missing, exit 1
python3 scripts/request_card.py card request.json          # the card; refused while something is missing
```

## The seven steps

`python3 scripts/request_card.py step request.json` names the step a request stands on and what it waits for.

| # | Step | Finished when |
|---|---|---|
| a | **Words and quality.** Copy the words as they were said, who (role), when, and a link to the place. Score them on the five points below. | The link opens at those words; each point is yes or no, each no says what is missing and how it was closed. |
| b | **Answer first, then questions.** Search the tracker, closed cards too; read the process page and the live system. Then ask what is left, all at once. | What each says today, with the time of reading; the card that already holds this result or "none"; every question answered. |
| c | **Kind.** Pick the kind from the closed list in [lists.json](references/lists.json); it sets the route. | A kind. An error needs its cause and no options; a new function always needs d and e. |
| d | **Business analysis.** Follow one real document to the cause. A new function also gets the step and role, today and after, how often and at what cost, rules, exceptions and examples. | Cause seen on the example; for a function `check` asks for nothing under `business`. |
| e | **System analysis.** What the system already does and what is missing; what changes on screens, in data, connections and for people. A new function also gets the native way shown and 2-4 options compared. | `check` asks for nothing under `analysis` and `system`. |
| f | **Ready to build.** The program prints the card; a reader who did not write it decides with [can-start.md](references/can-start.md). | `ready` recorded by somebody else; for a function with five questions of a builder, each answered from the card. |
| g | **Done.** After release the same points are checked again, each with a link to its proof. | `done` recorded by somebody else. |

### Where it stops early

- **b: the card exists.** Correct that card with this same file; do not open a second one.
- **b: it already works.** Answer the person with the proof. No card.
- **c: a question, or an order about how agents work.** Answer it or register it. No card.
- **c: people cannot work right now.** Restore the work first with the ticket or incident skill; the card for the cause comes after.
- **Several results in one request.** One file and one card per result (`one_thing` closed by `split`). A result is separate when it could be released, used and undone alone. All files keep the same source.

### Quality of the words (a)

Five points, each `met` true or false as the words were said: **complete** (what is wanted and why), **unambiguous** (one reading), **checkable** (a record can show it is done), **one thing**, **who and on which document**. The score is the number of yes. A no carries `gap` and `closed_by`: `found` (step b answered it), `question`, `assumed` or `split`. A low score is no reason to refuse: it says how much step b must find.

### Questions (b)

Read before asking: the system, the page and earlier answers come first. Ask only when a different answer gives a different card: at most five, sent together, each with 2-4 options, the recommendation first, and one line on what the answer changes. `to` is `requester` for anything about their own work, `owner` only `about` a `function`, a `process` or a `priority`. Everything else is decided by you and written under `assumed`.

### Analysis (d, e)

- **Example:** one real document, with number, link and time of reading. A test record does not count.
- **Cause:** why it happens, seen on that document. "Not known" means the work is an investigation, not a repair.
- **Native first:** what the system already does by itself and what exactly is missing.
- **What changes, today and after:** screens, data, connections, roles. All four; an empty one says why.
- **Kind extras:** in [lists.json](references/lists.json), for example old values and undo for data.
- **A new function, small:** at most two things change, none of them data or a connection, and the risk is low. It needs step, role, today, after, how often with a number read from the live system, one example, the native way as a link, and the options compared with the chosen one.
- **A new function, larger:** also a rule, three examples, the owner of the data, the direction, what the person sees on a refusal, what changes when the old system is switched off, a risk, performance and the test plan. The program counts the size from "what changes"; nobody chooses it.

### Card (f)

The top is for the person who asked: who it concerns, what is wrong today with one example, what will change, how we will know. It fits one phone screen: the program refuses long lines, clock times, file names and internal numbers there. Name people by role. Below it, for the builder: today/after tables, "can start when", "done when" (1-3 points, each with a check on a real record), what is not covered, risk and undo, time. One organisation has one card form. When the site profile names one, fill that form from the complete request file and check it with the site's own program; [card-template.md](references/card-template.md) is only for a site without a form.

The printed card goes to the tracker only through the site's card writer.

### Ready (f) and done (g)

```bash
python3 scripts/request_card.py ready request.json --by <session> --verdict pass --note "<what was opened>" --q "<builder's question> => <where the card answers it>"
python3 scripts/request_card.py done request.json --by <session> --built-by <session> --proof 1=<link> --proof 2=<link> --first-use <link>
```

The program refuses the author's own verdict, `done` before `ready`, and `done` by the builder. Changing the card's text cancels the verdict: the reader reads it again. A fail names the sentence that stopped the reader; correct the file, not the reader.

## Neighbours

This skill ends at a ready card and returns for "done". Building and release belong to `delivery-lead`, talking to the person who reported a ticket to `itil-ticket-handling`, projects to `project-management`. What was taken from them and from others, and what was left out: [sources.md](references/sources.md).
