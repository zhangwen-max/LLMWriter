"""Ali LLM 客户端封装"""
import json
import logging
import time
from typing import Optional, List, Dict, Any
import httpx
from app.config import config

logger = logging.getLogger(__name__)


class AliLLMClient:
    """Ali LLM 客户端"""
    
    def __init__(self):
        self.api_key = config.ALI_API_KEY
        self.base_url = config.ALI_BASE_URL
        self.model = config.ALI_CHAT_MODEL
        self.client = httpx.Client(timeout=120.0)
    
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> str:
        """
        生成文本
        
        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            temperature: 温度参数
            max_tokens: 最大 token 数
            json_mode: 是否强制 JSON 输出
        
        Returns:
            生成的文本
        """
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        
        # 记录请求日志
        logger.info(f"LLM Request - Model: {self.model}, Messages: {len(messages)}")
        
        # 记录完整的 Prompt 到日志文件
        self._log_prompt(system_prompt, user_prompt, temperature, max_tokens, json_mode)
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = self.client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                result = response.json()
                
                content = result["choices"][0]["message"]["content"]
                
                # 记录响应日志
                logger.info(f"LLM Response - Length: {len(content)}")
                
                return content
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    # 速率限制，指数退避
                    wait_time = (2 ** attempt) + (time.time() % 1)
                    logger.warning(f"Rate limited, retrying in {wait_time:.2f}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
                    raise
            except Exception as e:
                logger.error(f"LLM request failed: {e}")
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt)
                    time.sleep(wait_time)
                    continue
                raise
        
        raise Exception("LLM request failed after retries")
    
    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.3,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """
        生成 JSON 格式输出（带重试和严格 JSON 提示）
        
        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            temperature: 温度参数（JSON 模式建议较低）
            max_retries: 最大重试次数
        
        Returns:
            解析后的 JSON 字典
        """
        strict_prompt = user_prompt + "\n\n重要：必须输出严格有效的 JSON 格式，不要包含任何解释性文字或代码块标记。"
        
        for attempt in range(max_retries):
            try:
                content = self.generate(
                    system_prompt=system_prompt,
                    user_prompt=strict_prompt if attempt > 0 else user_prompt,
                    temperature=temperature,
                    json_mode=True,
                )
                
                # 尝试提取 JSON（可能被 markdown 代码块包裹）
                content = content.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()
                
                return json.loads(content)
                
            except json.JSONDecodeError as e:
                logger.warning(f"JSON parse failed (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    continue
                raise ValueError(f"无法解析 JSON 响应: {e}")
            except Exception as e:
                logger.error(f"JSON generation failed: {e}")
                if attempt < max_retries - 1:
                    continue
                raise
    
    def _log_prompt(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: Optional[int],
        json_mode: bool,
    ):
        """记录完整的 Prompt 到日志文件"""
        import os
        from pathlib import Path
        from datetime import datetime
        
        # 创建 prompts 日志目录
        log_dir = Path("logs/prompts")
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成日志文件名（按日期）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 精确到毫秒
        log_file = log_dir / f"prompt_{timestamp}.txt"
        
        # 写入完整 prompt
        with open(log_file, "w", encoding="utf-8") as f:
            f.write("=" * 80 + "\n")
            f.write(f"Prompt 日志 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            
            f.write("【请求参数】\n")
            f.write(f"Model: {self.model}\n")
            f.write(f"Temperature: {temperature}\n")
            f.write(f"Max Tokens: {max_tokens if max_tokens else '未设置'}\n")
            f.write(f"JSON Mode: {json_mode}\n")
            f.write("\n" + "-" * 80 + "\n\n")
            
            f.write("【System Prompt】\n")
            f.write("-" * 80 + "\n")
            f.write(system_prompt)
            f.write("\n\n" + "-" * 80 + "\n\n")
            
            f.write("【User Prompt】\n")
            f.write("-" * 80 + "\n")
            f.write(user_prompt)
            f.write("\n\n" + "=" * 80 + "\n")
        
        logger.info(f"Prompt 已记录到: {log_file}")
    
    def close(self):
        """关闭客户端"""
        self.client.close()

