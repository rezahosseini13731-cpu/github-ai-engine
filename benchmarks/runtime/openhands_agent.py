"""Run one OpenHands SDK task inside the isolated candidate container."""
from __future__ import annotations
import os, sys
from pathlib import Path
from pydantic import SecretStr
from openhands.sdk import LLM, Agent, Conversation
from openhands.sdk.tool.spec import Tool
from openhands.tools.file_editor import FileEditorTool
from openhands.tools.terminal import TerminalTool

def main() -> None:
    task_path = Path(sys.argv[1] if len(sys.argv) > 1 else "/opt/benchmark/task.md")
    prompt = task_path.read_text(encoding="utf-8")
    api_key, base_url = os.environ.get("LLM_API_KEY"), os.environ.get("LLM_BASE_URL")
    if not api_key or not base_url:
        raise SystemExit("Benchmark model configuration is missing")
    llm = LLM(
        usage_id="benchmark-openhands",
        model=os.environ.get("LLM_MODEL", "openai/@cf/zai-org/glm-4.7-flash"),
        base_url=base_url,
        api_key=SecretStr(api_key),
    )
    agent = Agent(llm=llm, tools=[Tool(name=TerminalTool.name), Tool(name=FileEditorTool.name)])
    conversation = Conversation(agent=agent, workspace=os.getcwd())
    conversation.send_message(prompt)
    conversation.run()
    print("OPENHANDS_TASK_FINISHED")

if __name__ == "__main__":
    main()
