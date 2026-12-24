#!/usr/bin/env python3
"""Rough size of the traffic fake ads could take, as a low / middle / high range. Plain arithmetic, no AI.

  python3 lost_traffic.py
Every input lives in lost_traffic.json and is invented. Replace them with your own numbers before quoting any result.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))


def estimate(i):
    clicks = i["brand_searches_per_month"] * i["share_of_searches_showing_a_fake"] * i["share_of_those_clicking_the_fake"]
    new = clicks * i["share_who_were_new_customers"]
    funded = new * i["new_visitor_to_funded_account"]
    return {"clicks_taken": clicks, "existing_customers_exposed": clicks - new, "funded_accounts_lost": funded, "value_lost": funded * i["value_per_funded_account"]}


if __name__ == "__main__":
    cases = json.load(open(os.path.join(HERE, "lost_traffic.json")))["cases"]
    got = {c: estimate(i) for c, i in cases.items()}
    for k in got["low"]:
        print(f"{k.replace('_', ' '):28}" + "".join(f"{got[c][k]:>14,.0f}" for c in ("low", "middle", "high")))
