from dotenv import load_dotenv
load_dotenv()

from graph import graph
from langchain_core.messages import HumanMessage

input_video = "input/test4.mp4"

# Example prompts to test different tools:
prompts = [
    f"Increase the volume of this video by 1.5x. File path is {input_video}",
    f"Trim this video from 00:00:00 to 00:00:05. File path is {input_video}",
    f"Crop this video to 500x500 starting at 10,10. File path is {input_video}",
    f"Extract audio from this video as mp3. File path is {input_video}",
    f"Resize this video to 480x360. File path is {input_video}",
    f"Speed up this video by 2x. File path is {input_video}",
    f"Convert this video to mkv format. File path is {input_video}",
    f"Generate a thumbnail for this video at 00:00:02. File path is {input_video}",
    f"Remove silence from this video. File path is {input_video}",
    f"Auto reframe this video to vertical 9:16. File path is {input_video}",
    f"Add captions to this video. File path is {input_video}",
    f"Generate a viral AI thumbnail for this video. File path is {input_video}",
]

# Select a prompt to run (change index to test different prompts)
selected_prompt = prompts[-1]

print(f"Running prompt: {selected_prompt}")

state = {
    "messages": [
        HumanMessage(
            content=f"add subtitles and generate thumbnail of {input_video}"
        )
    ]
}

result = graph.invoke(state)
# print(result) # Uncomment to see full state
print(f"Final Output: {result['messages'][-1].content}")
print("Done. Check the temp/ folder for results.")
