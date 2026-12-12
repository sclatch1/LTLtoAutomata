.agents/skills/exercise-to-test/SKILL.md

---
name: exercise-to-test
description: Turn a book exercise that the team solved by hand into a pytest test for the model checker. Use when adding a test based on an exercise from "Principles of Model Checking" (e.g. 2.10, 5.17, 5.18, 5.20).
---

# Turn a solved exercise into a test

Our hand-solved exercises are our best tests: the expected answer is already known.

## Steps
1. Ask for (or read) the exercise number, the input (formula, TS or model) and the
   hand-solved answer. Do not invent the expected answer yourself.
2. Put the test in the right file:
   - TS / program graph exercises -> `tests/test_model.py`
   - LTL, closure, elementary sets, GNBA -> `tests/test_ltl.py`
   - NBA, degeneralization, product -> `tests/test_automata.py`
   - full check (holds / violated) -> `tests/test_check.py`
3. Name the test after the exercise: `test_ex5_17_elementary_sets`.
4. Start the test with a short comment: the exercise number, what it checks, and
   the expected result in plain words.
5. Build the input with the shared structures from `mc/structures.py` only.
6. Prefer checking things that are easy to verify by hand:
   - counts (number of states, number of elementary sets)
   - yes/no results (holds / violated, accepted / rejected word)
   - small exact sets (initial states, one transition row)
7. For words, use lasso words: a prefix list and a loop list of letters,
   e.g. prefix `[{"a"}]`, loop `[set(), {"a"}]`.
8. Run `pytest -q` on the new test. Report clearly whether it passes.

## Rules
- Never change an expected value just to make a test pass. If the code disagrees with
  the hand solution, explain the difference and ask the team which one is wrong.
- Keep each test short and readable: it will also be shown in the presentation.