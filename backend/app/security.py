"""放到線上時的保護：進入密碼、使用次數限制、分辨不同使用者。"""
import hmac
import re
import threading
import time
from collections import defaultdict, deque
from datetime import date

from fastapi import Header, HTTPException, Request

from .config import settings

_CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def client_id(x_client_id: str | None = Header(default=None)) -> str:
    """瀏覽器第一次打開時產生的匿名編號，用來讓每個人有自己的調味料清單。"""
    if x_client_id and _CLIENT_ID_RE.match(x_client_id):
        return x_client_id
    return "local"


def password_ok(given: str | None) -> bool:
    if not settings.app_password:
        return True
    if not given:
        return False
    return hmac.compare_digest(given.encode(), settings.app_password.encode())


def require_password(x_app_password: str | None = Header(default=None)) -> None:
    if not password_ok(x_app_password):
        raise HTTPException(status_code=401, detail="需要輸入正確的密碼才能使用。")


class RateLimiter:
    """記憶體內的簡單計數器（單一服務足夠用；重啟後歸零）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._minute: dict[str, deque[float]] = defaultdict(deque)
        self._day: dict[str, int] = defaultdict(int)
        self._day_key = date.today()
        self._global_day = 0

    def reset(self) -> None:
        with self._lock:
            self._minute.clear()
            self._day.clear()
            self._global_day = 0
            self._day_key = date.today()

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            if date.today() != self._day_key:  # 過午夜，每日計數歸零
                self._day.clear()
                self._global_day = 0
                self._day_key = date.today()

            if self._global_day >= settings.global_per_day:
                raise HTTPException(status_code=429, detail="今天整個網站的使用次數已經用完了，明天再來試試。")
            if self._day[key] >= settings.rate_per_day:
                raise HTTPException(status_code=429, detail="你今天的使用次數已經用完了，明天再來試試。")
            window = self._minute[key]
            while window and now - window[0] > 60:
                window.popleft()
            if len(window) >= settings.rate_per_minute:
                raise HTTPException(status_code=429, detail="太頻繁了，請等一分鐘再試。")

            window.append(now)
            self._day[key] += 1
            self._global_day += 1


limiter = RateLimiter()


def _client_ip(request: Request) -> str:
    # 部署在 Render 之類的平台時，真正的使用者 IP 在 X-Forwarded-For
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(request: Request) -> None:
    limiter.hit(_client_ip(request))
