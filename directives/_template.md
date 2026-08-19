# Directive: <name>

> Copy this file to start a new directive. Keep the section headings — they are
> what makes a directive readable at a glance when the agent is mid-task.

## Goal

One or two sentences. What outcome does a successful run produce, and for whom?

## Inputs

| Input | Required | Notes |
|---|---|---|
| `example_id` | yes | Where it comes from, what a valid value looks like |

## Tools

Scripts in `execution/` to use, in order. Check these exist before writing
anything new.

1. `execution/<script>.py --flag <value>` — what this step accomplishes

## Steps

1. …
2. …
3. …

## Output

Where the deliverable lands. Cloud deliverables (Sheet, Slides, email) get a
link or address; intermediates go under `.tmp/` and are disposable.

## Edge cases

- **<condition>** — what to do instead.
- **<condition>** — what to do instead.

## Learnings

Append here as you run this: API limits, rate limits, timing expectations,
error messages worth recognizing. Date each entry.
