"""
Research Desk — Week 3 Project
===============================
Class hierarchy:
  Agent       — brain: chat(), _run_loop(), dispatch(), sessions
  REPLAgent   — terminal REPL + one-shot CLI
  TUIAgent    — Textual UI (in tui.py)

Usage:
  python agent.py                              # REPLAgent.run()
  python agent.py "What is quantum computing?" # REPLAgent.run_once()
  python agent.py --tui                        # TUIAgent.run()
  python agent.py --session abc123 "continue"
"""
"""
Build 1: Session Store
========================
Save and resume conversations on disk. Load AGENTS.md into the system prompt.

Tasks:
  1. create_session() -> session_id
  2. save_session(session_id, messages, title?)
  3. load_session(session_id) -> {id, title, messages, ...}
  4. list_sessions() -> [{id, title, updated_at}, ...]
  5. build_system_prompt() -> base + AGENTS.md contents

Run twice: save a session in run 1, load it in run 2 and confirm messages restored.
"""

import json
import os
import uuid
import sys
from openai import OpenAI
from dotenv import load_dotenv
from datetime import datetime, timezone
from tools.files import TOOLS as FILE_TOOLS, TOOL_REGISTRY as FILE_REGISTRY
from tools.exec import TOOLS as EXEC_TOOLS, TOOL_REGISTRY as EXEC_REGISTRY
from tools.search import TOOLS as SEARCH_TOOLS, TOOL_REGISTRY as SEARCH_REGISTRY
from tools.plan import TOOLS as PLAN_TOOLS, TOOL_REGISTRY as PLAN_REGISTRY
from tools.plan import get_todos



load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)
MODEL = "gpt-4o-mini"
SESSIONS_DIR = ".agent/sessions"
AGENTS_PATHS = ("AGENTS.md", ".agent/AGENTS.md")
SUMMARY_MODEL = "meta-llama/llama-3.3-70b-instruct"
MAX_ITERATIONS=25
MAX_MESSAGES = 20
MAX_TOOL_RESULT_CHARS=1500
BASE_PROMPT = """You are Code Scout, a coding agent. For every task:
CRITICAL: This is a Windows system. Use Windows commands only:
- Use 'dir' not 'ls', 'type' not 'cat', no 'pwd', no 'tail', no 'head'
- Use backslashes for paths: tests\\certs\\valid\\ca
- pytest runs as: python -m pytest (not just pytest)
- Do not use 'cd /workspace' — the working directory is already set correctly
- Use 'python -m pytest tests\\test_requests.py' directly without cd
For every task:
- Identify the user's goal.
- Decide what evidence is necessary to accomplish that goal.
- Select the most appropriate tools.
- Continue investigating until the evidence is sufficient.
- Base the final answer or modification only on the collected evidence.
Important guidelines:
- Run the test suite first to confirm the failure
- Your current session_id is {{session_id}}. Pass it to every todo tool call.
- Call add_todos to make a plan before touching any files
- Use grep and list_definitions before read_file — search first
- Every file change requires human approval — explain why before proposing
- Only mark a todo complete after running the verification command and seeing exit_code 0
- Never claim a fix works without an exit code to back it up.
- Gather only the evidence needed to support your answer.
- Do not stop while important claims remain unsupported.
- Avoid unnecessary searching once the required evidence has been collected.
- For broad repository questions:First identify what evidence is needed.If the answer depends on implementation, inspect the relevant source files before answering.Prefer evidence over assumptions.
- Do NOT exhaustively search every subtopic — pick the most relevant angle
- Only read full papers if the user specifically needs deep detail
- If a query is very broad, give a representative overview rather than exhaustive coverage.
- Repository-first policy:
If the answer may depend on the current repository, verify it using repository evidence before answering. Otherwise, answer from general knowledge.
"""
# ----TOOL_REGISTRY
TOOLS = FILE_TOOLS + EXEC_TOOLS + SEARCH_TOOLS + PLAN_TOOLS
TOOL_REGISTRY = {**FILE_REGISTRY, **EXEC_REGISTRY, **SEARCH_REGISTRY, **PLAN_REGISTRY}


# ---Session calls------

def create_session() -> str:
    """Return a new 8-char hex session ID."""
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    # TODO: initiate a new, empty session with a unique ID
    session_id=uuid.uuid4().hex[:8]
    session={
        "session_id":session_id,
        "createdAt":datetime.now().isoformat(),
        "updatedAt":datetime.now().isoformat(),
        "status":"initialised",
        "title":"Untitled",
        "metadata":{
            "cwd":"",
            "version":"",
        },
        "history":[],
    }
    path=f".agent/sessions/{session_id}.json"
    with open(path, "w", encoding="utf-8") as f: 
        json.dump(session, f, indent=2)
    return session_id


def save_session(session_id: str, messages: list, title: str = "Untitled") -> None:
    """Write session JSON to .agent/sessions/{id}.json"""
    # TODO: implement
    path=f".agent/sessions/{session_id}.json"
    clean_messages = [
        m if isinstance(m, dict) else m.model_dump()
        for m in messages
    ]
    session={
        "session_id":session_id,
        "title":title,
        "history":clean_messages,
        "updatedAt":datetime.now().isoformat(),
        "status":"finished",
    }
    with open(path,"w",encoding="utf-8") as f:
        json.dump(session,f,indent=2)
        


def load_session(session_id: str) -> dict:
    """Load and return session dict including messages list."""
    # TODO: implement
    path=f".agent/sessions/{session_id}.json"
    if os.path.exists(path):
        with open(path,"r",encoding="utf-8") as f:
            return json.loads(f.read())
    else: return {"messages": []}


def list_sessions() -> list[dict]:
    """Return sessions sorted by updated_at descending."""
    # TODO: implement
    sessions = [] 
    for filename in os.listdir(SESSIONS_DIR): 
        if filename.endswith(".json"): 
            path = os.path.join(SESSIONS_DIR, filename) 
            with open(path, "r", encoding="utf-8") as f: 
                sessions.append(json.load(f)) 
    sessions.sort( key=lambda session: session["updatedAt"], reverse=True ) 
    return sessions

# -------------Agent loop----------------------------------------

class Agent:
    """Core agent: loop, tools, sessions. No UI."""

    def __init__(self, workspace: str = ".", session_id: str | None = None):
        self.workspace = os.path.abspath(workspace)
        # TODO: session_id, load messages
        if session_id is not None:
            self.session_id=session_id
            session=load_session(session_id)
            self.messages=session["history"]
            self.title = session.get("title", "Untitled")
        else:
            self.session_id=create_session()
            self.messages = [{"role": "system", "content": build_system_prompt().replace("{{session_id}}", self.session_id)}]
            self.title = "Untitled"
        pass


    def chat(self, user_message: str) -> str:
        # TODO: append user msg, _run_loop(), save session, return answer
        self.messages.append({"role":"user","content":user_message})
        answer=self._run_loop()
        if self.title == "Untitled":
            self.title = user_message[:50] + ("..." if len(user_message) > 50 else "")
        save_session(self.session_id,self.messages,title=self.title)
        return answer
    

    def run_once(self, prompt: str) -> str:
        return self.chat(prompt)
    

    def _compact_old_messages(self) -> None:
        if len(self.messages) <= MAX_MESSAGES:
            return
        system = self.messages[0]
        keep_recent = MAX_MESSAGES - 2
        old = self.messages[1:-keep_recent]
        recent = self.messages[-keep_recent:]
        if not old:
            return
        
        # advance past any orphaned tool messages at the start of recent
        while recent and (recent[0] if isinstance(recent[0], dict) else recent[0].model_dump()).get("role") == "tool":
            recent = recent[1:]
        
        try:
            old_text = "\n".join(f"{m.get('role','?')}: {str(m.get('content',''))[:300]}" for m in old if isinstance(m, dict))
            resp = client.chat.completions.create(
                model=SUMMARY_MODEL,
                messages=[{"role": "user", "content": f"Summarize this conversation in 2-3 sentences:\n\n{old_text}"}],
                max_tokens=150,
            )
            summary = resp.choices[0].message.content or "Earlier conversation occurred."
        except Exception:
            summary = "Earlier conversation occurred (summary unavailable)."
        
        compacted = {"role": "system", "content": f"[Earlier context summary]: {summary}"}
        self.messages = [system, compacted] + recent

    def _run_loop(self) -> str:
        # TODO: agent loop — call self.dispatch(), self._emit() on tool calls
        for i in range(MAX_ITERATIONS):
            self._compact_old_messages()
            response=client.chat.completions.create(
                model=MODEL,
                messages=self.messages,
                temperature=0.3,
                top_p=0.9,
                tools=TOOLS,
                max_tokens=512,
            )
            message=response.choices[0].message
            self.messages.append(message)
            if not message.tool_calls:
                todos = get_todos(self.session_id)
                pending = todos.get("counts", {}).get("pending", 0) + todos.get("counts", {}).get("in_progress", 0)
                if pending > 0:
                    self.messages.append({
                        "role":"system",
                        "content":"There are pending todos.Either continue working OR explain why they cannot be completed."
                    })
                    continue
                return message.content or ""
            for tool in message.tool_calls:
                self._emit("tool_call",name=tool.function.name)
                reply=self.dispatch(tool)
                # print(f"  [result] {reply[:200]}", file=sys.stderr)
                if len(reply) > MAX_TOOL_RESULT_CHARS:
                    reply = reply[:MAX_TOOL_RESULT_CHARS] + "\n\n[...truncated]"
                self.messages.append({"role":"tool","tool_call_id": tool.id,"content": reply})
        return "Hit iteration limit."
        

    def dispatch(self, tool_call) -> str:
        name=tool_call.function.name
        try:
            args=json.loads(tool_call.function.arguments)
            if name not in TOOL_REGISTRY:
                return f"Unknown tool:{name}"
            else:
                return json.dumps(TOOL_REGISTRY[name](**args))
        except Exception as e:
            return json.dumps(f"error:{e}")

    def _trim_messages(self) -> None:
        if len(self.messages) > MAX_MESSAGES:
            system = self.messages[0]
            recent = self.messages[-(MAX_MESSAGES - 1):]
            self.messages = [system] + recent

    def _emit(self, event: str, **data) -> None:
        """Override in REPLAgent/TUIAgent for tool logging."""
        pass

class REPLAgent(Agent):
    def run(self) -> None:
        print(f"Research Desk [{self.session_id}] — /quit to exit, /sessions to list, /resume <id> to switch")
        while True:
            try:
                user_input = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not user_input or user_input in ("/quit", "/exit"):
                break

            if user_input == "/sessions":
                sessions = list_sessions()
                for s in sessions:
                    marker = "→" if s["session_id"] == self.session_id else " "
                    print(f"{marker} {s['session_id']}  |  {s.get('title', 'Untitled')}  |  {s['updatedAt']}")
                print()
                continue

            if user_input.startswith("/resume "):
                new_id = user_input.split(" ", 1)[1].strip()
                session = load_session(new_id)
                if session.get("messages") == [] and not os.path.exists(f"{SESSIONS_DIR}/{new_id}.json"):
                    print(f"Session {new_id} not found.")
                    continue
                self.session_id = new_id
                self.messages = session["history"]
                print(f"Resumed session [{new_id}]")
                continue

            print(self.chat(user_input))
            print()

    def _emit(self, event: str, **data) -> None:
        if event == "tool_call":
            print(f"  [tool] {data.get('name')}", file=sys.stderr)

def build_system_prompt() -> str:
    final_prompt=BASE_PROMPT
    for p in AGENTS_PATHS:
        if os.path.exists(p):
            with open(p,"r",encoding="utf-8") as f:
                final_prompt+=f.read()
    return final_prompt


def main():
    args = sys.argv[1:]
    session_id = None
    
    if "--session" in args:
        idx = args.index("--session")
        session_id = args[idx + 1]
        args = args[:idx] + args[idx + 2:]
    
    # if "--tui" in args:
    #     args.remove("--tui")
    #     from tui import TUIAgent
    #     agent = TUIAgent(session_id=session_id)                   
    #     agent.run()
    #     return
    
    agent = REPLAgent(session_id=session_id)
    if args:
        print(agent.run_once(" ".join(args)))
        print(f"\n[session: {agent.session_id}]", file=sys.stderr)
        return
    agent.run()                        

if __name__ == "__main__":
    main()
    
