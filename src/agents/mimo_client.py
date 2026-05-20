"""
Xiaomi MiMo API Client — reasoning engine for ChainSleuth.

MiMo handles:
1. Query parsing (natural language → structured forensics queries)
2. Pattern recognition (identify suspicious patterns in data)
3. Report generation (human-readable forensic reports)
4. Risk assessment (reasoning about threat levels)
"""

import asyncio
import aiohttp
from typing import Optional


class MiMoClient:
    """Xiaomi MiMo API client for forensics reasoning."""
    
    def __init__(self, api_key: str, model: str = "mimo-v2.5-pro",
                 base_url: str = "https://api.mimo.xiaomi.com/v1"):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None:
            self.session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self.session
    
    async def generate(self, prompt: str, system: str = None,
                       max_tokens: int = 2000, temperature: float = 0.3) -> str:
        """Generate response from MiMo."""
        session = await self._get_session()
        
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        
        try:
            async with session.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data["choices"][0]["message"]["content"]
                else:
                    error = await resp.text()
                    raise Exception(f"MiMo API error {resp.status}: {error}")
        except Exception as e:
            raise Exception(f"MiMo request failed: {e}")
    
    async def analyze_transaction(self, tx_data: dict) -> dict:
        """Analyze a transaction for suspicious patterns."""
        prompt = f"""Analyze this blockchain transaction for suspicious activity:

Transaction: {tx_data}

Identify:
1. Is this transaction suspicious? Why?
2. What pattern does it match? (mixing, wash trading, exploit, etc.)
3. Risk level (1-10)
4. Recommended actions

Respond as JSON."""
        
        response = await self.generate(prompt, max_tokens=1000)
        return self._parse_json(response)
    
    async def cluster_reasoning(self, cluster_data: dict) -> dict:
        """Reason about wallet cluster relationships."""
        prompt = f"""Analyze this wallet cluster data:

{cluster_data}

Determine:
1. Are these wallets controlled by the same entity?
2. What is their likely purpose? (trading bot, sybil, mixer, etc.)
3. Risk assessment
4. Evidence supporting your conclusion

Respond as JSON."""
        
        response = await self.generate(prompt, max_tokens=1500)
        return self._parse_json(response)
    
    async def summarize_forensics(self, investigation_data: dict) -> str:
        """Generate a human-readable forensic summary."""
        prompt = f"""You are an expert blockchain forensics analyst.

Investigation data:
{investigation_data}

Write a clear, professional forensic report with:
1. Executive Summary
2. Key Findings
3. Risk Assessment
4. Evidence Timeline
5. Recommendations

Be specific with addresses, amounts, and timestamps."""
        
        return await self.generate(prompt, max_tokens=3000)
    
    def _parse_json(self, text: str) -> dict:
        import json
        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            return json.loads(text[start:end])
        except Exception:
            return {"raw": text}
    
    async def close(self):
        if self.session:
            await self.session.close()
