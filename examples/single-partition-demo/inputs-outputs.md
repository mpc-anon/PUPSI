# Single-partition input/output check

| d | S deletes | S inserts | S after update | R deletes | R inserts | R after update | Actual R intersection | Check |
|---|---|---|---|---|---|---|---|---|
| 0 | {} | {} | {a,b,c,d} | {} | {} | {c,d,e,f} | {c,d} | PASS |
| 1 | {c} | {g} | {a,b,d,g} | {c,d} | {g} | {e,f,g} | {g} | PASS |
| 2 | {a} | {e} | {b,d,e,g} | {f} | {b} | {b,e,g} | {b,e,g} | PASS |
| 3 | {g} | {c} | {b,c,d,e} | {g} | {c} | {b,c,e} | {b,c,e} | PASS |
| 4 | {} | {} | {b,c,d,e} | {} | {} | {b,c,e} | {b,c,e} | PASS |
