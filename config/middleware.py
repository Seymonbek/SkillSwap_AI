from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.contrib.auth import get_user_model
from channels.middleware import BaseMiddleware
from django.db import close_old_connections
from urllib.parse import parse_qs

User = get_user_model()


@database_sync_to_async
def get_user(token_key):
    try:
        UntypedToken(token_key)
        from rest_framework_simplejwt.authentication import JWTAuthentication
        validated_token = JWTAuthentication().get_validated_token(token_key)
        user = JWTAuthentication().get_user(validated_token)
        return user
    except (InvalidToken, TokenError, User.DoesNotExist):
        return AnonymousUser()


class TokenAuthMiddleware(BaseMiddleware):
    # async def __call__(self, scope, receive, send):
    #     close_old_connections()
    #
    #     # Tokenni URL query dan olamiz: ws://...?token=ACCESS_TOKEN
    #     query_string = parse_qs(scope["query_string"].decode("utf8"))
    #     token = query_string.get("token")
    #
    #     if token:
    #         scope["user"] = await get_user(token[0])
    #     else:
    #         scope["user"] = AnonymousUser()
    #
    #     return await super().__call__(scope, receive, send)

    async def __call__(self, scope, receive, send):
        close_old_connections()

        # Logikani tekshirish uchun print
        query_string = scope.get("query_string", b"").decode("utf-8")
        qs = parse_qs(query_string)
        token = qs.get("token")

        print(f"DEBUG: Kelgan Query String: {query_string}")  # Terminalga chiqadi
        print(f"DEBUG: Topilgan Token: {token}")  # Terminalga chiqadi

        if token:
            user = await get_user(token[0])
            scope["user"] = user
            print(f"DEBUG: User aniqlandi: {user}")
        else:
            scope["user"] = AnonymousUser()
            print("DEBUG: Token yo'q, AnonymousUser")

        return await super().__call__(scope, receive, send)