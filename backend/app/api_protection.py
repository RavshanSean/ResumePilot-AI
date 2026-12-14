"""Shared SQLite API limits, bounded streaming, and conservative proxy identity.

Production source attribution requires explicit known proxy IP/CIDR values in
RESUMEPILOT_TRUSTED_PROXY_CIDRS; arbitrary forwarded headers are never trusted.
"""
import asyncio
import hashlib
import ipaddress
import os
import sqlite3
import time

from starlette.responses import JSONResponse
from app.auth import database_path
from app.runtime_database import postgres_runtime, service_connection
import psycopg

SOURCE_LIMIT = 300
GLOBAL_LIMIT = 3000
CONCURRENCY_LIMIT = 32
MAX_SOURCES = 10000
MAX_BODY = 320 * 1024 * 1024

class BodyLimitExceeded(Exception):
    pass

class BadForwardedChain(Exception):
    pass


def trusted_networks():
    raw = os.getenv('RESUMEPILOT_TRUSTED_PROXY_CIDRS', '')
    if not raw.strip():
        return ()
    values = raw.split(',')
    if len(values) > 32 or any(not v.strip() for v in values):
        raise ValueError('Invalid trusted proxy configuration')
    # Fail closed. Do not allow all-address proxies, even by accident.
    networks = tuple(ipaddress.ip_network(v.strip(), strict=False) for v in values)
    if any(n.prefixlen == 0 for n in networks):
        raise ValueError('Trusted proxy cannot cover all addresses')
    return networks


def client_address(scope):
    peer = (scope.get('client') or ('unknown', 0))[0]
    networks = trusted_networks()
    try:
        peer_ip = ipaddress.ip_address(peer)
    except ValueError:
        return str(peer)
    if not any(peer_ip in n for n in networks):
        return peer_ip.compressed
    forwarded = [v for k, v in scope.get('headers', []) if k.lower() == b'x-forwarded-for']
    if not forwarded:
        return peer_ip.compressed
    if len(forwarded) != 1 or len(forwarded[0]) > 2048:
        raise BadForwardedChain()
    try:
        chain = [ipaddress.ip_address(v.strip()) for v in forwarded[0].decode('ascii').split(',')]
        if not 1 <= len(chain) <= 32:
            raise ValueError()
    except (ValueError, UnicodeDecodeError):
        raise BadForwardedChain() from None
    # Select the nearest untrusted hop on the right. Ignore forged left-side hops.
    for address in reversed(chain):
        if not any(address in n for n in networks):
            return address.compressed
    return chain[0].compressed


def reserve_request(address, now=None):
    window = int(time.time() if now is None else now) // 60
    source = hashlib.sha256(address.encode('utf-8')).hexdigest()
    with service_connection(database_path(), timeout=3) as db:
        if not postgres_runtime():
            db.execute("""CREATE TABLE IF NOT EXISTS api_rate_windows (
                "window" INTEGER NOT NULL,
                source TEXT NOT NULL,
                count INTEGER NOT NULL,
                PRIMARY KEY("window", source))""")
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM api_rate_windows WHERE "window" < ?', (window,))
        def count(key):
            row = db.execute('SELECT count FROM api_rate_windows WHERE "window"=? AND source=?',
                             (window, key)).fetchone()
            return row[0] if row else 0
        if count('*') >= GLOBAL_LIMIT or count(source) >= SOURCE_LIMIT:
            return False
        sources = db.execute("""SELECT COUNT(*) FROM api_rate_windows
                                WHERE "window"=? AND source != '*' """, (window,)).fetchone()[0]
        if sources >= MAX_SOURCES and count(source) == 0:
            return False
        for key in ('*', source):
            db.execute("""INSERT INTO api_rate_windows("window",source,count) VALUES(?,?,1)
                          ON CONFLICT("window",source) DO UPDATE SET count=api_rate_windows.count+1""",
                       (window, key))
        return True


class APIProtection:
    def __init__(self, app):
        self.app = app
        self.active = 0
        self.lock = asyncio.Lock()

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        if (os.getenv('PYTEST_CURRENT_TEST') and
                os.getenv('RESUMEPILOT_API_PROTECTION') == 'test'):
            return await self.app(scope, receive, send)
        path = scope.get('path', '')
        if not path.startswith('/api/') or path == '/api/health':
            return await self.app(scope, receive, send)

        async def reject(status, message):
            await JSONResponse({'detail': message}, status_code=status,
                               headers={'Retry-After': '60'} if status == 429 else {})(
                                   scope, receive, send)

        length_headers = [v for k, v in scope.get('headers', [])
                          if k.lower() == b'content-length']
        if length_headers:
            if len(length_headers) != 1 or not length_headers[0].isdigit():
                return await reject(400, 'Invalid request length.')
            if int(length_headers[0]) > MAX_BODY:
                return await reject(413, 'Request too large.')

        try:
            address = client_address(scope)
        except (BadForwardedChain, ValueError):
            return await reject(400, 'Invalid proxy request.')

        async with self.lock:
            if self.active >= CONCURRENCY_LIMIT:
                admitted = False
            else:
                self.active += 1
                admitted = True
        if not admitted:
            return await reject(429, 'Server busy. Try again shortly.')

        response_started = False
        received = 0

        async def bounded_receive():
            nonlocal received
            message = await receive()
            if message['type'] == 'http.request':
                chunk = message.get('body', b'')
                received += len(chunk)
                if received > MAX_BODY:
                    raise BodyLimitExceeded()
            return message

        async def watched_send(message):
            nonlocal response_started
            if message['type'] == 'http.response.start':
                response_started = True
            await send(message)

        try:
            try:
                allowed = await asyncio.to_thread(reserve_request, address)
            except (sqlite3.Error, psycopg.Error, RuntimeError):
                return await reject(503, 'Request protection temporarily unavailable.')
            if not allowed:
                return await reject(429, 'Request limit reached. Try again shortly.')
            try:
                await self.app(scope, bounded_receive, watched_send)
            except BodyLimitExceeded:
                if response_started:
                    # A response cannot be replaced after headers are sent. Abort the request.
                    raise
                await reject(413, 'Request too large.')
        finally:
            async with self.lock:
                self.active -= 1
