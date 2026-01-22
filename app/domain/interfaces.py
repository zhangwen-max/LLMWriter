"""Domain层：接口抽象定义"""
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from app.domain.models import MemoryItem


class ILLMClient(ABC):
    """LLM客户端接口"""
    
    @abstractmethod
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
        pass
    
    @abstractmethod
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
        pass
    
    @abstractmethod
    def get_embedding(self, text: str) -> List[float]:
        """
        获取文本的向量嵌入
        
        Args:
            text: 输入文本
        
        Returns:
            向量嵌入列表
        """
        pass
    
    @abstractmethod
    def close(self):
        """关闭客户端，释放资源"""
        pass


class IVectorStore(ABC):
    """向量存储接口"""
    
    @abstractmethod
    def add_memory(self, memory: MemoryItem, embedding: List[float]):
        """
        添加记忆项到向量库
        
        Args:
            memory: 记忆项
            embedding: 向量嵌入
        """
        pass
    
    @abstractmethod
    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryItem]:
        """
        搜索记忆项
        
        Args:
            query_vector: 查询向量
            limit: 返回数量限制
            filters: 过滤条件字典
                - chapter_id_lt: 章节ID小于
                - chapter_id_gte: 章节ID大于等于
                - type: 记忆类型
                - status: 状态（仅Hook类型）
        
        Returns:
            记忆项列表
        """
        pass
    
    @abstractmethod
    def delete_memory(self, memory_id: str):
        """
        删除记忆项
        
        Args:
            memory_id: 记忆项ID
        """
        pass
    
    @abstractmethod
    def ensure_collection(self):
        """确保集合存在（创建索引等）"""
        pass
    
    @abstractmethod
    def delete_chapter_memories(self, chapter_num: int):
        """
        删除指定章节的所有记忆
        
        Args:
            chapter_num: 章节编号
        """
        pass
    
    @abstractmethod
    def healthcheck(self) -> bool:
        """
        健康检查
        
        Returns:
            是否可用
        """
        pass

