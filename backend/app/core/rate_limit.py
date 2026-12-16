"""Простий ліміт запитів у пам'яті процесу (фіксоване вікно).

На serverless (Vercel) кожен інстанс має власний лічильник, тож це захист від примітивного перебору,
а не гарантія. Для надійного ліміту потрібен зовнішній сервіс (Vercel WAF, Redis/Upstash).
"""
import time

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, tuple[int, float]] = {}

    def hit(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        if len(self._buckets) > 5000:
            self._buckets = {k: v for k, v in self._buckets.items() if v[1] > now}
        count, reset_at = self._buckets.get(key, (0, 0.0))
        if reset_at <= now:
            count, reset_at = 0, now + window_seconds
        count += 1
        self._buckets[key] = (count, reset_at)
        return count <= limit

    def reset(self) -> None:
        self._buckets.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    # Береться останній елемент X-Forwarded-For: його дописує найближчий довірений проксі (на Vercel заголовок
    # перезаписується платформою). Перший елемент задає сам клієнт, тож за ним ліміт легко обійти.
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[-1].strip() or (request.client.host if request.client else "unknown")


def enforce(scope: str, identifier: str, limit: int, window_seconds: int) -> None:
    """Кидає 429, якщо `identifier` перевищив `limit` запитів за `window_seconds`."""
    if not get_settings().rate_limit_enabled:
        return
    if not limiter.hit(f"{scope}:{identifier}", limit, window_seconds):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Забагато спроб. Спробуйте трохи пізніше.",
        )
