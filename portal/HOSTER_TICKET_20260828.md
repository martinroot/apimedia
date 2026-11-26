# Severe packet loss on 146.103.41.33 — first hop

**VPS:** 146.103.41.33 (CloudVPS116913.qcb1nu), gateway 146.103.41.254
**Started:** intermittent since 2026-07-24, sharply worse on 2026-08-28 from ~09:00 UTC
**Impact:** the service is effectively offline — inbound HTTPS from Cloudflare stopped
reaching nginx for a full hour (00:00–01:00 in the samples below), and outbound API
calls fail at connection setup.

## Measurements from inside the VM

ICMP to the default gateway (first hop, 0.3 ms RTT, 2 packets/second — not a rate-limit
pattern):

    20 packets transmitted,  0 received, 100% packet loss
    20 packets transmitted,  6 received,  70% packet loss
    30 packets transmitted,  9 received,  70% packet loss

ICMP to 1.1.1.1:

    20 packets transmitted, 13 received, 35% packet loss
    20 packets transmitted,  4 received,  80% packet loss

Outbound UDP:53 to public resolvers: 0/20 queries answered (dig @8.8.8.8, 2 s timeout).
Outbound TCP:443: 5/5 requests to our own Cloudflare-fronted hostname timed out at 15 s.

Kernel TCP counters (18 h uptime) — nearly every retransmit is a SYN, i.e. connections
die at the handshake while established sessions stay healthy:

    TcpOutSegs           1260608
    TcpRetransSegs         25211
    TcpExtTCPSynRetrans    23081
    TcpAttemptFails         1248

## What we ruled out on our side

- eth0: 0 RX errors, 0 TX errors, 0 carrier changes, 2207 RX dropped over 18 h; no link
  flaps in dmesg.
- Load average 0.04, 1.4 GB RAM available, disk 19 % used.
- conntrack 61 / 65536; iptables INPUT/OUTPUT policy ACCEPT with no drop rules.
- Loss reproduces against the gateway itself, so it is not routing or a remote peer.

## Request

Please check the host node and the switch port for 146.103.41.33 for packet loss,
a rate limiter, or a failing uplink. We can leave a continuous ping running and
provide timestamps on request.
