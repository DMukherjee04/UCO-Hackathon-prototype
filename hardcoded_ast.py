import os
import ast
import sys
import esprima

# ---------------------------
# PYTHON LOGIC (AST)
# ---------------------------

def py_extract_value(node):
    try:
        return ast.unparse(node)
    except Exception:
        return str(node)

def py_is_valid_constant(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return True
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return len(node.elts) > 0
    if isinstance(node, ast.Dict):
        return len(node.keys) > 0
    return False

def py_get_target_names(target):
    names = []
    if isinstance(target, ast.Name):
        names.append(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            names.extend(py_get_target_names(elt))
    return names

def scan_python_file(filepath):
    results = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=filepath)

        for node in ast.walk(tree):
            # Standard assignment: x = 1
            if isinstance(node, ast.Assign):
                if py_is_valid_constant(node.value):
                    val = py_extract_value(node.value)
                    for target in node.targets:
                        for name in py_get_target_names(target):
                            results.append(f"[PY-CONST] {filepath}:{node.lineno} → {name} = {val}")

            # Type annotated assignment: x: int = 1
            elif isinstance(node, ast.AnnAssign):
                if node.value and py_is_valid_constant(node.value):
                    val = py_extract_value(node.value)
                    for name in py_get_target_names(node.target):
                        results.append(f"[PY-CONST] {filepath}:{node.lineno} → {name} = {val}")
    except Exception as e:
        results.append(f"[PY-ERROR] {filepath}: {e}")
    return results

# ---------------------------
# JAVASCRIPT LOGIC (ESPRIMA)
# ---------------------------

def scan_javascript_file(file_path):
    results = []
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            code = f.read()

        lines = code.splitlines()
        tree = esprima.parseScript(code, loc=True)

        def get_full_text(start, end):
            return "\n".join(lines[start - 1:end])

        def visit(node):
            if isinstance(node, list):
                for n in node: visit(n)
                return
            if not hasattr(node, "type"):
                return

            # Variable declarations (let, const, var)
            if node.type == "VariableDeclaration":
                for decl in node.declarations:
                    if decl.init is not None:
                        start = decl.loc.start.line
                        end = decl.init.loc.end.line if decl.init.type == "ObjectExpression" else decl.loc.end.line
                        content = get_full_text(start, end)
                        results.append(f"[JS-ASSIGN] {file_path}:{start} → {content.strip()}")

            # Direct assignments (x = y)
            elif node.type == "AssignmentExpression":
                start = node.loc.start.line
                end = node.right.loc.end.line if node.right.type == "ObjectExpression" else node.loc.end.line
                content = get_full_text(start, end)
                results.append(f"[JS-ASSIGN] {file_path}:{start} → {content.strip()}")

            for attr in dir(node):
                if not attr.startswith("_"):
                    val = getattr(node, attr)
                    if isinstance(val, (list, object)):
                        visit(val)

        visit(tree)
    except Exception:
        pass # Silently skip JS parse errors as per original logic
    return results

# ---------------------------
# ORCHESTRATOR
# ---------------------------

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 merged_scanner.py <directory> [output_file]")
        sys.exit(1)

    root_dir = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    all_results = []

    print(f"🔍 Scanning directory: {root_dir}...")

    for root, _, files in os.walk(root_dir):
        for file in files:
            path = os.path.join(root, file)
            
            if file.endswith(".py"):
                all_results.extend(scan_python_file(path))
            elif file.endswith(".js"):
                all_results.extend(scan_javascript_file(path))

    # Output Handling
    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            for r in all_results:
                f.write(r + "\n")
        print(f"✅ Results saved to {output_file}")
    else:
        if not all_results:
            print("✅ No assignments found.")
        for r in all_results:
            print(r)

if __name__ == "__main__":
    main()