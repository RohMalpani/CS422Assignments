# Bonus ring: three- or four-host setup

The three-host example configures the **isolated Ethernet adapters** on two
Macs and one Windows computer. The scripts create a directed logical ring
over the shared switch:

| Node | Computer | Ethernet IP | Sends toward |
| --- | --- | --- | --- |
| n1 (rank 0) | Mac 1 | `10.77.0.1` | n2 |
| n2 (rank 1) | Mac 2 | `10.77.0.2` | n3 |
| n3 (rank 2) | Windows | `10.77.0.3` | n1 |

For example, n1's packets for n3 go **n1 → n2 → n3**, even though all three
adapters share a switch. A `/32` host route picks n2 as the next hop; a static
ARP entry pins n2's Ethernet MAC; IP forwarding lets n2 pass the packet on.
The three-host setup below is the configuration already tested. The instructor
also accepts a four-host demonstration; follow the four-host section below
when adding n4. The setup scripts also accept five nodes.

## Before applying anything

1. Copy the whole `assignment5` folder to each machine. Install Python 3.11+
   and the packages in `requirements.txt` on each machine while Internet
   access is available. The venv is **per machine** and is not copied.
2. Plug each Ethernet adapter into the switch. Use only the dedicated Ethernet
   adapters for this experiment. Leave them disconnected from other networks.
   Wi-Fi can remain available during setup for remote login, but all experiment IPs are on
   `10.77.0.0/24` and the scripts bind Gloo to Ethernet. Setup temporarily
   disables IPv6 on the dedicated Ethernet adapter because Gloo otherwise
   selected unreachable IPv6 link-local addresses during testing.
   Run setup from a local terminal or over Wi-Fi: changing the Windows adapter
   binding restarts that adapter and interrupts an SSH session over Ethernet.
3. Enable Remote Login (SSH) on the Macs and OpenSSH Server on Windows if you
   want to launch from another computer. SSH is optional; a terminal on each
   host works too. Make sure you can access each host before changing routes.
4. Discover each **Ethernet** interface name and MAC address:

   - macOS: `networksetup -listallhardwareports`, then `ifconfig enX`.
   - Windows PowerShell: `Get-NetAdapter | Format-Table Name,MacAddress,Status`.

   Write down every participating node's Ethernet MAC. Each setup command needs the **next node's**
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
so they cannot run with three or five ranks; use a two- or four-host run for
those algorithms. The setup commands for the ring topology support three,
four, or five hosts.

`run_all.py` is a **single-machine** benchmark and does not launch remote
processes. For the network experiment, run the per-host launchers above and
record each configuration's rank-0 output in your results.

Each launcher first prints `[rank N] connecting ...`, then `[rank N] Gloo
connected` once all ranks have established their process group. Rank 0 prints
the final timing result; the other ranks return to the prompt without a result
line. If a rank never connects, Gloo exits with a timeout after 90 seconds.

## Four-host demonstration

Keep n1, n2, and n3 in the same order and add n4 after n3. Connect n4's
Ethernet adapter to the switch and assign it `10.77.0.4` (rank 3). The
next-hop MAC passed to each setup script is:

| Node | Next hop | MAC to pass to setup |
| --- | --- | --- |
| n1 | n2 | n2's Ethernet MAC |
| n2 | n3 | n3's Ethernet MAC |
| n3 | n4 | n4's Ethernet MAC |
| n4 | n1 | n1's Ethernet MAC |

First undo the old three-host setup on n1 and n2 with
`sudo ./bonus_ring/mac/cleanup.sh NODE_INDEX 3`, and on Windows n3 with
`.\bonus_ring\windows\Undo-Ring.ps1 -NodeIndex 3 -NodeCount 3` in an
Administrator PowerShell. Keep each host's `.state` file until its matching
undo command completes. Reapply setup on all four hosts with node count `4`.
Use the setup commands above, replacing `3` with `4` and changing n3's
`-NextMac` to **n4's** Ethernet MAC. On n4, use the Mac setup script with
`4 4 IFACE N1_MAC` if it is a Mac, or the Windows setup script with
`-NodeIndex 4 -NodeCount 4 -InterfaceAlias 'ADAPTER' -NextMac 'N1_MAC'`
if it runs Windows. Run the plan without `--apply` or `-Apply` first, then
apply it with administrator privileges. Use the matching verify script with
node count `4` on every host.

For the demonstration, disconnect external networks as requested by the
assignment and use local terminals. Confirm each host can ping and SSH to
the others over `10.77.0.x`. Capture n1-to-n4 traffic on n2 and n3: the
packets should traverse `n1 -> n2 -> n3 -> n4`, with the destination Ethernet
MAC and IP TTL changing at each forwarding host.

### Show the route and ARP entries

Replace `enX` and `Ethernet 3` with the actual Ethernet interface names.
On n1 and n2, the route to n4 should point to the next node, and the ARP
entry should contain that next node's Ethernet MAC. Show each Mac's own
Ethernet MAC with `ifconfig enX | grep ether` so the entries can be compared:

```sh
# n1: destination n4 goes via n2
route -n get 10.77.0.4
arp -n -i enX 10.77.0.2

# n2: destination n4 goes via n3
route -n get 10.77.0.4
arp -n -i enX 10.77.0.3
```

On Windows n3, the next-neighbor entry must contain n4's MAC. Its `/32`
route back to n1 must also use n4 as the next hop:

```powershell
Get-NetAdapter -Name 'Ethernet 3' | Format-Table Name,MacAddress
Get-NetNeighbor -InterfaceAlias 'Ethernet 3' -IPAddress 10.77.0.4 |
    Format-Table IPAddress,LinkLayerAddress,State
Get-NetRoute -InterfaceAlias 'Ethernet 3' -DestinationPrefix '10.77.0.1/32' |
    Format-Table DestinationPrefix,NextHop,InterfaceAlias
```

On n4, show its neighbor entry for n1. Use the command for n4's operating
system:

```sh
arp -n -i enX 10.77.0.1
```

```powershell
Get-NetNeighbor -InterfaceAlias 'ADAPTER' -IPAddress 10.77.0.1 |
    Format-Table IPAddress,LinkLayerAddress,State
```

ARP and routes show the configured next hops; the packet captures below
show which hops were actually used.

### Show the packets crossing n2 and n3

Open a terminal on Mac n2 and start this capture before sending traffic:

```sh
sudo ./bonus_ring/mac/capture.sh enX 1 4
```

In an **Administrator PowerShell** on Windows n3, use the built-in Packet
Monitor to capture ICMP between n1 and n4. Start before the ping, then run
the stop and conversion commands afterward:

```powershell
pktmon filter remove
pktmon filter add RingProof -i 10.77.0.1 10.77.0.4 -t ICMP
pktmon start --capture --comp nics --pkt-size 0 --file-name "$env:TEMP\n3-ring.etl"
```

Then ping n4 from Mac n1:

```sh
ping -c 3 10.77.0.4
```

Now stop the n2 capture with Ctrl-C, and on n3 run:

```powershell
pktmon stop
pktmon etl2txt "$env:TEMP\n3-ring.etl" --out "$env:TEMP\n3-ring.txt" --verbose 3
Get-Content "$env:TEMP\n3-ring.txt"
```

Follow one echo request with IP source `10.77.0.1` and destination
`10.77.0.4`. At n2, the incoming Ethernet frame should have MACs
**n1 -> n2** and the forwarded frame **n2 -> n3**. At n3, the corresponding
frames should have MACs **n2 -> n3** and **n3 -> n4**. The IP source and
destination stay `10.77.0.1 -> 10.77.0.4`; TTL decreases by one at each
router. If the Windows text view is hard to read, convert the same capture
with `pktmon etl2pcap "$env:TEMP\n3-ring.etl" --out "$env:TEMP\n3-ring.pcapng"`
and inspect the Ethernet and IP headers in Wireshark. Save the terminal
output or capture file for the demonstration.

To show the actual collective's packets, run the same capture on n2 with
`sudo tcpdump -enni enX -vv 'tcp and host 10.77.0.1 and host 10.77.0.4'`
while all four ranks run the same algorithm. On n3, repeat the Packet
Monitor commands with `-t TCP` instead of `-t ICMP` and a different ETL
file name to capture the Gloo run. The ping capture gives a clear hop-by-hop
TTL example; the TCP capture ties the route to Gloo's traffic.
[Packet Monitor command reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/pktmon).

Run the same algorithm and message size on all four hosts. For example, use
`./bonus_ring/mac/run_rank.sh 1 4 IFACE ring 1024` on n1, the same command
with node index `2` on n2, and the appropriate Mac or Windows rank launcher
with node index `3` and `4` on n3 and n4. Repeat for `recursive-doubling`,
`swing`, `binary-tree`, and `binomial-tree`; all five algorithms accept four
ranks. Record rank 0's timing output and save the route and capture evidence
for the bonus report and in-person demonstration.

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

For a four-host setup, use `4` as the count on each host's matching cleanup
command; n4 also needs cleanup. The Mac shell scripts have been checked
locally for syntax and dry-run behavior. Actual four-host forwarding and
Windows packet capture must be checked on the connected machines.
