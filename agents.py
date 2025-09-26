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
