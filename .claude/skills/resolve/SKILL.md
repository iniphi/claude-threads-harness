---
name: resolve
description: End an orchestrated thread. Checks every ask in the brief against evidence, files what is left, and gives the orchestrator one report it can act on without opening the thread. Use when the job in the brief is finished or blocked. Session threads end with /close instead.
---

# Resolve an orchestrated thread

The orchestrator sees your report and nothing else. It should be able to act on it without opening
this thread.

1. **List every ask** in the brief, and any added later. Check each against its evidence (a merged or
   open pull request, a file, a test run) and mark it DONE, OPEN or FAILED. "I ran the command" is not
   evidence; what the target shows is.

2. **File what is left.** Work for another repository is a handoff. Friction should be on the board
   already: record any you missed. Do both with `tools/board.py`, as `contracts/` describes.

3. **Leave `STATE.md` alone**, unless updating it was your job. Put the change you want in the report.

4. **End with this report** as your last message:

   ```markdown
   ## Thread report
   **Result**: DONE | PARTLY DONE | BLOCKED, in one sentence.
   **Evidence**: the pull request, commit, file or test counts that prove it.
   **Left open**: each item and why. "Nothing" if nothing.
   **State change**: the sentence STATE.md should now say. "None" if none.
   **Filed**: handoff and friction issue numbers. "None" if none.
   **Needs the owner**: a decision only they can make, with the options. "Nothing" if nothing.
   ```
