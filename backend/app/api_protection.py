"""Process-local API admission control."""
import asyncio
import os
import time
from collections import OrderedDict, deque

from starlette.responses import JSONResponse


class APIProtection:
    def __init__(self, app):
        self.app = app
        self.active = 0
        self.clients = OrderedDict()
        self.lock = asyncio.Lock()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)


        if (
            os.getenv("PYTEST_CURRENT_TEST")
            and os.getenv("RESUMEPILOT_API_PROTECTION") == "test"
        ):
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if not path.startswith("/api/") or path == "/api/health":
            return await self.app(scope, receive, send)

        client = scope.get("client")
        address = client[0] if client else "unknown"
        now = time.monotonic()
        rejected = False

        async with self.lock:
            while self.clients:
                key, oldest = next(iter(self.clients.items()))
                if oldest and oldest[-1] > now - 60:
                    break
                self.clients.pop(key)

            if self.active >= 32:
                rejected = True
            elif address not in self.clients and len(self.clients) >= 10000:
                rejected = True
            else:
                requests = self.clients.setdefault(address, deque())
                while requests and requests[0] <= now - 60:
                    requests.popleft()

                if len(requests) >= 300:
                    rejected = True
                else:
                    requests.append(now)
                    self.clients.move_to_end(address)
                    self.active += 1

        if rejected:
            response = JSONResponse(
                {"detail": "Server busy. Please try again shortly."},
                status_code=429,
                headers={"Retry-After": "10"},
            )
            return await response(scope, receive, send)

        try:
            await self.app(scope, receive, send)
        finally:
            async with self.lock:
                self.active -= 1
