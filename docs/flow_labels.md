# Flow-line labels (cycle 3)

Requested in the supervisor evaluation of Report #2 (item 6): evaluate against the whole
vulnerability flow, not only the sink line.

**Rule.** `flow_lines` lists every line of the case file through which the tainted value or the
weak object passes, from its source or definition to the sink: the source (a request read or a
function parameter that receives untrusted input), each line that builds or carries the value, and
the sink. Imports, decorators and unrelated statements are not flow lines. Configuration weaknesses
without a data flow (e.g. `verify=False`, `debug=True`, `chmod 0o777`) have only their defining line.

**Scope.** All 29 vulnerable cases of the dev and holdout sets. The sink labels are unchanged and
are still reported. Safe cases have no flow lines.

**Disclosure.** The flow lines were added on 04.12.2026, after the cycle-2 results (which showed the
off-target records) had been seen. They were written from the code alone, by the rule above, and
the rule was fixed before any re-scoring; `sink_lines ⊆ flow_lines` is checked automatically.
