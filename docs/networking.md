# Wi-Lab networking guide

## Overview

Wi-Lab controls the network settings of the host to operate its access points. This document
tells you what Wi-Lab changes on the host, the risks, and how to examine the host state.

- The masquerade rule of each access point matches only the subnet of that access point.
- When you disable the Internet, Wi-Lab blocks the forwarded traffic of that access point. This
  includes the connections that are open.
- The clients stay connected to the Wi-Fi. A client that sends a TCP packet gets a reset, thus
  its applications can detect the interruption.

For the procedures to repair a fault, refer to [Troubleshooting](troubleshooting.md).

---

## System modifications

In the rule names below, `<interface>` is the interface name of the antenna.

### 1. IP forwarding

| | |
|---|---|
| **What** | Wi-Lab sets `net.ipv4.ip_forward=1` for the full host. |
| **When** | Wi-Lab enables the Internet for an access point. |
| **Effect** | The host can route between its interfaces. This is necessary for Internet access. |
| **Reversible** | Not automatically. Wi-Lab does not set the value back to `0` when the access points stop. |

If the host must not route, set `net.ipv4.ip_forward=0` manually after the access points stop.
While an access point with Internet runs, the watchdog sets the value to `1` again if it changes.

### 2. NAT rule (iptables)

| | |
|---|---|
| **What** | One `MASQUERADE` rule in `POSTROUTING` of the `nat` table (comment `wilab-nat-<interface>`). |
| **When** | An access point starts with the Internet enabled, or you enable the Internet. |
| **Effect** | The clients can connect to external networks through the upstream interface. |
| **Reversible** | Yes. Wi-Lab removes the rule when the access point stops or when you disable the Internet. |

```bash
# Example NAT rule
iptables -t nat -A POSTROUTING -s 192.168.120.0/24 -o eth0 -j MASQUERADE -m comment --comment wilab-nat-<interface>
```

### 3. FORWARD rules (iptables)

Wi-Lab adds these rules to the `FORWARD` chain of the `filter` table:

| Comment | Rule | Added | Removed |
|---|---|---|---|
| `wilab-forward-<interface>` | `ACCEPT` from the access point to the upstream interface, and `ACCEPT` for the related answers | The Internet is enabled | The access point stops, or you disable the Internet |
| `wilab-block-<interface>` | `REJECT` (TCP reset for TCP) from the access point, `DROP` to the access point | The Internet is disabled | The access point stops, or you enable the Internet |
| `wilab-isolation` | `DROP` between the subnets of two access points | The second access point starts | One of the two access points stops |
| `wilab-captive-<interface>` | Jump to the chain of the captive portal (section 4) | An access point starts with the captive portal | The access point stops |
| `wilab-protect-existing` | `ACCEPT` for the `ESTABLISHED,RELATED` connections of all interfaces | The Internet is enabled and the `FORWARD` policy is `DROP` (for example, with Docker) | See below |

**The `wilab-protect-existing` rule stays on the host.** Wi-Lab does not remove it when an access
point stops, and does not remove it when the service stops. The rule is not specific to an access
point: it accepts the established connections of all the forwarded traffic of the host.

- When the service starts, it removes all the Wi-Lab rules of the last run, this rule included.
  Wi-Lab adds the rule again the next time it enables the Internet with the `FORWARD` policy
  `DROP`.
- `uninstall.sh` removes the rule permanently.
- To remove the rule manually, stop the service, then delete the rule with `iptables -D`.

### 4. Captive portal rules (iptables)

| | |
|---|---|
| **What** | One chain `wilab-cp-<interface>` in the `nat` table and one in the `filter` table. `PREROUTING` and `FORWARD` jump to them (comment `wilab-captive-<interface>`). |
| **When** | An access point starts with `captive_portal.enabled: true`. |
| **Reversible** | Yes. Wi-Lab removes the chains when the access point stops. When the service starts, it removes the chains of the last run. |

Effect, for a client that did not sign in:

- The rules send its DNS requests to the gateway of the access point.
- The rules send its HTTP requests (TCP 80) to the portal, which listens on `captive_portal_port`
  (8081 in the example configuration).
- The rules reject its other forwarded traffic.

When a client signs in, Wi-Lab adds a `RETURN` rule for the MAC address and the IP address of
that client only.

```bash
# Inspect captive portal rules
sudo iptables -t nat -S | grep wilab-cp
sudo iptables -S | grep wilab-cp
```

### 5. Host guard rules (iptables and ip6tables)

| | |
|---|---|
| **What** | One chain `wilab-in-<interface>` in the IPv4 and the IPv6 `filter` tables. The first rule of `INPUT` jumps to it for the packets that arrive on the interface of the access point (comment `wilab-guard-<interface>`). If the kernel has no IPv6 (`ipv6.disable=1`, no `/proc/net/if_inet6`), only the IPv4 chain is installed: ip6tables cannot work, and a client cannot reach the host over IPv6. |
| **When** | Each access point. Wi-Lab installs the host guard before hostapd starts (see below). |
| **Reversible** | Yes. Wi-Lab removes the chain when the access point stops. When the service starts, it removes the chains of the last run. |

Effect: the clients of the access point cannot connect to the Wi-Lab host (SEC-3). This
includes the API, SSH (also through IPv6 link-local) and all other services of the host. The
clients can use only:

- DHCP (UDP 67)
- ICMP (for example, a ping to the gateway) and ICMPv6
- with the captive portal: DNS (UDP and TCP 53) and the portal page (`captive_portal_port`)

The host guard has no effect on the forwarded traffic (Internet, isolation).

**The order of the start.** Wi-Lab does the stages of a start in this sequence:

1. If the Internet is disabled: the Internet block (`wilab-block-<interface>`).
2. The host guard.
3. The isolation rules.
4. hostapd: the access point transmits.
5. The gateway address on the interface.
6. dnsmasq (DHCP).
7. The captive portal, if the request enables it.
8. NAT, if the Internet is enabled.

Thus the host guard and the isolation rules are in place before the access point transmits. A
client that connects immediately cannot connect to the host or to the other access points
(FS-14). `GET /access-point/{reservation_id}` shows the access point as started only after
the last stage.

- If a stage fails, the start fails: Wi-Lab stops the access point and removes what the stages
  installed. A failure of the host guard stage has the message "Failed to protect host". The answer shows the
  stage in `error.stage` (see [API client guide](api/4.2.0/api-client-guide-4.2.0.md)).
- If the jump rule disappears while the access point runs, the watchdog restarts the access
  point.

```bash
# Inspect the host guard
sudo iptables -S INPUT | grep wilab-guard
sudo iptables -S wilab-in-<interface>
sudo ip6tables -S INPUT | grep wilab-guard
```

### 6. Exclusion from the host network manager

| | |
|---|---|
| **What** | A runtime rule of systemd-networkd marks the Wi-Lab antennas as unmanaged. |
| **When** | The discovery adds an antenna. |
| **Effect** | Only on the Wi-Lab antennas. |
| **Reversible** | Yes. The file is in `/run`, thus a reboot removes it. Wi-Lab writes it again when it starts. |

```bash
cat /run/systemd/network/00-wilab-unmanaged.network
networkctl list
```

Wi-Lab does not support NetworkManager and does not communicate with it. While NetworkManager
runs, it can take an antenna back and stop an access point. Wi-Lab needs Ubuntu Server with the
host network on systemd-networkd.

Recommendations:

- Do not connect the Wi-Lab host to its network through Wi-Fi.
- Do not use Wi-Fi interfaces outside Wi-Lab on the host. If one is necessary, put it in the
  configuration with `disable: true`.

### 7. State of the Wi-Fi interface

| | |
|---|---|
| **What** | Wi-Lab sets the interface of the antenna to AP mode. |
| **When** | An access point starts. |
| **Effect** | Other applications cannot use the interface. |
| **Reversible** | Yes. When the access point stops, Wi-Lab sets the interface to managed mode and leaves it down. |

How Wi-Lab starts and stops the interface:

- Only hostapd sets the interface up. DHCP does not change the state of the interface.
- Wi-Lab reads the private control socket of hostapd to make sure that the access point is
  enabled. Only then does it assign the gateway address and start dnsmasq.
- This prevents an unnecessary down and up cycle. It does not repair a failure of the driver or
  of the firmware.
- hostapd runs in the foreground, as a child process of Wi-Lab. Wi-Lab makes sure that this
  process is stopped before it resets the interface. The cleanup after a timeout of the start
  does not use a PID file.
- If a start fails, Wi-Lab tries a rollback before the antenna can be used again.
- If Wi-Lab cannot stop the process or cannot reset the interface, it does not assign the antenna
  to a new reservation.

Radio failures during a start: Wi-Lab starts the access point again on the same antenna, in the
same create request. The limits (3 starts 1 s apart, then one more start after 5 s and one after
10 s, then the quarantine of the antenna) are in "Retry layers" of
[Architecture](architecture.md). The watchdog, the limits of its restarts and the quarantine are
also in that document. What the API client must do is in
[API client guide](api/4.2.0/api-client-guide-4.2.0.md).

Locks and status:

- Wi-Lab does the starts and the cleanups of one antenna in sequence. Different antennas do not
  wait for each other.
- An antenna stays held until its cleanup is successful, also after the reservation expires.
- If the cleanup of a failed start is not safe, Wi-Lab invalidates the reservation ID and puts
  the antenna in quarantine.
- `GET /api/v2/status` does not run a cleanup, does not wait for a start, and runs no host
  command. A background task does the health checks again every 10 s.

---

## Safety protections

### Subnet isolation

Each access point has its own `/24` subnet. With the example configuration:

- First access point: `192.168.120.0/24`
- Second access point: `192.168.121.0/24`
- Third access point: `192.168.122.0/24`

Rules:

- The clients of one access point **cannot** communicate with the clients of a different access
  point (`wilab-isolation` rules). The isolation is always active (NET-4).
- This is true for each value of `dhcp_base_network`, not only for `192.168.*` (NET-3).
- The clients of the same access point can communicate with each other, as on each Wi-Fi network.
- The clients cannot connect to the Wi-Lab host (host guard, section 5). Thus they cannot go
  through the host to a different subnet.
- Wi-Lab installs the isolation rules and the host guard before the access point transmits (see
  the order of the start in section 5).

### Specific rules

Each Wi-Lab rule has a source filter, a destination filter or an interface filter. Thus the rules
have no effect on other traffic. The only exception is `wilab-protect-existing` (section 3).

```bash
# Correctly scoped NAT rule
iptables -t nat -A POSTROUTING -s 192.168.120.0/24 -o ens18 -j MASQUERADE

# NOT a global MASQUERADE (which would be dangerous)
```

### SSH

The isolation rules match only the traffic between two Wi-Lab subnets
(`-s <AP subnet> -d <AP subnet>`). They have no effect on SSH or on other traffic of the
management network.

---

## Subnet conflicts

**WARNING: if an access point uses the same subnet as the host network, the host can lose all its
network connections, SSH included.**

### What Wi-Lab does

Before each start of an access point, Wi-Lab reads the IPv4 routes of the host. It does not use a
`/24` subnet that overlaps one of them.

- Example: the base is `192.168.9.0/24` and the host LAN is `192.168.10.0/24`. The first two
  access points use `192.168.9.0/24` and `192.168.11.0/24`.
- Wi-Lab does not use the default route in this check.
- If Wi-Lab cannot read the routes, the access point does not start.
- If no subnet is free up to the third octet 255, the access point does not start.
- In the two cases, the access points that run continue to run.

Wi-Lab does this check only when an access point starts. It does not find a host network that
appears while an access point runs.

### Symptoms of a conflict

- The SSH connection stops immediately after an access point starts.
- The host has no network connection.
- A reboot or the console is necessary to recover.

### Prevention

Set `dhcp_base_network` to a range that the host and its networks do not use.

```yaml
# In config.yaml

# Step 1: Check your host subnet
# $ ip addr show | grep "inet "
# Example: inet 192.168.10.113/24

# Step 2: Use a different subnet for WiFi
# ✅ CORRECT
dhcp_base_network: "192.168.120.0/24"

# ❌ WRONG (if host is on 192.168.10.x)
dhcp_base_network: "192.168.10.0/24"
```

To recover, use the scripts of "Issue 4" in [Troubleshooting](troubleshooting.md).

---

## Diagnostics and monitoring

Replace the interface name in the examples with the interface name of your antenna.

### Check the state of a Wi-Fi interface

```bash
# List WiFi interfaces
iw dev

# Check mode and administrative state after a successful network stop
iw dev wlx782051245264 info
ip -br link show wlx782051245264

# Check TX power capabilities
iw dev wlx782051245264 info | grep -i "tx power"
```

On the MT7921U, `iw` always shows 3 dBm. Refer to "Issue 5" in
[Troubleshooting](troubleshooting.md).

### Check the iptables rules

```bash
# View FORWARD chain (routing rules)
sudo iptables -L FORWARD -n -v -x

# View NAT table (Internet access rules)
sudo iptables -t nat -L POSTROUTING -n -v -x

# Check IP forwarding status
cat /proc/sys/net/ipv4/ip_forward
# Output: 1 (enabled) or 0 (disabled)
```

### Check the active access points

```bash
# Use Swagger UI to inspect active networks and interface state:
# http://localhost:8080/docs

# Check hostapd processes
ps aux | grep "[h]ostapd"

# Check dnsmasq processes
ps aux | grep "[d]nsmasq"
```

### Read the service logs

```bash
# Real-time logs
sudo journalctl -u wi-lab.service -f

# Last 50 lines
sudo journalctl -u wi-lab.service -n 50

# Since last boot
sudo journalctl -u wi-lab.service -b

# Errors only
sudo journalctl -u wi-lab.service | grep -i "error\|critical"

# Last hour
sudo journalctl -u wi-lab.service --since "1 hour ago"
```

---

## Good practices

### Tests before deployment

1. Find the subnet of the host: `ip addr show | grep "inet "`.
2. Select a subnet for the access points that causes no conflict, for example `192.168.120.0/24`.
3. Start and stop an access point. Make sure that SSH stays available.
4. Connect a client. Make sure that it gets an IP address.
5. Look for errors in the logs: `sudo journalctl -u wi-lab.service -f`.

### Continuous monitoring

```bash
# Monitor WiFi processes
watch -n 2 'ps aux | grep -E "[h]ostapd|[d]nsmasq"'

# Monitor iptables changes
watch -n 2 'sudo iptables -L FORWARD -n | tail -10'

# Monitor service health
watch -n 5 'sudo systemctl status wi-lab.service'
```

### Backup of the configuration

```bash
# Backup current iptables state BEFORE running Wi-Lab
sudo iptables-save > ~/.iptables-backup-pre-wilab.rules

# If needed, restore
sudo iptables-restore < ~/.iptables-backup-pre-wilab.rules

# Backup config and service file
cp config.yaml config.yaml.backup
sudo cp /etc/systemd/system/wi-lab.service /etc/systemd/system/wi-lab.service.backup
```

### The reservation controls the life of the access point

- An API client must reserve an antenna before it creates an access point. The reservation has a
  `duration_seconds`.
- When the reservation expires, Wi-Lab stops the access point and does the cleanup.
- Wi-Lab does not assign an antenna to a new reservation until the cleanup of its last access
  point is complete.
- If the cleanup fails, the antenna stays held. API clients can reserve the other free antennas.
- A release always answers `200`, also for the release of all reservations. The server does a
  failed cleanup again in the background: after 5 s, 15 s, 60 s, then every 5 min.
- During this time, `GET /api/v2/status` shows `cleanup_failed` in `service.degraded_reasons`.
  A reservation request that needs that antenna answers `409 / 1005`.

The full procedure for an API client is in [API client guide](api/4.2.0/api-client-guide-4.2.0.md).

---

## Checklist before deployment

Before you use Wi-Lab in production:

- [ ] The subnet of the host is known: `ip addr show | grep "inet "`
- [ ] The subnet of the access points is in a different range (for example, `192.168.120.0/24`)
- [ ] The start and the stop of an access point are tested
- [ ] SSH stays available during the tests
- [ ] The monitoring of the service logs is in place
- [ ] A backup of the iptables rules is available
- [ ] The network configuration is written down
- [ ] The recovery procedures are written down
- [ ] The automatic start after a reboot is tested

---

## More resources

- **iptables documentation:** https://linux.die.net/man/8/iptables
- **iw usage:** https://wireless.wiki.kernel.org/en/users/Documentation/iw
- **hostapd:** https://w1.fi/hostapd/
- **dnsmasq:** http://www.thekelleys.org.uk/dnsmasq/doc.html
- **systemd journalctl:** `man journalctl`
