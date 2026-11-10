"""POST /api/narrate — draft the findings section of a survey report.

Body:    {"facts": {...}}  (vehicle, loss, survey, damaged parts, open checks — no images)
Returns: {"cause": str, "observations": [str], "conclusion": str}

Claude writes wording only. Every number in the report comes from the assessment.
"""
import hmac
import json
import os
import re
from http.server import BaseHTTPRequestHandler

PROMPT = """You write the findings section of a motor insurance surveyor's final report in India. Use only the facts below. Neutral, formal surveyor English, short sentences, no new facts, no amounts. Mention any open checks as points the surveyor verified or must verify.

Facts:
{facts}

Reply with only JSON: {{"cause": "2-3 sentences on cause and nature of loss", "observations": ["3 to 5 short observations"], "conclusion": "1 sentence"}}"""


def parse_json(text: str):
    text = (text or "").strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        try:
            return json.loads(m.group(1))
        except ValueError:
            pass
    a, b = text.find("{"), text.rfind("}")
    if a != -1 and b > a:
        return json.loads(text[a : b + 1])
    raise ValueError("no JSON in reply")


def authorised(headers) -> bool:
    code = os.environ.get("DEMO_ACCESS_CODE", "")
    if not code:
        return True
    return hmac.compare_digest(headers.get("x-access-code", "") or "", code)


def handle(method, headers, body: bytes):
    if method != "POST":
        return 405, {"code": "method_not_allowed"}
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return 503, {"code": "not_configured"}
    if not authorised(headers):
        return 401, {"code": "need_code"}
    try:
        facts = json.loads(body or b"{}").get("facts")
    except ValueError:
        return 400, {"code": "invalid_request"}
    if not isinstance(facts, dict):
        return 400, {"code": "invalid_request"}
    facts_text = json.dumps(facts, ensure_ascii=False, indent=1)[:20000]

    import anthropic

    try:
        msg = anthropic.Anthropic().messages.create(
            model=os.environ.get("STRONG_MODEL", "claude-sonnet-5-5"),
            max_tokens=1200,
            messages=[{"role": "user", "content": PROMPT.format(facts=facts_text)}],
        )
    except anthropic.RateLimitError:
        return 429, {"code": "rate_limited"}
    except (anthropic.APIStatusError, anthropic.APIConnectionError):
        return 502, {"code": "upstream_error"}
    try:
        result = parse_json("".join(getattr(b, "text", "") for b in msg.content))
    except ValueError:
        return 502, {"code": "invalid_json"}
    return 200, result if isinstance(result, dict) else {"cause": "", "observations": [], "conclusion": ""}


class handler(BaseHTTPRequestHandler):
    def _reply(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("cache-control", "no-store")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        self._reply(*handle("POST", self.headers, body))
