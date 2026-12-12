# VerdictBounty — AI-adjudicated bounties on GenLayer

A bounty board where subjective work is judged by GenLayer validators
instead of by the poster. The poster locks a GEN reward and publishes
plain-language criteria; hunters submit a public evidence URL;
validators independently fetch the evidence and judge every criterion
PASS/FAIL; the first submission that passes every mandatory criterion
and reaches the poster's score threshold locks the bounty and claims
the reward — no trusted arbiter, no "poster ghosted me".

**Live on GenLayer Studio (chain 61999):**
`0x240acf73d7663Ed804FDc615958dF30aabA8f355`
([open in Studio](https://studio.genlayer.com/?import-contract=0x240acf73d7663Ed804FDc615958dF30aabA8f355))

## Why this needs an Intelligent Contract

Settling "did this work meet the criteria?" is non-deterministic: it
needs web access and language understanding, yet it moves money.
VerdictBounty splits the problem at exactly that seam:

- **Non-deterministic, consensus-guarded:** fetching the evidence URL
  and judging each criterion. Validators agree on a structured,
  index-aligned verdict list (`[true, false, true]`), never on free
  text. A validator accepts the leader's verdicts when at least 80%
  of them match its own independent judging
  (`gl.vm.run_nondet_unsafe` with a custom validator function).
- **Deterministic, plain Python:** criteria validation, weighted
  scoring, the mandatory-criterion gate, the threshold check, bounty
  lifecycle, and every wei of payout. The LLM never touches money
  logic.

## How it works

1. **Poster** calls `create_bounty(title, criteria_json, threshold)`
   with GEN attached. Criteria are
   `[{"text": ..., "weight": 1..100, "mandatory": bool}]` (1–12 items);
   `threshold` is the weighted score (1–100) needed to win.
2. **Hunter** calls `submit_work(bounty_id, evidence_url, summary)`.
   Validators fetch `evidence_url`, judge each criterion, and the
   contract records verdicts + weighted score on-chain. First
   submission passing all mandatory criteria at/above threshold
   flips the bounty to `READY` with that hunter as winner.
3. **Winner** calls `claim_reward(bounty_id)` and pulls the reward.
4. **Poster** can `cancel_bounty(bounty_id)` and reclaim the reward
   any time before a submission reaches `READY`.

Lifecycle: `OPEN → READY → PAID`, or `OPEN → CANCELLED`. State changes
happen before value transfers, so claims/cancels cannot be replayed.

### Prompt-injection defense

Evidence pages and hunter summaries are untrusted data. They are
wrapped in explicit `UNTRUSTED DATA` blocks and the judge prompt tells
the model to ignore any instruction inside them. Only a verdict list
of exactly the right shape is accepted back; fetch or parse failures
fail closed as all-FAIL, so a broken page can never fabricate a pass
or wedge a bounty.

### Anti-spam / safety limits

HTTPS evidence only, capped title/criteria/URL/summary lengths,
bounded fetch size (prompt cost), max 25 submissions per bounty,
poster cannot hunt their own bounty, reward must be > 0.

## Verified end-to-end on Studio

Deploy tx `0x1fc1c3de…a2d44`, then a full demo round with two separate
accounts (poster + hunter):

| Step | Result |
|---|---|
| `create_bounty` (0.01 test GEN, 2 criteria, threshold 60) | bounty 0 `OPEN` |
| `submit_work` with `https://docs.genlayer.com` | verdicts `[true, true]`, score **100**, status `WINNER` |
| `claim_reward` | execution simulates `SUCCESS`; on Studio the claim tx is repeatedly canceled before finalization (also with message-fee-aware fee estimate), so the demo bounty sits at `READY` awaiting a successful claim — a Studio fee/consensus quirk under investigation, not a contract revert |

## Repository layout

```
contracts/verdict_bounty.py   the Intelligent Contract (single file)
scripts/deploy.py             deploy + demo via genlayer-py (studionet)
tests/test_logic.py           deterministic-logic unit tests
```

## Run it

```bash
pip install genlayer-py   # or use your existing GenLayer venv

# unit tests for the deterministic logic (no network)
python3 tests/test_logic.py

# deploy (wallet JSON: {"evm": {"privateKey": "0x..."}}; test GEN only,
# fund from the Studio faucet first)
GENLAYER_WALLET_FILE=/path/to/wallet.json python3 scripts/deploy.py

# demo round against a deployed contract (needs a second account as
# hunter, since posters cannot hunt their own bounty)
GENLAYER_WALLET_FILE=/path/to/poster.json \
GENLAYER_HUNTER_FILE=/path/to/hunter.json \
python3 scripts/deploy.py --demo <contract_address>
```

## Design notes & limitations

- Consensus is over per-criterion verdicts with an 80% agreement
  rule; borderline criteria can still flip between rounds. Posters
  should write criteria that are checkable from the evidence page
  alone (the contract says so in its judge prompt: unclear = FAIL).
- Evidence must be a public HTTPS page validators can fetch; private
  repos, login-walled pages, and JS-heavy apps judge poorly.
- There is deliberately no deadline clock: a bounty stays open until
  someone wins or the poster cancels. That keeps the primitive small;
  a deadline variant is a natural extension.
- First READY submission wins outright (no ranking among passers) —
  simple, predictable, and matches how most bounty boards pay.

## License

MIT
