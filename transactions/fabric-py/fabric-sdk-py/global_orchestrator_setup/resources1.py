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

    # Sort bids by price ascending
    sorted_bids = sorted(bids, key=lambda b: b.price, reverse=False)

    # Winner is lowest bidder
    winner = sorted_bids[0]

    # Price to pay = second lowest bid (or their own if only one bidder)
    final_price = sorted_bids[1].price if len(sorted_bids) > 1 else winner.price

    return test_pb2.AuctionResult(
        winner=winner.server.address,
        bid_price=winner.price,
        final_price=final_price,
        msg=f"Winner is {winner.server.address} with bid {winner.price}, pays {final_price}")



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