---
name: start
description: Open a session thread. Marks this thread as the owner's, reads one repository's state, open handoffs and open pull requests, proposes two to four jobs sized for one sitting, and waits for the owner to pick. The owner types it as /start, optionally with a repository name from MAP.md.
disable-model-invocation: true
---

# Start a session

The owner is here and wants to work. Show them where things stand and let them choose.

1. **Mark the thread** as a session thread, so the hooks treat it as one:

   ```bash
   mkdir -p ~/.claude/state/threads && echo session > ~/.claude/state/threads/kind
   ```

2. **Settle the repository.** Use the name given with `/start`, else ask which line of `MAP.md`.
   Add it to this thread and clone it if it is not here, update it to the latest default branch, and
   read its `CLAUDE.md`.

3. **Read where things stand**, and only this:
   - `.threads/STATE.md`. If there is none, offer to create it from `templates/STATE.md`.
   - the newest file in `.threads/log/`
   - `python3 tools/board.py list --for <name>`, run from the threads repository
   - open pull requests: `gh api "repos/<owner>/<repository>/pulls?state=open"`

4. **Show the plan** in under 200 words:
   - **Last time**: one sentence.
   - **Waiting on you**: decisions or reviews only the owner can give.
   - **Pick one**: two to four jobs, each with what it produces and how you will both know it is done.

   If something could not be read, say so. Never show an unread list as an empty one.

5. **Wait for the pick.** Then write `.threads/log/YYYY-MM-DD-<short-title>.md` in the repository, with
   the goal and its done-test as the first lines, and begin. If the pick is a handoff, claim it first.
