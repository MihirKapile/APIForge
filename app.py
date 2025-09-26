import re
import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

from agents import api_agent
from dynamic_routes import add_virtual_endpoint, execute_virtual, generated_endpoints
import ast
import json
import shutil

load_dotenv()

app = Flask(__name__)
CORS(app)

@app.route("/generate_api", methods=["POST"])
def generate_api():
    data = request.get_json()
    user_prompt = data.get("prompt", "")

    # Ask LLM to generate a Flask API spec
    response = api_agent.run(user_prompt)
    raw_content = response.content.strip()

    # Remove stray code fences if the model disobeys
    cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", raw_content)
    cleaned = re.sub(r"```$", "", cleaned)

    try:
        api_spec = eval(cleaned)  # must be a dict
        add_virtual_endpoint(api_spec["route"], api_spec["methods"], api_spec["code"])
        return jsonify({"status": "success", "endpoint": api_spec})
    except Exception as e:
        return jsonify({"error": str(e), "raw": raw_content}), 500


@app.route("/generate_project", methods=["POST"])
def generate_project():
    """Ask the agent to generate a complete backend project.

    POST JSON: { "prompt": "...", "approve": false }
    If approve is true, write files to disk under generated_projects/<project_name>/
    Returns a preview of the file tree and write status.
    """
    data = request.get_json() or {}
    prompt = data.get("prompt", "")
    approve = bool(data.get("approve", False))

    # allow template override from query/body
    template_name = data.get("template") or request.args.get("template")

    response = api_agent.run(prompt)
    raw = response.content.strip()

    # remove code fences if present
    cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
    cleaned = re.sub(r"```$", "", cleaned)

    def parse_spec(text):
        # Try literal_eval (Python literal dict)
        try:
            return ast.literal_eval(text)
        except Exception:
            pass
        # Try JSON
        try:
            return json.loads(text)
        except Exception:
            pass
        # Fallback: extract first {...} block and try again
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            snippet = m.group(0)
            try:
                return ast.literal_eval(snippet)
            except Exception:
                try:
                    return json.loads(snippet)
                except Exception:
                    pass
        raise ValueError("Could not parse spec")

    try:
        spec = parse_spec(cleaned)
    except Exception:
        return jsonify({"error": "Failed to parse project spec; ensure the agent returns a Python literal dict or JSON.", "raw": raw}), 400

    # Basic validation
    if not isinstance(spec, dict):
        return jsonify({"error": "Spec is not a dict"}), 400

    project_name = spec.get("project_name")
    files = spec.get("files")
    if not project_name or not isinstance(project_name, str):
        return jsonify({"error": "Missing project_name"}), 400
    if not isinstance(files, dict):
        return jsonify({"error": "Missing or invalid files mapping"}), 400

    # Validate file paths (no absolute paths, no parent traversal)
    invalid_paths = [p for p in files.keys() if os.path.isabs(p) or ".." in p.replace("\\", "/")]
    if invalid_paths:
        return jsonify({"error": "Spec contains invalid file paths", "paths": invalid_paths}), 400

    preview = {"project_name": project_name, "files": list(files.keys())}

    if not approve:
        return jsonify({"status": "preview", "preview": preview, "raw": raw})

    # write files to generated_projects/<project_name>/
    base_dir = os.path.join(os.getcwd(), "generated_projects", project_name)
    # If a template was requested, copy it first
    if template_name:
        template_dir = os.path.join(os.getcwd(), "templates", template_name)
        if not os.path.isdir(template_dir):
            return jsonify({"error": "Unknown template", "template": template_name}), 400
        # remove existing dir if present to ensure fresh copy
        if os.path.exists(base_dir):
            shutil.rmtree(base_dir)
        shutil.copytree(template_dir, base_dir)
    else:
        os.makedirs(base_dir, exist_ok=True)

    try:
        # Write/override with agent-provided files
        for rel_path, content in files.items():
            target_path = os.path.normpath(os.path.join(base_dir, rel_path))
            # ensure target_path is inside base_dir
            if not os.path.abspath(target_path).startswith(os.path.abspath(base_dir)):
                return jsonify({"error": "Attempted path escape detected", "file": rel_path}), 400
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(content)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({"status": "written", "project": preview, "template_used": template_name})


@app.route('/list_templates', methods=['GET'])
def list_templates():
    templates_dir = os.path.join(os.getcwd(), 'templates')
    if not os.path.isdir(templates_dir):
        return jsonify([])
    items = [name for name in os.listdir(templates_dir) if os.path.isdir(os.path.join(templates_dir, name))]
    return jsonify(items)

@app.route("/list_apis", methods=["GET"])
def list_apis():
    return jsonify(generated_endpoints)

@app.route("/dynamic/<path:subpath>", methods=["GET", "POST"])
def dynamic_handler(subpath):
    route = "/" + subpath
    return execute_virtual(route)

if __name__ == "__main__":
    app.run(port=5000, debug=True)
import re
import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

from agents import api_agent
from dynamic_routes import add_virtual_endpoint, execute_virtual, generated_endpoints

load_dotenv()

app = Flask(__name__)
CORS(app)

@app.route("/generate_api", methods=["POST"])
def generate_api():
    data = request.get_json()
    user_prompt = data.get("prompt", "")

    # Ask LLM to generate a Flask API spec
    response = api_agent.run(user_prompt)
    raw_content = response.content.strip()

    # Remove stray code fences if the model disobeys
    cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", raw_content)
    cleaned = re.sub(r"```$", "", cleaned)

    try:
        api_spec = eval(cleaned)  # must be a dict
        add_virtual_endpoint(api_spec["route"], api_spec["methods"], api_spec["code"])
        return jsonify({"status": "success", "endpoint": api_spec})
    except Exception as e:
        return jsonify({"error": str(e), "raw": raw_content}), 500

@app.route("/list_apis", methods=["GET"])
def list_apis():
    return jsonify(generated_endpoints)

@app.route("/dynamic/<path:subpath>", methods=["GET", "POST"])
def dynamic_handler(subpath):
    route = "/" + subpath
    return execute_virtual(route)

if __name__ == "__main__":
    app.run(port=5000, debug=True)