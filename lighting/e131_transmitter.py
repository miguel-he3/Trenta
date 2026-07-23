import logging
import sacn
import config

logger = logging.getLogger(__name__)


class E131Transmitter:
    """Manages a long-lived sACN sender with one unicast output per universe."""

    def __init__(self) -> None:
        self._active_universes: list[int] = config.ALL_UNIVERSES
        self._sender: sacn.sACNsender | None = sacn.sACNsender()
        self._sender.manual_flush = True
        self._sender.start()

        for board, universes in config.UNIVERSE_MAP.items():
            ip_address = config.BRAINBOARD_IPS[board]
            for u in universes:
                self._sender.activate_output(u)
                self._sender[u].multicast = False
                self._sender[u].destination = ip_address

        self._sender.manual_flush = False
        logger.info("E131Transmitter initialized: %d universes across %d boards",
                    len(self._active_universes), len(config.UNIVERSE_MAP))

    def set_frames(self, frames: dict[int, bytes]) -> None:
        if self._sender is None:
            logger.warning("set_frames() called after shutdown - ignoring")
            return
        for universe, dmx_bytes in frames.items():
            self._sender[universe].dmx_data = dmx_bytes

    def blackout_all(self) -> None:
        if self._sender is None:
            return
        zero_frame = bytes(512)
        for u in self._active_universes:
            self._sender[u].dmx_data = zero_frame
        logger.info("Blackout sent to %d universes", len(self._active_universes))

    def shutdown(self) -> None:
        if hasattr(self, "_sender") and self._sender is not None:
            self._sender.stop()
            self._sender = None
            logger.info("E131Transmitter shut down")
