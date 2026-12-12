# RouterSense 1.0

A local machine-learning experiment for detecting walking-like changes in Wi-Fi signal strength. It uses one stream of **received** signal strength (RSSI) and no CSI. It predicts a label for each four-second window. A quiet window can include a person sitting or standing still.

## Can this run on a WE ZTE ZXHN H188A alone?

**There is no verified installation path for this model on the stock H188A.** The label identifies the model, but does not establish the firmware revision, access to radio telemetry or permission to execute a program. WE documents 2.4 GHz and 5 GHz 2×2 Wi-Fi. These bands use different frequencies. The public specifications do not document an interface for measuring echoes of the router's own transmissions or a runtime for user applications.

Every version needs a physical measurement of a signal that interacts with the room. RSSI condenses power into a single value. Many sets of complex subcarrier amplitudes and phases yield the same power. A classifier can learn from changes in that number without reproducing the missing CSI. Router uptime, Internet speed and channel utilization alone do not provide the input used here.

- For a strict one-box experiment, see **On-router sources**. The H188A has no verified source there. Do not upload this ZIP to its firmware or backup page.
- To test the model without buying hardware, use the **optional Ubuntu receiver** on a stationary Wi-Fi laptop. The laptop participates in sensing. It must stay on.
- To explore the recorded results offline, open the companion HTML report in a browser with JavaScript enabled. The report cannot sample a router or phone radio.

No password, network name, device identifier from a label, or administrator login is needed. Use your own network and test with the consent of everyone in the space. Keep the project in a private writable directory.

## Optional Ubuntu receiver

Unzip the project, open a terminal inside the RouterSense directory and connect the laptop to the H188A over Wi-Fi. Leave it stationary across the part of the room where you will walk. This path uses the laptop's Wi-Fi adapter and Linux driver. It does not depend on router administration access.

Install missing Ubuntu utilities only if needed.

```sh
sudo apt install iw iproute2 iputils-ping mawk coreutils
```

Run these commands in sequence. Proceed only after the preceding command succeeds.

```sh
sh sense check
sh sense probe ubuntu
sh sense calibrate ubuntu
sh sense watch ubuntu
```

The first connected managed Wi-Fi interface is selected. Supply a specific name, for example `sh sense probe ubuntu wlp2s0`, and keep it consistent across commands if there are several. The Ubuntu adapter sends small, local ICMP pings to the interface's IPv4 gateway at about 10 per second during sampling. It reads the associated AP's signal from local station statistics and only accepts updates when the received packet counter increases. Ping latency and throughput are excluded from classification. No scanning, password handling or radio reconfiguration is performed.

- **Probe** takes about four seconds. It checks coverage, not sensitivity to movement. Some drivers return cached, smoothed or unavailable readings even on an active link. If it fails, confirm that the chosen interface is connected to your router, has a local IPv4 gateway and supports reading station statistics. Check whether the gateway responds to ordinary local pings. A sleeping or heavily buffered link can give too few fresh samples.
- **Calibrate** takes roughly four minutes. Follow the eight WALK or QUIET prompts. Allow other sources of movement to settle. Keep equipment and transmit settings fixed. The first four blocks fit your room model. The last four test it on later data. Two consecutive WALK blocks are intentional. A dot marks an accepted window and a question mark marks a rejected one.
- **Validation** requires 10 or more correct answers out of 12 for each of walking and quiet. Rejected windows count against the result. If validation fails, the program does not save a new room model. Do not rely on a previous model after conditions change. An inconclusive link may simply be insensitive. Avoid repeated calibration until one run passes by chance.
- **Watch** reports one decision roughly every four seconds. Stop with Ctrl+C. Use `sh sense once ubuntu` for a single decision. Try fresh quiet and walking periods later that day. Repeat on another day before interpreting any results. Record false alarms while the room is empty and with normal appliances active.
- **Reset** by removing only the corresponding generated `local-<number>.model` file in your private project directory. The number is a link checksum for accidental mix-up prevention. It is not a cryptographic privacy guarantee. A valid calibration replaces the matching local model. After a channel or link change, run a fresh calibration.

## On-router sources

Only for routers where you already have authorized local program execution. The command must run **on the router** for these modes. Running `check` on a laptop checks that laptop alone. The core uses a POSIX shell and awk with floating-point math. Live adapters use Linux, /proc/uptime, mktemp, cksum, timeout, fractional sleep and common shell utilities. The self and peer adapters require iw. Tested with Debian sh and mawk. Embedded variants may differ.

| Mode | Necessary measurement | External radio needed? |
| --- | --- | --- |
| self | One local AP and an independent local receiver already on the same frequency, with per-beacon signal in radiotap | No, provided both radios are built into this router |
| vendor | A documented onboard power reader that measures a room-sensitive signal from the same box | No, if the source is genuinely self-contained |
| peer | Frequent uplink packets from an existing stationary client, measured by the router | Yes |
| ubuntu | A stationary Linux laptop receiving packets from the home router | Yes |

### Independent onboard radios

Requires tcpdump with radiotap and 802.11 filter support. The receiver must already be an authorized monitor interface. No interfaces are created or retuned. If `sh sense check` finds a candidate pair, use its actual names in place of the example names below.

```sh
sh sense check
sh sense probe self ap0 mon0
sh sense calibrate self ap0 mon0
sh sense watch self ap0 mon0
```

The script checks for different physical radio IDs, AP and monitor roles and an identical primary frequency. It selects only beacons with the local AP's transmitter and BSSID addresses, reads the received dBm value and discards the frame. It never writes packet captures. Multiple SSIDs on one PHY or a 2.4 GHz AP paired with a 5 GHz receiver fail the check.

**Experimental and unverified on physical hardware.** Proximity can make the direct signal dominate room reflections. Even a receiver that sees every beacon may provide no useful motion signal. The self mode measures total received power, without resolving echoes by range. No monostatic accuracy is claimed.

### Vendor input

This is an integration point for an existing documented reader. No vendor reader for the H188A is supplied or known to be available. The reader must be a trusted local executable on the router. Each invocation acquires one real four-second batch and writes strictly increasing elapsed milliseconds from 0 to 3999 and received dBm, one pair per line. It exits successfully within six seconds and runs for at least 3.5 seconds. Supply fresh data only. The adapter can check duration and input shape, but it cannot authenticate physical provenance.

```sh
sh sense probe vendor /absolute/path/to/power-reader
sh sense calibrate vendor /absolute/path/to/power-reader
sh sense watch vendor /absolute/path/to/power-reader
```

### Existing stationary client

On a compatible router, use a fixed, active client you own. The program reads only that client's station statistics. Keep the equipment still. It does not initiate traffic in this mode. Substitute the AP interface and your client's local address for the placeholders.

```sh
sh sense probe peer AP_INTERFACE FIXED_CLIENT_MAC
sh sense calibrate peer AP_INTERFACE FIXED_CLIENT_MAC
sh sense watch peer AP_INTERFACE FIXED_CLIENT_MAC
```

## Offline analysis

```sh
sh sense record ubuntu > room.csv
sh sense replay room.csv
```

Record accepts the same source arguments as probe. It writes ten four-second snapshots sequenced on a nominal 40-second timeline, excluding small delays between snapshots. An invalid snapshot becomes one out-of-range zero sentinel, scored as UNKNOWN. No raw data are kept by watch. Local capture files may reveal household routines. Keep them private.

For your own headerless CSV, use two columns per line in the order elapsed milliseconds and RSSI dBm. Start near zero, with strictly increasing times and fresh values at about 10 Hz or faster. AWK accepts spaces or commas. Replay prints a zero-based window number, state, score, number of usable bins and reason. The browser report supports the same input plus an optional header. Both use the fixed reference model. Live watch uses the room model.

| Output | Interpretation |
| --- | --- |
| MOTION_LIKE | The pattern resembles movement in the training examples. |
| QUIET_LIKE | The pattern resembles a quiet link. Occupancy is unknown. |
| UNKNOWN | Insufficient, irregular, invalid, shifted or ambiguous measurements. |

Interference, fans, pets, door movement, changes in transmit power, receiver gain and moving the equipment can all confound the result. Do not use this for security, medical, emergency or safety decisions. No identification, position, breathing, head count or pose estimates are produced.

## Reproduce and inspect

Read [MODEL.md](MODEL.md) for measurements, references and limitations. All online estimates run locally. Python 3.8+ is used only for tests and reproducing the research benchmark.

```sh
python3 tests/test_sense.py
python3 research/rebuild.py /path/to/the/source-repository --out rebuilt --test
```

The second command needs a local copy of the cited BUET dataset that you are entitled to use. The folder should contain phase1 and phase2. No original recordings or third-party project code are bundled. See research/sources.csv for each file, split and a SHA-256 digest of the normalized pairs. The script accepts `--extracted` for a flat directory of files with the original basenames and headerless device_timestamp_us,rssi integer pairs. Without `--test`, it evaluates training and validation only.
