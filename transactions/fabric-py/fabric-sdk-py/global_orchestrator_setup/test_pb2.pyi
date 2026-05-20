from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Empty(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ClusterList(_message.Message):
    __slots__ = ("clusters",)
    CLUSTERS_FIELD_NUMBER: _ClassVar[int]
    clusters: _containers.RepeatedCompositeFieldContainer[ClusterInfo]
    def __init__(self, clusters: _Optional[_Iterable[_Union[ClusterInfo, _Mapping]]] = ...) -> None: ...

class ClusterInfo(_message.Message):
    __slots__ = ("cluster_id", "cluster_type", "orchestrator_ip", "port", "status")
    CLUSTER_ID_FIELD_NUMBER: _ClassVar[int]
    CLUSTER_TYPE_FIELD_NUMBER: _ClassVar[int]
    ORCHESTRATOR_IP_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    cluster_id: str
    cluster_type: str
    orchestrator_ip: str
    port: int
    status: str
    def __init__(self, cluster_id: _Optional[str] = ..., cluster_type: _Optional[str] = ..., orchestrator_ip: _Optional[str] = ..., port: _Optional[int] = ..., status: _Optional[str] = ...) -> None: ...

class AuctionRequest(_message.Message):
    __slots__ = ("workload_id", "cpu_name", "time", "ip", "memory")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    CPU_NAME_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    IP_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    cpu_name: str
    time: str
    ip: str
    memory: str
    def __init__(self, workload_id: _Optional[str] = ..., cpu_name: _Optional[str] = ..., time: _Optional[str] = ..., ip: _Optional[str] = ..., memory: _Optional[str] = ...) -> None: ...

class CpuInfo(_message.Message):
    __slots__ = ("cpu", "time", "remaining_seconds", "memory")
    CPU_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    REMAINING_SECONDS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    cpu: str
    time: str
    remaining_seconds: int
    memory: str
    def __init__(self, cpu: _Optional[str] = ..., time: _Optional[str] = ..., remaining_seconds: _Optional[int] = ..., memory: _Optional[str] = ...) -> None: ...

class AuctionResult(_message.Message):
    __slots__ = ("winner", "bid_price", "final_price", "msg")
    WINNER_FIELD_NUMBER: _ClassVar[int]
    BID_PRICE_FIELD_NUMBER: _ClassVar[int]
    FINAL_PRICE_FIELD_NUMBER: _ClassVar[int]
    MSG_FIELD_NUMBER: _ClassVar[int]
    winner: str
    bid_price: float
    final_price: float
    msg: str
    def __init__(self, winner: _Optional[str] = ..., bid_price: _Optional[float] = ..., final_price: _Optional[float] = ..., msg: _Optional[str] = ...) -> None: ...

class Message(_message.Message):
    __slots__ = ("contents",)
    CONTENTS_FIELD_NUMBER: _ClassVar[int]
    contents: str
    def __init__(self, contents: _Optional[str] = ...) -> None: ...

class WalletAddr(_message.Message):
    __slots__ = ("addr",)
    ADDR_FIELD_NUMBER: _ClassVar[int]
    addr: str
    def __init__(self, addr: _Optional[str] = ...) -> None: ...

class Transaction(_message.Message):
    __slots__ = ("amount", "senderAddr", "recepientAddr")
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    SENDERADDR_FIELD_NUMBER: _ClassVar[int]
    RECEPIENTADDR_FIELD_NUMBER: _ClassVar[int]
    amount: int
    senderAddr: WalletAddr
    recepientAddr: WalletAddr
    def __init__(self, amount: _Optional[int] = ..., senderAddr: _Optional[_Union[WalletAddr, _Mapping]] = ..., recepientAddr: _Optional[_Union[WalletAddr, _Mapping]] = ...) -> None: ...

class IpAddr(_message.Message):
    __slots__ = ("address",)
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    address: str
    def __init__(self, address: _Optional[str] = ...) -> None: ...

class Bid(_message.Message):
    __slots__ = ("price", "expected_watts", "expected_time", "server", "workload_id", "cpu_model", "location")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_WATTS_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_TIME_FIELD_NUMBER: _ClassVar[int]
    SERVER_FIELD_NUMBER: _ClassVar[int]
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    CPU_MODEL_FIELD_NUMBER: _ClassVar[int]
    LOCATION_FIELD_NUMBER: _ClassVar[int]
    price: float
    expected_watts: float
    expected_time: float
    server: IpAddr
    workload_id: str
    cpu_model: str
    location: str
    def __init__(self, price: _Optional[float] = ..., expected_watts: _Optional[float] = ..., expected_time: _Optional[float] = ..., server: _Optional[_Union[IpAddr, _Mapping]] = ..., workload_id: _Optional[str] = ..., cpu_model: _Optional[str] = ..., location: _Optional[str] = ...) -> None: ...

class WorkloadRequest(_message.Message):
    __slots__ = ("workload_id",)
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    def __init__(self, workload_id: _Optional[str] = ...) -> None: ...

class BidEntry(_message.Message):
    __slots__ = ("price", "expected_watts", "expected_time", "address", "timestamp", "cpu", "location")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_WATTS_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_TIME_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    TIMESTAMP_FIELD_NUMBER: _ClassVar[int]
    CPU_FIELD_NUMBER: _ClassVar[int]
    LOCATION_FIELD_NUMBER: _ClassVar[int]
    price: float
    expected_watts: float
    expected_time: float
    address: str
    timestamp: str
    cpu: str
    location: str
    def __init__(self, price: _Optional[float] = ..., expected_watts: _Optional[float] = ..., expected_time: _Optional[float] = ..., address: _Optional[str] = ..., timestamp: _Optional[str] = ..., cpu: _Optional[str] = ..., location: _Optional[str] = ...) -> None: ...

class WorkloadHistory(_message.Message):
    __slots__ = ("workload_id", "initiator_cpu", "server_ip", "initiator_location", "bids", "winner", "bid_price", "final_price")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    INITIATOR_CPU_FIELD_NUMBER: _ClassVar[int]
    SERVER_IP_FIELD_NUMBER: _ClassVar[int]
    INITIATOR_LOCATION_FIELD_NUMBER: _ClassVar[int]
    BIDS_FIELD_NUMBER: _ClassVar[int]
    WINNER_FIELD_NUMBER: _ClassVar[int]
    BID_PRICE_FIELD_NUMBER: _ClassVar[int]
    FINAL_PRICE_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    initiator_cpu: str
    server_ip: str
    initiator_location: str
    bids: _containers.RepeatedCompositeFieldContainer[BidEntry]
    winner: str
    bid_price: float
    final_price: float
    def __init__(self, workload_id: _Optional[str] = ..., initiator_cpu: _Optional[str] = ..., server_ip: _Optional[str] = ..., initiator_location: _Optional[str] = ..., bids: _Optional[_Iterable[_Union[BidEntry, _Mapping]]] = ..., winner: _Optional[str] = ..., bid_price: _Optional[float] = ..., final_price: _Optional[float] = ...) -> None: ...
