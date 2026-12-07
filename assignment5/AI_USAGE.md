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
AI also traced the remaining Windows/macOS Gloo failure to the OS-specific
`sockaddr` byte layout in Gloo's address exchange (by logging store traffic)
and wrote `portable_store.py` with unit tests to translate it.
