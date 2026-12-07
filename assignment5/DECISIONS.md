# Decisions

- Start with ring AllGather and one worker script so the point-to-point data
  flow can be checked before adding the other collective schedules.
- Use one `uint8` element per message byte, so the requested size is the
  actual size contributed by each rank.
- Time each rank locally after a barrier, then report the slowest rank's time.
  The timing exchange happens after the measured algorithm call.
- Provide `run_local.py` for single-machine runs because `torchrun` stalled in
  rendezvous on the tested Mac, while direct rank launch completed correctly.
- Implement recursive doubling and Swing for power-of-two rank counts first,
  matching their simple logarithmic schedules and the 2/4/8-rank experiments.
- Precompute each rank's block owners from the deterministic partner schedule.
  This avoids exchanging extra metadata with every data message.
- Use a heap-shaped binary tree and a doubling binomial tree, both rooted at
  rank 0, to make their different forwarding schedules easy to compare.
- Use one local runner for 30 distinct configurations and save median
  slowest-rank times to CSV before plotting, so figures can be regenerated.
- Cap the local message-size sweep at 1 MiB per rank to keep eight-rank
  AllGather memory use manageable on one laptop.
- Use a dedicated `10.77.0.0/24` Ethernet subnet, next-neighbor static ARP,
  and `/32` routes for the bonus ring rehearsal. Keep setup dry-run by default
  and save prior host settings for cleanup.
- Temporarily disable IPv6 on only the dedicated Ethernet adapters for the
  bonus run and restore its prior state in cleanup. Gloo selected IPv6
  link-local addresses despite an attempted per-worker IPv4 option; the
  installed PyTorch version ignored that backend option.
- Wrap the Gloo rendezvous store in `PortableStore` (`portable_store.py`) so
  macOS and Windows ranks can connect. Gloo publishes each peer address as a
  raw 136-byte `sockaddr_storage` + sequence-number record; macOS writes
  `[sa_len=16][family=2]` and Windows writes `family=2` as a 2-byte value, so
  each side read the other's address family as garbage (Windows crashed in
  `connectContexts`, the Mac aborted with "Cannot close pair while waiting on
  connection"). Mac-to-Mac runs through the Windows router worked, which
  ruled out routing and firewalls. Confirmed the record format by logging a
  local Windows run's store traffic; the wrapper stores the Windows/Linux
  layout and converts on macOS. Only the first two bytes differ, since port
  and IPv4 address sit at the same offsets on both.
- Keep `PortableStore` records at 136 bytes. A brief 68-byte variant was
  reverted: logging a Windows 3-rank run shows Windows writes 136-byte
  records (272 bytes for two peers, sequence number at byte 128), and the
  68-byte variant reproduced the `136 vs 68` failure exactly. Set
  `BONUS_STORE_DEBUG=1` to print every address record each rank writes and
  reads, before and after conversion, instead of inferring sizes from errors.
