/*
Copyright IBM Corp. 2016 All Rights Reserved.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

		 http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
*/

package main

//WARNING - this chaincode's ID is hard-coded in chaincode_example04 to illustrate one way of
//calling chaincode from a chaincode. If this example is modified, chaincode_example04.go has
//to be modified as well with the new ID of chaincode_example02.
//chaincode_example05 show's how chaincode ID can be passed in as a parameter instead of
//hard-coding.

import (
	"fmt"
	"strconv"
	"sort"
	"encoding/json"

	"github.com/hyperledger/fabric/core/chaincode/shim"
	pb "github.com/hyperledger/fabric/protos/peer"
)

type Bid struct {
	Bidder string `json:"bidder"`
	Price  int    `json:"price"`
}

// SimpleChaincode example simple Chaincode implementation
type SimpleChaincode struct {
}

func (t *SimpleChaincode) Init(stub shim.ChaincodeStubInterface) pb.Response {
	fmt.Println("ex02 Init")
	_, args := stub.GetFunctionAndParameters()
	
	if len(args)%2 != 0 {
		return shim.Error("Incorrect argument numbers. Expecting pairs of (ID, Value)")
	}

	for i := 0; i < len(args); i += 2 {
		id := args[i]
		val, err := strconv.Atoi(args[i+1])
		if err != nil {
			return shim.Error(fmt.Sprintf("Expecting integer value for %s", id))
		}
		err = stub.PutState(id, []byte(strconv.Itoa(val)))
		if err != nil {
			return shim.Error(err.Error())
		}
		fmt.Printf("Initialized %s with %d\n", id, val)
	}

	return shim.Success(nil)
}

func (t *SimpleChaincode) Invoke(stub shim.ChaincodeStubInterface) pb.Response {
	fmt.Println("ex02 Invoke")
	function, args := stub.GetFunctionAndParameters()
	if function == "invoke" {
		// Make payment of X units from A to B
		return t.invoke(stub, args)
	} else if function == "delete" {
		// Deletes an entity from its state
		return t.delete(stub, args)
	} else if function == "query" {
		// the old "Query" is now implemtned in invoke
		return t.query(stub, args)
	} else if function == "recordBid" {
		// Records a bid for a workload
		return t.recordBid(stub, args)
	} else if function == "publishWorkload" {
		// Publishes a workload to the ledger
		return t.publishWorkload(stub, args)
	} else if function == "getBids" {
		// Returns all bids for a workload
		return t.getBids(stub, args)
	} else if function == "getWorkload" {
		// Returns workload details
		return t.getWorkload(stub, args)
	} else if function == "finalizeAuction" {
		// Finalizes an auction using Vickrey logic
		return t.finalizeAuction(stub, args)
	}

	return shim.Error("Invalid invoke function name. Expecting \"invoke\" \"delete\" \"query\" \"recordBid\" \"publishWorkload\" \"getBids\" \"getWorkload\" \"finalizeAuction\"")
}

// Transaction makes payment of X units from A to B
func (t *SimpleChaincode) invoke(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	var A, B string    // Entities
	var Aval, Bval int // Asset holdings
	var X int          // Transaction value
	var err error

	if len(args) != 3 {
		return shim.Error("Incorrect number of arguments. Expecting 3")
	}

	A = args[0]
	B = args[1]

	// Get the state from the ledger
	// TODO: will be nice to have a GetAllState call to ledger
	Avalbytes, err := stub.GetState(A)
	if err != nil {
		return shim.Error("Failed to get state")
	}
	if Avalbytes == nil {
		return shim.Error("Entity not found")
	}
	Aval, _ = strconv.Atoi(string(Avalbytes))

	Bvalbytes, err := stub.GetState(B)
	if err != nil {
		return shim.Error("Failed to get state")
	}
	if Bvalbytes == nil {
		return shim.Error("Entity not found")
	}
	Bval, _ = strconv.Atoi(string(Bvalbytes))

	// Perform the execution
	X, err = strconv.Atoi(args[2])
	if err != nil {
		return shim.Error("Invalid transaction amount, expecting a integer value")
	}
	Aval = Aval - X
	Bval = Bval + X
	fmt.Printf("Aval = %d, Bval = %d\n", Aval, Bval)

	// Write the state back to the ledger
	err = stub.PutState(A, []byte(strconv.Itoa(Aval)))
	if err != nil {
		return shim.Error(err.Error())
	}

	err = stub.PutState(B, []byte(strconv.Itoa(Bval)))
	if err != nil {
		return shim.Error(err.Error())
	}

	return shim.Success(nil)
}

// Deletes an entity from state
func (t *SimpleChaincode) delete(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 1 {
		return shim.Error("Incorrect number of arguments. Expecting 1")
	}

	A := args[0]

	// Delete the key from the state in ledger
	err := stub.DelState(A)
	if err != nil {
		return shim.Error("Failed to delete state")
	}

	return shim.Success(nil)
}

// query callback representing the query of a chaincode
func (t *SimpleChaincode) query(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	var A string // Entities
	var err error

	if len(args) != 1 {
		return shim.Error("Incorrect number of arguments. Expecting name of the person to query")
	}

	A = args[0]

	// Get the state from the ledger
	Avalbytes, err := stub.GetState(A)
	if err != nil {
		jsonResp := "{\"Error\":\"Failed to get state for " + A + "\"}"
		return shim.Error(jsonResp)
	}

	if Avalbytes == nil {
		jsonResp := "{\"Error\":\"Nil amount for " + A + "\"}"
		return shim.Error(jsonResp)
	}

	jsonResp := "{\"Name\":\"" + A + "\",\"Amount\":\"" + string(Avalbytes) + "\"}"
	fmt.Printf("Query Response:%s\n", jsonResp)
	return shim.Success(Avalbytes)
}

// recordBid stores a bid in the ledger: workload_id, bidder_ip, price
func (t *SimpleChaincode) recordBid(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 3 {
		return shim.Error("Incorrect number of arguments. Expecting 3 (workload_id, bidder_ip, price)")
	}

	workloadID := args[0]
	bidderIP := args[1]
	price := args[2]

	// Create a unique key for the bid
	bidKey := fmt.Sprintf("BID_%s_%s", workloadID, bidderIP)

	err := stub.PutState(bidKey, []byte(price))
	if err != nil {
		return shim.Error("Failed to record bid on ledger")
	}

	fmt.Printf("✅ Recorded bid: %s from %s for %s\n", price, bidderIP, workloadID)
	return shim.Success(nil)
}

// publishWorkload stores workload details in the ledger: workload_id, type, cpu_name, time
func (t *SimpleChaincode) publishWorkload(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 4 {
		return shim.Error("Incorrect number of arguments. Expecting 4 (workload_id, workload_type, cpu_name, time)")
	}

	workloadID := args[0]
	// Join details with a separator for easy parsing
	details := fmt.Sprintf("%s|%s|%s", args[1], args[2], args[3])

	err := stub.PutState("WORKLOAD_"+workloadID, []byte(details))
	if err != nil {
		return shim.Error("Failed to publish workload on ledger")
	}

	fmt.Printf("✅ Published workload: %s (Details: %s)\n", workloadID, details)
	return shim.Success(nil)
}

// getWorkload returns workload details: type|cpu_name|time
func (t *SimpleChaincode) getWorkload(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 1 {
		return shim.Error("Incorrect number of arguments. Expecting 1 (workload_id)")
	}
	val, err := stub.GetState("WORKLOAD_" + args[0])
	if err != nil {
		return shim.Error("Failed to get workload")
	}
	return shim.Success(val)
}

// getBids returns all bids for a workload as a JSON array string
func (t *SimpleChaincode) getBids(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 1 {
		return shim.Error("Incorrect number of arguments. Expecting 1 (workload_id)")
	}

	workloadID := args[0]
	startKey := fmt.Sprintf("BID_%s_", workloadID)
	endKey := fmt.Sprintf("BID_%s_~", workloadID)

	resultsIterator, err := stub.GetStateByRange(startKey, endKey)
	if err != nil {
		return shim.Error(err.Error())
	}
	defer resultsIterator.Close()

	var buffer string
	buffer = "["
	bArrayMemberAlreadyWritten := false
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return shim.Error(err.Error())
		}
		if bArrayMemberAlreadyWritten == true {
			buffer += ","
		}
		bidderIP := queryResponse.Key[len(startKey):]
		buffer += fmt.Sprintf("{\"bidder\": \"%s\", \"price\": \"%s\"}", bidderIP, string(queryResponse.Value))
		bArrayMemberAlreadyWritten = true
	}
	buffer += "]"

	return shim.Success([]byte(buffer))
}

// finalizeAuction: workload_id, initiator_id
func (t *SimpleChaincode) finalizeAuction(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 2 {
		return shim.Error("Incorrect number of arguments. Expecting 2 (workload_id, initiator_id)")
	}

	workloadID := args[0]
	initiatorID := args[1]

	// 1. Get all bids
	startKey := fmt.Sprintf("BID_%s_", workloadID)
	endKey := fmt.Sprintf("BID_%s_~", workloadID)

	resultsIterator, err := stub.GetStateByRange(startKey, endKey)
	if err != nil {
		return shim.Error(err.Error())
	}
	defer resultsIterator.Close()

	var bids []Bid
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return shim.Error(err.Error())
		}
		bidderIP := queryResponse.Key[len(startKey):]
		price, _ := strconv.Atoi(string(queryResponse.Value))
		bids = append(bids, Bid{Bidder: bidderIP, Price: price})
	}

	if len(bids) == 0 {
		return shim.Error("No bids received for this auction")
	}

	// 2. Sort bids by price (lowest to highest)
	sort.Slice(bids, func(i, j int) bool {
		return bids[i].Price < bids[j].Price
	})

	winner := bids[0]
	finalPrice := winner.Price

	if len(bids) > 1 {
		// Vickrey: second lowest price
		finalPrice = bids[1].Price
	}

	// 3. Execute Payment
	paymentArgs := []string{initiatorID, winner.Bidder, strconv.Itoa(finalPrice)}
	t.invoke(stub, paymentArgs)

	// Return winner and final price
	result := fmt.Sprintf("{\"winner\": \"%s\", \"final_price\": %d}", winner.Bidder, finalPrice)
	return shim.Success([]byte(result))
}

func main() {
	err := shim.Start(new(SimpleChaincode))
	if err != nil {
		fmt.Printf("Error starting Simple chaincode: %s", err)
	}
}
