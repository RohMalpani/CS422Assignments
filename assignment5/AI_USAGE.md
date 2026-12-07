# AI usage

AI helped explain the assignment, implement the three AllGather and two
Broadcast algorithms, build the worker, local launcher, experiment runner, and
plots, check the code with local multi-rank runs, and draft the report. The group
must review and understand the algorithms, code, and reported results before
submission and the oral exam.

AI also drafted the optional Mac and Windows network setup and launch scripts
in `bonus_ring/`. The group must test forwarding and captures on the physical
machines before using network measurements in the report.
AI also diagnosed a Gloo IPv6 link-local timeout, found that the installed
PyTorch version ignored the attempted IPv4 process-group option, and updated
the setup/cleanup scripts to use IPv4 on the dedicated Ethernet adapters.
AI inspected Gloo's UV address serialization and platform socket layouts to
explain the mixed macOS/Windows connection failure. This diagnosis is based on
the source code and the group's three-host and two-host runs; a same-OS
five-host collective run has not yet been demonstrated.
