"""POST /api/extract — read one claim document with Claude.

Body:    {"images": [{"media_type": "image/jpeg", "data": "<base64>"}], "tier": "quick" | "default"}
Returns: {"doc_type", "handwritten", "quality", "fields": {key: {"value", "confidence"}}, "line_items": [...], "notes"}

"quick" uses the fast, cheap model; "default" the stronger one. The page decides when to
escalate (handwritten pages, low confidence, totals that don't add up).
"""
import hmac
import json
import os
import re
from http.server import BaseHTTPRequestHandler

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_IMAGES = 3
MAX_B64_CHARS = 4_200_000  # Vercel caps request bodies at 4.5 MB

SCHEMA = """policy: policy_no, insurer, insured_name, period_from, period_to, idv, policy_type, reg_no, chassis_no, engine_no, make_model, zero_dep, compulsory_excess, voluntary_excess, ncb_percent
rc: reg_no, reg_date, reg_valid_upto, owner_name, chassis_no, engine_no, maker, model, mfg_year, vehicle_class, body_type, fuel, colour, seating, financier, rto
dl: dl_no, name, dob, issue_date, valid_upto, transport_valid_upto, cov, issuing_authority
claim_form: date_of_loss, time_of_loss, place_of_loss, intimation_date, driver_name, police_report, description
estimate or bill: garage_name, doc_no, doc_date, stated_total (plus line_items)"""


def build_prompt(n_pages: int) -> str:
    pages = "s are the pages" if n_pages > 1 else " is a page"
    return f"""You are the document reader inside a motor-insurance survey app used by licensed surveyors in India. The attached image{pages} of ONE document from a claim file.

1. Decide doc_type: policy (policy schedule / certificate of insurance), rc (registration certificate), dl (driving licence), claim_form, estimate (garage repair estimate), bill (final repair invoice), or other.
2. Extract the fields for that doc_type only:
{SCHEMA}
3. For estimate or bill, also return line_items: every row in order, each {{"description": string, "qty": number|null, "rate": number|null, "amount": number|null, "kind": "part"|"labour", "material": "metal"|"plastic"|"fibreglass"|"glass"|"rubber_battery_tyre"|null, "labour_type": "removal_refitting"|"denting"|"painting"|"other"|null, "confidence": number}}. Copy amounts exactly as written, even when the arithmetic is wrong. Set material to what that part is normally made of (bumper, grille, headlamp, clips, visor, mudguard: plastic; bonnet, door, fender, radiator, fork: metal; windshield: glass; battery, tyre, airbag: rubber_battery_tyre). Use null material for labour rows.

Rules: copy text exactly as printed; never guess or fill in from general knowledge; a field that is absent or unreadable is {{"value": null, "confidence": 0}}. Dates as YYYY-MM-DD (Indian documents print DD/MM/YYYY). Money and counts as plain numbers with no commas or currency signs. zero_dep is true only when a zero / nil depreciation add-on is listed. cov is an array of class codes such as ["MCWG","LMV"]. For mfg_year give the year only. confidence is from 0 to 1: how sure you are that every character is read correctly.

Reply with only this JSON:
{{"doc_type": "...", "handwritten": true or false, "quality": "good" or "poor", "fields": {{"<key>": {{"value": ..., "confidence": 0.0}}}}, "line_items": [], "notes": "one short sentence on anything a surveyor should check"}}"""


def models():
    return {
        "quick": os.environ.get("FAST_MODEL", "claude-haiku-5-5"),
        "default": os.environ.get("STRONG_MODEL", "claude-sonnet-5-5"),
    }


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
    """Returns (status, payload). Shared by the Vercel handler below and dev_server.py."""
    if method != "POST":
        return 405, {"code": "method_not_allowed"}
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return 503, {"code": "not_configured"}
    if not authorised(headers):
        return 401, {"code": "need_code"}
    try:
        req = json.loads(body or b"{}")
    except ValueError:
        return 400, {"code": "invalid_request"}
    images = req.get("images") or []
    if not (1 <= len(images) <= MAX_IMAGES):
        return 400, {"code": "invalid_request", "message": f"send 1 to {MAX_IMAGES} images"}
    if any(i.get("media_type") not in ALLOWED_TYPES or not i.get("data") for i in images):
        return 400, {"code": "image_rejected"}
    if sum(len(i["data"]) for i in images) > MAX_B64_CHARS:
        return 413, {"code": "image_rejected"}
    tier = req.get("tier") if req.get("tier") in ("quick", "default") else "quick"

    import anthropic  # imported here so dev_server can start without the package

    content = [{"type": "image", "source": {"type": "base64", "media_type": i["media_type"], "data": i["data"]}} for i in images]
    content.append({"type": "text", "text": build_prompt(len(images))})
    try:
        msg = anthropic.Anthropic().messages.create(
            model=models()[tier],
            max_tokens=4000,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.RateLimitError:
        return 429, {"code": "rate_limited"}
    except anthropic.APIStatusError as e:
        return 502, {"code": "upstream_error", "message": str(getattr(e, "message", e))[:200]}
    except anthropic.APIConnectionError:
        return 502, {"code": "upstream_error"}
    text = "".join(getattr(b, "text", "") for b in msg.content)
    try:
        result = parse_json(text)
    except ValueError:
        return 502, {"code": "invalid_json"}
    if not isinstance(result, dict):
        return 502, {"code": "invalid_json"}
    result["model"] = models()[tier]
    return 200, result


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

    def do_GET(self):
        self._reply(*handle("GET", self.headers, b""))
