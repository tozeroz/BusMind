from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
import logging
import time

from app.cache import CacheProvider, memory_cache_provider
from app.cache.cache_keys import (
    bus_arrival_service,
    bus_arrival_stop,
    traffic_speed_band_link,
    traffic_speed_bands_latest,
)
from app.core.time_utils import now_local
from app.services.lta_service import LtaDataMallClient

# ``uvicorn.error`` is the logger uvicorn configures with handlers, so any
# message routed through it lands in the same stream as the rest of the
# application logs.
server_logger = logging.getLogger("uvicorn.error")


class LtaCollectorService:
    def __init__(
        self,
        lta_client: LtaDataMallClient,
        cache: CacheProvider | None = None,
        arrival_ttl_seconds: int = 75,
        traffic_ttl_seconds: int = 180,
        # Skip the LTA request when the cached payload is younger than
        # ``min(arrival_ttl_seconds // 2, skip_remote_ttl_seconds)``. The
        # upstream is rate limited and proxy-transports requests
        # sequentially, so we issue a refresh at most once per stop+service
        # per cycle instead of letting duplicate scheduler jobs replay the
        # expensive network call.
        skip_remote_ttl_seconds: int = 30,
    ) -> None:
        self.lta_client = lta_client
        self.cache = cache or memory_cache_provider
        self.arrival_ttl_seconds = arrival_ttl_seconds
        self.traffic_ttl_seconds = traffic_ttl_seconds
        self.skip_remote_ttl_seconds = min(
            skip_remote_ttl_seconds, self.arrival_ttl_seconds // 2
        )

    def _fresh_skip_key(
        self, bus_stop_code: str, service_no: str | None
    ) -> tuple[str, float]:
        """Key used to dedupe refresh requests inside a window.

        Stops and services use different keys so that a stop-level refresh
        does not block a more specific service-level one. The expiry value
        is the cache TTL ceiling for the dedupe marker itself.
        """

        if service_no:
            key = bus_arrival_service(bus_stop_code, service_no)
        else:
            key = bus_arrival_stop(bus_stop_code)
        return key, float(self.skip_remote_ttl_seconds)

    async def refresh_bus_arrival(
        self,
        bus_stop_code: str,
        service_no: str | None = None,
    ) -> list[dict[str, object]]:
        refresh_key, refresh_ttl = self._fresh_skip_key(bus_stop_code, service_no)
        cached_payloads = self.cache.get(refresh_key)
        cached_items = cached_payloads if isinstance(cached_payloads, list) else [cached_payloads]
        def is_recent(item):
            try:
                age = (now_local() - datetime.fromisoformat(item['query_time'])).total_seconds()
                return 0 <= age < refresh_ttl
            except (KeyError, TypeError, ValueError):
                return False
        if cached_payloads and all(is_recent(item) for item in cached_items):
            server_logger.info(
                "skipping remote LTA call for %s/%s (cache hit, ttl=%.0fs)",
                bus_stop_code,
                service_no,
                refresh_ttl,
            )
            if isinstance(cached_payloads, list):
                return [item for item in cached_payloads if isinstance(item, dict)]
            if isinstance(cached_payloads, dict):
                return [cached_payloads]

        t0 = time.perf_counter()
        arrivals = await self.lta_client.get_bus_arrivals(bus_stop_code, service_no)
        elapsed = time.perf_counter() - t0
        server_logger.info(
            "LTA call for %s/%s returned %d arrivals in %.2fs",
            bus_stop_code,
            service_no,
            len(arrivals),
            elapsed,
        )
        collected_at = now_local().isoformat()
        self.cache.set('bus_arrival_meta:' + bus_stop_code + ':' + (service_no or '*'),
                       {'queried_at': collected_at, 'reported_count': len(arrivals), 'data_source':'lta'},
                       ttl_seconds=self.arrival_ttl_seconds)
        payloads: list[dict[str, object]] = []
        for arrival in arrivals:
            payload = asdict(arrival)
            payload["estimated_arrival"] = arrival.estimated_arrival.isoformat()
            payload["query_time"] = collected_at
            payload["data_source"] = "lta"
            payloads.append(payload)
            self.cache.set(
                bus_arrival_service(arrival.bus_stop_code, arrival.service_no),
                payload,
                ttl_seconds=self.arrival_ttl_seconds,
            )
        # A service key is consumed as a single arrival by CacheSyncService.
        # Keep the dictionary written above; only stop-level and empty results
        # use a list, so refresh deduplication cannot break DB synchronization.
        if not service_no or not payloads:
            self.cache.set(
                refresh_key,
                payloads,
                ttl_seconds=self.arrival_ttl_seconds,
            )
        return payloads

    async def refresh_traffic_speed_bands(self) -> list[dict[str, object]]:
        bands = await self.lta_client.get_traffic_speed_bands()
        payloads: list[dict[str, object]] = []
        for band in bands:
            payload = asdict(band)
            payload["query_time"] = band.query_time.isoformat()
            payloads.append(payload)
            if band.link_id is not None:
                self.cache.set(
                    traffic_speed_band_link(band.link_id),
                    payload,
                    ttl_seconds=self.traffic_ttl_seconds,
                )
        self.cache.set(
            traffic_speed_bands_latest(),
            payloads,
            ttl_seconds=self.traffic_ttl_seconds,
        )
        return payloads
