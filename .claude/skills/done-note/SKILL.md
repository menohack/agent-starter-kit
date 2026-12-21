---
name: done-note
description: Use when handing work back - reporting a finished change, sending it to review, closing an issue, or handing a question to a person. Gives the required note format.
---

# Done-note

Every hand-off of finished work uses these headings, in this order. Write "none" rather than dropping one.

- **Symptom**: what was wrong or asked for, as the user or the system saw it.
- **Root cause**: why it happened. "Unknown" is allowed if you say what you ruled out.
- **Fix**: what changed, by commit.
- **Deploy**: what has to happen for the fix to be live (merge, deploy, rebuild, client update), and whether it has.
- **Verified**: the commands you ran and the real output that shows it works. Nothing you did not observe.
- **Limits**: what this does not cover, what you could not test, and which blind spots of the checks apply.
- **Follow-ups filed**: issues you opened for work you found and did not do, with their IDs.

Rules:
- Name only commits on the shared branch. Never present a local or pending commit as shipped.
- No unfilled placeholders such as `${X}` or `<TODO>`.
- Handing a question to a person: ask one specific question they can answer, and give your recommendation with its reason. Agents recommend; people decide.
- Don't keep an issue you can't act on now. Hand it to the person it waits on.
