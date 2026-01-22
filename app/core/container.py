"""依赖注入容器"""
from injector import Module, singleton, provider, Injector
from app.domain.interfaces import ILLMClient, IVectorStore
from app.infrastructure.llm.qwen_client import QwenClient
from app.infrastructure.vector_store import get_vector_store
from app.services.chapter_service import ChapterService
from app.services.rag_service import RAGService
from app.services.memory_service import MemoryService
from app.services.project_service import ProjectService


class AppModule(Module):
    """应用模块：注册所有服务依赖"""
    
    @singleton
    @provider
    def provide_llm_client(self) -> ILLMClient:
        """提供LLM客户端"""
        return QwenClient()
    
    @singleton
    @provider
    def provide_vector_store(self) -> IVectorStore:
        """提供向量存储"""
        return get_vector_store()
    
    @singleton
    @provider
    def provide_rag_service(
        self,
        llm: ILLMClient,
        vector_store: IVectorStore
    ) -> RAGService:
        """提供RAG服务"""
        return RAGService(llm, vector_store)
    
    @singleton
    @provider
    def provide_memory_service(
        self,
        llm: ILLMClient,
        vector_store: IVectorStore
    ) -> MemoryService:
        """提供记忆服务"""
        return MemoryService(llm, vector_store)
    
    @singleton
    @provider
    def provide_chapter_service(
        self,
        llm: ILLMClient,
        rag: RAGService,
        memory: MemoryService
    ) -> ChapterService:
        """提供章节服务"""
        return ChapterService(llm, rag, memory)
    
    @singleton
    @provider
    def provide_project_service(
        self,
        vector_store: IVectorStore
    ) -> ProjectService:
        """提供项目服务"""
        return ProjectService(vector_store)


# 全局容器实例
container = Injector([AppModule()])

