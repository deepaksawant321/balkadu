"""Export the API contract.

Writes docs/03-architecture/openapi.json (machine-readable contract) and regenerates
docs/03-architecture/API_SPECIFICATION.md (human-readable endpoint catalogue).
Run from backend/:  uv run python scripts/export_openapi.py [--check]

--check exits non-zero if the committed files differ from the code (for CI).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from balkadu.main import create_app
from balkadu.platform.config import Settings

OUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "03-architecture"

HEADER = """# BALKADU · API Specification

**Generated** from the FastAPI application by `backend/scripts/export_openapi.py`. Do not edit by hand;
change the code and regenerate. The machine-readable contract is [openapi.json](openapi.json).

## Conventions
- Base path `/api/v1`. JSON bodies use **camelCase**. Unknown fields are rejected (422).
- Errors are `application/problem+json`: `{type, title, status, code, detail, requestId, …}`. Clients key
  messages on `code`; `detail` is English fallback text. Validation errors never echo submitted values.
- **Auth:** session cookie `__Host-bk_session` (HttpOnly, Secure, SameSite=Lax). Every POST/PUT/PATCH/DELETE
  made with a session cookie must send `X-CSRF-Token` equal to the `__Host-bk_csrf` cookie, and a same-origin
  `Origin` when present.
- **Access levels** used below: *public* · *any session* (adult, parent, learner PIN/teen) · *account*
  (adult/parent, not in child mode) · *staff* (staff role; admin API disabled unless `BALKADU_ADMIN_API_ENABLED`).
- Rate-limit and lockout responses are 429 with `Retry-After`.

"""


def _dependency_calls() -> dict[tuple[str, str], set[str]]:
    """Map (METHOD, path) -> names of every dependency callable in the route's tree."""
    from fastapi.routing import APIRoute

    from balkadu.modules.content import api as content_api
    from balkadu.modules.family import api as family_api
    from balkadu.modules.identity import api as identity_api

    def walk(dep, acc: set[str]) -> None:  # type: ignore[no-untyped-def]
        for sub in dep.dependencies:
            if sub.call is not None:
                acc.add(getattr(sub.call, "__qualname__", repr(sub.call)))
            walk(sub, acc)

    out: dict[tuple[str, str], set[str]] = {}
    for router in (identity_api.router, family_api.router, content_api.router, content_api.admin):
        for route in router.routes:
            if isinstance(route, APIRoute):
                names: set[str] = set()
                walk(route.dependant, names)
                for m in route.methods:
                    out[(m, route.path)] = names
    return out


_DEPS: dict[tuple[str, str], set[str]] = {}


def access_for(method: str, path: str) -> str:
    if not _DEPS:
        _DEPS.update(_dependency_calls())
    names = _DEPS.get((method, path), set())
    if any(n.startswith("require_staff") for n in names):
        return "staff"
    if "require_account" in names:
        return "account"
    if "require_auth" in names:
        return "any session"
    return "public"


def schema_ref(content: dict | None) -> str:
    if not content:
        return "—"
    media = content.get("application/json", {}).get("schema", {})
    if "$ref" in media:
        return f"`{media['$ref'].rsplit('/', 1)[-1]}`"
    if media.get("type") == "array" and "$ref" in media.get("items", {}):
        return f"`{media['items']['$ref'].rsplit('/', 1)[-1]}[]`"
    return "JSON"


def render(spec: dict) -> str:
    lines = [HEADER, "## Endpoints\n"]
    by_tag: dict[str, list[tuple[str, str, dict]]] = {}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            tag = (op.get("tags") or ["other"])[0]
            by_tag.setdefault(tag, []).append((method.upper(), path, op))
    for tag in sorted(by_tag):
        lines.append(f"### {tag}\n")
        lines.append("| Method | Path | Request | Success | Access |")
        lines.append("|---|---|---|---|---|")
        for method, path, op in sorted(by_tag[tag], key=lambda t: (t[1], t[0])):
            req = schema_ref(op.get("requestBody", {}).get("content"))
            ok = next((c for c in op.get("responses", {}) if c.startswith("2")), "200")
            resp = schema_ref(op["responses"].get(ok, {}).get("content"))
            lines.append(f"| {method} | `{path}` | {req} | {ok} {resp} | {access_for(method, path)} |")
        lines.append("")
    lines.append("## Schemas\n")
    for name, schema in sorted(spec.get("components", {}).get("schemas", {}).items()):
        if name.startswith(("HTTPValidationError", "ValidationError")):
            continue
        props = schema.get("properties", {})
        required = set(schema.get("required", []))
        fields = ", ".join(f"`{k}`{'' if k in required else '?'}" for k in props) or "—"
        lines.append(f"- **{name}**: {fields}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    check = "--check" in sys.argv
    app = create_app(Settings(env="test"))
    spec = app.openapi()
    spec_text = json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    md_text = render(spec)
    targets = {OUT_DIR / "openapi.json": spec_text, OUT_DIR / "API_SPECIFICATION.md": md_text}
    if check:
        stale = [p.name for p, t in targets.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        if stale:
            print("API contract is out of date:", ", ".join(stale), "- run scripts/export_openapi.py")
            return 1
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for path, text in targets.items():
        path.write_text(text, encoding="utf-8")
        print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
