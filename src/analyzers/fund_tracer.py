"""
Fund Flow Tracer — traces stolen/exploited funds across chains.

Features:
1. Multi-hop tracing (follow funds through 10+ wallets)
2. Bridge detection (cross-chain transfers)
3. Mixer detection (Tornado Cash, Sinbad, etc.)
4. DEX swap tracking (token → ETH → token)
5. Exchange deposit detection (CEX deposits for freezing)
"""

import asyncio
from dataclasses import dataclass
from typing import Optional


@dataclass
class FundFlow:
    source: str
    destination: str
    amount: float
    token: str
    chain: str
    tx_hash: str
    hop_number: int
    is_bridge: bool = False
    is_mixer: bool = False
    is_exchange: bool = False


class FundTracer:
    """Traces fund flows across multiple chains and protocols."""
    
    KNOWN_MIXERS = {
        "tornado_cash": "0x722122dF12D4e14e13Ac3b6895a86e84145b6967",
        "sinbad": "0x84443CFd09A48AF9eE515C2b15C3182b79e5D3D8",
    }
    
    KNOWN_BRIDGES = {
        "wormhole": "0x3ee18B2214AFF97000D974cf647E7C347E8fa585",
        "stargate": "0x8731d54E9D02c286767d56ac03e8037C07e01e98",
    }
    
    KNOWN_EXCHANGES = {
        "binance": ["0x28C6c06298d514Db089934071355E5743bf21d60"],
        "coinbase": ["0x71660c4005BA85c37ccec55d0C4493E66Fe775d3"],
        "okx": ["0x6cC5F688a315f3dC28A7781717a9A798a59fDA7b"],
    }
    
    def __init__(self, config: dict):
        self.max_hops = config.get("max_hops", 10)
        self.min_amount_usd = config.get("min_amount_usd", 100)
    
    async def trace(self, raw_data: dict, entities: list) -> dict:
        """Trace fund flows from source entities."""
        flows = []
        
        for entity in entities:
            entity_flows = await self._trace_from_entity(entity, raw_data)
            flows.extend(entity_flows)
        
        # Build flow graph
        graph = self._build_flow_graph(flows)
        
        # Identify endpoints
        endpoints = self._identify_endpoints(flows)
        
        # Check for mixing/bridging
        mixing_detected = any(f.is_mixer for f in flows)
        bridge_detected = any(f.is_bridge for f in flows)
        exchange_deposits = [f for f in flows if f.is_exchange]
        
        return {
            "total_flows": len(flows),
            "total_hops": max((f.hop_number for f in flows), default=0),
            "graph": graph,
            "endpoints": endpoints,
            "mixing_detected": mixing_detected,
            "bridge_detected": bridge_detected,
            "exchange_deposits": [
                {"exchange": f.destination, "amount": f.amount, "tx": f.tx_hash}
                for f in exchange_deposits
            ],
            "risk_score": self._calculate_risk(flows),
            "confidence": 0.9 if flows else 0,
        }
    
    async def _trace_from_entity(self, entity: str, raw_data: dict) -> list:
        """Trace funds from a single entity."""
        flows = []
        visited = set()
        queue = [(entity, 0)]
        
        while queue:
            current, hop = queue.pop(0)
            if current in visited or hop >= self.max_hops:
                continue
            visited.add(current)
            
            # Get outgoing transfers
            transfers = self._get_outgoing_transfers(current, raw_data)
            
            for transfer in transfers:
                flow = FundFlow(
                    source=current,
                    destination=transfer["to"],
                    amount=transfer["amount"],
                    token=transfer.get("token", "SOL/ETH"),
                    chain=transfer.get("chain", "unknown"),
                    tx_hash=transfer.get("tx", ""),
                    hop_number=hop,
                    is_bridge=self._is_bridge(transfer["to"]),
                    is_mixer=self._is_mixer(transfer["to"]),
                    is_exchange=self._is_exchange(transfer["to"]),
                )
                flows.append(flow)
                queue.append((transfer["to"], hop + 1))
        
        return flows
    
    def _get_outgoing_transfers(self, address: str, raw_data: dict) -> list:
        # Would query chain for outgoing transfers
        return []
    
    def _is_bridge(self, address: str) -> bool:
        return any(address.lower() == addr.lower() 
                   for addrs in self.KNOWN_BRIDGES.values() 
                   for addr in (addrs if isinstance(addrs, list) else [addrs]))
    
    def _is_mixer(self, address: str) -> bool:
        return any(address.lower() == addr.lower() 
                   for addr in self.KNOWN_MIXERS.values())
    
    def _is_exchange(self, address: str) -> bool:
        return any(address.lower() == addr.lower() 
                   for addrs in self.KNOWN_EXCHANGES.values() 
                   for addr in addrs)
    
    def _build_flow_graph(self, flows: list) -> dict:
        nodes = set()
        edges = []
        for f in flows:
            nodes.add(f.source)
            nodes.add(f.destination)
            edges.append({
                "from": f.source, "to": f.destination,
                "amount": f.amount, "token": f.token,
                "tx": f.tx_hash, "hop": f.hop_number,
            })
        return {"nodes": list(nodes), "edges": edges}
    
    def _identify_endpoints(self, flows: list) -> list:
        """Find final destinations of funds."""
        destinations = set()
        sources = set()
        for f in flows:
            sources.add(f.source)
            destinations.add(f.destination)
        # Endpoints = destinations that aren't also sources
        return list(destinations - sources)
    
    def _calculate_risk(self, flows: list) -> float:
        if not flows:
            return 0
        risk = 0
        if any(f.is_mixer for f in flows):
            risk += 40
        if any(f.is_bridge for f in flows):
            risk += 20
        if max((f.hop_number for f in flows), default=0) > 5:
            risk += 15
        return min(risk, 100)
