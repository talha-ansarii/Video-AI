from langgraph.graph import StateGraph, END
from state import AgentState
from agent_node import agent_node
from decision import should_continue
from langgraph.prebuilt import ToolNode
from tools import adjust_volume, trim_video, crop_video, extract_audio, resize_video, speed_up_video, convert_format, generate_thumbnail, remove_silence, auto_reframe, add_captions


workflow = StateGraph(AgentState)

workflow.add_node("agent", agent_node)
tools = [adjust_volume, trim_video, crop_video, extract_audio, resize_video, speed_up_video, convert_format, generate_thumbnail, remove_silence, auto_reframe, add_captions]
workflow.add_node("tools", ToolNode(tools))

workflow.set_entry_point("agent")

workflow.add_conditional_edges(
    "agent",
    should_continue,
    {
        "tools": "tools",
        "end": END,
    },
)

workflow.add_edge("tools", "agent")

graph = workflow.compile()
