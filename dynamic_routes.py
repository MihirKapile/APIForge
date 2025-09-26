from flask import jsonify

generated_endpoints = {}

def add_virtual_endpoint(route, methods, logic_code):
    """Store a virtual endpoint definition."""
    generated_endpoints[route] = {
        "methods": methods,
        "code": logic_code
    }


def execute_virtual(route):
    """Execute the handler code for a virtual endpoint."""
    spec = generated_endpoints.get(route)
    if not spec:
        return jsonify({"error": "Endpoint not found"}), 404
    
    try:
        local_scope = {}
        exec(spec["code"], {}, local_scope)
        if "handler" in local_scope:
            return jsonify(local_scope["handler"]())
        return jsonify({"error": "No handler function defined"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500