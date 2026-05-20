"""
ChainSleuth Core Engine — Orchestrates forensics pipeline.

Flow:
1. Parse user query → extract entities (wallets, txs, tokens)
2. Fetch on-chain data from multi-chain indexer
3. Run analyzers (cluster, rug, trace)
4. Feed results to MiMo for reasoning
5. Generate human-readable report
"""

import asyncio
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

from src.agents.mimo_client import MiMoClient
from src.analyzers.cluster import ClusterAnalyzer
from src.analyzers.rug_detector import RugDetector
from src.analyzers.fund_tracer import FundTracer
from src.core.indexer import MultiChainIndexer


class QueryType(Enum):
    TRACE_FUNDS = "trace_funds"
    CLUSTER_ANALYSIS = "cluster_analysis"
    RUG_DETECTION = "rug_detection"
    WALLET_PROFILE = "wallet_profile"
    GENERAL_INVESTIGATION = "general_investigation"


@dataclass
class InvestigationResult:
    query: str
    query_type: QueryType
    raw_data: dict
    analysis: dict
    report: str
    confidence: float
    risk_score: float
    entities: list = field(default_factory=list)
    visualizations: list = field(default_factory=list)


class ChainSleuthEngine:
    """Main forensics engine — coordinates all components."""
    
    def __init__(self, config: dict):
        self.config = config
        self.mimo = MiMoClient(
            api_key=config["mimo"]["api_key"],
            model=config["mimo"].get("model", "mimo-v2.5-pro"),
        )
        self.indexer = MultiChainIndexer(config["chains"])
        self.cluster = ClusterAnalyzer(config.get("cluster", {}))
        self.rug = RugDetector(config.get("rug", {}))
        self.tracer = FundTracer(config.get("tracer", {}))
    
    async def investigate(self, query: str) -> InvestigationResult:
        """Main investigation pipeline."""
        
        # Step 1: Parse query with MiMo
        parsed = await self._parse_query(query)
        query_type = QueryType(parsed["type"])
        entities = parsed["entities"]
        
        # Step 2: Fetch on-chain data
        raw_data = await self._fetch_data(query_type, entities)
        
        # Step 3: Run appropriate analyzer
        analysis = await self._analyze(query_type, raw_data, entities)
        
        # Step 4: Generate report with MiMo
        report = await self._generate_report(query, query_type, raw_data, analysis)
        
        # Step 5: Calculate scores
        risk_score = analysis.get("risk_score", 0)
        confidence = analysis.get("confidence", 0)
        
        return InvestigationResult(
            query=query,
            query_type=query_type,
            raw_data=raw_data,
            analysis=analysis,
            report=report,
            confidence=confidence,
            risk_score=risk_score,
            entities=entities,
        )
    
    async def _parse_query(self, query: str) -> dict:
        """Use MiMo to parse natural language query into structured action."""
        prompt = f"""Analyze this blockchain forensics query and extract:
1. Query type (trace_funds, cluster_analysis, rug_detection, wallet_profile, general_investigation)
2. Entities: wallet addresses, transaction hashes, token names, chains
3. Time range if specified
4. Any specific chains mentioned

Query: {query}

Respond as JSON:
{{"type": "...", "entities": [...], "time_range": "...", "chains": [...]}}"""
        
        response = await self.mimo.generate(prompt, max_tokens=500)
        return self._parse_json(response)
    
    async def _fetch_data(self, query_type: QueryType, entities: list) -> dict:
        """Fetch relevant on-chain data based on query type."""
        tasks = []
        
        for entity in entities:
            if entity.startswith("0x") and len(entity) == 42:
                tasks.append(self.indexer.get_wallet_data(entity))
            elif entity.startswith("0x") and len(entity) == 66:
                tasks.append(self.indexer.get_transaction(entity))
            elif len(entity) >= 32:
                tasks.append(self.indexer.get_token_data(entity))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return {"results": [r for r in results if not isinstance(r, Exception)]}
    
    async def _analyze(self, query_type: QueryType, raw_data: dict, entities: list) -> dict:
        """Run the appropriate analyzer."""
        analyzers = {
            QueryType.CLUSTER_ANALYSIS: self.cluster.analyze,
            QueryType.RUG_DETECTION: self.rug.analyze,
            QueryType.TRACE_FUNDS: self.tracer.trace,
            QueryType.WALLET_PROFILE: self.cluster.profile_wallet,
            QueryType.GENERAL_INVESTIGATION: self._general_analysis,
        }
        
        analyzer = analyzers.get(query_type, self._general_analysis)
        return await analyzer(raw_data, entities)
    
    async def _general_analysis(self, raw_data: dict, entities: list) -> dict:
        """Fallback analysis for general queries."""
        return {"type": "general", "data_points": len(raw_data.get("results", []))}
    
    async def _generate_report(self, query: str, query_type: QueryType, 
                                raw_data: dict, analysis: dict) -> str:
        """Generate human-readable forensic report using MiMo."""
        prompt = f"""You are ChainSleuth, an expert blockchain forensics analyst.

A user asked: "{query}"

Query type: {query_type.value}

Raw on-chain data summary:
{self._summarize_data(raw_data)}

Analysis results:
{self._summarize_analysis(analysis)}

Generate a clear, professional forensic report that:
1. Answers the user's question directly
2. Highlights suspicious patterns found
3. Provides risk assessment (1-10 scale)
4. Includes relevant transaction hashes and addresses
5. Suggests next steps for investigation

Format as a structured report with headers."""
        
        return await self.mimo.generate(prompt, max_tokens=2000)
    
    def _summarize_data(self, raw_data: dict) -> str:
        results = raw_data.get("results", [])
        return f"{len(results)} data points fetched from chain"
    
    def _summarize_analysis(self, analysis: dict) -> str:
        return str(analysis)[:500]
    
    def _parse_json(self, text: str) -> dict:
        import json
        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            return json.loads(text[start:end])
        except Exception:
            return {"type": "general_investigation", "entities": [], "chains": []}
