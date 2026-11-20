# Operating limits

## Resource Constraints

| Setting | Default |
|---|---|
| max_parallel_teammates | 1 across the dependent stages |
| total_wall_clock_budget | Use the run's available session budget |
| total_token_budget | Use the user's configured WorkSwarm budget |

## Behavioral Constraints

The three roles use one frozen configuration and separate output responsibilities. The auditor uses raw prices, exported portfolios and certificates. The optimizer preserves every failure. Use the fixed encoder on CPU.

## Failure Handling

A missing filing, invalid price panel, failed solver check or inconsistent audit stops the run. Give the responsible role the command, case, date and diagnostic. Retry in a new result directory after correcting the input or code.
