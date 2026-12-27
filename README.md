> **This is a fork of [chalimov/sole-ftms-ha](https://github.com/chalimov/sole-ftms-ha).** It changes how the integration connects, in `custom_components/ftms/__init__.py`. When the cached GATT service list has neither the Sole service nor Treadmill Data (2ACD), it clears the cache and connects once more. A connect that fails closes its link, so the treadmill can advertise again. A failed connect to a treadmill that is present is retried with Home Assistant's own backoff, not with a reload at each advertisement. A late disconnect of an old link no longer drops the new one. No belt or incline command is added or changed. `tests/` covers these cases.
> Read branch **`gatt-cache-retry`**; `main` mirrors upstream unchanged.
>
> **The README below is upstream's**, unchanged.
> An install step or link in it that names another repository, or a branch other than
> `gatt-cache-retry`, does not give you the changes above.
> To get this fork: `git clone -b gatt-cache-retry https://github.com/pete-jorgensen/sole-ftms-ha.git`.
# Fitness Machine Service

[Home Assistant](https://www.home-assistant.io/) [HACS](https://hacs.xyz/) custom component for working with fitness equipment with a Bluetooth interface.

The component is based on the [pyftms](https://github.com/dudanov/pyftms) library, which complies with the [Bluetooth Fitness Machine Service v1.0 standard](https://www.bluetooth.com/specifications/specs/fitness-machine-service-1-0/).

Component capabilities:

1. Automatically detect Bluetooth fitness devices nearby, notifying the user about it;
2. Setup Wizard, which allows you to easily configure the device by determining its type and set of sensors in automatic or manual modes. The set of sensors can be changed.
3. Collects training data from fitness equipment and allows you to set training parameters specific to the type of equipment.

Supported fitness machines:

1. **Treadmill**
2. **Cross Trainer** (Elliptical Trainer)
3. **Rower** (Rowing Machine)
4. **Indoor Bike** (Spin Bike)

Device view example for `FitShow FS-BT-D2 Indoor bike` fitness machine:

![image](images/main.png)

## Installation

### HACS

Follow [this guide](https://hacs.xyz/docs/faq/custom_repositories/) to add this git repository as a custom HACS repository. Then install from HACS as normal.

### Manual Installation

Copy `custom_components/ftms` into your Home Assistant `$HA_HOME/config` directory, then restart Home Assistant.

## Disclaimer

Since there is a lot of different equipment that I do not own, and given the fact that not all manufacturers follow the FTMS standard strictly, some functions may not work correctly or not work at all.
Please create an [issue](https://github.com/dudanov/hassio-ftms/issues), and I will try to help solve the problem.

## Support

If you find the component useful and want to support me and my work, you can do this by sending me a donation in [TONs](https://ton.org/): `UQCji6LsYAYrJP-Rij7SPjJcL0wkblVDmIkoWVpvP2YydnlA`.
