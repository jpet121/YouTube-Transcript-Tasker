# Recover a stopped task

| What you see | Meaning | Next step |
| --- | --- | --- |
| Library unavailable | Setup is incomplete in this Python environment | Run `setup`, then `doctor` |
| Cutoff has zero or several matches | The title does not identify one boundary | Inspect the catalog and correct the title |
| Exact video is not in the catalog | Wrong channel, wrong URL, or ineligible live item | Check the source and the Live preference |
| Direct requests are restricted | YouTube has limited caption access | Respect the saved cooldown; use normal browser fallback if available |
| Transcript missing | No usable source was collected | Inspect the collect report; do not mark the run complete |
| Receipt, input or output changed | Saved bytes differ from the checked version | Review the change, then explicitly rerun the owning stage |
| Cleanup pending | Some confirmed cleanup remains unfinished | Fix the reported filesystem problem, then use `data finish` |
| Workspace/run locked | Another process may be using it | Wait; inspect a stale lock only after its process stops |

## Stop and resume

Press Ctrl+C in the terminal. The tasker saves progress and releases its locks on
normal interruption. Resume the same run with `resume --run-id RUN_ID`. A forced
process kill can leave a stale lock. Confirm the recorded process has stopped before
removing that lock. Do not change a request or selection to turn a resume into a new scope.

## Browser captions

Follow [Browser fallback](BROWSER-FALLBACK.md). Capture the normal transcript panel,
import the result, then resume. A screenshot of a few lines is not a full transcript.
The tool does not change IPs, solve CAPTCHAs or bypass access controls.

## Windows launch rejection

Use the `new` command. See [Launch troubleshooting](LAUNCH-TROUBLESHOOTING.md) for the
known host filter collision with the legacy `start` alias and a URL. An unknown
policy rejection needs diagnosis, not encoded inputs or weaker safety settings.

## Remove the tool

There is no global install or scheduled job. Close its terminal and files, then
remove the copied folder when you no longer need its local data. Keep any outputs
or archives you need first. The Debian virtual environment and installed libraries
are under `.runtime/` in that folder.
