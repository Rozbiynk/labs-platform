"""Проверка JWT Cloudflare Access (заголовок Cf-Access-Jwt-Assertion).

Вторая линия защиты: даже если до приложения доберутся мимо Access, без
подписанного Cloudflare токена с нужным aud ответ будет 401.
"""
import jwt

HEADER = "cf-access-jwt-assertion"


class AccessVerifier:
    def __init__(self, team_domain: str, aud: str, jwks_client: jwt.PyJWKClient | None = None):
        self.issuer = f"https://{team_domain}" if team_domain else ""
        self.aud = aud
        self.jwks = jwks_client or (
            jwt.PyJWKClient(f"{self.issuer}/cdn-cgi/access/certs", cache_keys=True, lifespan=3600)
            if team_domain else None
        )

    @property
    def configured(self) -> bool:
        return bool(self.jwks and self.aud)

    def verify(self, token: str) -> dict:
        if not self.configured:
            raise jwt.InvalidTokenError("не заданы CF_TEAM_DOMAIN / CF_ACCESS_AUD")
        key = self.jwks.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=self.aud,
            issuer=self.issuer,
            options={"require": ["exp", "iat", "aud", "iss"]},
            leeway=30,
        )
