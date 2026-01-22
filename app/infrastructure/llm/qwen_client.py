"""Qwen LLM客户端实现（实现ILLMClient接口）"""
import json
import logging
import time
from typing import Optional, List, Dict, Any
import httpx
from app.domain.interfaces import ILLMClient
from app.core.config import settings

logger = logging.getLogger(__name__)


class QwenClient(ILLMClient):
    """Qwen LLM客户端（实现ILLMClient接口）"""
    
    def __init__(self):
        self.api_key = settings.ALI_API_KEY
        self.base_url = settings.ALI_BASE_URL
        self.model = settings.ALI_CHAT_MODEL
        self.embedding_model = settings.ALI_EMBEDDING_MODEL
        self.client = httpx.Client(timeout=120.0)
        self._embedding_client = None  # 延迟初始化
    
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        生成文本
        
        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词（可选）
            temperature: 温度参数
            max_tokens: 最大token数
        
        Returns:
            生成的文本
        """
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        # 记录请求日志
        logger.info(f"LLM Request - Model: {self.model}, Messages: {len(messages)}")
        
        # 记录完整的 Prompt 到日志文件
        self._log_prompt(system_prompt or "", prompt, temperature, max_tokens, False)
        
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
        prompt: str,
        schema: Any,
        system_prompt: Optional[str] = None,
        temperature: float = 0.3
    ) -> Any:
        """
        生成JSON格式的文本并解析为指定schema
        
        Args:
            prompt: 用户提示词
            schema: Pydantic模型类或类型
            system_prompt: 系统提示词（可选）
            temperature: 温度参数
        
        Returns:
            解析后的对象
        """
        # 构建JSON模式提示
        if hasattr(schema, 'model_json_schema'):
            # Pydantic模型
            json_schema = schema.model_json_schema()
            schema_prompt = f"\n\n请输出严格有效的JSON格式，符合以下schema：\n{json.dumps(json_schema, indent=2, ensure_ascii=False)}"
        elif schema == dict:
            # 普通字典
            schema_prompt = "\n\n请输出严格有效的JSON格式。"
        else:
            schema_prompt = "\n\n请输出严格有效的JSON格式。"
        
        strict_prompt = prompt + schema_prompt
        
        max_retries = 2
        for attempt in range(max_retries):
            try:
                content = self.generate(
                    prompt=strict_prompt if attempt > 0 else prompt + schema_prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=None,
                )
                
                # 尝试提取JSON（可能被markdown代码块包裹）
                content = content.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()
                
                # 解析JSON
                json_data = json.loads(content)
                
                # 如果schema是Pydantic模型，进行验证
                if hasattr(schema, 'model_validate'):
                    return schema.model_validate(json_data)
                else:
                    return json_data
                
            except json.JSONDecodeError as e:
                logger.warning(f"JSON parse failed (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    continue
                raise ValueError(f"无法解析JSON响应: {e}")
            except Exception as e:
                logger.error(f"JSON generation failed: {e}")
                if attempt < max_retries - 1:
                    continue
                raise
    
    def get_embedding(self, text: str) -> List[float]:
        """
        获取文本的向量嵌入
        
        Args:
            text: 输入文本
        
        Returns:
            向量嵌入列表
        """
        # 延迟初始化embedding客户端
        if self._embedding_client is None:
            from app.infrastructure.llm.embedding import AliEmbeddingClient
            self._embedding_client = AliEmbeddingClient()
        
        return self._embedding_client.embed_single(text)
    
    def _log_prompt(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: Optional[int],
        json_mode: bool,
    ):
        """记录完整的Prompt到日志文件"""
        import os
        from pathlib import Path
        from datetime import datetime
        
        # 创建prompts日志目录
        log_dir = Path("logs/prompts")
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成日志文件名（按日期）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 精确到毫秒
        log_file = log_dir / f"prompt_{timestamp}.txt"
        
        # 写入完整prompt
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
            
            if system_prompt:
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
        """关闭客户端，释放资源"""
        self.client.close()
        if self._embedding_client:
            self._embedding_client.close()

