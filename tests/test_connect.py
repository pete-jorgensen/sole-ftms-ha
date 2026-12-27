"""Connect, retry and close, in a real Home Assistant with no radio.

A treadmill with stale cached services, one that never shows its data, and one
that is switched off. The Bluetooth client is a stand-in that has no write to a
control: a test that sends one fails.
"""

from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from bleak.exc import BleakError
from bleak.uuids import normalize_uuid_str
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

import custom_components.ftms as ftms
from custom_components.ftms.sole_client import SOLE_SERVICE_UUID

ADDRESS = "AA:BB:CC:DD:EE:FF"
TREADMILL_DATA = "00002acd-0000-1000-8000-00805f9b34fb"


class Client:
    """One connection. `found` holds the UUIDs that its service list has."""

    def __init__(self, *found, clear_fails=False):
        self.found, self.clear_fails = found, clear_fails
        self.is_connected, self.cleared = True, False
        self.callback: Any = None
        self.services = SimpleNamespace(get_service=self.get, get_characteristic=self.get)

    def get(self, uuid):
        uuid = normalize_uuid_str(str(uuid))
        return uuid if uuid in self.found else None

    async def clear_cache(self):
        self.cleared = True
        if self.clear_fails:
            raise BleakError("no cache")
        return True

    async def start_notify(self, char, _callback):
        assert self.is_connected
        if self.get(char) is None:
            raise BleakError(f"Characteristic {char} was not found!")

    async def disconnect(self):
        self.is_connected = False
        self.callback(self)


class Radio:
    """Hands out `clients` in turn; `present` is what Home Assistant's Bluetooth has heard."""

    def __init__(self, *clients, present=True):
        self.clients, self.opened = list(clients), []
        self.on_advert: Any = None
        self.info = SimpleNamespace(
            device=BLEDevice(ADDRESS, "F80", {}),
            advertisement=AdvertisementData(
                local_name="F80", manufacturer_data={}, service_data={},
                service_uuids=[ftms.FTMS_SERVICE_UUID], tx_power=None, rssi=-50, platform_data=(),
            ),
        )
        self.present = present

    async def establish(self, client_class, device, name, disconnected_callback, **_):
        assert hasattr(client_class, "clear_cache")
        client = self.clients.pop(0)
        if isinstance(client, Exception):
            raise client
        client.callback = disconnected_callback
        self.opened.append(client)
        return client

    async def close_stale(self, _device):
        pass

    def register(self, _hass, callback, *_):
        self.on_advert = callback
        return lambda: None


@pytest.fixture
def start(hass: HomeAssistant, enable_custom_integrations):
    """start(radio) sets the entry up. -> (entry, the reloads that were asked for)."""
    with ExitStack() as stack:

        async def _start(radio):
            for target, name, new in (
                (ftms, "establish_connection", radio.establish),
                (ftms, "close_stale_connections", radio.close_stale),
                (ftms.bluetooth, "async_last_service_info",
                 lambda *_: radio.info if radio.present else None),
                (ftms.bluetooth, "async_register_callback", radio.register),
                (ftms.bluetooth, "async_rediscover_address", lambda *_: None),
            ):
                stack.enter_context(patch.object(target, name, new))
            reloads = []
            stack.enter_context(
                patch.object(hass.config_entries, "async_schedule_reload", reloads.append)
            )
            hass.config.components.add("ftms")
            entry = MockConfigEntry(
                domain="ftms", data={"address": ADDRESS}, options={"sensors": ["speed_instant"]}
            )
            entry.add_to_hass(hass)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            return entry, reloads

        yield _start


@pytest.mark.parametrize("clear_fails", [False, True])
async def test_stale_services_are_cleared_and_read_again(start, clear_fails) -> None:
    stale, fresh = Client(clear_fails=clear_fails), Client(SOLE_SERVICE_UUID, TREADMILL_DATA)
    entry, reloads = await start(Radio(stale, fresh))
    assert entry.state is ConfigEntryState.LOADED
    assert stale.cleared and not stale.is_connected
    assert fresh.is_connected and not fresh.cleared
    assert reloads == []


@pytest.mark.parametrize("found", [SOLE_SERVICE_UUID, TREADMILL_DATA])
async def test_good_services_connect_once(start, found) -> None:
    radio = Radio(Client(found))
    entry, _ = await start(radio)
    assert entry.state is ConfigEntryState.LOADED
    assert len(radio.opened) == 1 and not radio.opened[0].cleared


@pytest.mark.parametrize(
    ("clients", "links"),
    [((Client(), Client()), 2), ((Client(), BleakError("no slot")), 1), ((BleakError("gone"),), 0)],
)
async def test_failed_connect_closes_its_link_and_home_assistant_retries(
    start, clients, links
) -> None:
    radio = Radio(*clients)
    entry, reloads = await start(radio)
    assert len(radio.opened) == links
    assert not any(client.is_connected for client in radio.opened)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    # Nothing listens for advertisements, so none can start a reload
    assert radio.on_advert is None and reloads == []


async def test_late_disconnect_of_an_old_link_leaves_the_new_one(start) -> None:
    stale, fresh = Client(), Client(TREADMILL_DATA)
    entry, reloads = await start(Radio(stale, fresh))
    stale.callback(stale)
    assert entry.runtime_data.ftms.is_connected and reloads == []


async def test_lost_link_reloads_once(start) -> None:
    client = Client(TREADMILL_DATA)
    entry, reloads = await start(Radio(client))
    client.is_connected = False
    client.callback(client)
    client.callback(client)
    assert reloads == [entry.entry_id]


async def test_switched_off_treadmill_waits_for_its_first_advertisement(start) -> None:
    radio = Radio(present=False)
    entry, reloads = await start(radio)
    assert entry.state is ConfigEntryState.LOADED
    assert reloads == []
    radio.on_advert(radio.info, None)
    assert reloads == [entry.entry_id]
