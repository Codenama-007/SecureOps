SECURITY.md

Security guidelines for AI coding agents and developers working on this project. This stack is a Next.js frontend talking to a FastAPI backend. Read this file before writing or modifying any code that handles user input, authentication, data access, files, secrets, network requests, or HTML rendering.

0. Ground Rules for Agents
Never trust the client. Frontend checks (hidden buttons, disabled inputs, route guards in React) are UX only. Every protected operation must be enforced on the FastAPI server.
Never hardcode secrets. No API keys, passwords, tokens, or connection strings in source code, tests, comments, or examples. Use environment variables.
Never log secrets, passwords, tokens, or full stack traces to logs visible to users or to client responses.
Never disable a security control to make something work (CORS * with credentials, verify=False, turning off CSRF/auth checks, debug=True in production). Fix the cause instead, and flag it to the human if you cannot.
Validate all input at the boundary, on both the Next.js side and the FastAPI side.
Ask before adding new dependencies, changing auth logic, changing CORS/CSP/cookie settings, or adding file upload/download, shell execution, or raw SQL.
If you are unsure whether something is safe, say so in your summary instead of guessing.
1. Secrets and Configuration
Rules
Backend settings are loaded with pydantic-settings from environment variables.
Frontend secrets must never use the NEXT_PUBLIC_ prefix. Anything with that prefix is shipped to every browser.
.env, .env.local, and .env.* files must be in .gitignore. Only commit .env.example with placeholder values.
Rotate any secret that has ever been committed, even if the commit was later removed.
Backend (FastAPI)
python
# BAD
SECRET_KEY = "super-secret-123"

# GOOD
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    secret_key: str            # required, no default
    database_url: str
    frontend_origin: str

    model_config = {"env_file": ".env"}

settings = Settings()
Frontend (Next.js)
ts
// BAD: exposed to the browser
const key = process.env.NEXT_PUBLIC_STRIPE_SECRET_KEY;

// GOOD: server-only, used in a Server Component, Route Handler, or Server Action
import "server-only";
const key = process.env.STRIPE_SECRET_KEY;

Add import "server-only" to any module that touches secrets so the build fails if a client component imports it.

2. Injection
2.1 SQL Injection

Never build SQL with string concatenation or f-strings containing user input.

python
# BAD
query = f"SELECT * FROM users WHERE username = '{username}'"
db.execute(text(query))

# GOOD: ORM
user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()

# GOOD: raw SQL with bound parameters
db.execute(text("SELECT * FROM users WHERE username = :username"), {"username": username})

Use SQLAlchemy (or SQLModel) and bound parameters everywhere. Dynamic column or table names must come from an allowlist, never from user input.

2.2 Command Injection

Never use shell=True or pass user input to a shell.

python
# BAD
subprocess.run(f"ping -c 1 {host}", shell=True)

# GOOD
import ipaddress, subprocess

def validate_host(host: str) -> str:
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid host")

ip = validate_host(host)
subprocess.run(["ping", "-c", "1", ip], check=False, timeout=5, capture_output=True)
2.3 Cross-Site Scripting (XSS) in the Frontend

React escapes output by default. Break that protection only deliberately.

tsx
// BAD
<div dangerouslySetInnerHTML={{ __html: comment.body }} />

// GOOD: render as text
<div>{comment.body}</div>

// If HTML must be rendered, sanitize first with a maintained library
import DOMPurify from "isomorphic-dompurify";
<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(comment.body) }} />

Also avoid:

innerHTML, outerHTML, document.write, and eval / new Function with untrusted data
Building URLs with javascript: schemes from user input
Rendering user-controlled values into <script> tags or inline event handlers
2.4 Input Validation

Backend: Pydantic models with constraints on every request body.

python
from pydantic import BaseModel, Field, EmailStr

class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=1000)

@router.post("/comments")
def create_comment(payload: CommentIn, user: User = Depends(get_current_user)):
    ...

Avoid accepting dict or Any as request bodies. Declare explicit models.

Frontend: validate before sending, but do not rely on it. Use zod in Server Actions and Route Handlers, and treat all client-side validation as a UX convenience only.

3. Authentication and Sessions
Backend
Hash passwords with bcrypt or argon2 only. Never store plaintext or reversible encryption.
Use passlib with bcrypt, or pwdlib with argon2.
python
from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

hashed = pwd_context.hash(password)
pwd_context.verify(password, user.hashed_password)
Protect routes with a dependency, not with ad hoc checks inside handlers:
python
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    # decode and validate the token, raise 401 on failure
    ...

@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user
JWTs: set and verify exp, iss, and aud. Use a strong signing key (32+ random bytes) from settings. Never accept alg: none. Pin the expected algorithm when decoding.
Rate-limit login, password reset, and OTP endpoints (for example with slowapi).
Return the same generic message for "wrong username" and "wrong password."
Frontend
Store session tokens in HttpOnly, Secure, SameSite cookies, not in localStorage or sessionStorage. Storage that JavaScript can read is exposed to any XSS.
Set the cookie from the FastAPI response or from a Next.js Route Handler, never from client JavaScript.
python
# FastAPI
response.set_cookie(
    key="session",
    value=token,
    httponly=True,
    secure=True,
    samesite="lax",
    max_age=60 * 60,
)
ts
// Next.js: authorization is checked server-side on each protected request
const session = (await cookies()).get("session")?.value;
if (!session) redirect("/login");
Auth checks belong at the point of data access

Middleware and layout checks in Next.js are convenient for redirects, but they are not sufficient on their own. Every Server Action, Route Handler, and FastAPI endpoint that reads or changes data must verify the user itself.

4. Authorization and IDOR

Insecure Direct Object Reference (IDOR) happens when an ID in a URL is accepted without checking ownership.

python
# BAD: any logged-in user can read any order by changing the ID
@router.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    return db.get(Order, order_id)

# GOOD: scope the query to the current user
@router.get("/orders/{order_id}")
def get_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.execute(
        select(Order).where(Order.id == order_id, Order.owner_id == user.id)
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404)  # 404, not 403, to avoid confirming existence
    return order
Check role and permission on the server for every admin or privileged action.
Test with at least two users and two roles before marking a feature complete.
5. Path Traversal and File Handling

Never join user input directly into a filesystem path.

python
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse

UPLOAD_DIR = Path("/srv/app/uploads").resolve()

@router.get("/files/{filename}")
def download(filename: str, user: User = Depends(get_current_user)):
    target = (UPLOAD_DIR / filename).resolve()
    if not target.is_relative_to(UPLOAD_DIR) or not target.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(target)

For uploads:

Enforce a maximum file size and an allowlist of MIME types and extensions. Do not trust the client-supplied Content-Type; inspect the file content.
Generate server-side filenames (UUIDs). Do not store files under user-supplied names.
Store uploads outside the web root and outside the Next.js public/ directory.
Serve user uploads with Content-Disposition: attachment where possible, and with X-Content-Type-Options: nosniff.
6. Unsafe Deserialization
Never use pickle, marshal, shelve, or yaml.load (without SafeLoader) on untrusted data. These can execute code on load.
Use JSON, validated by Pydantic models, for all data crossing a trust boundary.
Use yaml.safe_load if YAML is unavoidable.
Do not deserialize data from cookies, query strings, or client-side storage unless it is signed or verified.
python
# BAD
obj = pickle.loads(request_body)

# GOOD
payload = ItemIn.model_validate_json(request_body)
7. Error Handling and Information Disclosure
Set debug=False in production. Disable interactive docs in production:
python
import os
is_prod = os.getenv("ENV") == "production"

app = FastAPI(
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)
Add a global exception handler that returns a generic message and logs details server-side:
python
import logging
logger = logging.getLogger(__name__)

@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
Do not return str(e), SQL errors, or stack traces to clients.
Next.js: in production, render generic error pages (app/error.tsx, app/global-error.tsx). Do not display raw error messages from the backend.
8. CORS
python
# BAD
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)

# GOOD
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],   # exact origin(s) only
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
Never combine allow_origins=["*"] with allow_credentials=True.
CORS is not authentication. Every endpoint still checks the caller.
Prefer routing browser calls through Next.js Route Handlers or Server Actions. The backend then stays private, and the browser never needs to call FastAPI directly.
9. CSRF
Cookie-authenticated, state-changing requests (POST, PUT, PATCH, DELETE) need protection:
Keep SameSite=Lax or Strict on session cookies.
Validate the Origin header on state-changing requests in FastAPI.
Use a CSRF token for forms if cookies are SameSite=None.
Never perform state changes on GET requests.
Next.js Server Actions include built-in origin checks. Do not disable them. Still apply authorization inside each action.
python
ALLOWED_ORIGINS = {settings.frontend_origin}

@app.middleware("http")
async def check_origin(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        if origin and origin not in ALLOWED_ORIGINS:
            return JSONResponse(status_code=403, content={"detail": "Forbidden origin"})
    return await call_next(request)
10. Open Redirects

Never redirect to a URL taken from user input without validation.

ts
// BAD
redirect(searchParams.get("next") ?? "/");

// GOOD: only allow relative paths on this site
const next = searchParams.get("next") ?? "/";
const safe = next.startsWith("/") && !next.startsWith("//") ? next : "/";
redirect(safe);
11. Frontend Security Headers

Configure in next.config.js (or next.config.ts) and verify in production:

js
const securityHeaders = [
  { key: "Content-Security-Policy", value: "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; frame-ancestors 'none'; object-src 'none'; base-uri 'self'" },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

module.exports = {
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};
Next.js inline scripts may need nonces or hashes for a strict CSP. Test the policy in report-only mode before enforcing it.
Links that open a new tab need rel="noopener noreferrer".
12. Transport and Deployment
Serve everything over HTTPS with valid certificates. Redirect HTTP to HTTPS.
Never ask users to bypass certificate warnings.
Set session cookies with Secure.
Do not expose the FastAPI port publicly if Next.js is the only intended client. Put it behind a reverse proxy or private network.
Run the app as a non-root user, in a container if possible.
Do not commit node_modules, .next, __pycache__, .venv, database dumps, or backups.
13. Dependencies and Supply Chain
Backend: run pip-audit (and keep requirements.txt or uv.lock pinned).
Frontend: run npm audit (or pnpm audit) and keep the lockfile committed.
Enable Dependabot or Renovate for automated updates.
Do not add packages for trivial functionality. Each dependency is attack surface.
Verify package names before installing. Typosquatted packages are a common attack.
Review install scripts (postinstall) in new npm packages.
bash
pip-audit
npm audit --omit=dev
14. Logging and Monitoring
Log authentication events (login success/failure, password change, role change) without logging credentials.
Never log: passwords, tokens, session IDs, full credit card or ID numbers, or raw request bodies from auth endpoints.
Include request IDs in logs to correlate events.
15. Pre-Merge Checklist for Agents

Before declaring a task complete, confirm each applicable item:

[ ] No secrets in code, tests, or committed config. NEXT_PUBLIC_ is not used for any secret.
[ ] Every new request body has a Pydantic model (FastAPI) or zod schema (Next.js) with length and type limits.
[ ] All database access uses the ORM or bound parameters. No string-built SQL.
[ ] No shell=True, no eval, no pickle on untrusted data.
[ ] Every protected endpoint and Server Action checks authentication, and checks ownership or role for the specific resource (no IDOR).
[ ] No dangerouslySetInnerHTML unless the content is sanitized with DOMPurify.
[ ] Session tokens are in HttpOnly, Secure, SameSite cookies, not in browser storage.
[ ] File paths are resolved and checked against an allowed base directory. Uploads are validated and renamed.
[ ] Errors return generic messages to clients. Details are logged server-side only.
[ ] CORS lists exact origins. No wildcard with credentials.
[ ] Redirects only accept relative, same-site paths.
[ ] Security headers and CSP are configured. No new unsafe-eval or broad script-src entries.
[ ] Rate limits are applied to login, signup, password reset, and OTP endpoints.
[ ] New dependencies are justified, from trusted sources, and pass pip-audit / npm audit.
[ ] Tests cover the unauthorized path (wrong user, no token, wrong role), not only the happy path.
16. Quick Reference
Risk	Required approach
SQL injection	SQLAlchemy ORM or bound parameters
Command injection	subprocess.run([...]), validated input, no shell
XSS	React escaping; DOMPurify if HTML is needed; strict CSP
Hardcoded secrets	Env vars via pydantic-settings / server-only process.env
Broken auth	bcrypt/argon2, short-lived tokens, rate limiting
Session theft	HttpOnly + Secure + SameSite cookies
IDOR	Filter queries by owner or role on the server
Path traversal	resolve() + is_relative_to() against a base directory
Insecure deserialization	JSON + Pydantic; never pickle on untrusted input
Error leakage	Global exception handlers; debug=False; docs off in prod
CORS misconfig	Exact origins; no * with credentials
CSRF	SameSite cookies, Origin checks, no GET state changes
Open redirects	Allow only relative paths
Clickjacking	frame-ancestors 'none' / X-Frame-Options: DENY
Vulnerable deps	pip-audit, npm audit, Dependabot/Renovate
MitM	HTTPS everywhere, HSTS