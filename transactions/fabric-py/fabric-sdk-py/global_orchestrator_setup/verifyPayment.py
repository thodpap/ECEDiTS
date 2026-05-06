import asyncio
from hfc.fabric import Client

try:
    loop = asyncio.get_event_loop()
except RuntimeError:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
cli = Client(net_profile="test/fixtures/network.json")

# Use Org1 admin for querying
org1_admin = cli.get_user('org1.example.com', 'Admin')
cli.new_channel('businesschannel')

def verify_payment(winner_addr):
    try:
        response = loop.run_until_complete(cli.chaincode_query(
            requestor=org1_admin,
            channel_name='businesschannel',
            peers=['peer0.org1.example.com'],
            cc_name='ecerp_audit_cc',
            args=[winner_addr]
        ))
        # print(f"✅ Ledger query: {winner_addr} holds {response} units")
        return f"✅ Ledger query: {winner_addr} holds {response} units"
    except Exception as e:
        # print(f"❌ Failed to query ledger: {e}")
        return f"❌ Failed to query ledger: {e}"

# if __name__ == "__main__":
#     # Example: check balance for the auction winner
#     for i in range(0, 12):
#         verify_payment(f"10.0.0.{i}")
