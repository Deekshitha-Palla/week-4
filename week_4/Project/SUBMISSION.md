# Week 4 Submission — Code Scout

## What I built

> Code Scout is a CLI coding agent that takes a natural language task about a codebase it has never seen, explores the repo using grep and AST tools, makes a plan with a todo list, proposes fixes with a human approval gate, and verifies the fix by actually running the test suite. It's basically Week 3's Research Desk but pointed at code instead of the web — same Agent class hierarchy, same session persistence, but completely new tools: run_command, grep, list_definitions, and add_todos/get_todos/mark_todo.
>
> The biggest design shift from Week 3 is the stop condition. The agent doesn't stop just because the model stopped calling tools — it stops when every todo item is marked complete with verified evidence. No exit code, no done.

### Target repo

>I used psf/requests — the Python HTTP library. It's large enough that you can't just read the whole thing (635 tests, multiple modules), has a real test suite, and it turned out to have a genuine pre-existing Windows bug that was perfect for this.
>
>I picked requests specifically because it's something I've actually used in my own projects (stock price prediction, the web tools in Week 2), so I had some familiarity with what it does even if I'd never read the source.

### The bug I investigated

> When you clone the requests repo on Windows, git doesn't handle symlinks the way it does on Linux. tests/certs/valid/ca is supposed to be a symlink pointing to ../expired/ca, but on Windows it gets cloned as a plain 13-byte text file containing the string ../expired/ca. So when the test tries to pass tests/certs/valid/ca/ca.crt as a TLS certificate bundle, the path doesn't exist — it's trying to treat a file as a directory.

### The failing test was:

> tests/test_requests.py::TestPreparingURLs::test_different_connection_pool_for_tls_settings_verify_bundle_unexpired_cert
>OSError: Could not find a suitable TLS CA certificate bundle, invalid path: tests/certs/valid/ca/ca.crt
>
> This wasn't a bug I introduced — it's a real Windows-specific issue in the repo itself. Which honestly made it a better test for the agent.

### Fix and verification

> Root cause: tests/certs/valid/ca is a 13-byte text file on Windows (a broken symlink) instead of a real directory containing ca.crt.

### Fix:

>Delete the broken symlink text file
>Create a real directory at tests/certs/valid/ca/
>Copy ca.crt from tests/certs/expired/ca/ into the new directory


### Verification:

>python -m pytest tests/test_requests.py::TestPreparingURLs::test_different_connection_pool_for_tls_settings_verify_bundle_unexpired_cert -xvs
>Result: 1 passed (exit code 0)

>The agent correctly identified the root cause through read_file on the ca path (saw the 13-byte content ../expired/ca), understood it was a broken symlink, and proposed the three fix commands. The approval gate fired on all three (del, mkdir, copy) because they were unclassified Windows commands.

### Approval gate example

>When the agent ran del target_repo\tests\certs\valid\ca, the approval prompt showed:

>APPROVAL REQUIRED
>━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
>Command : del target_repo\tests\certs\valid\ca
>Function : Unclassified command — purpose unknown, review carefully
>Working : ...week_4\project\target_repo
>━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

>I approved it because I'd already verified what tests/certs/valid/ca was (a broken 13-byte text file) and knew deleting it was the right first step. This is exactly the point of the gate — I had enough context to make an informed decision, and the agent didn't just silently delete things.

>The gate also correctly fired on mkdir and copy, which are write/create operations. Read-only commands like python -m pytest and grep ran immediately without asking.

>What worked well

>The tool hierarchy came together cleanly. grep + list_definitions before read_file is a genuinely better pattern than just reading files blindly — the agent used grep to find cert-related code in adapters.py, then used read_file with specific line ranges instead of dumping the whole file. That's exactly the search-first behavior the architecture was designed for.

>The todo stop condition worked as intended. The agent kept re-checking get_todos and nudging itself to keep working when pending items remained. Without this, it would have stopped after the first diagnostic run and called it done.

>Session persistence carried over from Week 3 with no changes needed — each run saves to .agent/sessions/ and the todo list ties to the session ID.

### What I'd improve

>Windows command confusion — the model was trained mostly on Linux examples so it kept generating Unix commands (ls, pwd, tail -20) that don't work on Windows. I had to add Windows-specific entries to READ_ONLY_PREFIXES and update AGENTS.md with a "you're on Windows" note. A production agent would detect the OS at startup and inject the right shell context automatically.

>Path convention bug — run_command defaults cwd=target_repo, so commands should use paths relative to target_repo/. But the agent kept prefixing paths with target_repo\ anyway, turning tests\certs\valid\ca into target_repo\target_repo\tests\certs\valid\ca. This caused the copy command to fail silently. I'd fix this by being more explicit in AGENTS.md and by adding a path normalization step in dispatch.

>Model limitations — on free-tier models (deepseek-v4-flash:free, llama-3.1-8b-instruct:free), the agent was good at exploration but weak at deciding "I have enough information, now act." It kept running inspection commands even after reading the broken 13-byte file, instead of moving straight to the fix. When I switched to gpt-4o-mini the action-taking improved significantly. The agent architecture is solid — the bottleneck was the model.

>Too many approval prompts — read-only Windows commands (dir, type, 2>nul redirects) kept triggering approval because they weren't in my allowlist. In a real agent you'd want a more complete allowlist and maybe a "remember this approval for the session" option so you're not re-approving the same safe commands repeatedly.

### Reflections

>The most useful insight from this week: the approval gate's value isn't in blocking things — it's in making you read what the agent is about to do before it happens. Half the time I approved things I didn't fully understand, which is the failure mode. The gate only works if you actually check the command against what you know about the repo state.

>Also: running Claude Code on the same task and comparing its approach was really illuminating. It went grep → read → fix in about 4 tool calls. My agent took 25+ iterations on the same task. The difference isn't architecture — it's model quality and prompt engineering. Mini-SWE-agent scores 74% on SWE-bench Verified in 100 lines of code. The framework really is just scaffolding; the prompt and tools are doing the work.