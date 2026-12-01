"""Prevent caching of private API responses, including handled errors."""
from starlette.datastructures import MutableHeaders


class SecurityHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)

        async def protected_send(message):
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)
                headers['X-Content-Type-Options'] = 'nosniff'
                headers['X-Frame-Options'] = 'DENY'
                headers['Referrer-Policy'] = 'no-referrer'
                path = scope.get('path', '')
                if path == '/api' or path.startswith('/api/'):
                    headers['Cache-Control'] = 'no-store, private'
                    headers['Pragma'] = 'no-cache'
            await send(message)

        await self.app(scope, receive, protected_send)
