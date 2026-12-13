# Figure definitions

Online time is measured AFTER both owners finish their local update preparation,
including the receiver insertion snapshot and pre-serialized encrypted coefficients.
It includes cache publication/installation, new-cache-dependent evaluation,
decryption, matching/OT, result maintenance and synchronization. Readiness control
and full-round/preparation costs are separately retained. No CPU-only claim.

The six online-time panels separate insertion, deletion and mixed updates, under
LAN and WAN. Every curve fixes one actual initial N per party. u=16/32/64 is total
changes PER PARTY; mixed deletes u/2 and inserts u/2. Points are three-target means;
whiskers are the observed min/max within the same session, not confidence intervals.
Horizontal axes use base-2 logarithmic spacing for the observed u=16,32,64.
Each target has a real inverse. No OT/randomness rollback or artificial coordinate
offsets. Axis ranges are individually fitted to each panel; all begin at zero.

The local-preparation figure uses actual LAN-phase local measurements. This is
owner-local elapsed before readiness, reported as the per-round maximum across
owners and averaged over three targets. Work is not assumed free or omitted.

The communication figure deliberately shows ONE recorded configuration,
N=2^16 under LAN, to avoid overlapping nearly identical byte curves. It is actual
bidirectional online application traffic, MB=10^6 bytes, excluding TCP/IP overhead.
All other sizes/profiles remain in JSON/CSV. No extrapolated point is inserted.

One real partition, one arithmetic process per owner, owners concurrent. RR22 is
one thread during initial O0 only. Initial state/caches are established once per
N and reused through continuously advancing LAN/WAN update phases. Dataset pools
are committed before a routing seed and deterministically selected to control
distinct affected buckets across sizes; this is not unbiased random routing.
Legacy Paillier1024. Source/build hashes and full timing definitions accompany
the dataset. Three actual initial sizes and three actual update sizes, no global
sixteen-partition projection. Full raw oracle checks cover all 327 states.
