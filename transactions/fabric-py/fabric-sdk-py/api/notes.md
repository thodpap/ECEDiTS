# Step 1
We first create the test.proto creating services
and response and request methods.

# Step 2
After doing so, we generate the appropriate files with the following command run from within the folder (this will generate the files we need to continue):
python -m grpc_tools.protoc -I. --python_out=. --pyi_out=. --grpc_python_out=. test.proto

# Step 3
We then create the test_db.json and resources.py to simulate extracting and reading data from a CSV database
Will later change this to getting data from the ledger, this is for simulation purposes.

# Step 4
We create the server and the clients and then we run

# Our API
Goal is to receive the bids from different clients or clusters, save them then find out winning bid and return a response.
For this reason, the server will feature a 


### This api has 3 clients : Thread client, will simulate 10 different IP's sending bids to the server,
### startAuction client is the first one and needs to be called for the server to start the auction timer
### and accept bids. Finally, client fetches data from the CSV database to verify that everything has been
### executed correctly.