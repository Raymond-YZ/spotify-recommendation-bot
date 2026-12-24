"""Tells the app when a visitor leaves, which the workers package doesn't."""

import asyncio


def with_disconnects(app, left: asyncio.Event):
    """Pass requests on to the app, and end them with http.disconnect once `left` is set."""

    async def run(scope, receive, send):
        if scope["type"] != "http":
            await app(scope, receive, send)
            return
        body_is_read = False

        async def receive_or_leave():
            nonlocal body_is_read
            if not body_is_read:
                message = await receive()
                body_is_read = not message.get("more_body")
                return message
            await left.wait()
            return {"type": "http.disconnect"}

        await app(scope, receive_or_leave, send)

    return run
