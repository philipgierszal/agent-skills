# request-to-card: evaluation record

## 2026-12-27, the failure and the first trial

- Context: a small company moving to Odoo 20. Agents build most changes; an owner who does not program decides. Requests come from a warehouse chat, tickets and the owner's own sentences.
- Failure that motivated the skill: one card grew out of an audit gap without the words of any person on it. It held four results (complaints, returns, price corrections, write-offs), used document codes at the top, and the owner could not say what it was for.
- Program: `python -m unittest tests.test_request_card`. No card is printed without a source, a kind from the list or an analysis; each case is a separate test.
- Trial: three real December requests (one note from our own review, one question from the warehouse chat, one ticket) were taken from their words to a printed card. A separate read-only session that had not written them then used [can-start.md](../skills/request-to-card/references/can-start.md).

| Request | First reading | What the reader found |
|---|---|---|
| Goods written off twice (the review note behind the vague card) | leaning fail | A "done when" point that would look the same without the change; the quoted words did not say what the card said they did; no word on the stock in Odoo after the person's answer |
| Refusal shown too late (chat) | leaning pass | Three of eleven past refusals came from faults repaired since, so they may rightly show nothing |
| Daily false alarm (ticket) | leaning fail | The list the card promises was not defined: thirteen open payments, not two |

- The first reading was stopped before its last checks, so these are not verdicts.
- A new reader then read the corrected cards. Two passed at once; the write-off card failed, because it did not say what happens to a document typed the same day, before the night copy. After that correction all three passed.
- The new reader also saw a reading time later than the clock. The program now refuses one.
- What the program cannot see: all three cards had passed it. Only the reader found that a proof proved nothing. Step g is therefore not optional.
- Two sentences from the owner were followed as well, about a refusal message and about a delivery note without a project number. Both were already solved in production, one with two duplicate cards still open. Step c gives an answer there and no card.
- Not yet measured: time per request, and one card followed to "done" after its release.

## 2026-12-27, the quality score, the analysis of a new function and the builder's questions

- Failure that motivated it: in 14 days of build orders most new functions started with no options compared and no record of what the system already does; the owner asked that every request is first scored, questioned and given a kind, and that a function gets a business and a system analysis.
- Program: `python -m unittest tests.test_request_card`, 35 tests. New: a score of five points with each gap closed; at most five questions, the owner asked only about a function, a process or a priority; a new function refused without step, role, a counted scale, examples, the native way shown and two options; the size of the analysis counted from what changes; `ready` for a function only with five questions of a builder; `step` names where a request stands.
- Trial: five real December requests, recorded with their readers' verdicts in the organisation's own repository.
