# Feature: DNS Query Log and Traffic Analysis of the Clients

**Priority:** 5.0.0  
**Status:** TO DECIDE (the scope and the method are not defined)  
**Estimated Effort:** to define  

## Description

Version 5.0.0 must add two functions for each access point:

1. A DNS server that records each DNS query of the clients of the access point.
2. An analysis of the traffic of the clients.

The scope (how much data) and the method (how) are not defined. This document collects the
facts and the questions for that decision.

## Current Behaviour (4.x)

- The DHCP answer gives the clients the `dns_server` of `config.yaml` (an external server).
  The clients send their DNS queries directly to that server. Wi-Lab does not see them.
- dnsmasq runs only as a DHCP server (`port=0`, in `wilab/network/dhcp.py`).
- With a captive portal, dnsmasq also answers DNS, but only to send each name to the gateway
  (`address=/#/<gateway>`).

## DNS Query Log: Facts for the Decision

- dnsmasq can be the DNS server of the access point: it listens on the gateway, sends the
  queries to `dns_server`, and records each query (`log-queries`, `log-facility`).
- The DHCP answer then gives the gateway as the DNS server.
- A record has the IP address of the client. The DHCP leases give the MAC address for that IP.
- Some clients do not use the DNS server of the DHCP answer:
  - A fixed DNS server in the client (for example `8.8.8.8`): a NAT rule can send all the
    traffic to port 53 to the gateway.
  - DNS over TLS (port 853): Wi-Lab can block it, and then most clients use port 53 again.
  - DNS over HTTPS (port 443): Wi-Lab cannot see it or separate it from other HTTPS traffic.
- The same DNS server is necessary for [dns-manipulation.md](dns-manipulation.md).
  Design the two functions together.

## Traffic Analysis: Possible Levels

| Level | Data | Source | Existing proposal |
|-------|------|--------|-------------------|
| 1 | Bytes and packets of the interface | `/proc/net/dev` | [interface-traffic.md](../../observability/interface-traffic.md) |
| 2 | Bytes and packets of each client | counters, `iw station dump` | [client-statistics.md](../../4.x/activities/client-statistics.md) |
| 3 | Connections of each client: destination, port, protocol, bytes | `conntrack` | none |
| 4 | The server names of TLS connections (SNI) | packet inspection | none |
| 5 | All the packets, for Wireshark | `tcpdump` | [packet-capture.md](packet-capture.md) |

## Open Questions

1. Which levels are necessary for the tests? Start with the DNS log and level 3?
2. The API: a list to read (`GET`), a download, or events ([event-stream.md](event-stream.md))?
3. How long does Wi-Lab keep the data? Is the data deleted at the end of the reservation?
4. What are the limits of size and of CPU on the lab VM?
5. Privacy: the records show the activity of real devices. Who can read them?
6. Must the DNS server be optional for each access point, or always on?

## Breaking Changes

- To decide. A DNS server on the gateway changes the `dns_server` that the clients receive.
