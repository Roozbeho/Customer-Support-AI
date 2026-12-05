"""AST index and offline declarations for the repository's Python application."""

import ast
import json
import re
import sys
import tomllib
from pathlib import Path

METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFINITIONS = (*FUNCTIONS, ast.ClassDef)


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else ""
    return ""


def structural(node):
    if node is None:
        return None
    if any(
        isinstance(item, ast.Constant) and isinstance(item.value, (str, bytes))
        for item in ast.walk(node)
    ):
        from copy import deepcopy

        class HideLiterals(ast.NodeTransformer):
            def visit_Constant(self, value):
                if isinstance(value.value, (str, bytes)):
                    return ast.copy_location(ast.Constant("redacted"), value)
                return value

        node = HideLiterals().visit(deepcopy(node))
    return ast.unparse(node)[:240]


def literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ""


def walk_scope(nodes):
    for node in nodes:
        yield node
        if not isinstance(node, DEFINITIONS):
            yield from walk_scope(ast.iter_child_nodes(node))


def digest_shape(node):
    if not isinstance(node, FUNCTIONS):
        return None
    count = sum(1 for _ in ast.walk(node))
    if count < 90:
        return None
    from hashlib import sha256

    normalized = [type(item).__name__ for statement in node.body for item in ast.walk(statement)]
    return sha256(" ".join(normalized).encode()).hexdigest()


def scans(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"), filename=path)
    branches_at = {}

    def add_context(branch, nodes, label):
        for current in walk_scope(nodes):
            branches_at.setdefault(id(current), []).append((branch.lineno, label))

    for statement in ast.walk(tree):
        if isinstance(statement, ast.If):
            add_context(statement, statement.body, "condition true")
            add_context(statement, statement.orelse, "condition false")

    def enclosing(node):
        scopes = branches_at.get(id(node), [])
        return max(scopes, key=lambda x: x[0], default=(None, None))

    prefixes = {}
    hidden = set()
    definitions, usages, routes, branches = [], [], [], []
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            if dotted(node.value.func).endswith("APIRouter"):
                for target in node.targets:
                    if any(
                        k.arg == "include_in_schema"
                        and isinstance(k.value, ast.Constant)
                        and k.value.value is False
                        for k in node.value.keywords
                    ):
                        hidden.add(dotted(target))
                    prefixes[dotted(target)] = next(
                        (literal(k.value) for k in node.value.keywords if k.arg == "prefix"), ""
                    )

    def scope(body, owner=""):
        for node in walk_scope(body):
            if isinstance(node, DEFINITIONS):
                name = ".".join(filter(None, (owner, node.name)))
                params = []
                fields = []
                if isinstance(node, FUNCTIONS):
                    params = [
                        {"name": a.arg, "type": structural(a.annotation)}
                        for a in (
                            *node.args.posonlyargs,
                            *node.args.args,
                            *node.args.kwonlyargs,
                            *filter(None, (node.args.vararg, node.args.kwarg)),
                        )
                    ]
                else:
                    fields = [
                        {"name": dotted(child.target), "type": structural(child.annotation)}
                        for child in node.body
                        if isinstance(child, ast.AnnAssign)
                    ]
                returns = structural(node.returns) if isinstance(node, FUNCTIONS) else None
                labels = [
                    dotted(d.func if isinstance(d, ast.Call) else d) for d in node.decorator_list
                ]
                definitions.append(
                    dict(
                        name=name,
                        short=node.name,
                        owner=owner,
                        line=node.lineno,
                        end=node.end_lineno,
                        params=params,
                        returns=returns,
                        fields=fields,
                        bases=[dotted(b) for b in getattr(node, "bases", [])],
                        labels=labels,
                        shape=digest_shape(node),
                        type="class" if isinstance(node, ast.ClassDef) else "function",
                    )
                )
                for d in node.decorator_list:
                    if (
                        not isinstance(d, ast.Call)
                        or not d.args
                        or not isinstance(d.args[0], ast.Constant)
                        or not isinstance(d.args[0].value, str)
                    ):
                        continue
                    target = dotted(d.func).split(".")
                    if (
                        len(target) == 2
                        and target[1] in METHODS
                        and (target[0] in prefixes or target[0] == "app")
                    ):
                        prefix = prefixes.get(target[0], "")
                        route = literal(d.args[0])
                        if route == "" and prefix or re.fullmatch(r"/[\w/{}.:\-]*", route):
                            routes.append(
                                dict(
                                    name=name,
                                    method=target[1].upper(),
                                    path=prefix + route,
                                    line=d.lineno,
                                    hidden=target[0] in hidden
                                    or any(
                                        kw.arg == "include_in_schema"
                                        and isinstance(kw.value, ast.Constant)
                                        and kw.value.value is False
                                        for kw in d.keywords
                                    ),
                                )
                            )
                if isinstance(node, FUNCTIONS):
                    scope(ast.iter_child_nodes(node), name)
                else:
                    scope(node.body, name)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    base = (
                        "." * node.level + (node.module or "")
                        if isinstance(node, ast.ImportFrom)
                        else ""
                    )
                    usages.append(
                        dict(
                            kind="import",
                            owner=owner,
                            ref=alias.name,
                            base=base,
                            fromImport=isinstance(node, ast.ImportFrom),
                            alias=alias.asname
                            or (
                                alias.name
                                if isinstance(node, ast.ImportFrom)
                                else alias.name.split(".")[0]
                            ),
                            line=node.lineno,
                        )
                    )
            elif isinstance(node, ast.Call):
                ref = dotted(node.func)
                if ref:
                    usages.append(dict(kind="call", owner=owner, ref=ref, line=node.lineno))
                if ref.endswith(("execute", "proxy", "publish")) and not ref.endswith("op.execute"):
                    branches.append(
                        dict(
                            kind="operation",
                            owner=owner,
                            line=node.lineno,
                            label=ref,
                            context=enclosing(node),
                        )
                    )
                for arg in node.args:
                    val = literal(arg)
                    if (
                        ref.endswith(".require") and re.fullmatch(r"[a-z_]{2,40}", val)
                    ) or re.fullmatch(
                        r"(manager|reviewer|auditor|agent|admin|ingest|support_[a-z_]+)", val
                    ):
                        usages.append(dict(kind="role", owner=owner, ref=val, line=node.lineno))
            elif isinstance(node, (ast.Name, ast.Attribute)) and isinstance(node.ctx, ast.Load):
                ref = dotted(node)
                if ref:
                    usages.append(dict(kind="reference", owner=owner, ref=ref, line=node.lineno))
            elif isinstance(node, (ast.If, ast.Match, ast.Raise, ast.ExceptHandler)):
                kind = type(node).__name__
                term = (
                    getattr(node, "test", None)
                    or getattr(node, "exc", None)
                    or getattr(node, "type", None)
                )
                branches.append(
                    dict(
                        kind=kind,
                        owner=owner,
                        line=node.lineno,
                        label=structural(term) or kind,
                        context=enclosing(node),
                    )
                )

    scope(tree.body)
    return dict(definitions=definitions, usages=usages, routes=routes, branches=branches)


def reflection():
    """Instantiate declarations only. Never enter FastAPI lifespan or run migration functions."""
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateIndex, ForeignKeyConstraint, UniqueConstraint

    from support_ai.api import create_app
    from support_ai.persistence.schema_v1 import metadata
    from support_ai.settings import Settings

    def safe_default(value):
        if value is None:
            return None
        raw = str(value.arg if hasattr(value, "arg") else value)
        return (
            raw
            if re.fullmatch(
                r"(?:-?\d+(?:\.\d+)?|true|false|CURRENT_TIMESTAMP|gen_random_uuid\(\)|'\{\}'::jsonb|ticket_number)",
                raw,
                re.IGNORECASE,
            )
            else "[expression redacted]"
        )

    dialect = postgresql.dialect()
    tables = {}
    for table in sorted(metadata.tables.values(), key=lambda t: t.name):
        unique = [
            list(c.columns.keys()) for c in table.constraints if isinstance(c, UniqueConstraint)
        ]
        indexes = sorted(table.indexes, key=lambda i: i.name or "")
        tables[table.name] = {
            "columns": [
                {
                    "name": c.name,
                    "type": c.type.compile(dialect=dialect),
                    "primary": c.primary_key,
                    "nullable": c.nullable,
                    "unique": c.unique is True,
                    "default": safe_default(c.server_default),
                    "references": sorted(f.target_fullname for f in c.foreign_keys),
                }
                for c in table.columns
            ],
            "primary": list(table.primary_key.columns.keys()),
            "unique": sorted(unique),
            "indexes": [
                {
                    "name": i.name,
                    "columns": list(i.columns.keys()),
                    "unique": i.unique,
                    "partial": " WHERE " in str(CreateIndex(i).compile(dialect=dialect)).upper(),
                }
                for i in indexes
            ],
            "foreignKeys": sorted(
                [
                    {
                        "columns": list(f.column_keys),
                        "targets": [e.target_fullname for e in f.elements],
                        "onDelete": f.ondelete,
                    }
                    for f in table.constraints
                    if isinstance(f, ForeignKeyConstraint)
                ],
                key=lambda f: f["columns"],
            ),
        }
    spec = create_app(Settings(_env_file=None)).openapi()

    def scrub(value):
        if isinstance(value, dict):
            return {
                k: scrub(v)
                for k, v in value.items()
                if k
                not in {"example", "examples", "default", "description", "servers", "externalDocs"}
            }
        if isinstance(value, list):
            return [scrub(v) for v in value]
        return value

    return {
        "tables": tables,
        "paths": scrub(spec["paths"]),
        "schemas": scrub(spec["components"]["schemas"]),
    }


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "scan":
        output = {}
        for file in json.load(sys.stdin):
            try:
                output[file] = scans(file)
            except (SyntaxError, UnicodeError, OSError):
                output[file] = {"error": "Source could not be parsed."}
    elif action == "metadata":
        output = reflection()
    else:
        with open("pyproject.toml", "rb") as manifest:
            output = tomllib.load(manifest)["project"]["dependencies"]
    print(json.dumps(output, ensure_ascii=False))
