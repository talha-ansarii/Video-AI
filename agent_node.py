from tools import adjust_volume, trim_video, crop_video, extract_audio, resize_video, speed_up_video, convert_format, generate_thumbnail, remove_silence, auto_reframe, add_captions
from langchain_google_genai import ChatGoogleGenerativeAI

llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0
)

tools = [adjust_volume, trim_video, crop_video, extract_audio, resize_video, speed_up_video, convert_format, generate_thumbnail, remove_silence, auto_reframe, add_captions]
llm_with_tools = llm.bind_tools(tools)

from langchain_core.messages import SystemMessage

# System prompt to guide the agent in chaining tools
system_prompt = SystemMessage(
    content="""You are an advanced video editing assistant. 
    You have access to a variety of tools to edit video and audio.
    
    CRITICAL INSTRUCTION FOR MULTI-STEP TASKS:
    When the user asks for multiple operations (e.g., "trim and then add captions"), you MUST chain the tools.
    1. Perform the first operation on the input file.
    2. Get the *output file path* from the first tool's result.
    3. Use that *new output file output* as the `input_file` for the next operation.
    4. Repeat until all steps are done.
    
    Do NOT use the original input file for subsequent steps if the video content has supposedly changed!
    Always return the final processing status.
    """
)

def agent_node(state):
    messages = [system_prompt] + state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}
