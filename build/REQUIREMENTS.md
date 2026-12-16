# Public-source requirements

| ID | Requirement | Main check |
| --- | --- | --- |
| R1 | Select exact URLs/IDs, inclusive newest-through or bounded ranges, or all Videos | Exact scope/order tests |
| R2 | Show menu titles/count before requesting captions | Declined-review test |
| R3 | Keep every run isolated and resumable | Workflow and receipt tests |
| R4 | Preserve original caption wording and label text overrides | Assembly/provenance tests |
| R5 | Require full verification before complete delivery | Tampering and missing-input tests |
| R6 | Offer explicit old-data choices and recoverable cleanup | Lifecycle and filesystem tests |
| R7 | Provide Windows and Debian/XFCE launch paths | Platform-specific process/shell fixtures |
| R8 | Offer a useful offline first result without an account | Synthetic demo |
| R9 | Ship no private runtime data or personal history | Allowlist, scanner, ZIP inventory and review |
| R10 | Document limits, data locations, recovery and actual evidence | Human guides, current verification, and disclosed limits |
| R11 | Provide a visible launcher, editable Input request and verified Output reading copies without replacing existing results | Desktop process, publication, recovery and privacy fixtures |

Add complexity only when a stated requirement needs it. The current output is a
folder-based tool, not a web app. Keep commands and artifact checks usable without an LLM.
