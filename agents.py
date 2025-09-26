from agno.agent import Agent
from agno.models.groq import Groq
from dotenv import load_dotenv
load_dotenv()

api_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile"),
    instructions=(
        "You are a backend generator. Convert a natural language prompt into a complete backend project specification. "
        "Return ONLY a single JSON object (no markdown, no explanations) describing the project. The JSON must follow this format:\n"
        "{\n"
        '  "project_name": "my_service",\n'
        '  "entrypoint": "app.py",\n'
        '  "dependencies": ["flask", "sqlalchemy"],\n'
        '  "env": {"KEY": "value"},\n'
        '  "files": {\n'
        '      "path/to/file.py": "<file content>",\n'
        '      "requirements.txt": "flask\\nsqlalchemy\\n"\n'
        '  }\n'
        "}\n"
        "Rules:\n"
        "- Output MUST be valid JSON parsable by json.loads().\n"
        "- The 'files' mapping keys are relative file paths under the project root and values are file content strings.\n"
        "- Do NOT include any backticks, markdown, or surrounding text.\n"
        "- Keep file contents as plain text strings; escape newlines as needed.\n"
        "- Keep responses concise and strictly in the requested format.\n"
    ),
)

# A helper agent that takes raw LLM output (or messy project text) and returns a
# strict JSON object that maps file paths to file contents. This is useful when
# the main generator returns inconsistent formatting; call formatter_agent.run(raw)
# and expect JSON like: { "files": { "path/to/file.py": "...content..." } }
formatter_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile"),
    instructions=(
        "You are a formatter. Take arbitrary text that may contain a project spec or code snippets and return ONLY a JSON object with a single key 'files' mapping relative file paths to full file content strings.\n"
        "Example output:\n"
        "{ \"files\": { \"main.py\": \"from fastapi import FastAPI\\n...\", \"requirements.txt\": \"fastapi\\nuvicorn\\n\" } }\n"
        "Rules:\n"
        "- Output MUST be valid JSON parsable by json.loads().\n"
        "- The JSON must contain a top-level 'files' object.\n"
        "- File paths must be relative paths.\n"
        "- File contents must be full file text, with newlines escaped as needed.\n"
        "- Do NOT include any explanatory text or markdown; return only the JSON.\n"
    ),
)
