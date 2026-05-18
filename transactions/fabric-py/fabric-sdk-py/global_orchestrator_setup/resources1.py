# Copyright 2015 gRPC authors.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Common resources used in the gRPC route guide example."""

import json

import test_pb2

def run_auction(bids: list):
    """
    Run a Vickrey (second-price sealed-bid) auction.
    bids: list of Bid messages
    Returns: test_pb2.AuctionResult with winner and final price
    """
    if not bids:
        return test_pb2.AuctionResult(
            winner="",
            bid_price=0,
            final_price=0,
            msg="No bids received",
        )

    # 1. Sort bids by price (lowest to highest)
    # Python's sort is stable, ensuring a deterministic winner in case of ties.
    sorted_bids = sorted(bids, key=lambda b: b.price)

    # 2. Select exactly one winner (the lowest bidder)
    winner = sorted_bids[0]

    # 3. Determine final price
    # If there is only one bidder, use their own bid price (especially for GPU clusters).
    # 3. Determine final price
    if len(sorted_bids) == 1:
        final_price = round(winner.price, 2)
        msg = f"Single bidder auction. Winner is {winner.server.address} with bid {round(winner.price, 2)}, pays their own bid {final_price}."
    else:
        # Vickrey Auction: Winner pays the price of the second-best (second-lowest) bid.
        final_price = round(sorted_bids[1].price, 2)
        msg = f"Competitive auction. Winner is {winner.server.address} with bid {round(winner.price, 2)}, pays second-best price {final_price}."

    return test_pb2.AuctionResult(
        winner=winner.server.address,
        bid_price=round(winner.price, 2),
        final_price=final_price,
        msg=msg)


def read_route_guide_database():
    """Reads the route guide database.

    Returns:
      The full contents of the route guide database as a sequence of
        route_guide_pb2.Features.
    """
    feature_list = []
    with open("test_db.json") as route_guide_db_file:
        for item in json.load(route_guide_db_file):
            feature = test_pb2.Transaction(
                senderAddr=test_pb2.WalletAddr(
                    addr=item["walletAddr"]
                ),
                recepientAddr=test_pb2.WalletAddr(
                    addr=item["transaction"]["receipient"]
                ),
                amount=item["transaction"]["amount"]
            )
            feature_list.append(feature)
    return feature_list