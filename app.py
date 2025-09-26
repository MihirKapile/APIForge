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

    # Always attempt to have the formatter_agent clean up messy raw output into a strict files map
    formatted_files = None
    formatted_json_raw = None
    try:
        from agents import formatter_agent
        fmt_resp = formatter_agent.run(raw)
        formatted_json_raw = fmt_resp.content.strip()
        # Remove code fences if the formatter accidentally wrapped its JSON in triple backticks
        formatted_json_clean = re.sub(r"^```[a-zA-Z]*\n?", "", formatted_json_raw)
        formatted_json_clean = re.sub(r"```$", "", formatted_json_clean)
        try:
            fmt_json = json.loads(formatted_json_clean)
            formatted_files = fmt_json.get("files") if isinstance(fmt_json, dict) else None
            # keep the cleaned JSON string for logging/audit
            formatted_json_raw = formatted_json_clean
        except Exception:
            formatted_files = None
    except Exception:
        formatted_files = None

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
        # If top-level parsing failed, but formatter produced files mapping, create a minimal spec using those files
        if formatted_files:
            spec = {"project_name": "unnamed_project", "files": formatted_files}
        else:
            return jsonify({"error": "Failed to parse project spec; ensure the agent returns a Python literal dict or JSON.", "raw": raw, "formatted": formatted_json_raw}), 400

    # If we have formatted files, merge them into spec (formatted wins)
    if formatted_files:
        if not isinstance(spec, dict):
            spec = {"project_name": spec.get("project_name", "unnamed_project") if isinstance(spec, dict) else "unnamed_project"}
        spec_files = spec.get("files") or {}
        # formatted files override parsed spec files
        merged = {**spec_files, **formatted_files}
        spec["files"] = merged

    # Basic validation
    if not isinstance(spec, dict):
        return jsonify({"error": "Spec is not a dict"}), 400

    project_name = spec.get("project_name")
    files = spec.get("files")
    # If the formatter produced a files mapping, prefer it as the definitive files map
    if formatted_files and isinstance(formatted_files, dict):
        files = formatted_files
    if not project_name or not isinstance(project_name, str):
        project_name = spec.get("project_name") or project_name or "unnamed_project"
    if not isinstance(files, dict):
        return jsonify({"error": "Missing or invalid files mapping"}), 400

    # Validate file paths (no absolute paths, no parent traversal)
    invalid_paths = [p for p in files.keys() if os.path.isabs(p) or ".." in p.replace("\\", "/")]
    if invalid_paths:
        return jsonify({"error": "Spec contains invalid file paths", "paths": invalid_paths}), 400

    preview = {"project_name": project_name, "files": list(files.keys()), "files_map": files}

    # Minimal preview response: only file list and files mapping
    if not approve:
        return jsonify({"status": "preview", "preview": {"files": list(files.keys())}, "files": files})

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

    # Return the written project info plus the files mapping and formatter outputs for auditing
    return jsonify({"status": "written", "project": {"files": list(files.keys())}, "files": files, "template_used": template_name})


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