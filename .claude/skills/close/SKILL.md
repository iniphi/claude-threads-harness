---
name: close
description: Close a session thread. Checks the session's goals against evidence, rewrites the repository's STATE.md so the next thread starts from the truth, finishes the session log, settles the board, opens the pull request and reads everything back. The owner types it as /close.
disable-model-invocation: true
---

# Close a session

The next thread will know only what you write here. Leave it the truth.

1. **Check each goal against evidence.** For every goal in this session's log, find the proof: a commit,
   a file, a test run. Mark it DONE, OPEN or FAILED. Run the repository's tests if code changed, and
   give the counts.

2. **Settle what is open** with the owner, one question at a time: finish it now, leave it under Next,
   hand it to another repository, or drop it.

3. **Rewrite `.threads/STATE.md`** to what is true now, following `contracts/state.md`. Replace old
   statements instead of adding to them.

4. **Finish the log**: what changed, what was decided and why, what is left. Ten lines is plenty.

5. **Settle the board**: close the handoffs this session finished, with evidence, and open any it owes.

6. **Ship it.** Commit the named files, push this thread's branch and open a pull request (the command
   is in `docs/traps.md`, under Git and GitHub). Ask the
   owner whether to merge now. Until it is merged, the next thread still reads the old state: say so.

7. **Read everything back**: the pull request, `STATE.md` on the branch, each issue. Then finish with:

   > **Done**: ...
   > **Open**: ...
   > **Waiting on you**: ...
   > **Next time, start with**: ...
