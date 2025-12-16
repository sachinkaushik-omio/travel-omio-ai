from __future__ import annotations

from typing import Annotated, Callable, Literal, Optional, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph, add_messages
from langgraph.prebuilt import ToolNode

from app.config import Settings, get_settings
from app.graph.state import ConversationMetadata, SlotState
from app.instrumentation.langfuse import configure_trace
from app.prompts import get_system_prompt
from app.tools.registry import get_tools


class GraphState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    slots: SlotState
    metadata: ConversationMetadata


def build_graph(settings: Optional[Settings] = None):
    # Import lazily to keep module import side effects minimal (important for tests/environments
    # that intentionally don't have network/SSL access).
    from langchain_openai import ChatOpenAI

    settings = settings or get_settings()
    tools = get_tools()
    # Pass reasoning_effort as a direct parameter instead of in model_kwargs
    llm_kwargs = {
        "model": settings.openai_model,
        "api_key": settings.openai_api_key,
        "temperature": 0,
        "streaming": True,
    }
    if settings.openai_reasoning_effort:
        llm_kwargs["reasoning_effort"] = settings.openai_reasoning_effort
    llm = ChatOpenAI(**llm_kwargs)
    llm_with_tools = llm.bind_tools(tools)
    tool_node = ToolNode(tools)

    async def agent_node(state: GraphState) -> dict:
        configure_trace(state["metadata"].conversation_id, settings=settings)
        response = await llm_with_tools.ainvoke(state["messages"])
        return {"messages": [response]}

    def route_after_agent(state: GraphState) -> Literal["tools", "end"]:
        last = state["messages"][-1] if state["messages"] else None
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    def passthrough(state: GraphState) -> GraphState:
        return state

    graph = StateGraph(GraphState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)
    graph.add_node("final", passthrough)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route_after_agent, {"tools": "tools", "end": "final"})
    graph.add_edge("tools", "agent")
    graph.add_edge("final", END)

    return graph.compile()


def initial_state(user_message: str, metadata: ConversationMetadata) -> GraphState:
    base_messages = [
        SystemMessage(content=get_system_prompt()),
        HumanMessage(content=user_message),
    ]
    return {
        "messages": base_messages,
        "slots": SlotState(),
        "metadata": metadata,
    }

