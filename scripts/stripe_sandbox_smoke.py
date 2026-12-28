#!/usr/bin/env python3
"""Test existing ResumePilot Stripe checkout against an isolated sandbox.

Run from the repository root. Requires Docker and Stripe CLI (Homebrew installs
the CLI if needed). No live keys, customer database, or paid AI workers used.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = Path.cwd()
BRANCH = "billing/stripe-production"
ORIGIN = "http://127.0.0.1:5173"
EVENTS = "checkout.session.completed,checkout.session.async_payment_succeeded"


class Blocked(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Blocked(message)


def run(*args, capture=False, env=None, check=True):
    return subprocess.run(args, cwd=ROOT, env=env, check=check,
                          text=True, stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)


def output(*args):
    return run(*args, capture=True).stdout.strip()


def request(url, token=None, payload=None, raw=None, headers=None):
    hdr = {"Accept": "application/json", **(headers or {})}
    if token:
        hdr["Authorization"] = "Bearer " + token
    if payload is not None:
        raw = json.dumps(payload).encode()
    if raw is not None:
        hdr["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=raw, headers=hdr),
                                    timeout=25) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        # Never print raw provider response or credentials.
        raise Blocked(f"HTTP {exc.code} from {url.split('?')[0]}") from None
    except urllib.error.URLError:
        raise Blocked("Network request failed; check Docker or internet connection.") from None


def stripe_get(path, key):
    return request("https://api.stripe.com/v1/" + path, token=key)


def cli_path():
    cli = shutil.which("stripe")
    if not cli:
        brew = shutil.which("brew")
        require(brew, "Install Stripe CLI first: https://docs.stripe.com/stripe-cli")
        print("Installing Stripe CLI with Homebrew...", flush=True)
        run(brew, "install", "stripe")
        cli = shutil.which("stripe") or next(
            (str(p) for p in (Path("/opt/homebrew/bin/stripe"), Path("/usr/local/bin/stripe"))
             if p.is_file()), None)
    require(cli, "Stripe CLI not found after installation.")
    return cli


def start_listener(cli, key, folder):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("STRIPE_") and k != "OPENAI_API_KEY"}
    env["STRIPE_API_KEY"] = key
    env["XDG_CONFIG_HOME"] = str(folder / "config")
    command = [cli, "--config", str(folder / "stripe.toml"),
               "listen", "--events", EVENTS,
               "--forward-to", ORIGIN + "/api/billing/webhook"]
    process = subprocess.Popen(command, cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, bufsize=1)
    messages = queue.Queue()

    def consume():
        for line in process.stdout:
            match = re.search(r"whsec_[A-Za-z0-9_]+", line)
            if match and ("signing secret" in line.lower() or "ready" in line.lower()):
                messages.put(match.group(0))
            # Never print Stripe CLI output: it includes a signing secret.
        messages.put(None)

    threading.Thread(target=consume, daemon=True).start()
    try:
        signing_secret = messages.get(timeout=60)
        require(signing_secret, "Stripe CLI listener did not start. Check sandbox key permissions and CLI.")
        return process, signing_secret
    except BaseException:
        stop_listener(process)
        raise


def stop_listener(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def wait_backend(name):
    for _ in range(90):
        try:
            if request(ORIGIN + "/api/health").get("status") == "ok":
                return
        except (Blocked, OSError):
            pass
        if output("docker", "inspect", "-f", "{{.State.Running}}", name) != "true":
            break
        time.sleep(1)
    raise Blocked("Isolated backend failed to start. No production service was modified.")


def test_payment(key, signing_secret, cli_process, name):
    packs = request(ORIGIN + "/api/billing/packages")
    require(packs.get("checkout_enabled") is True, "Sandbox checkout is disabled.")
    starter = next((p for p in packs["packages"] if p["id"] == "starter"), None)
    require(starter and starter["credits"] > 0 and starter["cents"] > 0,
            "Starter package not found in existing backend.")
    email = "rp-stripe-" + secrets.token_hex(8) + "@example.com"
    user = request(ORIGIN + "/api/auth/register",
                   payload={"email": email, "password": secrets.token_urlsafe(32)})
    token = user["access_token"]
    user_id = user["user"]["id"]

    def balance():
        return request(ORIGIN + "/api/credits/balance", token=token)["balance"]

    before = balance()
    order = request(ORIGIN + "/api/billing/checkout", token=token,
                    payload={"package": "starter"})
    url = order["checkout_url"]
    require(url.startswith("https://checkout.stripe.com/"), "Unexpected checkout URL.")
    order_id = order["order_id"]
    print(f"PASS: Authenticated checkout created for {starter['credits']} credits "
          f"at ${starter['cents']/100:.2f} (test money).", flush=True)

    # Query only the private, disposable database, without printing user data.
    db_code = """
import json,sys
from app.auth import connection
with connection() as db:
    row=db.execute('SELECT state,stripe_session,amount,currency,credits FROM billing_orders WHERE id=? AND user_id=?',tuple(sys.argv[1:])).fetchone()
    events=db.execute('SELECT event_id FROM billing_events WHERE order_id=?',(sys.argv[1],)).fetchall()
    print(json.dumps({'order':dict(row) if row else None,'events':[r['event_id'] for r in events]}))
"""
    def db_status():
        return json.loads(output("docker", "exec", name, "python", "-B", "-c",
                                 db_code, order_id, user_id))

    session_id = db_status()["order"]["stripe_session"]
    require(session_id.startswith("cs_test_"), "Checkout session is not test mode.")
    session = stripe_get("checkout/sessions/" + session_id, key)
    require(session.get("livemode") is False, "Stripe session was not sandbox.")
    print("\nComplete the opened Stripe sandbox checkout:", flush=True)
    print("  Email:", email)
    print("  Card: 4242 4242 4242 4242")
    print("  Expiry: 12/30 (or another future date) | CVC: 123 | ZIP: 11235")
    print("  Use any synthetic name. Do NOT enter a real card.")
    print("  Return here after clicking Pay. Waiting up to 5 minutes.", flush=True)
    if not webbrowser.open(url, new=2):
        print("Open this sandbox Checkout URL:", url, flush=True)
    expected = before + starter["credits"]
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        require(cli_process.poll() is None, "Stripe listener stopped before payment arrived.")
        status = db_status()
        if status["order"]["state"] == "paid":
            break
        time.sleep(5)
    else:
        raise Blocked("No paid sandbox webhook arrived in five minutes. No real money moved.")

    require(balance() == expected and len(status["events"]) == 1,
            "Credit ledger or billing event mismatch.")
    session = stripe_get("checkout/sessions/" + session_id, key)
    require(session.get("livemode") is False
            and session.get("payment_status") == "paid"
            and session.get("amount_total") == starter["cents"]
            and session.get("currency") == "usd", "Stripe payment details mismatch.")
    print(f"PASS: Real sandbox webhook; credit balance {before} -> {expected}.", flush=True)

    event = stripe_get("events/" + status["events"][0], key)
    require(event.get("livemode") is False and event.get("id") == status["events"][0],
            "Unexpected event identity.")
    raw = json.dumps(event, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    sig = hmac.new(signing_secret.encode(), timestamp.encode() + b"." + raw,
                   hashlib.sha256).hexdigest()
    replay = request(ORIGIN + "/api/billing/webhook", raw=raw,
                     headers={"Stripe-Signature": f"t={timestamp},v1={sig}"})
    require(replay.get("received") is True and replay.get("credits_granted") is False
            and balance() == expected and len(db_status()["events"]) == 1,
            "Duplicate webhook incorrectly modified credits.")
    print("PASS: Duplicate webhook cannot grant extra credits.", flush=True)


def record_success():
    # Only copy the secret-free test script into Git, never environment files.
    target = ROOT / "scripts" / "stripe_sandbox_smoke.py"
    contents = Path(__file__).read_bytes()
    if target.exists():
        require(target.read_bytes() == contents,
                "Existing scripts/stripe_sandbox_smoke.py differs. No file overwritten.")
    branch = output("git", "branch", "--show-current")
    if branch == "main":
        existing = output("git", "branch", "--list", BRANCH)
        require(not existing, f"Local branch {BRANCH} already exists; switch to it first.")
        run("git", "switch", "-c", BRANCH)
    require(output("git", "branch", "--show-current") == BRANCH,
            f"Switch to {BRANCH} before recording the test.")
    target.parent.mkdir(exist_ok=True)
    if not target.exists():
        target.write_bytes(contents)
    run("git", "add", "--", "scripts/stripe_sandbox_smoke.py")
    run("git", "diff", "--cached", "--check")
    if output("git", "diff", "--cached", "--name-only"):
        run("git", "commit", "-m", "test: exercise isolated Stripe sandbox checkout and webhook replay")
    run("git", "push", "-u", "origin", BRANCH)
    roadmap = Path.home() / "ResumePilot-Private" / "ROADMAP.md"
    marker = "- Stripe sandbox: verified hosted checkout, paid webhook, credit grant and duplicate replay in isolated SQLite; no live payments.\n"
    roadmap.parent.mkdir(mode=0o700, exist_ok=True)
    if not roadmap.exists() or marker not in roadmap.read_text():
        with roadmap.open("a") as f:
            f.write(marker)
    run("git", "status", "--short")
    print("ALL STRIPE SANDBOX CHECKS PASSED; LIVE PAYMENTS REMAIN OFF.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-id", required=True, help="ResumePilot Stripe sandbox account ID")
    args = parser.parse_args()
    require(re.fullmatch(r"acct_[A-Za-z0-9]+", args.account_id),
            "Enter the sandbox account ID (acct_...).")
    require((ROOT / "backend" / "Dockerfile.deploy").is_file()
            and (ROOT / "backend" / "app" / "billing.py").is_file(),
            "Run from the ResumePilot-AI repository root.")
    require(output("git", "branch", "--show-current") in ("main", BRANCH),
            "Expected main or billing/stripe-production.")
    require(not output("git", "status", "--porcelain"),
            "Working tree is not clean. Commit previous changes first.")
    run("docker", "info", "--format", "{{.ServerVersion}}", capture=True)
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 5173))
        except OSError:
            raise Blocked("Port 5173 is occupied. Stop only your local dev server or free this port.") from None

    key = getpass.getpass("Paste ResumePilot Stripe SANDBOX secret key (hidden): ").strip()
    require(key.startswith("sk_test_") and not any(c.isspace() for c in key),
            "Expected a Stripe test secret key starting with sk_test_. Live keys are forbidden.")
    account = stripe_get("account", key)
    require(account.get("id") == args.account_id,
            "Wrong Stripe account. Copy the ResumePilot sandbox secret key, not Game Central.")
    print("PASS: Correct ResumePilot Stripe sandbox account.", flush=True)
    cli = cli_path()
    image = "resumepilot-stripe-sandbox-test:" + output("git", "rev-parse", "--short", "HEAD")
    run("docker", "build", "-t", image, "-f", "backend/Dockerfile.deploy", "backend")
    name = "resumepilot-stripe-sandbox-" + secrets.token_hex(5)
    listener = None
    started = False
    with tempfile.TemporaryDirectory(prefix="rp-stripe-") as directory:
        folder = Path(directory)
        try:
            listener, signing_secret = start_listener(cli, key, folder)
            print("PASS: Stripe test-mode webhook listener ready.", flush=True)
            settings = {
                "STRIPE_SECRET_KEY": key,
                "STRIPE_WEBHOOK_SECRET": signing_secret,
                "RESUMEPILOT_DATABASE_ENGINE": "sqlite",
                "RESUMEPILOT_DATABASE": "/data/stripe-sandbox.sqlite",
                "RESUMEPILOT_TEMP_STORAGE": "/data/private",
                "RESUMEPILOT_TEMP_STORAGE_BACKEND": "local",
                "RESUMEPILOT_STRIPE_TEST_MODE": "1",
                "RESUMEPILOT_PUBLIC_ORIGIN": ORIGIN,
                "RESUMEPILOT_COOKIE_SECURE": "1",
                "RESUMEPILOT_ENABLE_OPENAI": "0",
                "RESUMEPILOT_ENABLE_WORKER_LOOP": "0",
                "RESUMEPILOT_ENABLE_AI_WORKER": "0",
                "RESUMEPILOT_RECOVER_STALE_ON_STARTUP": "0",
                "RESUMEPILOT_TEST_BYPASS_AUTH": "0",
                "AI_PROVIDER": "ollama",
                "PYTHONDONTWRITEBYTECODE": "1",
                "OPENAI_API_KEY": "",
            }
            envfile = folder / "sandbox.env"
            fd = os.open(envfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                for k, v in settings.items():
                    f.write(f"{k}={v}\n")
            boot = """
from app.main import app
from fastapi.responses import PlainTextResponse
import uvicorn
@app.get("/",include_in_schema=False)
def stripe_test_return():
    return PlainTextResponse("Stripe sandbox checkout returned. Check the terminal for verification.")
uvicorn.run(app,host="0.0.0.0",port=8000,proxy_headers=False)
"""
            run("docker", "run", "-d", "--rm", "--name", name,
                "--network", "bridge", "-p", "127.0.0.1:5173:8000",
                "--env-file", str(envfile), "--read-only",
                "--tmpfs", "/data:rw,uid=10001,gid=10001,mode=0700,size=128m",
                "--tmpfs", "/tmp:rw,mode=1777,size=128m",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
                "--memory", "1g", "--pids-limit", "128", "--cpus", "1",
                image, "python", "-B", "-c", boot, capture=True)
            started = True
            envfile.unlink()
            wait_backend(name)
            print("PASS: Disposable SQLite backend, isolated from production.", flush=True)
            test_payment(key, signing_secret, listener, name)
        finally:
            stop_listener(listener)
            if started:
                run("docker", "rm", "-f", name, capture=True, check=False)
    print("PASS: Disposable backend and webhook listener cleaned up.", flush=True)
    record_success()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled. No live payments enabled.", file=sys.stderr)
        sys.exit(130)
    except (Blocked, subprocess.CalledProcessError, TimeoutError, queue.Empty, OSError) as exc:
        # Do not render subprocess arguments or provider responses; they may be sensitive.
        message = str(exc) if isinstance(exc, Blocked) else type(exc).__name__
        print("STOPPED:", message, file=sys.stderr)
        print("No live payments enabled. Share only the non-secret error line.", file=sys.stderr)
        sys.exit(1)
