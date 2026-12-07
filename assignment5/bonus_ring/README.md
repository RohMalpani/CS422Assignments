# Bonus ring: three-host rehearsal

> **Mixed macOS/Windows Gloo limitation:** The network setup and forwarding
> work with two Macs and one Windows PC, and a two-rank Mac-to-Mac Gloo run
> succeeds through the Windows router. A native Windows rank cannot join the
> Mac ranks with the tested PyTorch Gloo `uv` transport: Gloo exchanges raw
> `sockaddr_storage` bytes, whose IPv4 address-family layout differs between
> macOS and Windows. The observed mixed-OS run aborts in `uv/pair.cc` while
> connecting peers, before the AllGather algorithm starts. For the collective
> demonstration, use machines running the same OS (for example, additional
> Macs), or run every rank in compatible Linux environments with Ethernet
> connectivity. Retrying the native Windows rank, changing the message size,
> or adjusting the ring routes will not fix this transport mismatch.

> Source: [Gloo UV address serialization](https://github.com/pytorch/gloo/blob/main/gloo/transport/uv/address.cc),
> [Apple `sockaddr_in` layout](https://developer.apple.com/library/archive/documentation/NetworkingInternet/Conceptual/NetworkingTopics/Articles/UsingSocketsandSocketStreams.html),
> [Windows `sockaddr_in` layout](https://learn.microsoft.com/en-us/windows/win32/winsock/sockaddr-2).

These scripts configure the **isolated Ethernet adapters** on two Macs and one
Windows computer. They create a directed logical ring over the shared switch:

| Node | Computer | Ethernet IP | Sends toward |
| --- | --- | --- | --- |
| n1 (rank 0) | Mac 1 | `10.77.0.1` | n2 |
| n2 (rank 1) | Mac 2 | `10.77.0.2` | n3 |
| n3 (rank 2) | Windows | `10.77.0.3` | n1 |

For example, n1's packets for n3 go **n1 → n2 → n3**, even though all three
adapters share a switch. A `/32` host route picks n2 as the next hop; a static
ARP entry pins n2's Ethernet MAC; IP forwarding lets n2 pass the packet on.
The three-host setup is a rehearsal. The assignment's five-host bonus still
requires two more computers and a five-host demonstration. The setup scripts
also accept five nodes when those computers are available.

## Before applying anything

1. Copy the whole `assignment5` folder to each machine. Install Python 3.11+
   and the packages in `requirements.txt` on each machine while Internet
   access is available. The venv is **per machine** and is not copied.
2. Plug each Ethernet adapter into the switch. Use only the dedicated Ethernet
   adapters for this experiment. Leave them disconnected from other networks.
   Wi-Fi can remain available for remote login, but all experiment IPs are on
   `10.77.0.0/24` and the scripts bind Gloo to Ethernet. Setup temporarily
   disables IPv6 on the dedicated Ethernet adapter because Gloo otherwise
   selected unreachable IPv6 link-local addresses during the three-host test.
   Run setup from a local terminal or over Wi-Fi: changing the Windows adapter
   binding restarts that adapter and interrupts an SSH session over Ethernet.
3. Enable Remote Login (SSH) on the Macs and OpenSSH Server on Windows if you
   want to launch from another computer. SSH is optional; a terminal on each
   host works too. Make sure you can access each host before changing routes.
4. Discover each **Ethernet** interface name and MAC address:

   - macOS: `networksetup -listallhardwareports`, then `ifconfig enX`.
   - Windows PowerShell: `Get-NetAdapter | Format-Table Name,MacAddress,Status`.

   Write down n1, n2, and n3 MACs. Each setup command needs the **next node's**
   MAC, not its own. Do not use the Wi-Fi MAC.

On each Mac, from `assignment5`:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On Windows, from `assignment5` in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Plan, apply, and inspect

Replace `enX`, `Ethernet`, and the example MACs with your actual adapter names
and next-node MACs. The setup commands print a plan until `--apply` or
`-Apply` is supplied. Run them from each machine's `assignment5` folder.

**Mac 1 (n1):** pass n2's MAC.

```sh
./bonus_ring/mac/setup.sh 1 3 enX aa:bb:cc:dd:ee:02
sudo ./bonus_ring/mac/setup.sh 1 3 enX aa:bb:cc:dd:ee:02 --apply
./bonus_ring/mac/verify.sh 1 3 enX
```

**Mac 2 (n2):** pass n3's Windows Ethernet MAC.

```sh
./bonus_ring/mac/setup.sh 2 3 enX aa:bb:cc:dd:ee:03
sudo ./bonus_ring/mac/setup.sh 2 3 enX aa:bb:cc:dd:ee:03 --apply
./bonus_ring/mac/verify.sh 2 3 enX
```

**Windows (n3):** pass n1's MAC. Run PowerShell as Administrator for `-Apply`
and undo. If script execution is blocked, start a session with
`powershell.exe -NoProfile -ExecutionPolicy Bypass` and run the commands there.

```powershell
.\bonus_ring\windows\Setup-Ring.ps1 -NodeIndex 3 -NodeCount 3 -InterfaceAlias 'Ethernet' -NextMac 'AA-BB-CC-DD-EE-01'
.\bonus_ring\windows\Setup-Ring.ps1 -NodeIndex 3 -NodeCount 3 -InterfaceAlias 'Ethernet' -NextMac 'AA-BB-CC-DD-EE-01' -Apply
.\bonus_ring\windows\Verify-Ring.ps1 -NodeIndex 3 -NodeCount 3 -InterfaceAlias 'Ethernet'
```

The apply scripts save prior forwarding, redirect, IPv6, and DHCP settings in
`bonus_ring/.state/` so their cleanup scripts can restore them. Keep that
folder on each machine until cleanup. If setup stops partway through, run the
matching cleanup script before trying again.

## Prove the path

On Mac 2, capture Ethernet headers and IP time-to-live values:

```sh
sudo ./bonus_ring/mac/capture.sh enX
```

While the capture runs, on Mac 1 run `ping -c 3 10.77.0.3`. The request should
appear on Mac 2's Ethernet adapter with a destination MAC of **n2**, then
leave it with destination MAC **n3** and TTL decreased by one. A successful
ping alone proves reachability; the capture proves forwarding through n2.
Save the capture output or a screenshot for the report. The reply takes the
direct n3 → n1 edge of this directed ring.

## Run the collectives

Update `worker.py` and the rank launchers on every computer before running.
The launchers set `BONUS_RING_IP=10.77.0.<node>` so Gloo binds to that exact
IPv4 address. Selecting only an Ethernet interface is insufficient when it
also has an automatically assigned `169.254.x.x` address. The worker uses a
registered backend factory to pass the explicit device directly to Gloo;
some PyTorch versions ignore Gloo options supplied to `init_process_group`.
This still uses Gloo for all communication. Startup messages show the selected
IP, successful initialization, and correctness completion. Initialization and
Gloo operations use a 90-second timeout for bonus runs.

Start the same algorithm and message size on all three hosts within a short
time of each other. Each process waits for the others at rendezvous. The rank
printed by `worker.py` is node index minus one. Run from `assignment5`:
Use the updated setup scripts on **every** host. If you applied an older
version, first run its matching cleanup command below, then apply setup again
with the correct MAC. This clears the old state file and disables IPv6 on the
Ethernet adapter so Gloo uses the configured IPv4 addresses.

```sh
# Mac 1
./bonus_ring/mac/run_rank.sh 1 3 enX ring 1024
# Mac 2, in its terminal or SSH session
./bonus_ring/mac/run_rank.sh 2 3 enX ring 1024
```

```powershell
# Windows, in its PowerShell session
.\bonus_ring\windows\Run-Rank.ps1 -NodeIndex 3 -NodeCount 3 -InterfaceAlias 'Ethernet' -Algorithm ring -MessageBytes 1024
```

Repeat with `binary-tree` and `binomial-tree`. Rank 0 prints the median time
after correctness checks, two warmups, and five measured runs. Recursive
doubling and Swing require a power-of-two rank count in this implementation,
so they cannot run with three or five ranks; use a two-host run or add a fourth
host for those algorithms. The setup commands for the ring topology itself
support three or five hosts.

`run_all.py` is a **single-machine** benchmark and does not launch remote
processes. For the network experiment, run the per-host launchers above and
record each configuration's rank-0 output in your results.

Each launcher first prints `[rank N] connecting ...`, then `[rank N] Gloo
connected` once all ranks have established their process group. Rank 0 prints
the final timing result; the other ranks return to the prompt without a result
line. If a rank never connects, Gloo exits with a timeout after 90 seconds.

## Undo

Run cleanup on each host before disconnecting the switch or repurposing its
Ethernet adapter:

```sh
sudo ./bonus_ring/mac/cleanup.sh 1 3  # Mac 1
sudo ./bonus_ring/mac/cleanup.sh 2 3  # Mac 2
```

```powershell
.\bonus_ring\windows\Undo-Ring.ps1 -NodeIndex 3 -NodeCount 3
```

The Mac shell scripts have been checked locally for syntax and dry-run
behavior. Actual forwarding and Windows PowerShell behavior still require
testing on your three connected machines; inspect `verify` and the capture
before taking benchmark measurements.
