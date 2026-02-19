"""
shortener.py — URL Shortener API integration
Supports: shrinkme.io, gplinks.in, earningmonkey.in, mdisk.me, ouo.io, shorte.st
and any API that follows: https://SITE/api?api=KEY&url=URL
"""

import aiohttp
import logging
from config import SHORTENER_API_KEY, SHORTENER_SITE

logger = logging.getLogger(__name__)

# Some sites have different endpoint formats — handle them here
SPECIAL_ENDPOINTS = {
    "ouo.io":    "https://ouo.io/api/{key}?s={url}",
    "shorte.st": "https://api.shorte.st/v1/data/url",   # needs special handling
}

async def shorten(long_url: str) -> str:
    """
    Returns shortened URL string.
    Falls back to original URL if shortening fails.
    """
    if not SHORTENER_API_KEY or SHORTENER_API_KEY == "YOUR_SHORTENER_API_KEY":
        logger.warning("No shortener API key set — returning original URL")
        return long_url

    site = SHORTENER_SITE.strip().lower()

    # ── ouo.io ──────────────────────────────────────
    if site == "ouo.io":
        api_url = f"https://ouo.io/api/{SHORTENER_API_KEY}?s={long_url}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(api_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    text = await resp.text()
                    if resp.status == 200 and text.startswith("http"):
                        return text.strip()
        except Exception as e:
            logger.error(f"ouo.io shortener error: {e}")
        return long_url

    # ── shorte.st ────────────────────────────────────
    if site == "shorte.st":
        try:
            async with aiohttp.ClientSession() as session:
                async with session.put(
                    "https://api.shorte.st/v1/data/url",
                    headers={"public-api-token": SHORTENER_API_KEY},
                    json={"urlToShorten": long_url},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    data = await resp.json()
                    short = data.get("shortenedUrl", "")
                    if short:
                        return short
        except Exception as e:
            logger.error(f"shorte.st shortener error: {e}")
        return long_url

    # ── Standard shrinkme-style API ──────────────────
    # Works for: shrinkme.io, gplinks.in, earningmonkey.in, mdisk.me, etc.
    api_url = f"https://{site}/api?api={SHORTENER_API_KEY}&url={long_url}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(api_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                data = await resp.json(content_type=None)
                if data.get("status") == "success":
                    return data.get("shortenedUrl", long_url)
                else:
                    logger.error(f"Shortener API error: {data}")
    except Exception as e:
        logger.error(f"Shortener request failed: {e}")

    return long_url   # fallback: original URL
