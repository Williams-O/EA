# Development Workflow

This repository uses a simple branch workflow to keep the stable version separate from ongoing work.

## Branches
- `main`: stable baseline and milestone releases. Keep this branch clean.
- `development`: integration branch for completed, reviewed features.
- `feature/*`: branches for individual tasks, fixes, or phases. Open pull requests into `development`.

## Workflow
1. Start a feature branch from `development`.
2. Make one focused change at a time and commit it with a clear message.
3. Run the tests locally (Python 3.13 is the current project environment).
4. Open a pull request from the feature branch into `development`.
5. Review the diff, test results, and safety scope before merging.
6. Periodically promote a tested `development` milestone to `main` with a pull request.

## Forex bot safety
- XAUUSD is the target instrument unless explicitly changed.
- Trading stays disabled by default.
- Do not add live order execution without a separate review and explicit approval.
- Never commit credentials, API keys, passwords, or account information.
- Broker symbol specifications and session times must be verified against the selected broker; example specs are not authoritative.

## Current stacked work
Gold configuration is PR #1. Phase 1 market-data review is PR #2, currently based on the gold configuration branch. Merge PR #1 into `development` first; then retarget PR #2 to `development` so its changes can be reviewed and merged independently.
