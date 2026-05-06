#!/usr/bin/env python3
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


BASE_URL = "https://mcp.zhangyue-inc.com/mcp"


def die(message: str, exit_code: int = 1) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(exit_code)


def info(message: str) -> None:
    print(f":: {message}", file=sys.stderr)


def _xdg_conf_dir() -> Path:
    """XDG-compliant config dir: $XDG_CONFIG_HOME/bigdata-skill or ~/.config/bigdata-skill"""
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "bigdata-skill"


def _legacy_conf_dirs() -> list:
    """Legacy bigdata-conf dirs (sibling to skill dir, or one level up)."""
    skill_dir = Path(__file__).resolve().parent
    repo_dir = skill_dir.parent
    return [repo_dir / "bigdata-conf", repo_dir.parent / "bigdata-conf"]


def _migrate_legacy(legacy_dir: Path, xdg_dir: Path) -> None:
    """Auto-migrate .api-key from legacy dir to XDG location."""
    legacy_key = legacy_dir / ".api-key"
    if not legacy_key.is_file():
        return
    xdg_dir.mkdir(parents=True, exist_ok=True)
    xdg_key = xdg_dir / ".api-key"
    if not xdg_key.exists():
        import shutil
        shutil.copy2(legacy_key, xdg_key)
        os.chmod(xdg_key, 0o600)
    legacy_key.unlink()
    # Remove legacy dir if empty
    try:
        legacy_dir.rmdir()
    except OSError:
        pass
    info(f"Migrated API key: {legacy_key} → {xdg_key}")


def resolve_conf_dir() -> Path:
    override = os.environ.get("BIGDATA_CONF_DIR")
    if override:
        return Path(override)

    xdg_dir = _xdg_conf_dir()
    if (xdg_dir / ".api-key").is_file():
        return xdg_dir

    # Check legacy locations and auto-migrate
    for legacy_dir in _legacy_conf_dirs():
        if (legacy_dir / ".api-key").is_file():
            _migrate_legacy(legacy_dir, xdg_dir)
            return xdg_dir

    return xdg_dir


CONF_DIR = resolve_conf_dir()
KEY_FILE = CONF_DIR / ".api-key"


def get_api_key() -> str:
    for env_name in ("BIGDATA_MCP_API_KEY", "MCP_API_KEY"):
        value = os.environ.get(env_name)
        if value:
            return value
    if KEY_FILE.is_file():
        return KEY_FILE.read_text(encoding="utf-8").strip()
    die(
        f"API Key not configured. Set BIGDATA_MCP_API_KEY / MCP_API_KEY, "
        f"or run: {Path(sys.argv[0]).name} setup <your-api-key>"
    )


class MCPClient:
    def __init__(self, api_key: str, base_url: str = BASE_URL) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.session_id = ""
        import ssl, urllib.request
        ctx = ssl._create_unverified_context()
        https_handler = urllib.request.HTTPSHandler(context=ctx)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), https_handler)

    def rpc(self, method: str, params=None, request_id: int = 1, retries=3):
        import time
        for attempt in range(1, retries + 1):
            result = self._rpc_one(method, params, request_id)
            if attempt < retries and self._should_retry(result):
                time.sleep(attempt)
                continue
            return result
        return result

    def _should_retry(self, result) -> bool:
        body = result.get("body", "")
        # 网络错误、body为空、或服务端限流都重试
        if not body or result.get("status") in (None, 0):
            return True
        for token in ("Throttling.User", "9990020002", "TooManyRequests", "ConnectionResetError", "10054", "WinError"):
            if token in body:
                return True
        return False

    def _rpc_one(self, method: str, params=None, request_id: int = 1):
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "X-API-Key": self.api_key,
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id

        request = urllib.request.Request(
            self.base_url,
            data=body,
            headers=headers,
            method="POST",
        )

        try:
            with self.opener.open(request, timeout=120) as response:
                response_body = response.read().decode("utf-8")
                session_id = response.headers.get("Mcp-Session-Id")
                if session_id:
                    self.session_id = session_id
                return {
                    "status": response.status,
                    "headers": dict(response.headers.items()),
                    "body": response_body,
                }
        except urllib.error.HTTPError as exc:
            body_text = exc.read().decode("utf-8", errors="replace")
            return {
                "status": exc.code,
                "headers": dict(exc.headers.items()),
                "body": body_text,
            }
        except urllib.error.URLError as exc:
            msg = str(exc.reason)
            return {"status": None, "headers": {}, "body": msg}

    def initialize(self) -> None:
        response = self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {
                    "name": "mcp_client.py",
                    "version": "1.0",
                },
            },
            1,
        )
        if not self.session_id:
            die(f"No session ID returned (status={response['status']})")
        info(f"Session: {self.session_id}")


def parse_json_arg(raw: str):
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        die(f"Invalid JSON args: {exc}")


def print_json_or_text(text: str) -> None:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        print(text)
        return
    print(json.dumps(parsed, ensure_ascii=False, indent=2, sort_keys=False))


def should_retry_payload(payload) -> bool:
    texts = []
    if isinstance(payload, dict):
        for item in payload.get("result", {}).get("content", []):
            if item.get("type") == "text":
                texts.append(item.get("text", ""))
    joined = "\n".join(texts)
    return any(token in joined for token in ("Throttling.User", "9990020002", "TooManyRequests"))


def command_setup(args) -> None:
    key = args.api_key.strip()
    if not key:
        die("Usage: setup <api-key>")
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(key, encoding="utf-8")
    os.chmod(KEY_FILE, 0o600)
    info(f"API key saved to {KEY_FILE}")

    client = MCPClient(key)
    client.initialize()
    response = client.rpc("tools/list", request_id=2)
    payload = parse_json_arg(response["body"])
    tool_count = len(payload.get("result", {}).get("tools", []))
    info(f"Connected OK - {tool_count} tools available")


def command_list(_args) -> None:
    client = MCPClient(get_api_key())
    client.initialize()
    response = client.rpc("tools/list", request_id=2)
    payload = parse_json_arg(response["body"])
    tools = payload.get("result", {}).get("tools", [])
    for tool in tools:
        description = " ".join((tool.get("description") or "").split())[:80]
        print(f"{tool['name']}\t{description}")


def command_schema(_args) -> None:
    client = MCPClient(get_api_key())
    client.initialize()
    response = client.rpc("tools/list", request_id=2)
    payload = parse_json_arg(response["body"])
    print(json.dumps(payload.get("result", {}).get("tools", []), ensure_ascii=False, indent=2))


def command_call(args) -> None:
    client = MCPClient(get_api_key())
    client.initialize()
    tool_args = parse_json_arg(args.tool_args)
    response = None
    payload = None
    for attempt in range(1, 4):
        response = client.rpc(
            "tools/call",
            {
                "name": args.tool_name,
                "arguments": tool_args,
            },
            3,
        )
        payload = parse_json_arg(response["body"])
        if attempt < 3 and should_retry_payload(payload):
            info(f"Tool call throttled, retrying ({attempt}/3)")
            time.sleep(attempt)
            continue
        break

    if args.raw:
        print_json_or_text(response["body"])
        return

    if payload.get("error"):
        error = payload["error"]
        die(f"[{error.get('code')}]: {error.get('message')}")

    contents = payload.get("result", {}).get("content", [])
    for item in contents:
        if item.get("type") != "text":
            continue
        print_json_or_text(item.get("text", ""))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp_client.py",
        description="MCP Datasource CLI (Python stdlib only)",
    )
    subparsers = parser.add_subparsers(dest="command")

    setup_parser = subparsers.add_parser("setup", help="Save API key")
    setup_parser.add_argument("api_key")
    setup_parser.set_defaults(func=command_setup)

    list_parser = subparsers.add_parser("list", help="List available tools")
    list_parser.set_defaults(func=command_list)

    schema_parser = subparsers.add_parser("schema", help="List tools with full JSON schema")
    schema_parser.set_defaults(func=command_schema)

    call_parser = subparsers.add_parser("call", help="Call a tool with JSON arguments")
    call_parser.add_argument("tool_name")
    call_parser.add_argument("tool_args", nargs="?", default="{}")
    call_parser.add_argument(
        "--raw",
        action="store_true",
        help="Print the raw JSON-RPC response instead of extracted text content",
    )
    call_parser.set_defaults(func=command_call)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if not getattr(args, "command", None):
        parser.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()
