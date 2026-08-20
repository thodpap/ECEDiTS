from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Iterable as _Iterable, Mapping as _Mapping, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class AuctionRequest(_message.Message):
    __slots__ = ("workload_id", "cpu_name", "time", "ip", "auction_mode", "max_waiting_time", "deadline_s", "max_budget", "w_time", "w_energy", "w_co2", "w_price")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    CPU_NAME_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    IP_FIELD_NUMBER: _ClassVar[int]
    AUCTION_MODE_FIELD_NUMBER: _ClassVar[int]
    MAX_WAITING_TIME_FIELD_NUMBER: _ClassVar[int]
    DEADLINE_S_FIELD_NUMBER: _ClassVar[int]
    MAX_BUDGET_FIELD_NUMBER: _ClassVar[int]
    W_TIME_FIELD_NUMBER: _ClassVar[int]
    W_ENERGY_FIELD_NUMBER: _ClassVar[int]
    W_CO2_FIELD_NUMBER: _ClassVar[int]
    W_PRICE_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    cpu_name: str
    time: str
    ip: str
    auction_mode: str
    max_waiting_time: float
    deadline_s: float
    max_budget: float
    w_time: float
    w_energy: float
    w_co2: float
    w_price: float
    def __init__(self, workload_id: _Optional[str] = ..., cpu_name: _Optional[str] = ..., time: _Optional[str] = ..., ip: _Optional[str] = ..., auction_mode: _Optional[str] = ..., max_waiting_time: _Optional[float] = ..., deadline_s: _Optional[float] = ..., max_budget: _Optional[float] = ..., w_time: _Optional[float] = ..., w_energy: _Optional[float] = ..., w_co2: _Optional[float] = ..., w_price: _Optional[float] = ...) -> None: ...

class CpuInfo(_message.Message):
    __slots__ = ("cpu", "time")
    CPU_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    cpu: str
    time: str
    def __init__(self, cpu: _Optional[str] = ..., time: _Optional[str] = ...) -> None: ...

class AuctionResult(_message.Message):
    __slots__ = ("winner", "bid_price", "final_price", "msg", "auction_mode", "winner_total_co2_g", "winner_score", "winner_expected_time", "winner_waiting_time", "phase")
    WINNER_FIELD_NUMBER: _ClassVar[int]
    BID_PRICE_FIELD_NUMBER: _ClassVar[int]
    FINAL_PRICE_FIELD_NUMBER: _ClassVar[int]
    MSG_FIELD_NUMBER: _ClassVar[int]
    AUCTION_MODE_FIELD_NUMBER: _ClassVar[int]
    WINNER_TOTAL_CO2_G_FIELD_NUMBER: _ClassVar[int]
    WINNER_SCORE_FIELD_NUMBER: _ClassVar[int]
    WINNER_EXPECTED_TIME_FIELD_NUMBER: _ClassVar[int]
    WINNER_WAITING_TIME_FIELD_NUMBER: _ClassVar[int]
    PHASE_FIELD_NUMBER: _ClassVar[int]
    winner: str
    bid_price: float
    final_price: float
    msg: str
    auction_mode: str
    winner_total_co2_g: float
    winner_score: float
    winner_expected_time: float
    winner_waiting_time: float
    phase: str
    def __init__(self, winner: _Optional[str] = ..., bid_price: _Optional[float] = ..., final_price: _Optional[float] = ..., msg: _Optional[str] = ..., auction_mode: _Optional[str] = ..., winner_total_co2_g: _Optional[float] = ..., winner_score: _Optional[float] = ..., winner_expected_time: _Optional[float] = ..., winner_waiting_time: _Optional[float] = ..., phase: _Optional[str] = ...) -> None: ...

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
    __slots__ = ("price", "expected_kW", "expected_time", "server", "workload_id", "cpu_model", "location", "total_co2_g", "operational_co2_g", "embodied_co2_g", "pue", "grid_intensity_gco2_per_kwh", "it_energy_kwh", "facility_energy_kwh", "electricity_price_per_kwh", "embodied_kg_total", "waiting_time_s", "node_pubkey", "bid_signature", "image_cached", "image_size_bytes")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_KW_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_TIME_FIELD_NUMBER: _ClassVar[int]
    SERVER_FIELD_NUMBER: _ClassVar[int]
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    CPU_MODEL_FIELD_NUMBER: _ClassVar[int]
    LOCATION_FIELD_NUMBER: _ClassVar[int]
    TOTAL_CO2_G_FIELD_NUMBER: _ClassVar[int]
    OPERATIONAL_CO2_G_FIELD_NUMBER: _ClassVar[int]
    EMBODIED_CO2_G_FIELD_NUMBER: _ClassVar[int]
    PUE_FIELD_NUMBER: _ClassVar[int]
    GRID_INTENSITY_GCO2_PER_KWH_FIELD_NUMBER: _ClassVar[int]
    IT_ENERGY_KWH_FIELD_NUMBER: _ClassVar[int]
    FACILITY_ENERGY_KWH_FIELD_NUMBER: _ClassVar[int]
    ELECTRICITY_PRICE_PER_KWH_FIELD_NUMBER: _ClassVar[int]
    EMBODIED_KG_TOTAL_FIELD_NUMBER: _ClassVar[int]
    WAITING_TIME_S_FIELD_NUMBER: _ClassVar[int]
    NODE_PUBKEY_FIELD_NUMBER: _ClassVar[int]
    BID_SIGNATURE_FIELD_NUMBER: _ClassVar[int]
    IMAGE_CACHED_FIELD_NUMBER: _ClassVar[int]
    IMAGE_SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    price: float
    expected_kW: float
    expected_time: float
    server: IpAddr
    workload_id: str
    cpu_model: str
    location: str
    total_co2_g: float
    operational_co2_g: float
    embodied_co2_g: float
    pue: float
    grid_intensity_gco2_per_kwh: float
    it_energy_kwh: float
    facility_energy_kwh: float
    electricity_price_per_kwh: float
    embodied_kg_total: float
    waiting_time_s: float
    node_pubkey: str
    bid_signature: str
    image_cached: bool
    image_size_bytes: int
    def __init__(self, price: _Optional[float] = ..., expected_kW: _Optional[float] = ..., expected_time: _Optional[float] = ..., server: _Optional[_Union[IpAddr, _Mapping]] = ..., workload_id: _Optional[str] = ..., cpu_model: _Optional[str] = ..., location: _Optional[str] = ..., total_co2_g: _Optional[float] = ..., operational_co2_g: _Optional[float] = ..., embodied_co2_g: _Optional[float] = ..., pue: _Optional[float] = ..., grid_intensity_gco2_per_kwh: _Optional[float] = ..., it_energy_kwh: _Optional[float] = ..., facility_energy_kwh: _Optional[float] = ..., electricity_price_per_kwh: _Optional[float] = ..., embodied_kg_total: _Optional[float] = ..., waiting_time_s: _Optional[float] = ..., node_pubkey: _Optional[str] = ..., bid_signature: _Optional[str] = ..., image_cached: bool = ..., image_size_bytes: _Optional[int] = ...) -> None: ...

class WorkloadRequest(_message.Message):
    __slots__ = ("workload_id",)
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    def __init__(self, workload_id: _Optional[str] = ...) -> None: ...

class BidEntry(_message.Message):
    __slots__ = ("price", "expected_kW", "expected_time", "address", "timestamp", "cpu", "location", "total_co2_g", "operational_co2_g", "embodied_co2_g", "pue", "grid_intensity_gco2_per_kwh", "it_energy_kwh", "facility_energy_kwh", "electricity_price_per_kwh", "embodied_kg_total", "waiting_time_s")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_KW_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_TIME_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    TIMESTAMP_FIELD_NUMBER: _ClassVar[int]
    CPU_FIELD_NUMBER: _ClassVar[int]
    LOCATION_FIELD_NUMBER: _ClassVar[int]
    TOTAL_CO2_G_FIELD_NUMBER: _ClassVar[int]
    OPERATIONAL_CO2_G_FIELD_NUMBER: _ClassVar[int]
    EMBODIED_CO2_G_FIELD_NUMBER: _ClassVar[int]
    PUE_FIELD_NUMBER: _ClassVar[int]
    GRID_INTENSITY_GCO2_PER_KWH_FIELD_NUMBER: _ClassVar[int]
    IT_ENERGY_KWH_FIELD_NUMBER: _ClassVar[int]
    FACILITY_ENERGY_KWH_FIELD_NUMBER: _ClassVar[int]
    ELECTRICITY_PRICE_PER_KWH_FIELD_NUMBER: _ClassVar[int]
    EMBODIED_KG_TOTAL_FIELD_NUMBER: _ClassVar[int]
    WAITING_TIME_S_FIELD_NUMBER: _ClassVar[int]
    price: float
    expected_kW: float
    expected_time: float
    address: str
    timestamp: str
    cpu: str
    location: str
    total_co2_g: float
    operational_co2_g: float
    embodied_co2_g: float
    pue: float
    grid_intensity_gco2_per_kwh: float
    it_energy_kwh: float
    facility_energy_kwh: float
    electricity_price_per_kwh: float
    embodied_kg_total: float
    waiting_time_s: float
    def __init__(self, price: _Optional[float] = ..., expected_kW: _Optional[float] = ..., expected_time: _Optional[float] = ..., address: _Optional[str] = ..., timestamp: _Optional[str] = ..., cpu: _Optional[str] = ..., location: _Optional[str] = ..., total_co2_g: _Optional[float] = ..., operational_co2_g: _Optional[float] = ..., embodied_co2_g: _Optional[float] = ..., pue: _Optional[float] = ..., grid_intensity_gco2_per_kwh: _Optional[float] = ..., it_energy_kwh: _Optional[float] = ..., facility_energy_kwh: _Optional[float] = ..., electricity_price_per_kwh: _Optional[float] = ..., embodied_kg_total: _Optional[float] = ..., waiting_time_s: _Optional[float] = ...) -> None: ...

class WorkloadHistory(_message.Message):
    __slots__ = ("workload_id", "initiator_cpu", "server_ip", "initiator_location", "bids", "winner", "bid_price", "final_price", "auction_mode", "winner_total_co2_g", "max_waiting_time", "winner_expected_time", "winner_waiting_time")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    INITIATOR_CPU_FIELD_NUMBER: _ClassVar[int]
    SERVER_IP_FIELD_NUMBER: _ClassVar[int]
    INITIATOR_LOCATION_FIELD_NUMBER: _ClassVar[int]
    BIDS_FIELD_NUMBER: _ClassVar[int]
    WINNER_FIELD_NUMBER: _ClassVar[int]
    BID_PRICE_FIELD_NUMBER: _ClassVar[int]
    FINAL_PRICE_FIELD_NUMBER: _ClassVar[int]
    AUCTION_MODE_FIELD_NUMBER: _ClassVar[int]
    WINNER_TOTAL_CO2_G_FIELD_NUMBER: _ClassVar[int]
    MAX_WAITING_TIME_FIELD_NUMBER: _ClassVar[int]
    WINNER_EXPECTED_TIME_FIELD_NUMBER: _ClassVar[int]
    WINNER_WAITING_TIME_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    initiator_cpu: str
    server_ip: str
    initiator_location: str
    bids: _containers.RepeatedCompositeFieldContainer[BidEntry]
    winner: str
    bid_price: float
    final_price: float
    auction_mode: str
    winner_total_co2_g: float
    max_waiting_time: float
    winner_expected_time: float
    winner_waiting_time: float
    def __init__(self, workload_id: _Optional[str] = ..., initiator_cpu: _Optional[str] = ..., server_ip: _Optional[str] = ..., initiator_location: _Optional[str] = ..., bids: _Optional[_Iterable[_Union[BidEntry, _Mapping]]] = ..., winner: _Optional[str] = ..., bid_price: _Optional[float] = ..., final_price: _Optional[float] = ..., auction_mode: _Optional[str] = ..., winner_total_co2_g: _Optional[float] = ..., max_waiting_time: _Optional[float] = ..., winner_expected_time: _Optional[float] = ..., winner_waiting_time: _Optional[float] = ...) -> None: ...

class Empty(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NodeWaitingTime(_message.Message):
    __slots__ = ("address", "busy", "workload_id", "waiting_time_s", "progress_pct")
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    BUSY_FIELD_NUMBER: _ClassVar[int]
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    WAITING_TIME_S_FIELD_NUMBER: _ClassVar[int]
    PROGRESS_PCT_FIELD_NUMBER: _ClassVar[int]
    address: str
    busy: bool
    workload_id: str
    waiting_time_s: float
    progress_pct: float
    def __init__(self, address: _Optional[str] = ..., busy: bool = ..., workload_id: _Optional[str] = ..., waiting_time_s: _Optional[float] = ..., progress_pct: _Optional[float] = ...) -> None: ...

class NodeWaitingTimeList(_message.Message):
    __slots__ = ("nodes",)
    NODES_FIELD_NUMBER: _ClassVar[int]
    nodes: _containers.RepeatedCompositeFieldContainer[NodeWaitingTime]
    def __init__(self, nodes: _Optional[_Iterable[_Union[NodeWaitingTime, _Mapping]]] = ...) -> None: ...

class WorkloadCompleteNotice(_message.Message):
    __slots__ = ("address", "workload_id")
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    address: str
    workload_id: str
    def __init__(self, address: _Optional[str] = ..., workload_id: _Optional[str] = ...) -> None: ...

class SeedBusyRequest(_message.Message):
    __slots__ = ("address", "workload_id", "total_duration_s", "completion_pct")
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    TOTAL_DURATION_S_FIELD_NUMBER: _ClassVar[int]
    COMPLETION_PCT_FIELD_NUMBER: _ClassVar[int]
    address: str
    workload_id: str
    total_duration_s: float
    completion_pct: float
    def __init__(self, address: _Optional[str] = ..., workload_id: _Optional[str] = ..., total_duration_s: _Optional[float] = ..., completion_pct: _Optional[float] = ...) -> None: ...

class ConfirmRequest(_message.Message):
    __slots__ = ("workload_id", "address", "accept")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    ACCEPT_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    address: str
    accept: bool
    def __init__(self, workload_id: _Optional[str] = ..., address: _Optional[str] = ..., accept: bool = ...) -> None: ...

class ConfirmReply(_message.Message):
    __slots__ = ("status", "msg", "final_price")
    STATUS_FIELD_NUMBER: _ClassVar[int]
    MSG_FIELD_NUMBER: _ClassVar[int]
    FINAL_PRICE_FIELD_NUMBER: _ClassVar[int]
    status: str
    msg: str
    final_price: float
    def __init__(self, status: _Optional[str] = ..., msg: _Optional[str] = ..., final_price: _Optional[float] = ...) -> None: ...

class ExecutionReport(_message.Message):
    __slots__ = ("workload_id", "address", "exec_duration_s", "exit_code", "energy_available", "rapl_energy_kwh", "marginal_energy_kwh", "cpu_total_ns", "online_cpus", "image_cached", "image_size_bytes", "pull_duration_s")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    EXEC_DURATION_S_FIELD_NUMBER: _ClassVar[int]
    EXIT_CODE_FIELD_NUMBER: _ClassVar[int]
    ENERGY_AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    RAPL_ENERGY_KWH_FIELD_NUMBER: _ClassVar[int]
    MARGINAL_ENERGY_KWH_FIELD_NUMBER: _ClassVar[int]
    CPU_TOTAL_NS_FIELD_NUMBER: _ClassVar[int]
    ONLINE_CPUS_FIELD_NUMBER: _ClassVar[int]
    IMAGE_CACHED_FIELD_NUMBER: _ClassVar[int]
    IMAGE_SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    PULL_DURATION_S_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    address: str
    exec_duration_s: float
    exit_code: int
    energy_available: bool
    rapl_energy_kwh: float
    marginal_energy_kwh: float
    cpu_total_ns: int
    online_cpus: int
    image_cached: bool
    image_size_bytes: int
    pull_duration_s: float
    def __init__(self, workload_id: _Optional[str] = ..., address: _Optional[str] = ..., exec_duration_s: _Optional[float] = ..., exit_code: _Optional[int] = ..., energy_available: bool = ..., rapl_energy_kwh: _Optional[float] = ..., marginal_energy_kwh: _Optional[float] = ..., cpu_total_ns: _Optional[int] = ..., online_cpus: _Optional[int] = ..., image_cached: bool = ..., image_size_bytes: _Optional[int] = ..., pull_duration_s: _Optional[float] = ...) -> None: ...

class SettlementResult(_message.Message):
    __slots__ = ("workload_id", "address", "state", "paid_to_node", "refund_client", "slash", "delta_cost", "delta_time", "reputation", "energy_verified", "msg")
    WORKLOAD_ID_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    PAID_TO_NODE_FIELD_NUMBER: _ClassVar[int]
    REFUND_CLIENT_FIELD_NUMBER: _ClassVar[int]
    SLASH_FIELD_NUMBER: _ClassVar[int]
    DELTA_COST_FIELD_NUMBER: _ClassVar[int]
    DELTA_TIME_FIELD_NUMBER: _ClassVar[int]
    REPUTATION_FIELD_NUMBER: _ClassVar[int]
    ENERGY_VERIFIED_FIELD_NUMBER: _ClassVar[int]
    MSG_FIELD_NUMBER: _ClassVar[int]
    workload_id: str
    address: str
    state: str
    paid_to_node: float
    refund_client: float
    slash: float
    delta_cost: float
    delta_time: float
    reputation: float
    energy_verified: bool
    msg: str
    def __init__(self, workload_id: _Optional[str] = ..., address: _Optional[str] = ..., state: _Optional[str] = ..., paid_to_node: _Optional[float] = ..., refund_client: _Optional[float] = ..., slash: _Optional[float] = ..., delta_cost: _Optional[float] = ..., delta_time: _Optional[float] = ..., reputation: _Optional[float] = ..., energy_verified: bool = ..., msg: _Optional[str] = ...) -> None: ...
