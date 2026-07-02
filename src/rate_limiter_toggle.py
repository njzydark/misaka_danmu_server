"""Runtime toggle proxy for the rate limiter."""

from src.db import crud


class RateLimiterToggleProxy:
    """Proxy that adds a persisted on/off switch to the real limiter."""

    def __init__(self, wrapped, session_factory):
        object.__setattr__(self, "_wrapped", wrapped)
        object.__setattr__(self, "_session_factory", session_factory)

    def __getattr__(self, name):
        if name == "_verification_failed":
            return False
        return getattr(self._wrapped, name)

    def __setattr__(self, name, value):
        if name in {"_wrapped", "_session_factory"}:
            object.__setattr__(self, name, value)
        else:
            setattr(self._wrapped, name, value)

    async def refresh_enabled(self):
        async with self._session_factory() as session:
            enabled_value = await crud.get_config_value(session, "rateLimitEnabled", "true")
        self._wrapped.enabled = str(enabled_value).lower() == "true"
        return self._wrapped.enabled

    async def set_enabled(self, enabled: bool):
        self._wrapped.enabled = enabled

    async def check(self, *args, **kwargs):
        if not await self.refresh_enabled():
            return
        try:
            return await self._wrapped.check(*args, **kwargs)
        except RuntimeError as exc:
            if self._is_verification_error(exc):
                return
            raise

    async def increment(self, *args, **kwargs):
        if not await self.refresh_enabled():
            return
        try:
            return await self._wrapped.increment(*args, **kwargs)
        except RuntimeError as exc:
            if self._is_verification_error(exc):
                return
            raise

    async def check_fallback(self, *args, **kwargs):
        if not await self.refresh_enabled():
            return
        try:
            return await self._wrapped.check_fallback(*args, **kwargs)
        except RuntimeError as exc:
            if self._is_verification_error(exc):
                return
            raise

    async def increment_fallback(self, *args, **kwargs):
        if not await self.refresh_enabled():
            return
        try:
            return await self._wrapped.increment_fallback(*args, **kwargs)
        except RuntimeError as exc:
            if self._is_verification_error(exc):
                return
            raise

    async def get_global_limit_status(self, *args, **kwargs):
        if not await self.refresh_enabled():
            return False, 0.0
        try:
            return await self._wrapped.get_global_limit_status(*args, **kwargs)
        except RuntimeError as exc:
            if self._is_verification_error(exc):
                return False, 0.0
            raise

    @staticmethod
    def _is_verification_error(exc: RuntimeError) -> bool:
        message = str(exc)
        return "配置验证失败" in message or "verification" in message.lower()


def install_rate_limit_toggle(rate_limiter, session_factory):
    """Wrap an existing limiter with rateLimitEnabled handling."""
    if isinstance(rate_limiter, RateLimiterToggleProxy):
        return rate_limiter
    return RateLimiterToggleProxy(rate_limiter, session_factory)
