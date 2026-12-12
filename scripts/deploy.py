#!/usr/bin/env python3
"""Deploy VerdictBounty to GenLayer Studio (chain 61999) and smoke-test it.

Uses genlayer-py against studionet. The deployer key is read from a
local wallet JSON file (path via GENLAYER_WALLET_FILE); it is never
printed. Only test GEN is used: fund the wallet from the Studio
faucet first if its balance is low.

Usage:
  GENLAYER_WALLET_FILE=/path/to/wallet.json python3 scripts/deploy.py
  python3 scripts/deploy.py --demo <contract_address>
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HTTPS_PROXY", "http://127.0.0.1:18080")
os.environ.setdefault("https_proxy", "http://127.0.0.1:18080")

from genlayer_py import create_account, create_client  # noqa: E402
from genlayer_py.chains import studionet  # noqa: E402

CONTRACT = Path(__file__).parent.parent / "contracts" / "verdict_bounty.py"
MAX_FEE_WEI = 500_000_000_000_000_000  # sanity cap: 0.5 test GEN


def load_account():
    path = os.environ.get("GENLAYER_WALLET_FILE")
    if not path:
        sys.exit("set GENLAYER_WALLET_FILE to a wallet JSON with evm.privateKey")
    wallet = json.loads(Path(path).read_text())
    return create_account(wallet["evm"]["privateKey"])


def fees(client):
    est = client.estimate_transaction_fees()
    fee_value, distribution = est.get("feeValue"), est.get("distribution")
    if not distribution or not isinstance(fee_value, int) \
            or not (0 < fee_value <= MAX_FEE_WEI):
        sys.exit("bad fee estimate: %r" % (est,))
    return {"distribution": distribution, "feeValue": fee_value}


def wait(client, tx_id, label):
    print(label, "tx:", tx_id)
    final = client.wait_for_finalization(tx_id, interval=15000, retries=40)
    status = final.get("status") if isinstance(final, dict) else str(final)
    print(label, "finalized:", status)
    return final


def deploy(client, account):
    code = CONTRACT.read_text(encoding="utf-8")
    tx_id = client.deploy_contract(code=code, account=account,
                                   fees=fees(client))
    final = wait(client, tx_id, "deploy")
    # The deployed address is in the finalized receipt; print the keys
    # we can find so the caller can record it verbatim.
    print(json.dumps(final, default=str)[:2000])
    return tx_id


def demo(client, account, address):
    """Create a bounty, submit evidence as a second account, read back.

    The poster cannot hunt their own bounty, so the hunter is a
    separate throwaway account (GENLAYER_HUNTER_FILE, same JSON shape;
    fund it with test GEN from the faucet before running).
    """
    hunter_path = os.environ.get("GENLAYER_HUNTER_FILE")
    if not hunter_path:
        sys.exit("set GENLAYER_HUNTER_FILE for the demo hunter account")
    hunter = create_account(
        json.loads(Path(hunter_path).read_text())["evm"]["privateKey"])
    print("hunter:", hunter.address,
          "balance wei:", client.get_balance(hunter.address))
    criteria = json.dumps([
        {"text": "The page is the official GenLayer documentation "
                 "homepage or docs landing page",
         "weight": 60, "mandatory": True},
        {"text": "The page mentions Intelligent Contracts",
         "weight": 40, "mandatory": False},
    ])
    reward = 10**16  # 0.01 test GEN
    tx = client.write_contract(
        address=address, function_name="create_bounty", account=account,
        args=["Demo: point at the GenLayer docs", criteria, 60],
        value=reward, fees=fees(client))
    wait(client, tx, "create_bounty")
    print("bounty 0:", client.read_contract(
        address=address, function_name="get_bounty", args=[0]))
    tx = client.write_contract(
        address=address, function_name="submit_work", account=hunter,
        args=[0, "https://docs.genlayer.com",
              "Official GenLayer docs landing page."],
        fees=fees(client))
    wait(client, tx, "submit_work")
    print("submission 0:", client.read_contract(
        address=address, function_name="get_submission", args=[0]))
    print("stats:", client.read_contract(
        address=address, function_name="get_stats", args=[]))


if __name__ == "__main__":
    account = load_account()
    client = create_client(chain=studionet, account=account)
    assert client.chain_id == 61999, client.chain_id
    print("deployer:", account.address,
          "balance wei:", client.get_balance(account.address))
    if len(sys.argv) > 2 and sys.argv[1] == "--demo":
        demo(client, account, sys.argv[2])
    else:
        deploy(client, account)
