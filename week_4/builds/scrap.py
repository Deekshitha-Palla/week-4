What's completely missing for Code Scout:
1 — agent.py with todo stop condition — the single most important new piece:
pythonif not message.tool_calls:
    todos = get_todos()
    pending = todos["counts"]["pending"] + todos["counts"]["in_progress"]
    if pending > 0:
        self.messages.append({
            "role": "user",
            "content": f"You still have {pending} incomplete todos. Keep working until the plan is verified."
        })
        continue
    return message.content or ""
2 — tools/files.py — ported from Week 3, but write_file and edit_file need the approval gate added. The rule from the assignment: every tool that writes or changes the repo goes through the same y/n flow. Right now your Week 3 file tools write silently.
3 — AGENTS.md for the target repo — needs Week 4 specific rules. Without this the model won't know the expected tool order or when to verify.
4 — A target repo — you haven't cloned one yet. The assignment is explicit: pick something like requests, flask, or httpie — small enough to run tests fast, large enough that reading the whole thing isn't an option. Then deliberately break a test (change a return value, delete a function body) so you have a known bug to fix.
5 — SYSTEM_PROMPT / BASE_PROMPT update — your Week 3 prompt says "You are a research assistant." Week 4 needs a coding-agent prompt that enforces the workflow shape from the worked example:
You are Code Scout, a coding agent. For every task:
1. Run the test suite first to confirm the failure
2. Call add_todos to make a plan before touching any files
3. Use grep and list_definitions before read_file — search first
4. Every file change requires human approval — explain why before proposing
5. Only mark a todo complete after running the verification command and seeing exit_code 0
Never claim a fix works without an exit code to back it up.

The build order from here:
Step 1 — fix the three bugs in builds 1-3 (30 min)
Step 2 — create week_4/project/ structure, port tools/
Step 3 — add approval gate to write_file/edit_file
Step 4 — port agent.py from Week 3, add todo stop condition
Step 5 — write AGENTS.md
Step 6 — clone target repo, break a test deliberately
Step 7 — run end-to-end, observe approval prompt firing
Step 8 — SUBMISSION.md
Start with Step 1 — fix the three bugs and post the corrected builds. Then we assemble the project folder.


BASE_PROMPT = f"""You are Code Scout...
Your current session_id is {{session_id}}. Pass it to every todo tool call.
"""