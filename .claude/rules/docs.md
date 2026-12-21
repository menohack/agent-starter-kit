---
paths:
  - "**/*.md"
---

# Writing docs

- Lead with what the reader needs: what it is, how it works, how it fails, where to look.
- Each fact once. Link instead of repeating.
- Describe how things work today. History, incidents and "we changed X" go in commit messages.
- One sentence of why per rule: enough that nobody deletes it as pointless.
- Name things exactly as the code spells them: paths, task names, statuses.
- Point at code by path and symbol, never by line number.
- Diagrams are mermaid. Open with a `%%` comment saying what it shows, use real names as node ids, and keep to about 12 nodes.
- When a doc replaces an older one, delete the old one in the same change.
- A file over its budget in `tools/verify/gates.json` gets split, not a bigger budget.
